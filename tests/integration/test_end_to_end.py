import tomllib
from pathlib import Path

from gitbi.config import DEFAULT_CONFIG_TOML, Config
from gitbi.cost import CostTracker
from gitbi.db.connection import connect
from gitbi.db.migrations import apply_migrations
from gitbi.diff_filter import DiffFilter
from gitbi.embeddings import Embedder
from gitbi.facts_store import FactsStore
from gitbi.llm.answerer import answer_question
from gitbi.llm.client import LLMClient
from gitbi.llm.rollup import generate_rollups
from gitbi.paths import GitbiPaths
from gitbi.pipeline import ingest
from tests.fixtures.fake_provider import FakeProvider
from tests.fixtures.synthetic_repo import build_synthetic_repo


def _extract_responses(n: int):
    return [
        {"facts": [{"kind": "capability_added" if i % 2 == 0 else "refactor",
                    "subsystem": "auth" if i < 5 else "billing",
                    "summary": f"thing {i}", "confidence": 0.7}],
         "subsystem_updates": ([{"name": "auth", "description": "a"}] if i == 0
                               else [{"name": "billing", "description": "b"}] if i == 5
                               else []),
         "rolling_summary_delta": f"step {i}."}
        for i in range(n)
    ]


def test_ingest_rollup_ask(tmp_path: Path):
    repo = build_synthetic_repo(tmp_path)
    paths = GitbiPaths(repo).ensure()
    paths.config.write_text(DEFAULT_CONFIG_TOML)
    cfg = Config(**tomllib.loads(DEFAULT_CONFIG_TOML))

    # one shared FakeProvider covers all three phases: extract (15 commits), rollup (5), answer (1)
    fake = FakeProvider(tool_responses=(
        _extract_responses(15)
        + [{"markdown": "# Capabilities"}, {"markdown": "# Architecture"},
           {"markdown": "# Changelog"},
           {"markdown": "# auth"}, {"markdown": "# billing"}]
        + [{"answer": "auth has OAuth [aaaaaaa].", "citations": []}]
    ))

    with connect(paths.db) as conn:
        apply_migrations(conn)
        store = FactsStore(conn)
        emb = Embedder()
        llm_extract = LLMClient(provider=fake, model=cfg.extract_model, backoff_base=0)
        df = DiffFilter(cfg.excluded_suffixes, cfg.excluded_paths, cfg.max_diff_bytes)
        n = ingest(repo=repo, cfg=cfg, store=store, llm=llm_extract,
                   diff_filter=df, tracker=CostTracker(budget_usd=None),
                   embedder=emb)
        assert n > 0

        llm_rollup = LLMClient(provider=fake, model=cfg.rollup_model, backoff_base=0)
        written = generate_rollups(store=store, llm=llm_rollup, docs_dir=paths.docs)
        assert len(written) >= 3

        llm_answer = LLMClient(provider=fake, model=cfg.answer_model, backoff_base=0)
        out = answer_question(store=store, embedder=emb, llm=llm_answer,
                              question="What happens in auth?")
    assert "auth" in out["answer"].lower() or "oauth" in out["answer"].lower()
    assert (paths.docs / "capabilities.md").exists()
