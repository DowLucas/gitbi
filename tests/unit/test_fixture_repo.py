from pathlib import Path
import subprocess
from tests.fixtures.synthetic_repo import build_synthetic_repo


def test_synthetic_repo_has_expected_commits(tmp_path: Path):
    repo = build_synthetic_repo(tmp_path)
    out = subprocess.check_output(
        ["git", "-C", str(repo), "log", "--oneline"], text=True
    ).strip().splitlines()
    assert len(out) >= 10
    assert any("auth" in line.lower() for line in out)
