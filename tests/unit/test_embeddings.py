from pathlib import Path

from gitbi.db.connection import connect
from gitbi.db.migrations import apply_migrations
from gitbi.embeddings import Embedder, store_embedding, vector_search


def test_embed_and_search(tmp_path: Path):
    emb = Embedder(model="BAAI/bge-small-en-v1.5")
    db = tmp_path / "state.db"
    with connect(db) as conn:
        apply_migrations(conn)
        conn.execute("INSERT INTO commits (sha) VALUES ('deadbeef')")
        cur = conn.execute(
            "INSERT INTO facts (commit_sha, kind, summary)"
            " VALUES ('deadbeef','bugfix','fix login crash')"
        )
        fid1 = cur.lastrowid
        cur = conn.execute(
            "INSERT INTO facts (commit_sha, kind, summary)"
            " VALUES ('deadbeef','capability_added','add billing export')"
        )
        fid2 = cur.lastrowid
        store_embedding(conn, fid1, emb.embed("fix login crash"))
        store_embedding(conn, fid2, emb.embed("add billing export"))
        results = vector_search(conn, emb.embed("authentication bug"), k=2)
        assert results
        assert results[0]["fact_id"] == fid1  # nearer to login crash
