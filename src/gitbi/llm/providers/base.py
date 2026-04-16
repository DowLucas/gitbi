from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol

@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0

@dataclass
class ToolCallResult:
    arguments: dict
    usage: Usage
    model: str

class Provider(Protocol):
    name: str

    def call_tool(
        self, *,
        model: str,
        system: str,
        messages: list[dict],
        tool_name: str,
        tool_schema: dict,
        cache_system: bool,
        max_tokens: int,
    ) -> ToolCallResult: ...
