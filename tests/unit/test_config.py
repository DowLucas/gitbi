from pathlib import Path

from gitbi.config import DEFAULT_CONFIG_TOML, load_config


def test_default_config_has_sensible_values(tmp_path: Path):
    cfg_path = tmp_path / "config.toml"
    cfg_path.write_text(DEFAULT_CONFIG_TOML)
    cfg = load_config(cfg_path)
    assert cfg.extract_model.startswith("claude-sonnet-4")
    assert cfg.rollup_model.startswith("claude-opus-4")
    assert cfg.budget_usd is None
    assert ".min.js" in cfg.excluded_suffixes
    assert cfg.max_diff_bytes > 0


def test_override_budget(tmp_path: Path):
    cfg_path = tmp_path / "config.toml"
    cfg_path.write_text('budget_usd = 5.0\n')
    cfg = load_config(cfg_path)
    assert cfg.budget_usd == 5.0
