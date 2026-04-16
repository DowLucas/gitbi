from pathlib import Path
from gitbi.db.connection import connect
from gitbi.db.migrations import apply_migrations
from gitbi.facts_store import FactsStore
from gitbi.mcp_server import build_tool_handlers
from gitbi.models import CommitMeta, ExtractedFact, FactKind, SubsystemUpdate

def test_list_subsystems_tool(tmp_path: Path):
    db = tmp_path / "state.db"
    with connect(db) as conn:
        apply_migrations(conn)
        store = FactsStore(conn)
        c = CommitMeta(sha="a"*40, parent_sha=None, author="x", ts=1, message="m", files=[])
        store.upsert_commit(c)
        store.upsert_subsystem(SubsystemUpdate(name="auth", description="login"), c.sha)
        tools = build_tool_handlers(store=store, embedder=None, llm=None, docs_dir=tmp_path)
        out = tools["list_subsystems"]()
    assert out == [{"name": "auth", "description": "login"}]

def test_get_doc_reads_markdown(tmp_path: Path):
    docs = tmp_path / "docs"
    (docs / "subsystems").mkdir(parents=True)
    (docs / "capabilities.md").write_text("# Caps")
    db = tmp_path / "state.db"
    with connect(db) as conn:
        apply_migrations(conn)
        store = FactsStore(conn)
        tools = build_tool_handlers(store=store, embedder=None, llm=None, docs_dir=docs)
        md = tools["get_doc"]("capabilities")
    assert md == "# Caps"
