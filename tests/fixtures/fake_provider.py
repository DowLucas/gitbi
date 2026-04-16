from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from gitbi.llm.providers.base import ToolCallResult, Usage


@dataclass
class FakeProvider:
    tool_responses: list[dict[str, Any]] = field(default_factory=list)
    name: str = "fake"
    last_call: dict[str, Any] | None = None

    def call_tool(self, *, model, system, messages, tool_name, tool_schema,
                  cache_system, max_tokens) -> ToolCallResult:
        self.last_call = {
            "model": model, "system": system, "messages": messages,
            "tool_name": tool_name, "tool_schema": tool_schema,
            "cache_system": cache_system, "max_tokens": max_tokens,
        }
        args = self.tool_responses.pop(0)
        return ToolCallResult(
            arguments=dict(args), usage=Usage(input_tokens=100, output_tokens=50), model=model
        )
