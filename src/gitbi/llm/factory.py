from __future__ import annotations
from gitbi.llm.providers.base import Provider


def build_provider(name: str) -> Provider:
    if name == "anthropic":
        from gitbi.llm.providers.anthropic import AnthropicProvider
        return AnthropicProvider()
    if name == "google":
        from gitbi.llm.providers.google import GoogleProvider
        return GoogleProvider()
    raise ValueError(f"Unknown provider: {name!r}. Supported: anthropic, google")
