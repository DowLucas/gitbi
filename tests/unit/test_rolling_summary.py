from gitbi.rolling_summary import apply_delta, compact_if_over_ceiling


def test_apply_delta_appends():
    out = apply_delta("alpha.", "beta.")
    assert "alpha" in out and "beta" in out


def test_apply_empty_delta_unchanged():
    assert apply_delta("alpha", "") == "alpha"


def test_compact_trims_old_sentences():
    text = " ".join(f"s{i}." for i in range(100))
    compacted = compact_if_over_ceiling(text, token_ceiling=20)
    # rough: 1 token ~ 4 chars; compacted should be much shorter
    assert len(compacted) < len(text)


def test_compact_under_ceiling_is_noop():
    text = "short"
    assert compact_if_over_ceiling(text, token_ceiling=1000) == "short"
