from pathlib import Path
from gitbi.git_walker import walk_commits, commit_diff
from tests.fixtures.synthetic_repo import build_synthetic_repo

def test_walk_yields_in_chronological_order(tmp_path: Path):
    repo = build_synthetic_repo(tmp_path)
    commits = list(walk_commits(repo))
    assert len(commits) >= 10
    assert commits[0].message.startswith("Initial")
    assert commits[-1].message.startswith("Add export")

def test_walk_since_sha_excludes_ancestors(tmp_path: Path):
    repo = build_synthetic_repo(tmp_path)
    all_commits = list(walk_commits(repo))
    mid = all_commits[5].sha
    later = list(walk_commits(repo, since_sha=mid))
    assert all(c.ts > all_commits[5].ts for c in later)

def test_commit_diff_not_empty(tmp_path: Path):
    repo = build_synthetic_repo(tmp_path)
    commits = list(walk_commits(repo))
    diff = commit_diff(repo, commits[1].sha)
    assert "app.py" in diff
