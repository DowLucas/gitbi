from __future__ import annotations

from dataclasses import dataclass

# USD per million tokens. Approximate; adjust as pricing evolves.
PRICES: dict[str, dict[str, float]] = {
    "claude-sonnet-4-6": {"input": 3.0, "output": 15.0,
                          "cache_write": 3.75, "cache_read": 0.30},
    "claude-opus-4-7":   {"input": 15.0, "output": 75.0,
                          "cache_write": 18.75, "cache_read": 1.50},
    # Google Gemini (approximate; verify current pricing)
    "gemini-2.5-flash-lite": {"input": 0.10, "output": 0.40,
                              "cache_write": 0.10, "cache_read": 0.025},
    "gemini-2.5-flash":      {"input": 0.30, "output": 2.50,
                              "cache_write": 0.30, "cache_read": 0.075},
    "gemini-2.5-pro":        {"input": 1.25, "output": 10.0,
                              "cache_write": 1.25, "cache_read": 0.3125},
}
_DEFAULT = {"input": 3.0, "output": 15.0, "cache_write": 3.75, "cache_read": 0.30}

class BudgetExceeded(RuntimeError):
    pass

@dataclass
class CostTracker:
    budget_usd: float | None
    total_usd: float = 0.0
    total_input: int = 0
    total_output: int = 0
    total_cache_read: int = 0

    def charge(self, model: str, input_tokens: int, output_tokens: int,
               cache_creation_input_tokens: int, cache_read_input_tokens: int) -> float:
        p = PRICES.get(model, _DEFAULT)
        cost = (
            input_tokens        * p["input"]       / 1_000_000
          + output_tokens       * p["output"]      / 1_000_000
          + cache_creation_input_tokens * p["cache_write"] / 1_000_000
          + cache_read_input_tokens     * p["cache_read"]  / 1_000_000
        )
        self.total_usd += cost
        self.total_input += input_tokens
        self.total_output += output_tokens
        self.total_cache_read += cache_read_input_tokens
        return cost

    def preflight(self) -> None:
        if self.budget_usd is not None and self.total_usd >= self.budget_usd:
            raise BudgetExceeded(
                f"Spent ${self.total_usd:.4f} of ${self.budget_usd:.4f} budget"
            )
