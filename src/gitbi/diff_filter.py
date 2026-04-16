from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DiffFilter:
    excluded_suffixes: list[str]
    excluded_paths: list[str]
    max_bytes: int

    def should_skip_file(self, path: str) -> bool:
        for p in self.excluded_paths:
            if path.startswith(p):
                return True
        for s in self.excluded_suffixes:
            if path.endswith(s):
                return True
        return False

    def truncate_diff(self, diff_text: str) -> tuple[str, bool]:
        if len(diff_text.encode("utf-8")) <= self.max_bytes:
            return diff_text, False
        keep = diff_text[: self.max_bytes]
        return keep + "\n... [diff truncated by gitbi] ...\n", True
