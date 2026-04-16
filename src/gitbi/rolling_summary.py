from __future__ import annotations

# Rough token heuristic: 1 token ~= 4 chars (English).
_CHARS_PER_TOKEN = 4


def apply_delta(current: str, delta: str) -> str:
    delta = delta.strip()
    if not delta:
        return current
    if not current:
        return delta
    return f"{current.rstrip()} {delta}".strip()


def compact_if_over_ceiling(text: str, token_ceiling: int) -> str:
    max_chars = token_ceiling * _CHARS_PER_TOKEN
    if len(text) <= max_chars:
        return text
    # keep most recent sentences that fit under the ceiling
    sentences = [s.strip() for s in text.split(".") if s.strip()]
    kept: list[str] = []
    total = 0
    for s in reversed(sentences):
        piece = s + "."
        if total + len(piece) > max_chars:
            break
        kept.append(piece)
        total += len(piece) + 1
    return " ".join(reversed(kept))
