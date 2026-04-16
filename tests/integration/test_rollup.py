from pathlib import Path
from gitbi.config import Config, DEFAULT_CONFIG_TOML
import tomllib
from gitbi.db.connection import connect
from gitbi.db.migrations import apply_migrations
from gitbi.facts_store import FactsStore
from gitbi.llm.client import LLMClient
from gitbi.llm.rollup import generate_rollups, DEFAULT_ROLLUP_KINDS
from gitbi.models import CommitMeta, ExtractedFact, FactKind, SubsystemUpdate
from tests.fixtures.fake_anthropic import FakeAnthropic

def _seed(conn):
    store = FactsStore(conn)
    c = CommitMeta(sha="a"*40, parent_sha=None, author="x",
                   ts=1, message="seed", files=[])
    store.upsert_commit(c)
    store.insert_facts(c.sha, [
        ExtractedFact(kind=FactKind.CAPABILITY_ADDED, subsystem="auth",
                      summary="OAuth login via Google"),
        ExtractedFact(kind=FactKind.CAPABILITY_ADDED, subsystem="billing",
                      summary="Stripe checkout"),
    ])
    store.upsert_subsystem(SubsystemUpdate(name="auth", description="login"), seen_sha=c.sha)
    store.upsert_subsystem(SubsystemUpdate(name="billing", description="payments"), seen_sha=c.sha)
    store.mark_commit_processed(c.sha, model="m", cost_usd=0.0, cache_hit_tokens=0)

def test_generate_rollups_writes_files(tmp_path: Path):
    cfg = Config(**tomllib.loads(DEFAULT_CONFIG_TOML))
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "subsystems").mkdir()
    db = tmp_path / "state.db"
    fake = FakeAnthropic(tool_responses=[
        {"markdown": "# Capabilities\n- OAuth [aaaaaaa](a" + "a"*39 + ")"},
        {"markdown": "# Architecture\n- auth + billing [aaaaaaa](a" + "a"*39 + ")"},
        {"markdown": "# Changelog\n- 2025-01: added OAuth [aaaaaaa](a" + "a"*39 + ")"},
        {"markdown": "# auth\n- login [aaaaaaa](a" + "a"*39 + ")"},
        {"markdown": "# billing\n- payments [aaaaaaa](a" + "a"*39 + ")"},
    ])
    with connect(db) as conn:
        apply_migrations(conn)
        _seed(conn)
        store = FactsStore(conn)
        client = LLMClient(anthropic=fake, model=cfg.rollup_model, backoff_base=0)
        written = generate_rollups(store=store, llm=client, docs_dir=docs)
    assert (docs / "capabilities.md").exists()
    assert (docs / "architecture.md").exists()
    assert (docs / "changelog.md").exists()
    assert (docs / "subsystems" / "auth.md").exists()
    assert (docs / "subsystems" / "billing.md").exists()
    assert len(written) == 5
