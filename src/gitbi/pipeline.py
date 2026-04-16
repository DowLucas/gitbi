from __future__ import annotations

import logging
from pathlib import Path

from gitbi.config import Config
from gitbi.cost import BudgetExceeded, CostTracker
from gitbi.diff_filter import DiffFilter
from gitbi.embeddings import Embedder, store_embedding
from gitbi.facts_store import FactsStore
from gitbi.git_walker import commit_diff, walk_commits
from gitbi.llm.client import LLMClient
from gitbi.llm.extractor import Extractor
from gitbi.rolling_summary import apply_delta, compact_if_over_ceiling

log = logging.getLogger("gitbi.pipeline")

def ingest(*, repo: Path, cfg: Config, store: FactsStore, llm: LLMClient,
           diff_filter: DiffFilter, tracker: CostTracker,
           embedder: Embedder | None = None,
           limit: int | None = None) -> int:
    watermark = store.watermark()
    processed = 0

    # load rolling summary
    row = store.conn.execute("SELECT text FROM rolling_summary WHERE id=1").fetchone()
    rolling = row[0] if row else ""

    for commit in walk_commits(repo, since_sha=watermark):
        if limit is not None and processed >= limit:
            break
        try:
            tracker.preflight()
        except BudgetExceeded as e:
            log.warning("budget reached: %s", e)
            break

        store.upsert_commit(commit)

        # filter files + fetch diff
        kept_files = [f for f in commit.files if not diff_filter.should_skip_file(f)]
        if not kept_files and commit.files:
            store.mark_commit_skipped(commit.sha, "all files excluded by filter")
            continue
        raw_diff = commit_diff(repo, commit.sha)
        diff_text, _ = diff_filter.truncate_diff(raw_diff)

        extractor = Extractor(
            client=llm,
            known_subsystems=store.list_subsystems(),
            rolling_summary=rolling,
        )
        try:
            resp, usage = extractor.extract(commit=commit, diff=diff_text)
        except Exception as e:
            log.exception("extract failed for %s", commit.sha)
            store.mark_commit_skipped(commit.sha, f"extract error: {e.__class__.__name__}")
            continue

        # persist
        store.replace_facts_for_commit(commit.sha, resp.facts)
        fact_rows = store.conn.execute(
            "SELECT id, summary, detail FROM facts WHERE commit_sha=? ORDER BY id",
            (commit.sha,),
        ).fetchall()
        if embedder is not None:
            for fid, summary, detail in fact_rows:
                text = summary + ("\n" + detail if detail else "")
                store_embedding(store.conn, fid, embedder.embed(text))
        for sub in resp.subsystem_updates:
            store.upsert_subsystem(sub, seen_sha=commit.sha)
        rolling = compact_if_over_ceiling(
            apply_delta(rolling, resp.rolling_summary_delta),
            cfg.rolling_summary_token_ceiling,
        )
        store.conn.execute(
            "UPDATE rolling_summary"
            " SET text=?, up_to_sha=?, updated_at=strftime('%s','now') WHERE id=1",
            (rolling, commit.sha),
        )

        cost = tracker.charge(
            model=llm.model,
            input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
            cache_creation_input_tokens=usage.cache_creation_input_tokens,
            cache_read_input_tokens=usage.cache_read_input_tokens,
        )
        store.mark_commit_processed(
            commit.sha, model=llm.model,
            cost_usd=cost, cache_hit_tokens=usage.cache_read_input_tokens,
        )
        store.conn.commit()
        processed += 1

    return processed
