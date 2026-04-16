from __future__ import annotations
import time
from dataclasses import dataclass
from typing import Any, Protocol

class _MessagesLike(Protocol):
    def create(self, **kwargs) -> Any: ...

class _AnthropicLike(Protocol):
    messages: _MessagesLike

@dataclass
class Usage:
    input_tokens: int
    output_tokens: int
    cache_creation_input_tokens: int
    cache_read_input_tokens: int

@dataclass
class ToolCallResult:
    arguments: dict
    usage: Usage
    model: str

class LLMClient:
    def __init__(self, anthropic: _AnthropicLike, model: str,
                 max_retries: int = 3, backoff_base: float = 1.0):
        self.anthropic = anthropic
        self.model = model
        self.max_retries = max_retries
        self.backoff_base = backoff_base

    def call_tool(
        self, *,
        system: str,
        messages: list[dict],
        tool_name: str,
        tool_schema: dict,
        cache_system: bool = True,
        max_tokens: int = 2000,
    ) -> ToolCallResult:
        sys_blocks: list[dict] = [{"type": "text", "text": system}]
        if cache_system:
            sys_blocks[0]["cache_control"] = {"type": "ephemeral"}
        tool = {"name": tool_name, "description": "Structured output",
                "input_schema": tool_schema}
        last_err: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                resp = self.anthropic.messages.create(
                    model=self.model,
                    max_tokens=max_tokens,
                    system=sys_blocks,
                    messages=messages,
                    tools=[tool],
                    tool_choice={"type": "tool", "name": tool_name},
                )
                for block in resp.content:
                    if getattr(block, "type", None) == "tool_use" and block.name == tool_name:
                        u = resp.usage
                        return ToolCallResult(
                            arguments=dict(block.input),
                            usage=Usage(
                                input_tokens=getattr(u, "input_tokens", 0),
                                output_tokens=getattr(u, "output_tokens", 0),
                                cache_creation_input_tokens=getattr(u, "cache_creation_input_tokens", 0),
                                cache_read_input_tokens=getattr(u, "cache_read_input_tokens", 0),
                            ),
                            model=self.model,
                        )
                raise RuntimeError("model did not call the required tool")
            except Exception as e:
                last_err = e
                if attempt < self.max_retries - 1:
                    time.sleep(self.backoff_base * (2 ** attempt))
        assert last_err is not None
        raise last_err
