from pathlib import Path
from typer.testing import CliRunner
from gitbi.cli import app
from tests.fixtures.synthetic_repo import build_synthetic_repo

runner = CliRunner()

def test_init_creates_gitbi_dir(tmp_path: Path):
    repo = build_synthetic_repo(tmp_path)
    result = runner.invoke(app, ["init", str(repo)])
    assert result.exit_code == 0, result.output
    assert (repo / ".gitbi" / "config.toml").exists()
    assert (repo / ".gitbi" / "state.db").exists()

def test_status_on_fresh_repo(tmp_path: Path):
    repo = build_synthetic_repo(tmp_path)
    runner.invoke(app, ["init", str(repo)])
    result = runner.invoke(app, ["status", "--repo", str(repo)])
    assert result.exit_code == 0
    assert "pending" in result.output.lower() or "processed" in result.output.lower()
