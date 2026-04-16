import json
from pathlib import Path
from gitbi.db.connection import connect
from gitbi.db.migrations import apply_migrations
from gitbi.facts_store import FactsStore
from gitbi.models import ExtractedFact, FactKind, SubsystemUpdate, CommitMeta

def _store(tmp_path: Path):
    db = tmp_path / "state.db"
    conn_cm = connect(db)
    conn = conn_cm.__enter__()
    apply_migrations(conn)
    return FactsStore(conn), conn_cm

def test_upsert_commit_and_watermark(tmp_path: Path):
    store, _ = _store(tmp_path)
    assert store.watermark() is None
    c = CommitMeta(sha="a"*40, parent_sha=None, author="x",
                   ts=1, message="init", files=["README.md"])
    store.upsert_commit(c)
    store.mark_commit_processed(c.sha, model="m", cost_usd=0.01, cache_hit_tokens=100)
    assert store.watermark() == "a"*40

def test_insert_facts_and_fts_lookup(tmp_path: Path):
    store, _ = _store(tmp_path)
    c = CommitMeta(sha="b"*40, parent_sha=None, author="x",
                   ts=2, message="add login", files=["auth.py"])
    store.upsert_commit(c)
    store.insert_facts(c.sha, [
        ExtractedFact(kind=FactKind.CAPABILITY_ADDED,
                      subsystem="auth",
                      summary="Add OAuth login flow",
                      detail="Supports Google provider",
                      confidence=0.9),
    ])
    store.mark_commit_processed(c.sha, model="m", cost_usd=0.0, cache_hit_tokens=0)
    rows = list(store.search_fts("OAuth", limit=5))
    assert rows and "OAuth" in rows[0]["summary"]

def test_upsert_subsystem(tmp_path: Path):
    store, _ = _store(tmp_path)
    store.upsert_subsystem(SubsystemUpdate(name="auth", description="login"),
                           seen_sha="c"*40)
    store.upsert_subsystem(SubsystemUpdate(name="auth", description="login v2"),
                           seen_sha="d"*40)
    items = store.list_subsystems()
    assert len(items) == 1 and items[0]["description"] == "login v2"

def test_reingest_replaces_facts(tmp_path: Path):
    store, _ = _store(tmp_path)
    c = CommitMeta(sha="e"*40, parent_sha=None, author="x",
                   ts=3, message="m", files=[])
    store.upsert_commit(c)
    store.insert_facts(c.sha, [ExtractedFact(kind=FactKind.BUGFIX, summary="fix A")])
    store.replace_facts_for_commit(c.sha, [
        ExtractedFact(kind=FactKind.BUGFIX, summary="fix B"),
    ])
    rows = list(store.search_fts("fix", limit=5))
    assert len(rows) == 1 and "fix B" in rows[0]["summary"]
