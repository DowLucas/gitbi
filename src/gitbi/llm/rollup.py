from __future__ import annotations

import json
import time
from pathlib import Path

from gitbi.facts_store import FactsStore
from gitbi.llm.client import LLMClient
from gitbi.llm.prompts import ROLLUP_SYSTEM

DEFAULT_ROLLUP_KINDS = ("capabilities", "architecture", "changelog")

_TOOL_SCHEMA = {
    "type": "object",
    "properties": {"markdown": {"type": "string"}},
    "required": ["markdown"],
}

def _facts_payload(store: FactsStore, subsystem: str | None = None) -> str:
    sql = """SELECT f.commit_sha, c.ts, f.kind, f.subsystem, f.summary, f.detail
             FROM facts f JOIN commits c ON c.sha = f.commit_sha
             WHERE c.status='processed'"""
    params: list = []
    if subsystem is not None:
        sql += " AND f.subsystem = ?"
        params.append(subsystem)
    sql += " ORDER BY c.ts ASC"
    rows = store.conn.execute(sql, params).fetchall()
    return json.dumps([
        {"sha": r[0], "ts": r[1], "kind": r[2], "subsystem": r[3],
         "summary": r[4], "detail": r[5]}
        for r in rows
    ])

def _run_one(llm: LLMClient, kind_label: str, payload: str, user_preamble: str) -> str:
    res = llm.call_tool(
        system=ROLLUP_SYSTEM,
        messages=[{"role": "user",
                   "content": f"{user_preamble}\n\nFACTS (JSON):\n{payload}"}],
        tool_name="write_rollup",
        tool_schema=_TOOL_SCHEMA,
        cache_system=True,
        max_tokens=8192,
    )
    md = str(res.arguments["markdown"])
    return md

def generate_rollups(*, store: FactsStore, llm: LLMClient, docs_dir: Path) -> list[str]:
    written: list[str] = []

    all_facts = _facts_payload(store)

    capabilities = _run_one(
        llm, "capabilities", all_facts,
        "Write a current-state CAPABILITIES catalog. Group by subsystem. "
        "Only list capabilities that exist *now* (respect capability_removed).",
    )
    (docs_dir / "capabilities.md").write_text(capabilities)
    _record_rollup(store, "capabilities", capabilities, llm.model)
    written.append("capabilities")

    architecture = _run_one(
        llm, "architecture", all_facts,
        "Write an ARCHITECTURE overview. Describe subsystems, how they relate, "
        "external integrations, and data model decisions.",
    )
    (docs_dir / "architecture.md").write_text(architecture)
    _record_rollup(store, "architecture", architecture, llm.model)
    written.append("architecture")

    changelog = _run_one(
        llm, "changelog", all_facts,
        "Write a human CHANGELOG grouped by month, newest first. "
        "One bullet per capability/change with its commit citation.",
    )
    (docs_dir / "changelog.md").write_text(changelog)
    _record_rollup(store, "changelog", changelog, llm.model)
    written.append("changelog")

    for sub in store.list_subsystems():
        sub_facts = _facts_payload(store, subsystem=sub["name"])
        md = _run_one(
            llm, f"subsystem:{sub['name']}", sub_facts,
            f"Write a subsystem doc for '{sub['name']}'. "
            f"Describe what it does, how it works, integrations, and open questions.",
        )
        (docs_dir / "subsystems" / f"{sub['name']}.md").write_text(md)
        _record_rollup(store, f"subsystem:{sub['name']}", md, llm.model)
        written.append(f"subsystem:{sub['name']}")

    return written

def _record_rollup(store: FactsStore, kind: str, markdown: str, model: str) -> None:
    range_row = store.conn.execute(
        "SELECT MIN(sha), MAX(sha) FROM commits WHERE status='processed'"
    ).fetchone()
    rng = f"{range_row[0] or ''}..{range_row[1] or ''}"
    store.conn.execute(
        """INSERT INTO rollups (kind, markdown, source_commit_range, generated_at, model)
           VALUES (?, ?, ?, ?, ?)""",
        (kind, markdown, rng, int(time.time()), model),
    )
