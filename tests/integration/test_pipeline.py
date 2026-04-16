from pathlib import Path
from gitbi.config import Config, DEFAULT_CONFIG_TOML
import tomllib
from gitbi.db.connection import connect
from gitbi.db.migrations import apply_migrations
from gitbi.facts_store import FactsStore
from gitbi.pipeline import ingest
from gitbi.cost import CostTracker
from gitbi.diff_filter import DiffFilter
from gitbi.llm.client import LLMClient
from tests.fixtures.fake_anthropic import FakeAnthropic
from tests.fixtures.synthetic_repo import build_synthetic_repo

def _cfg() -> Config:
    return Config(**tomllib.loads(DEFAULT_CONFIG_TOML))

def _fake_responses(n: int):
    return [
        {"facts": [{"kind": "refactor", "summary": f"commit {i}", "confidence": 0.5}],
         "subsystem_updates": [], "rolling_summary_delta": f"c{i}."}
        for i in range(n)
    ]

def test_ingest_processes_all_commits(tmp_path: Path):
    repo = build_synthetic_repo(tmp_path)
    cfg = _cfg()
    db = tmp_path / "state.db"
    fake = FakeAnthropic(tool_responses=_fake_responses(20))
    with connect(db) as conn:
        apply_migrations(conn)
        store = FactsStore(conn)
        client = LLMClient(anthropic=fake, model=cfg.extract_model, backoff_base=0)
        diff_filter = DiffFilter(
            excluded_suffixes=cfg.excluded_suffixes,
            excluded_paths=cfg.excluded_paths,
            max_bytes=cfg.max_diff_bytes,
        )
        tracker = CostTracker(budget_usd=None)
        processed = ingest(
            repo=repo, cfg=cfg, store=store, llm=client,
            diff_filter=diff_filter, tracker=tracker,
        )
        assert processed >= 10
        assert store.counts()["processed"] == processed
        assert store.watermark() is not None

def test_ingest_resumes_from_watermark(tmp_path: Path):
    repo = build_synthetic_repo(tmp_path)
    cfg = _cfg()
    db = tmp_path / "state.db"
    fake1 = FakeAnthropic(tool_responses=_fake_responses(5))
    with connect(db) as conn:
        apply_migrations(conn)
        store = FactsStore(conn)
        client = LLMClient(anthropic=fake1, model=cfg.extract_model, backoff_base=0)
        ingest(repo=repo, cfg=cfg, store=store, llm=client,
               diff_filter=DiffFilter(cfg.excluded_suffixes, cfg.excluded_paths, cfg.max_diff_bytes),
               tracker=CostTracker(budget_usd=None), limit=5)

    fake2 = FakeAnthropic(tool_responses=_fake_responses(20))
    with connect(db) as conn:
        store = FactsStore(conn)
        client = LLMClient(anthropic=fake2, model=cfg.extract_model, backoff_base=0)
        remaining = ingest(repo=repo, cfg=cfg, store=store, llm=client,
                           diff_filter=DiffFilter(cfg.excluded_suffixes, cfg.excluded_paths, cfg.max_diff_bytes),
                           tracker=CostTracker(budget_usd=None))
    assert remaining > 0
    # second run should not consume all the responses since most commits already processed
    assert fake2.tool_responses  # leftover unused responses

def test_ingest_respects_budget(tmp_path: Path):
    repo = build_synthetic_repo(tmp_path)
    cfg = _cfg()
    db = tmp_path / "state.db"
    fake = FakeAnthropic(tool_responses=_fake_responses(20))
    tracker = CostTracker(budget_usd=0.0001)  # almost nothing
    with connect(db) as conn:
        apply_migrations(conn)
        store = FactsStore(conn)
        client = LLMClient(anthropic=fake, model=cfg.extract_model, backoff_base=0)
        n = ingest(repo=repo, cfg=cfg, store=store, llm=client,
                   diff_filter=DiffFilter(cfg.excluded_suffixes, cfg.excluded_paths, cfg.max_diff_bytes),
                   tracker=tracker)
    assert n < 20  # budget stopped it early

def test_ingest_populates_embeddings(tmp_path: Path):
    repo = build_synthetic_repo(tmp_path)
    cfg = _cfg()
    db = tmp_path / "state.db"
    fake = FakeAnthropic(tool_responses=_fake_responses(20))
    from gitbi.embeddings import Embedder
    with connect(db) as conn:
        apply_migrations(conn)
        store = FactsStore(conn)
        client = LLMClient(anthropic=fake, model=cfg.extract_model, backoff_base=0)
        ingest(
            repo=repo, cfg=cfg, store=store, llm=client,
            diff_filter=DiffFilter(cfg.excluded_suffixes, cfg.excluded_paths, cfg.max_diff_bytes),
            tracker=CostTracker(budget_usd=None),
            embedder=Embedder(),
        )
        n_emb = conn.execute("SELECT COUNT(*) FROM embeddings").fetchone()[0]
        n_facts = conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
    assert n_emb == n_facts > 0
