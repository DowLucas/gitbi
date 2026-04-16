from pathlib import Path
from gitbi.db.connection import connect
from gitbi.db.migrations import apply_migrations
from gitbi.facts_store import FactsStore
from gitbi.embeddings import Embedder, store_embedding
from gitbi.llm.client import LLMClient
from gitbi.llm.answerer import answer_question
from gitbi.models import CommitMeta, ExtractedFact, FactKind
from tests.fixtures.fake_anthropic import FakeAnthropic

def test_answer_with_citations(tmp_path: Path):
    emb = Embedder()
    db = tmp_path / "state.db"
    with connect(db) as conn:
        apply_migrations(conn)
        store = FactsStore(conn)
        c = CommitMeta(sha="a"*40, parent_sha=None, author="x",
                       ts=1, message="m", files=[])
        store.upsert_commit(c)
        ids = store.insert_facts(c.sha, [
            ExtractedFact(kind=FactKind.CAPABILITY_ADDED,
                          summary="OAuth login via Google", subsystem="auth"),
        ])
        store_embedding(conn, ids[0], emb.embed("OAuth login via Google"))
        store.mark_commit_processed(c.sha, model="m", cost_usd=0, cache_hit_tokens=0)

        fake = FakeAnthropic(tool_responses=[{
            "answer": "Users sign in with Google OAuth [aaaaaaa].",
            "citations": ["a"*40],
        }])
        client = LLMClient(anthropic=fake, model="claude-sonnet-4-6", backoff_base=0)
        out = answer_question(store=store, embedder=emb, llm=client,
                              question="How do users log in?")
    assert "OAuth" in out["answer"]
    assert out["citations"] == ["a"*40]
