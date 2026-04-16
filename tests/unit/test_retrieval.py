from pathlib import Path
from gitbi.db.connection import connect
from gitbi.db.migrations import apply_migrations
from gitbi.facts_store import FactsStore
from gitbi.embeddings import Embedder, store_embedding
from gitbi.retrieval import hybrid_search
from gitbi.models import CommitMeta, ExtractedFact, FactKind

def test_hybrid_search_combines_bm25_and_vector(tmp_path: Path):
    emb = Embedder()
    db = tmp_path / "state.db"
    with connect(db) as conn:
        apply_migrations(conn)
        store = FactsStore(conn)
        c = CommitMeta(sha="a"*40, parent_sha=None, author="x",
                       ts=1, message="m", files=[])
        store.upsert_commit(c)
        ids = store.insert_facts(c.sha, [
            ExtractedFact(kind=FactKind.CAPABILITY_ADDED, summary="Add OAuth login"),
            ExtractedFact(kind=FactKind.CAPABILITY_ADDED, summary="Add CSV export"),
            ExtractedFact(kind=FactKind.BUGFIX, summary="Fix null pointer in login handler"),
        ])
        for fid, text in zip(ids, ["Add OAuth login", "Add CSV export",
                                   "Fix null pointer in login handler"], strict=True):
            store_embedding(conn, fid, emb.embed(text))
        out = hybrid_search(conn, emb, "how do users authenticate?", k=3)
        summaries = [r["summary"] for r in out]
        # both login-related facts should appear before CSV export
        login_idxs = [i for i, s in enumerate(summaries) if "login" in s.lower()]
        csv_idx = next(i for i, s in enumerate(summaries) if "csv" in s.lower())
        assert all(i < csv_idx for i in login_idxs)
