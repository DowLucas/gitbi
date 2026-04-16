from __future__ import annotations
import subprocess
from pathlib import Path

COMMITS: list[tuple[str, dict[str, str]]] = [
    ("Initial commit", {"README.md": "# demo\n"}),
    ("Add app skeleton", {"app.py": "print('hi')\n"}),
    ("Add user model", {"models.py": "class User: pass\n"}),
    ("Add db migration", {"migrations/0001.sql": "CREATE TABLE users(id INT);\n"}),
    ("Implement login route", {"auth.py": "def login(): pass\n"}),
    ("Add OAuth provider",
     {"auth.py": "def login(): pass\ndef oauth_google(): pass\n"}),
    ("Add billing module", {"billing.py": "def charge(): pass\n"}),
    ("Integrate Stripe",
     {"billing.py": "import stripe\ndef charge(): pass\n"}),
    ("Add webhook handler", {"webhooks.py": "def handle(event): pass\n"}),
    ("Fix null auth bug",
     {"auth.py": "def login(): return None\ndef oauth_google(): pass\n"}),
    ("Refactor billing", {"billing.py": "# refactored\ndef charge(): pass\n"}),
    ("Add admin dashboard", {"admin.py": "def dashboard(): pass\n"}),
    ("Add rate limiting", {"middleware.py": "def rate_limit(): pass\n"}),
    ("Drop legacy endpoint", {"legacy.py": ""}),
    ("Add export feature", {"export.py": "def to_csv(): pass\n"}),
]


def build_synthetic_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir()
    _run(["git", "init", "-q", "-b", "main"], cwd=repo)
    _run(["git", "config", "user.email", "t@t.t"], cwd=repo)
    _run(["git", "config", "user.name", "T"], cwd=repo)
    for i, (msg, files) in enumerate(COMMITS):
        for p, content in files.items():
            fp = repo / p
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(content)
        _run(["git", "add", "-A"], cwd=repo)
        _run(["git", "commit", "-q", "--allow-empty",
              "--date", f"2025-01-{i+1:02d}T00:00:00",
              "-m", msg], cwd=repo,
             env_extra={"GIT_AUTHOR_DATE": f"2025-01-{i+1:02d}T00:00:00",
                        "GIT_COMMITTER_DATE": f"2025-01-{i+1:02d}T00:00:00"})
    return repo


def _run(cmd: list[str], cwd: Path, env_extra: dict | None = None) -> None:
    import os
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    subprocess.run(cmd, cwd=cwd, check=True, env=env,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
