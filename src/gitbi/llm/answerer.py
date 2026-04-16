from __future__ import annotations
import json
from gitbi.embeddings import Embedder
from gitbi.facts_store import FactsStore
from gitbi.llm.client import LLMClient
from gitbi.llm.prompts import ANSWER_SYSTEM
from gitbi.retrieval import hybrid_search

_TOOL_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answer", "citations"],
}

def answer_question(*, store: FactsStore, embedder: Embedder,
                    llm: LLMClient, question: str, k: int = 8) -> dict:
    facts = hybrid_search(store.conn, embedder, question, k=k)
    if not facts:
        return {"answer": "I don't have information about that in this repo's history.",
                "citations": []}
    # enrich with commit messages
    shas = tuple({f["commit_sha"] for f in facts})
    placeholders = ",".join("?" * len(shas))
    commit_rows = store.conn.execute(
        f"SELECT sha, ts, message FROM commits WHERE sha IN ({placeholders})",
        list(shas),
    ).fetchall()
    commits_by_sha = {r[0]: {"sha": r[0], "ts": r[1], "message": r[2]} for r in commit_rows}

    context = json.dumps({
        "facts": [
            {"sha": f["commit_sha"], "kind": f["kind"], "subsystem": f["subsystem"],
             "summary": f["summary"], "detail": f["detail"]}
            for f in facts
        ],
        "commits": list(commits_by_sha.values()),
    })
    res = llm.call_tool(
        system=ANSWER_SYSTEM,
        messages=[{"role": "user",
                   "content": f"Question: {question}\n\nContext (JSON):\n{context}"}],
        tool_name="answer",
        tool_schema=_TOOL_SCHEMA,
        cache_system=True,
    )
    return {"answer": res.arguments["answer"],
            "citations": list(res.arguments.get("citations", []))}
