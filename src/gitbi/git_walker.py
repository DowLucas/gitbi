from __future__ import annotations
import subprocess
from collections.abc import Iterator
from pathlib import Path
from gitbi.models import CommitMeta

_FMT = "%H%x1f%P%x1f%an%x1f%at%x1f%s%x1e"

def walk_commits(repo: Path, since_sha: str | None = None) -> Iterator[CommitMeta]:
    rev = f"{since_sha}..HEAD" if since_sha else "HEAD"
    out = subprocess.check_output(
        ["git", "-C", str(repo), "log", "--reverse", "--first-parent",
         f"--pretty=format:{_FMT}", rev],
        text=True,
    )
    for record in out.split("\x1e"):
        record = record.strip("\n")
        if not record:
            continue
        sha, parents, author, ts, *msg_parts = record.split("\x1f")
        message = "\x1f".join(msg_parts)
        parent = parents.split(" ")[0] if parents.strip() else None
        files = _files_for(repo, sha)
        yield CommitMeta(
            sha=sha, parent_sha=parent, author=author,
            ts=int(ts), message=message, files=files,
        )

def _files_for(repo: Path, sha: str) -> list[str]:
    out = subprocess.check_output(
        ["git", "-C", str(repo), "show", "--name-only",
         "--pretty=format:", sha],
        text=True,
    )
    return [line for line in out.splitlines() if line.strip()]

def commit_diff(repo: Path, sha: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(repo), "show", "--format=", "--no-color", sha],
        text=True,
    )
