from __future__ import annotations
import sqlite3
from gitbi.embeddings import Embedder, vector_search

def _rrf_merge(lists: list[list[int]], k_rrf: int = 60) -> list[int]:
    scores: dict[int, float] = {}
    for lst in lists:
        for rank, fid in enumerate(lst):
            scores[fid] = scores.get(fid, 0.0) + 1.0 / (k_rrf + rank + 1)
    return [fid for fid, _ in sorted(scores.items(), key=lambda kv: -kv[1])]

def _fts_query_ids(conn: sqlite3.Connection, query: str, k: int) -> list[int]:
    # fts5 dislikes some chars — sanitize
    safe = "".join(c if c.isalnum() or c.isspace() else " " for c in query)
    if not safe.strip():
        return []
    rows = conn.execute(
        """SELECT facts_fts.rowid FROM facts_fts
           WHERE facts_fts MATCH ?
           ORDER BY bm25(facts_fts) LIMIT ?""",
        (safe, k),
    ).fetchall()
    return [r[0] for r in rows]

def _vec_ids(conn: sqlite3.Connection, emb: Embedder, query: str, k: int) -> list[int]:
    vec = emb.embed(query)
    return [r["fact_id"] for r in vector_search(conn, vec, k=k)]

def hybrid_search(conn: sqlite3.Connection, emb: Embedder,
                  query: str, k: int = 10) -> list[dict]:
    fts_ids = _fts_query_ids(conn, query, k * 2)
    vec_ids = _vec_ids(conn, emb, query, k * 2)
    merged = _rrf_merge([fts_ids, vec_ids])[:k]
    if not merged:
        return []
    placeholders = ",".join("?" * len(merged))
    rows = conn.execute(
        f"""SELECT id, commit_sha, kind, subsystem, summary, detail
            FROM facts WHERE id IN ({placeholders})""",
        merged,
    ).fetchall()
    cols = ("id", "commit_sha", "kind", "subsystem", "summary", "detail")
    by_id = {r[0]: dict(zip(cols, r, strict=True)) for r in rows}
    return [by_id[i] for i in merged if i in by_id]
