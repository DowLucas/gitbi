from __future__ import annotations
import time
from gitbi.llm.providers.base import Provider, ToolCallResult

# Re-export for backward-compatible imports
from gitbi.llm.providers.base import Usage as Usage  # noqa: F401
from gitbi.llm.providers.base import ToolCallResult as ToolCallResult  # noqa: F401

class LLMClient:
    def __init__(self, provider: Provider, model: str,
                 max_retries: int = 3, backoff_base: float = 1.0):
        self.provider = provider
        self.model = model
        self.max_retries = max_retries
        self.backoff_base = backoff_base

    def call_tool(self, *, system: str, messages: list[dict],
                  tool_name: str, tool_schema: dict,
                  cache_system: bool = True, max_tokens: int = 2000) -> ToolCallResult:
        last_err: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                return self.provider.call_tool(
                    model=self.model, system=system, messages=messages,
                    tool_name=tool_name, tool_schema=tool_schema,
                    cache_system=cache_system, max_tokens=max_tokens,
                )
            except Exception as e:
                last_err = e
                if attempt < self.max_retries - 1:
                    time.sleep(self.backoff_base * (2 ** attempt))
        assert last_err is not None
        raise last_err
