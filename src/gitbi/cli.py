from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

from gitbi.config import DEFAULT_CONFIG_TOML, load_config
from gitbi.cost import CostTracker
from gitbi.db.connection import connect
from gitbi.db.migrations import apply_migrations
from gitbi.diff_filter import DiffFilter
from gitbi.embeddings import Embedder
from gitbi.facts_store import FactsStore
from gitbi.llm.answerer import answer_question
from gitbi.llm.client import LLMClient
from gitbi.llm.factory import build_provider
from gitbi.llm.rollup import generate_rollups
from gitbi.paths import GitbiPaths
from gitbi.pipeline import ingest

app = typer.Typer(no_args_is_help=True, add_completion=False)
console = Console()


def _load_paths_and_config(repo: Path):
    paths = GitbiPaths(repo)
    if not paths.root.exists():
        raise typer.BadParameter(f"{paths.root} not initialized. Run: gitbi init {repo}")
    cfg = load_config(paths.config)
    return paths, cfg


def _provider(cfg):
    try:
        return build_provider(cfg.provider)
    except Exception as e:
        raise typer.BadParameter(str(e)) from e


@app.command("init")
def init_cmd(repo: Path = typer.Argument(..., exists=True, file_okay=False)):  # noqa: B008
    """Initialize .gitbi/ inside REPO."""
    paths = GitbiPaths(repo).ensure()
    if not paths.config.exists():
        paths.config.write_text(DEFAULT_CONFIG_TOML)
    with connect(paths.db) as conn:
        apply_migrations(conn)
    console.print(f"[green]Initialized[/] {paths.root}")


@app.command("ingest")
def ingest_cmd(
    repo: Path = typer.Option(..., "--repo", exists=True, file_okay=False),  # noqa: B008
    budget_usd: float | None = typer.Option(None, "--budget-usd"),  # noqa: B008
    limit: int | None = typer.Option(None, "--limit"),  # noqa: B008
    since: str | None = typer.Option(None, "--since", help="Override watermark"),
):
    """Run the ingest pipeline."""
    paths, cfg = _load_paths_and_config(repo)
    if budget_usd is not None:
        cfg = cfg.model_copy(update={"budget_usd": budget_usd})
    provider = _provider(cfg)
    with connect(paths.db) as conn:
        apply_migrations(conn)
        store = FactsStore(conn)
        if since:
            store.conn.execute(
                "UPDATE commits SET status='pending' WHERE ts >= "
                "(SELECT ts FROM commits WHERE sha=?)", (since,),
            )
        embedder = Embedder(model=cfg.embedding_model)
        llm = LLMClient(provider=provider, model=cfg.extract_model)
        df = DiffFilter(cfg.excluded_suffixes, cfg.excluded_paths, cfg.max_diff_bytes)
        tracker = CostTracker(budget_usd=cfg.budget_usd)
        n = ingest(repo=repo, cfg=cfg, store=store, llm=llm,
                   diff_filter=df, tracker=tracker,
                   embedder=embedder, limit=limit)
    console.print(f"[green]Processed {n} commits[/]; total ${tracker.total_usd:.4f}")


@app.command("rollup")
def rollup_cmd(repo: Path = typer.Option(..., "--repo", exists=True, file_okay=False)):  # noqa: B008
    """Regenerate markdown docs from the fact table."""
    paths, cfg = _load_paths_and_config(repo)
    provider = _provider(cfg)
    with connect(paths.db) as conn:
        apply_migrations(conn)
        store = FactsStore(conn)
        llm = LLMClient(provider=provider, model=cfg.rollup_model)
        written = generate_rollups(store=store, llm=llm, docs_dir=paths.docs)
    console.print(f"[green]Wrote {len(written)} docs[/]: {', '.join(written)}")


@app.command("ask")
def ask_cmd(
    question: str = typer.Argument(...),  # noqa: B008
    repo: Path = typer.Option(..., "--repo", exists=True, file_okay=False),  # noqa: B008
    as_json: bool = typer.Option(False, "--json"),  # noqa: B008
):
    """Ask a question grounded in the fact table."""
    paths, cfg = _load_paths_and_config(repo)
    provider = _provider(cfg)
    with connect(paths.db) as conn:
        store = FactsStore(conn)
        emb = Embedder(model=cfg.embedding_model)
        llm = LLMClient(provider=provider, model=cfg.answer_model)
        result = answer_question(store=store, embedder=emb, llm=llm, question=question)
    if as_json:
        import json as _json
        console.print(_json.dumps(result))
    else:
        console.print(result["answer"])
        if result["citations"]:
            console.print(f"\n[dim]Citations: {', '.join(c[:7] for c in result['citations'])}[/]")


@app.command("mcp")
def mcp_cmd(repo: Path = typer.Option(..., "--repo", exists=True, file_okay=False)):  # noqa: B008
    """Start MCP server over stdio."""
    import sqlite3

    import sqlite_vec

    from gitbi.mcp_server import run_server

    paths, cfg = _load_paths_and_config(repo)
    provider = _provider(cfg)
    # long-lived connection outside ctx-manager
    conn = sqlite3.connect(paths.db)
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    apply_migrations(conn)
    store = FactsStore(conn)
    emb = Embedder(model=cfg.embedding_model)
    llm = LLMClient(provider=provider, model=cfg.answer_model)
    run_server(store=store, embedder=emb, llm=llm, docs_dir=paths.docs)


@app.command("status")
def status_cmd(repo: Path = typer.Option(..., "--repo", exists=True, file_okay=False)):  # noqa: B008
    """Show watermark, counts, cost."""
    paths = GitbiPaths(repo)
    if not paths.root.exists():
        raise typer.BadParameter(f"{paths.root} not initialized")
    with connect(paths.db) as conn:
        apply_migrations(conn)
        store = FactsStore(conn)
        counts = store.counts()
        total = store.total_cost()
        wm = store.watermark()
    console.print(f"Watermark: {wm or '(none)'}")
    for k, v in counts.items():
        console.print(f"  {k}: {v}")
    console.print(f"Total cost: ${total:.4f}")
