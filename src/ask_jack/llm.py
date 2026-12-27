"""Unified OpenAI-compatible Chat Completions client for Z.ai and Google Gemini.

Both Z.ai (https://api.z.ai/api/paas/v4) and Google's Gemini API
(https://generativelanguage.googleapis.com/v1beta/openai) expose an OpenAI-compatible
/chat/completions endpoint with tool calling, so one client supports both providers
cleanly, alongside an offline FakeLLM for no-key previews and tests.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any

import httpx

from ask_jack.core.types import LLMResponse, ModelSettings, Usage

_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


class LLMError(RuntimeError):
    """Raised when an upstream LLM provider call fails."""


class QuotaExceededError(LLMError):
    """Raised on HTTP 429 from the upstream provider."""


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    label: str
    base_url: str
    key_env: str
    default_model: str
    # Conservative USD per 1M tokens: (input_rate, output_rate)
    usd_per_1m_input: float
    usd_per_1m_output: float
    # Default reasoning_effort sent on OpenAI-compatible payloads to avoid slow max-thinking defaults.
    # Z.ai glm-5.3-flash forces thinking on and defaults to "max"; "low" is its fastest supported level.
    # Google Gemini 2.5 Flash supports "none" to disable thinking completely.
    default_reasoning_effort: str | None = None


PROVIDERS: dict[str, ProviderConfig] = {
    "zai": ProviderConfig(
        name="zai",
        label="Z.ai",
        base_url="https://api.z.ai/api/paas/v4",
        key_env="ZAI_API_KEY",
        default_model="glm-5.3-flash",
        usd_per_1m_input=0.15,
        usd_per_1m_output=0.50,
        default_reasoning_effort="low",
    ),
    "gemini": ProviderConfig(
        name="gemini",
        label="Google Gemini API",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        key_env="GEMINI_API_KEY",
        default_model="gemini-2.5-flash",
        usd_per_1m_input=0.30,
        usd_per_1m_output=2.50,
        default_reasoning_effort="none",
    ),
}


def estimate_cost_usd(
    prompt_tokens: int,
    completion_tokens: int,
    provider: ProviderConfig,
) -> float:
    return (
        (prompt_tokens / 1_000_000.0) * provider.usd_per_1m_input
        + (completion_tokens / 1_000_000.0) * provider.usd_per_1m_output
    )


def strip_think_tags(text: str) -> str:
    return _THINK_BLOCK.sub("", text).strip()


class OpenAICompatLLM:
    """Async OpenAI-compatible Chat Completions client for Z.ai and Gemini."""

    def __init__(
        self,
        provider: ProviderConfig,
        api_key: str,
        *,
        model: str | None = None,
        reasoning_effort: str | None = None,
        timeout: float = 45.0,
    ) -> None:
        self.provider = provider
        self.provider_name = provider.name
        self.default_model = model or provider.default_model
        self.reasoning_effort = (
            provider.default_reasoning_effort if reasoning_effort is None else (reasoning_effort or None)
        )
        self._api_key = api_key
        self._timeout = timeout

    def build_payload(
        self,
        messages: list[dict[str, Any]],
        settings: ModelSettings,
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": settings.model or self.default_model,
            "messages": messages,
            "max_tokens": settings.max_output_tokens,
        }
        if settings.temperature is not None:
            payload["temperature"] = settings.temperature
        effort = settings.reasoning_effort if settings.reasoning_effort is not None else self.reasoning_effort
        if effort:
            payload["reasoning_effort"] = effort
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        return payload

    async def chat(
        self,
        messages: list[dict[str, Any]],
        settings: ModelSettings,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        url = f"{self.provider.base_url.rstrip('/')}/chat/completions"
        payload = self.build_payload(messages, settings, tools=tools)

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise LLMError(f"{self.provider.label} network error: {exc}") from exc

        if resp.status_code == 429:
            raise QuotaExceededError(
                f"{self.provider.label} rate limit or quota reached (HTTP 429)."
            )
        if resp.status_code >= 400:
            snippet = resp.text[:240].replace("\n", " ")
            raise LLMError(f"{self.provider.label} HTTP {resp.status_code}: {snippet}")

        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise LLMError(f"{self.provider.label} returned no choices.")

        choice = choices[0]
        raw_msg = choice.get("message") or {}
        content = strip_think_tags(str(raw_msg.get("content") or ""))
        tool_calls = raw_msg.get("tool_calls") or []

        raw_usage = data.get("usage") or {}
        prompt_t = int(raw_usage.get("prompt_tokens") or 0)
        comp_t = int(raw_usage.get("completion_tokens") or 0)
        total_t = int(raw_usage.get("total_tokens") or (prompt_t + comp_t))
        cost = estimate_cost_usd(prompt_t, comp_t, self.provider)

        return LLMResponse(
            message={
                "role": "assistant",
                "content": content,
                "tool_calls": tool_calls,
            },
            usage=Usage(
                prompt_tokens=prompt_t,
                completion_tokens=comp_t,
                total_tokens=total_t,
                estimated_cost_usd=cost,
            ),
            finish_reason=choice.get("finish_reason"),
        )


class FakeLLM:
    """Offline zero-cost LLM for tests and no-API-key previews.

    Calls get_project_info on the first step when a known project slug or 'mario'
    appears in the user's question, then returns a clean grounded summary from the
    tool observation so the full ReAct + asset pipeline can be verified offline.
    """

    provider_name = "fake"
    default_model = "fake-offline"
    reasoning_effort: str | None = None

    @staticmethod
    def _mario_card_response(latest_q: str) -> LLMResponse:
        asset_choice = ["comparison.png"]
        if any(k in latest_q for k in ("note", "harness", "loop")):
            asset_choice = ["v3_loop.svg", "astra-notes-off.png"]
        elif any(k in latest_q for k in ("dqn", "live", "speed")):
            asset_choice = ["ddqn.png"]
        elif any(k in latest_q for k in ("death", "fail", "goomba")):
            asset_choice = ["run1_landing.png"]

        card_json = {
            "project_slug": "mario-ops",
            "headline": "The model mattered; the in-game notes did not.",
            "metrics": [
                {"label": "Astra flags", "value": "5 of 9"},
                {"label": "Smaller models", "value": "0 of 12"},
                {"label": "Live DQN speed", "value": "0.8 ms/step"},
            ],
            "bullets": [
                "**Controlled test:** GPT-6.3 Astra cleared World 1-1 across all harness setups, including one flag with notes turned off.",
                "**Same harness, smaller models:** two smaller vision models reached **0 of 12** flags on the exact same V3 loop (p ≈ 0.006).",
                "**Speed vs. generality:** the 1.7M-parameter Double DQN plays live (~0.8 ms), while Astra needs ~5 s per API call.",
            ],
            "details": (
                "Offline preview mode (no `ZAI_API_KEY` or `GEMINI_API_KEY` set). "
                "Honest caveats from the brief: 3 games per arm is a small sample, the "
                "Double DQN checkpoint flag rate was not formally benchmarked across seeds, "
                "and 64-vCPU AWS scaling remains deferred."
            ),
            "asset_files": asset_choice,
            "follow_ups": [
                "Did the in-game notes actually help Astra reach the flag?",
                "Why can the small Double DQN play live while GPT-6.3 Astra cannot?",
                "How did Mario Ops move from Colab notebooks to Docker and AWS?",
            ],
        }
        return LLMResponse(
            message={"role": "assistant", "content": json.dumps(card_json)},
            usage=Usage(),
            finish_reason="stop",
        )

    @staticmethod
    def _cs336_card_response(latest_q: str) -> LLMResponse:
        asset_choice = ["stage2_training_curves.png"]
        if any(k in latest_q for k in ("sst5", "sst-5", "lora", "sentiment")):
            asset_choice = ["sst5_accuracy.png"]
        elif any(k in latest_q for k in ("hellaswag", "gpt-2", "gpt2", "compare")):
            asset_choice = ["inference_progress.png", "sst5_accuracy.png"]
        elif any(k in latest_q for k in ("sweep", "spike")):
            asset_choice = ["lr_sweep.png"]
        elif any(k in latest_q for k in ("tinystories", "22.7m", "track 1")):
            asset_choice = ["tinystories_curves.png"]

        card_json = {
            "project_slug": "cs336",
            "headline": "Three tracks scaled from 22.7M on Colab T4 to a 1.38B GPT-2 XL-level model on Modal.",
            "metrics": [
                {"label": "Track 3 CORE", "value": "0.2584"},
                {"label": "Total Modal cost", "value": "USD 156.10"},
                {"label": "124M HellaSwag", "value": "31.19%"},
            ],
            "bullets": [
                "**Track 1 & 2 (Colab):** 22.7M reached 1.4099 val loss on TinyStories; 124.7M trained on 10B FineWeb-Edu tokens (2.984 loss, 31.19% HellaSwag, 52.2% SST-5).",
                "**Track 3 (Modal 8xH100):** 1.38B depth-24 model trained on 6.93B ClimbMix tokens in 2.46 h (~818k tok/s, 49% MFU) to CORE 0.2584 vs. GPT-2 XL's 0.256525.",
                "**Chat release:** SFT (ChatCORE 0.2096, model of record) and DPO (0.2029) released on Hugging Face, staying well under the USD 300 cap.",
            ],
            "details": (
                "Offline preview mode (no `ZAI_API_KEY` or `GEMINI_API_KEY` set). "
                "Honest caveats: Track 3's CORE score is a single run inside nanochat's 0.251 to 0.268 spread, "
                "validation losses across tracks are not directly comparable, and the chat models still make confident factual errors."
            ),
            "asset_files": asset_choice,
            "follow_ups": [
                "How did the 1.38B Track 3 model reach GPT-2 XL's CORE score for $156?",
                "Why did learning-rate decay matter so much in the 124M FineWeb-Edu run?",
                "How did the 124M model compare to OpenAI's GPT-2 on HellaSwag and SST-5?",
            ],
        }
        return LLMResponse(
            message={"role": "assistant", "content": json.dumps(card_json)},
            usage=Usage(),
            finish_reason="stop",
        )

    async def chat(
        self,
        messages: list[dict[str, Any]],
        settings: ModelSettings,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        last = messages[-1]
        user_msgs = [str(m.get("content") or "") for m in messages if m.get("role") == "user"]
        latest_q = (user_msgs[-1] if user_msgs else "").lower()
        system_text = str(messages[0].get("content") or "") if messages else ""

        if last.get("role") == "tool":
            obs = str(last.get("content") or "")
            if "slug: mario-ops" in obs:
                return self._mario_card_response(latest_q)
            if "slug: cs336" in obs:
                return self._cs336_card_response(latest_q)

            preview_lines = [line.lstrip("- ").strip() for line in obs.splitlines() if line.strip()]
            card_json = {
                "headline": "Curated projects currently loaded in Ask Jack.",
                "metrics": [],
                "bullets": preview_lines[1:4] or preview_lines[:3],
                "details": "Offline preview mode (set `ZAI_API_KEY` or `GEMINI_API_KEY` for live answers).",
                "asset_files": [],
                "follow_ups": [
                    "Walk me through Mario Ops: what was the main finding?",
                    "Walk me through CS336: how did the 3 tracks scale from 22.7M to 1.38B?",
                ],
            }
            return LLMResponse(
                message={"role": "assistant", "content": json.dumps(card_json)},
                usage=Usage(),
                finish_reason="stop",
            )

        # Single-pass fast path: preloaded project brief is already in the system prompt
        if "Pre-loaded verified project record(s)" in system_text:
            if "slug: cs336" in system_text:
                return self._cs336_card_response(latest_q)
            if "slug: mario-ops" in system_text:
                return self._mario_card_response(latest_q)

        user_text = str(last.get("content") or "").lower()
        tool_names = {
            (t.get("function") or {}).get("name") for t in (tools or [])
        }
        if "mario" in user_text and "get_project_info" in tool_names:
            return LLMResponse(
                message={
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "fake_call_1",
                            "type": "function",
                            "function": {
                                "name": "get_project_info",
                                "arguments": json.dumps({"slug": "mario-ops"}),
                            },
                        }
                    ],
                },
                usage=Usage(),
                finish_reason="tool_calls",
            )
        if any(k in user_text for k in ("cs336", "fineweb", "tinystories", "track 3", "climbmix")) and "get_project_info" in tool_names:
            return LLMResponse(
                message={
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "fake_call_cs336",
                            "type": "function",
                            "function": {
                                "name": "get_project_info",
                                "arguments": json.dumps({"slug": "cs336"}),
                            },
                        }
                    ],
                },
                usage=Usage(),
                finish_reason="tool_calls",
            )

        if "list_projects" in tool_names:
            return LLMResponse(
                message={
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "fake_call_list",
                            "type": "function",
                            "function": {
                                "name": "list_projects",
                                "arguments": "{}",
                            },
                        }
                    ],
                },
                usage=Usage(),
                finish_reason="tool_calls",
            )

        return LLMResponse(
            message={
                "role": "assistant",
                "content": "Offline preview mode active. Set ZAI_API_KEY or GEMINI_API_KEY for live replies.",
            },
            usage=Usage(),
            finish_reason="stop",
        )


def _parse_reasoning_effort_env() -> str | None:
    raw = os.getenv("ASK_JACK_REASONING_EFFORT", "").strip().lower()
    if not raw:
        return None
    if raw == "default":
        return ""
    return raw


def build_llm_from_env() -> OpenAICompatLLM | FakeLLM:
    """Select LLM provider from environment variables cleanly.

    Priority:
    1. Explicit ASK_JACK_PROVIDER ('zai', 'gemini', or 'fake').
    2. Auto-detect: 'zai' if ZAI_API_KEY is set, else 'gemini' if GEMINI_API_KEY is set,
       else offline 'fake'.
    """
    explicit = os.getenv("ASK_JACK_PROVIDER", "").strip().lower()
    model_override = os.getenv("ASK_JACK_MODEL", "").strip() or None
    reasoning_override = _parse_reasoning_effort_env()

    if explicit == "fake":
        return FakeLLM()

    if explicit in PROVIDERS:
        cfg = PROVIDERS[explicit]
        key = os.getenv(cfg.key_env, "").strip()
        if not key:
            raise LLMError(
                f"ASK_JACK_PROVIDER={explicit!r} requires {cfg.key_env} to be set."
            )
        return OpenAICompatLLM(
            cfg,
            api_key=key,
            model=model_override,
            reasoning_effort=reasoning_override,
        )

    if explicit:
        valid = ", ".join([*sorted(PROVIDERS), "fake"])
        raise LLMError(f"Unsupported ASK_JACK_PROVIDER={explicit!r}. Use one of: {valid}.")

    for name in ("zai", "gemini"):
        cfg = PROVIDERS[name]
        key = os.getenv(cfg.key_env, "").strip()
        if key:
            return OpenAICompatLLM(
                cfg,
                api_key=key,
                model=model_override,
                reasoning_effort=reasoning_override,
            )

    return FakeLLM()
