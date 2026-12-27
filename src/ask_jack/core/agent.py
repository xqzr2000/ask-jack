"""Minimal ReAct BaseAgent loop adapted from xqzr2000/Russells_BaseAgent (main @ 1ad7244)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ask_jack.core.types import LLMClient, ModelSettings, Tool, Usage


@dataclass
class TurnResult:
    final_text: str
    steps: int
    stop_reason: str
    usage: Usage
    tools_used: list[str] = field(default_factory=list)
    assets: list[dict[str, str]] = field(default_factory=list)


GROUNDING_REWRITE_NOTE = (
    "Check your draft reply before sending it. It states {claims}, which does not appear "
    "in the user's message or the tool outputs from this turn. Rewrite concisely using only "
    "verified facts returned by your tools; if a number is missing, say so."
)


class BaseAgent:
    """Subclassable ReAct loop: subclasses supply system_prompt(), get_tools(), and hooks."""

    max_steps: int = 6

    def __init__(
        self,
        llm: LLMClient,
        settings: ModelSettings | None = None,
    ) -> None:
        self.llm = llm
        self.settings = settings or ModelSettings(model=llm.default_model)
        self.history: list[dict[str, Any]] = []
        self.total_usage = Usage()
        self._tools: dict[str, Tool] = {t.name: t for t in self.get_tools()}

    def system_prompt(self) -> str:
        return "You are a helpful assistant."

    def get_tools(self) -> list[Tool]:
        return []

    def reply_without_model(self, user_message: str) -> str | None:
        """Optional zero-token short-circuit reply (e.g. fixed identity greeting)."""
        return None

    def ungrounded_claims(self, reply: str, sources: str) -> list[str]:
        """Optional hook returning unsupported claims (percentages/filenames) to check."""
        return []

    def preload_turn(
        self, user_message: str
    ) -> tuple[str, list[dict[str, str]], list[str], bool]:
        """Optional hook returning (extra_system_context, assets, tool_labels, skip_tools)."""
        return ("", [], [], False)

    async def run_turn(self, user_message: str) -> TurnResult:
        quick = self.reply_without_model(user_message)
        if quick is not None:
            self.history.append({"role": "user", "content": user_message})
            self.history.append({"role": "assistant", "content": quick})
            return TurnResult(
                final_text=quick,
                steps=0,
                stop_reason="identity_shortcut",
                usage=Usage(),
            )

        self.history.append({"role": "user", "content": user_message})
        extra_context, preloaded_assets, preloaded_tools, skip_tools = self.preload_turn(
            user_message
        )
        tool_schemas = None if skip_tools else ([t.openai_schema() for t in self._tools.values()] or None)

        turn_usage = Usage()
        tools_used: list[str] = list(preloaded_tools)
        collected_assets: list[dict[str, str]] = []
        seen_asset_urls: set[str] = set()
        for asset in preloaded_assets:
            url = asset.get("url", "")
            if url and url not in seen_asset_urls:
                seen_asset_urls.add(url)
                collected_assets.append(asset)

        sources_chunks: list[str] = [user_message]
        if extra_context:
            sources_chunks.append(extra_context)
        grounding_retried = False

        base_system = self.system_prompt()
        turn_system = f"{base_system}\n\n{extra_context}" if extra_context else base_system

        for step in range(1, self.max_steps + 1):
            messages = [{"role": "system", "content": turn_system}, *self.history]
            response = await self.llm.chat(messages, self.settings, tools=tool_schemas)
            turn_usage.add(response.usage)
            self.total_usage.add(response.usage)

            msg = response.message
            tool_calls = msg.get("tool_calls") or []
            content = (msg.get("content") or "").strip()

            if tool_calls:
                self.history.append(
                    {
                        "role": "assistant",
                        "content": content or None,
                        "tool_calls": tool_calls,
                    }
                )
                for tc in tool_calls:
                    fn_info = tc.get("function") or {}
                    t_name = fn_info.get("name", "")
                    t_args = fn_info.get("arguments", "{}")
                    tc_id = tc.get("id", f"call_{step}_{t_name}")

                    tool = self._tools.get(t_name)
                    if tool is None:
                        obs = f"Tool '{t_name}' is not available."
                    else:
                        tools_used.append(t_name)
                        result = await tool.invoke(t_args)
                        obs = result.output
                        for asset in result.assets:
                            url = asset.get("url", "")
                            if url and url not in seen_asset_urls:
                                seen_asset_urls.add(url)
                                collected_assets.append(asset)

                    sources_chunks.append(obs)
                    self.history.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc_id,
                            "name": t_name,
                            "content": obs,
                        }
                    )
                continue

            if not content:
                if step < self.max_steps:
                    self.history.append(
                        {
                            "role": "user",
                            "content": "Your last reply was empty. Call a tool or give a concise answer.",
                        }
                    )
                    continue
                return TurnResult(
                    final_text="I could not produce a reply for that question. Please try rephrasing.",
                    steps=step,
                    stop_reason="empty_reply",
                    usage=turn_usage,
                    tools_used=tools_used,
                    assets=collected_assets,
                )

            # Grounding check: verify stated percentages/filenames against tool outputs
            if not grounding_retried and step < self.max_steps:
                claims = self.ungrounded_claims(content, "\n".join(sources_chunks))
                if claims:
                    grounding_retried = True
                    self.history.append({"role": "assistant", "content": content})
                    self.history.append(
                        {
                            "role": "user",
                            "content": GROUNDING_REWRITE_NOTE.format(claims=", ".join(claims)),
                        }
                    )
                    continue

            self.history.append({"role": "assistant", "content": content})
            return TurnResult(
                final_text=content,
                steps=step,
                stop_reason="completed",
                usage=turn_usage,
                tools_used=tools_used,
                assets=collected_assets,
            )

        return TurnResult(
            final_text="I hit my step limit before finishing that lookup. Please try a narrower question.",
            steps=self.max_steps,
            stop_reason="max_steps",
            usage=turn_usage,
            tools_used=tools_used,
            assets=collected_assets,
        )
