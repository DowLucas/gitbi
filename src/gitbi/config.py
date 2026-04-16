from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

DEFAULT_CONFIG_TOML = """\
provider = "anthropic"
# For Google: provider = "google"; extract_model = "gemini-2.5-flash-lite";
#             rollup_model = "gemini-2.5-flash-lite"; answer_model = "gemini-2.5-flash-lite"
extract_model = "claude-sonnet-4-6"
rollup_model = "claude-opus-4-7"
answer_model = "claude-sonnet-4-6"
embedding_model = "BAAI/bge-small-en-v1.5"
# budget_usd  (unset = unlimited)
max_diff_bytes = 200_000
rolling_summary_token_ceiling = 2000
excluded_suffixes = [
    ".lock", ".min.js", ".min.css", ".map", ".snap",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf",
    ".ico", ".woff", ".woff2", ".ttf", ".otf",
]
excluded_paths = [
    "node_modules/", "dist/", "build/", "vendor/", ".next/", "__pycache__/",
]
"""


class Config(BaseModel):
    provider: Literal["anthropic", "google"] = "anthropic"
    extract_model: str
    rollup_model: str
    answer_model: str
    embedding_model: str
    budget_usd: float | None = None
    max_diff_bytes: int = 200_000
    rolling_summary_token_ceiling: int = 2000
    excluded_suffixes: list[str] = Field(default_factory=list)
    excluded_paths: list[str] = Field(default_factory=list)


def load_config(path: Path) -> Config:
    data = tomllib.loads(path.read_text())
    # layer over defaults
    defaults = tomllib.loads(DEFAULT_CONFIG_TOML)
    defaults.update(data)
    return Config(**defaults)
