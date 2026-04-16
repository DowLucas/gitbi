from pathlib import Path
from gitbi.paths import GitbiPaths

def test_layout(tmp_path: Path):
    p = GitbiPaths(tmp_path)
    assert p.root == tmp_path / ".gitbi"
    assert p.db == tmp_path / ".gitbi" / "state.db"
    assert p.docs == tmp_path / ".gitbi" / "docs"
    assert p.logs == tmp_path / ".gitbi" / "logs"
    assert p.config == tmp_path / ".gitbi" / "config.toml"

def test_ensure_creates_dirs(tmp_path: Path):
    p = GitbiPaths(tmp_path).ensure()
    assert p.root.is_dir()
    assert p.docs.is_dir()
    assert p.logs.is_dir()
    assert (p.docs / "subsystems").is_dir()
