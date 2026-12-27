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


PROVIDERS: dict[str, ProviderConfig] = {
    "zai": ProviderConfig(
        name="zai",
        label="Z.ai",
        base_url="https://api.z.ai/api/paas/v4",
        key_env="ZAI_API_KEY",
        default_model="glm-5.3-flash",
        usd_per_1m_input=0.15,
        usd_per_1m_output=0.50,
    ),
    "gemini": ProviderConfig(
        name="gemini",
        label="Google Gemini API",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        key_env="GEMINI_API_KEY",
        default_model="gemini-2.5-flash",
        usd_per_1m_input=0.30,
        usd_per_1m_output=2.50,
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
        timeout: float = 45.0,
    ) -> None:
        self.provider = provider
        self.provider_name = provider.name
        self.default_model = model or provider.default_model
        self._api_key = api_key
        self._timeout = timeout

    async def chat(
        self,
        messages: list[dict[str, Any]],
        settings: ModelSettings,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        url = f"{self.provider.base_url.rstrip('/')}/chat/completions"
        payload: dict[str, Any] = {
            "model": settings.model or self.default_model,
            "messages": messages,
            "max_tokens": settings.max_output_tokens,
        }
        if settings.temperature is not None:
            payload["temperature"] = settings.temperature
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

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

    async def chat(
        self,
        messages: list[dict[str, Any]],
        settings: ModelSettings,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        last = messages[-1]
        if last.get("role") == "tool":
            obs = str(last.get("content") or "")
            preview_lines = [line for line in obs.splitlines() if line.strip()][:10]
            body = "\n".join(preview_lines)
            return LLMResponse(
                message={
                    "role": "assistant",
                    "content": (
                        "Running in offline preview mode (no ZAI_API_KEY or GEMINI_API_KEY set). "
                        "Here is what I retrieved from Russell's verified portfolio brief:\n\n"
                        f"{body}"
                    ),
                },
                usage=Usage(),
                finish_reason="stop",
            )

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


def build_llm_from_env() -> OpenAICompatLLM | FakeLLM:
    """Select LLM provider from environment variables cleanly.

    Priority:
    1. Explicit ASK_JACK_PROVIDER ('zai', 'gemini', or 'fake').
    2. Auto-detect: 'zai' if ZAI_API_KEY is set, else 'gemini' if GEMINI_API_KEY is set,
       else offline 'fake'.
    """
    explicit = os.getenv("ASK_JACK_PROVIDER", "").strip().lower()
    model_override = os.getenv("ASK_JACK_MODEL", "").strip() or None

    if explicit == "fake":
        return FakeLLM()

    if explicit in PROVIDERS:
        cfg = PROVIDERS[explicit]
        key = os.getenv(cfg.key_env, "").strip()
        if not key:
            raise LLMError(
                f"ASK_JACK_PROVIDER={explicit!r} requires {cfg.key_env} to be set."
            )
        return OpenAICompatLLM(cfg, api_key=key, model=model_override)

    if explicit:
        valid = ", ".join([*sorted(PROVIDERS), "fake"])
        raise LLMError(f"Unsupported ASK_JACK_PROVIDER={explicit!r}. Use one of: {valid}.")

    for name in ("zai", "gemini"):
        cfg = PROVIDERS[name]
        key = os.getenv(cfg.key_env, "").strip()
        if key:
            return OpenAICompatLLM(cfg, api_key=key, model=model_override)

    return FakeLLM()
