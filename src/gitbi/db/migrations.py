from __future__ import annotations
import sqlite3
import time
from gitbi.db.schema import SCHEMA_V1


def _current_version(conn: sqlite3.Connection) -> int:
    try:
        row = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
        return row[0] or 0
    except sqlite3.OperationalError:
        return 0


def apply_migrations(conn: sqlite3.Connection) -> None:
    if _current_version(conn) >= 1:
        return
    for stmt in SCHEMA_V1:
        conn.execute(stmt)
    conn.execute(
        "INSERT INTO schema_version (version, applied_at) VALUES (1, ?)",
        (int(time.time()),),
    )
