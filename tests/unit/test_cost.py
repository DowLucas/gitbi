import pytest
from gitbi.cost import BudgetExceeded, CostTracker, PRICES

def test_tracks_total():
    t = CostTracker(budget_usd=None)
    t.charge(model="claude-sonnet-4-6",
             input_tokens=1000, output_tokens=500,
             cache_creation_input_tokens=0, cache_read_input_tokens=0)
    assert t.total_usd > 0

def test_budget_enforced_before_next_charge():
    t = CostTracker(budget_usd=0.01)
    # burn the budget
    for _ in range(500):
        t.charge("claude-sonnet-4-6", 1000, 500, 0, 0)
    with pytest.raises(BudgetExceeded):
        t.preflight()

def test_cache_reads_are_cheaper():
    t1 = CostTracker(budget_usd=None)
    t1.charge("claude-sonnet-4-6", 10_000, 0, 0, 0)
    t2 = CostTracker(budget_usd=None)
    t2.charge("claude-sonnet-4-6", 0, 0, 0, 10_000)
    assert t2.total_usd < t1.total_usd

def test_unknown_model_uses_default_price():
    t = CostTracker(budget_usd=None)
    t.charge("unknown-model", 1000, 500, 0, 0)
    assert t.total_usd > 0
