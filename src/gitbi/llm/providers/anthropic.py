from __future__ import annotations
from typing import Any
from gitbi.llm.providers.base import Provider, ToolCallResult, Usage

class AnthropicProvider:
    name = "anthropic"

    def __init__(self, client: Any | None = None):
        if client is None:
            from anthropic import Anthropic
            client = Anthropic()
        self._client = client

    def call_tool(self, *, model, system, messages, tool_name, tool_schema,
                  cache_system, max_tokens):
        sys_blocks = [{"type": "text", "text": system}]
        if cache_system:
            sys_blocks[0]["cache_control"] = {"type": "ephemeral"}
        tool = {"name": tool_name, "description": "Structured output",
                "input_schema": tool_schema}
        resp = self._client.messages.create(
            model=model, max_tokens=max_tokens,
            system=sys_blocks, messages=messages,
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
                    model=model,
                )
        raise RuntimeError("model did not call the required tool")
