from __future__ import annotations
from pathlib import Path
from typing import Callable
from gitbi.embeddings import Embedder
from gitbi.facts_store import FactsStore
from gitbi.llm.answerer import answer_question
from gitbi.llm.client import LLMClient


def build_tool_handlers(*, store: FactsStore, embedder: Embedder | None,
                        llm: LLMClient | None, docs_dir: Path) -> dict[str, Callable]:
    def ask(question: str) -> dict:
        if embedder is None or llm is None:
            raise RuntimeError("ask requires embedder and llm")
        return answer_question(store=store, embedder=embedder, llm=llm, question=question)

    def get_doc(kind: str, name: str | None = None) -> str:
        if kind == "subsystem":
            if not name:
                raise ValueError("subsystem requires name")
            path = docs_dir / "subsystems" / f"{name}.md"
        elif kind in {"capabilities", "architecture", "changelog"}:
            path = docs_dir / f"{kind}.md"
        else:
            raise ValueError(f"unknown doc kind: {kind}")
        return path.read_text() if path.exists() else ""

    def list_subsystems() -> list[dict]:
        return [
            {"name": s["name"], "description": s["description"]}
            for s in store.list_subsystems()
        ]

    def find_capability(query: str) -> list[dict]:
        rows = store.search_fts(query, limit=20)
        return [{"summary": r["summary"],
                 "first_seen_sha": r["commit_sha"],
                 "kind": r["kind"], "subsystem": r["subsystem"]}
                for r in rows if r["kind"].startswith("capability_")]

    return {"ask": ask, "get_doc": get_doc,
            "list_subsystems": list_subsystems, "find_capability": find_capability}


def run_server(*, store: FactsStore, embedder: Embedder,
               llm: LLMClient, docs_dir: Path) -> None:
    from fastmcp import FastMCP
    mcp = FastMCP("gitbi")
    tools = build_tool_handlers(store=store, embedder=embedder, llm=llm, docs_dir=docs_dir)

    @mcp.tool()
    def ask(question: str) -> dict:
        """Answer a question grounded in this repo's history."""
        return tools["ask"](question)

    @mcp.tool()
    def get_doc(kind: str, name: str | None = None) -> str:
        """Return markdown for: capabilities | architecture | changelog | subsystem (with name)."""
        return tools["get_doc"](kind, name)

    @mcp.tool()
    def list_subsystems() -> list[dict]:
        """List subsystems known to gitbi."""
        return tools["list_subsystems"]()

    @mcp.tool()
    def find_capability(query: str) -> list[dict]:
        """Search capabilities by keyword."""
        return tools["find_capability"](query)

    mcp.run()
