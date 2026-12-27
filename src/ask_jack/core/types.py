"""Core types, tool registration, and LLMClient protocol.

Adapted from xqzr2000/Russells_BaseAgent (main @ 1ad7244) and stripped to the
minimal pure-Python subset needed for a read-only public showcase agent.
"""

from __future__ import annotations

import inspect
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0

    def add(self, other: Usage) -> None:
        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens
        self.total_tokens += other.total_tokens
        self.estimated_cost_usd += other.estimated_cost_usd


@dataclass(frozen=True)
class ModelSettings:
    model: str
    temperature: float | None = 0.2
    max_output_tokens: int = 900
    reasoning_effort: str | None = None


@dataclass
class LLMResponse:
    # OpenAI chat-completion assistant message dict:
    # {"role": "assistant", "content": str, "tool_calls"?: [...]}
    message: dict[str, Any]
    usage: Usage = field(default_factory=Usage)
    finish_reason: str | None = None


class LLMClient(Protocol):
    provider_name: str
    default_model: str

    async def chat(
        self,
        messages: list[dict[str, Any]],
        settings: ModelSettings,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse: ...


@dataclass
class ToolResult:
    output: str
    assets: list[dict[str, str]] = field(default_factory=list)
    is_error: bool = False


class ToolError(RuntimeError):
    """Raised when a tool call fails validation or execution."""


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    fn: Callable[..., Any]

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    async def invoke(self, raw_args: str | dict[str, Any]) -> ToolResult:
        if isinstance(raw_args, str):
            try:
                kwargs = json.loads(raw_args) if raw_args.strip() else {}
            except json.JSONDecodeError as exc:
                return ToolResult(output=f"Invalid JSON arguments: {exc}", is_error=True)
        elif isinstance(raw_args, dict):
            kwargs = raw_args
        else:
            return ToolResult(output="Tool arguments must be a JSON object.", is_error=True)

        if not isinstance(kwargs, dict):
            return ToolResult(output="Tool arguments must be a JSON object.", is_error=True)

        allowed = set(self.parameters.get("properties", {}).keys())
        unknown = set(kwargs.keys()) - allowed
        if unknown:
            return ToolResult(
                output=f"Unexpected argument(s): {', '.join(sorted(unknown))}",
                is_error=True,
            )

        required = set(self.parameters.get("required", []))
        missing = required - set(kwargs.keys())
        if missing:
            return ToolResult(
                output=f"Missing required argument(s): {', '.join(sorted(missing))}",
                is_error=True,
            )

        try:
            res = self.fn(**kwargs)
            if inspect.isawaitable(res):
                res = await res
        except ToolError as exc:
            return ToolResult(output=f"Tool error: {exc}", is_error=True)
        except Exception as exc:  # noqa: BLE001  # pragma: no cover - defensive boundary
            return ToolResult(output=f"Unexpected tool failure: {exc}", is_error=True)

        if isinstance(res, ToolResult):
            return res
        return ToolResult(output=str(res))


def make_tool(
    name: str,
    description: str,
    parameters: dict[str, Any],
    fn: Callable[..., Any] | Callable[..., Awaitable[Any]],
) -> Tool:
    return Tool(name=name, description=description, parameters=parameters, fn=fn)
