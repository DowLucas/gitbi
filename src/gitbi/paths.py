from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class GitbiPaths:
    repo: Path

    @property
    def root(self) -> Path: return self.repo / ".gitbi"
    @property
    def db(self) -> Path: return self.root / "state.db"
    @property
    def docs(self) -> Path: return self.root / "docs"
    @property
    def logs(self) -> Path: return self.root / "logs"
    @property
    def config(self) -> Path: return self.root / "config.toml"

    def ensure(self) -> "GitbiPaths":
        self.root.mkdir(exist_ok=True)
        self.docs.mkdir(exist_ok=True)
        (self.docs / "subsystems").mkdir(exist_ok=True)
        self.logs.mkdir(exist_ok=True)
        return self
