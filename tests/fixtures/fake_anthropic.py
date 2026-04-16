from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any

@dataclass
class _Usage:
    input_tokens: int = 100
    output_tokens: int = 50
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0

@dataclass
class _ToolUseBlock:
    type: str = "tool_use"
    name: str = ""
    input: dict = field(default_factory=dict)

@dataclass
class _Response:
    content: list
    usage: _Usage
    stop_reason: str = "tool_use"

class FakeMessages:
    def __init__(self, outer: "FakeAnthropic"):
        self.outer = outer

    def create(self, **kwargs) -> _Response:
        self.outer.last_call = kwargs
        tool_args = self.outer.tool_responses.pop(0)
        name = kwargs.get("tools", [{}])[0].get("name", "")
        block = _ToolUseBlock(name=name, input=tool_args)
        return _Response(content=[block], usage=_Usage())

class FakeAnthropic:
    def __init__(self, tool_responses: list[dict[str, Any]]):
        self.tool_responses = list(tool_responses)
        self.messages = FakeMessages(self)
        self.last_call: dict[str, Any] | None = None
