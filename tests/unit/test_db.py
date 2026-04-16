from pathlib import Path
from gitbi.db.connection import connect
from gitbi.db.migrations import apply_migrations


def test_apply_migrations_creates_tables(tmp_path: Path):
    db = tmp_path / "state.db"
    with connect(db) as conn:
        apply_migrations(conn)
        names = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
    expected = {"commits", "facts", "subsystems", "rollups",
                "rolling_summary", "embeddings", "facts_fts",
                "schema_version"}
    assert expected.issubset(names)


def test_migrations_are_idempotent(tmp_path: Path):
    db = tmp_path / "state.db"
    with connect(db) as conn:
        apply_migrations(conn)
        apply_migrations(conn)  # twice
        v = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    assert v == 1


def test_vec_extension_loads(tmp_path: Path):
    db = tmp_path / "state.db"
    with connect(db) as conn:
        apply_migrations(conn)
        row = conn.execute("SELECT vec_version()").fetchone()
    assert row is not None
