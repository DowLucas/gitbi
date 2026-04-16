from __future__ import annotations
import json
import sqlite3
import time
from typing import Iterable
from gitbi.models import CommitMeta, ExtractedFact, SubsystemUpdate

class FactsStore:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    # --- commits / watermark ---

    def upsert_commit(self, c: CommitMeta) -> None:
        self.conn.execute(
            """INSERT INTO commits (sha, parent_sha, author, ts, message, files_json, status)
               VALUES (?, ?, ?, ?, ?, ?, 'pending')
               ON CONFLICT(sha) DO UPDATE SET
                 parent_sha=excluded.parent_sha,
                 author=excluded.author, ts=excluded.ts,
                 message=excluded.message, files_json=excluded.files_json""",
            (c.sha, c.parent_sha, c.author, c.ts, c.message, json.dumps(c.files)),
        )

    def mark_commit_processed(self, sha: str, model: str,
                              cost_usd: float, cache_hit_tokens: int) -> None:
        self.conn.execute(
            """UPDATE commits
               SET status='processed', processed_at=?, model=?,
                   cost_usd=?, cache_hit_tokens=?
               WHERE sha=?""",
            (int(time.time()), model, cost_usd, cache_hit_tokens, sha),
        )

    def mark_commit_skipped(self, sha: str, reason: str) -> None:
        self.conn.execute(
            "UPDATE commits SET status='skipped', skip_reason=? WHERE sha=?",
            (reason, sha),
        )

    def watermark(self) -> str | None:
        row = self.conn.execute(
            """SELECT sha FROM commits
               WHERE status='processed'
               ORDER BY ts DESC LIMIT 1"""
        ).fetchone()
        return row[0] if row else None

    # --- facts ---

    def insert_facts(self, sha: str, facts: Iterable[ExtractedFact]) -> list[int]:
        ids: list[int] = []
        for f in facts:
            cur = self.conn.execute(
                """INSERT INTO facts
                   (commit_sha, kind, subsystem, summary, detail, evidence_quote, confidence)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (sha, f.kind.value, f.subsystem, f.summary,
                 f.detail, f.evidence_quote, f.confidence),
            )
            ids.append(cur.lastrowid)
        return ids

    def replace_facts_for_commit(self, sha: str, facts: Iterable[ExtractedFact]) -> list[int]:
        self.conn.execute("DELETE FROM facts WHERE commit_sha=?", (sha,))
        return self.insert_facts(sha, facts)

    def search_fts(self, query: str, limit: int = 20) -> list[dict]:
        sql = """SELECT f.id, f.commit_sha, f.kind, f.subsystem, f.summary, f.detail,
                        bm25(facts_fts) AS score
                 FROM facts_fts
                 JOIN facts f ON f.id = facts_fts.rowid
                 WHERE facts_fts MATCH ?
                 ORDER BY score LIMIT ?"""
        rows = self.conn.execute(sql, (query, limit)).fetchall()
        cols = ("id", "commit_sha", "kind", "subsystem", "summary", "detail", "score")
        return [dict(zip(cols, r, strict=True)) for r in rows]

    # --- subsystems ---

    def upsert_subsystem(self, s: SubsystemUpdate, seen_sha: str) -> None:
        self.conn.execute(
            """INSERT INTO subsystems (name, description, first_seen_sha, updated_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(name) DO UPDATE SET
                 description=excluded.description,
                 updated_at=excluded.updated_at""",
            (s.name, s.description, seen_sha, int(time.time())),
        )

    def list_subsystems(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT name, description, first_seen_sha, updated_at FROM subsystems"
        ).fetchall()
        cols = ("name", "description", "first_seen_sha", "updated_at")
        return [dict(zip(cols, r, strict=True)) for r in rows]

    # --- stats ---

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for status in ("processed", "skipped", "pending"):
            n = self.conn.execute(
                "SELECT COUNT(*) FROM commits WHERE status=?", (status,)
            ).fetchone()[0]
            out[status] = n
        out["facts"] = self.conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        return out

    def total_cost(self) -> float:
        row = self.conn.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM commits").fetchone()
        return float(row[0] or 0)
