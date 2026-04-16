# gitbi — design spec

**Date:** 2026-04-16
**Author:** Lucas (with Claude)
**Status:** Approved

## Problem

Product knowledge drifts away from what the code actually does. Marketing claims, sales decks, and internal docs lag behind commits. A single engineer/founder needs a truthful, current answer to two questions about their own repo:

1. *What can this product actually do today?*
2. *How does the system work?*

## Goal

A local CLI that walks a git repo commit-by-commit, uses an LLM to extract structured facts per commit, accumulates those facts into a knowledge base, and exposes:

- **Q&A** — "what does the billing flow do?", "when did SSO land?" — via CLI and MCP.
- **Living product docs** — auto-maintained markdown (capabilities, architecture, human changelog, per-subsystem notes).

Every answer is traceable to concrete commits.

## Non-goals (v1)

Multi-repo, multi-user, web UI, team sharing, authentication, hosted deployment, non-Anthropic LLM providers, file-level call graphs, GitHub issue/PR correlation, fine-tuning.

## Users

One: Lucas, running on his own machine against repos he owns.

## Stack

- **Python 3.13**, managed with **uv**.
- **Anthropic SDK** direct. Sonnet 4.6 for per-commit extraction, Opus 4.7 for periodic rollup synthesis. Prompt caching on the static portions of every call.
- **SQLite** (single file) for structured facts, metadata, and watermarks.
- **sqlite-vec** for embeddings and vector search.
- **Markdown** files on disk for the living docs (human-readable, git-diffable).
- **Typer** for the CLI.
- **FastMCP** for the MCP server.
- **pytest** + a small synthetic fixture repo for tests.

## Layout

```
<target-repo>/
  .gitbi/
    state.db                # SQLite
    docs/
      capabilities.md
      architecture.md
      changelog.md
      subsystems/*.md
    logs/                   # per-run logs, jsonl
    config.toml             # model choices, budget, excludes
```

The tool itself lives in a separate project directory; it operates on any repo by path.

## Data model (SQLite)

```
commits(
  sha TEXT PRIMARY KEY,
  parent_sha TEXT,
  author TEXT, ts INTEGER, message TEXT,
  files_json TEXT,           -- paths + added/removed line counts
  status TEXT,               -- 'processed' | 'skipped' | 'pending'
  skip_reason TEXT,          -- populated when status = 'skipped'
  processed_at INTEGER,
  model TEXT,
  cost_usd REAL,
  cache_hit_tokens INTEGER
)

facts(
  id INTEGER PRIMARY KEY,
  commit_sha TEXT REFERENCES commits(sha),
  kind TEXT,                 -- see enum below
  subsystem TEXT,
  summary TEXT,              -- one sentence
  detail TEXT,               -- optional paragraph
  evidence_quote TEXT,       -- short snippet from diff/message
  confidence REAL            -- 0..1 from the model
)

subsystems(
  name TEXT PRIMARY KEY,
  description TEXT,
  first_seen_sha TEXT,
  updated_at INTEGER
)

rollups(
  id INTEGER PRIMARY KEY,
  kind TEXT,                 -- capabilities | architecture | changelog | subsystem:<name>
  markdown TEXT,
  source_commit_range TEXT,  -- "first_sha..last_sha"
  generated_at INTEGER,
  model TEXT
)

rolling_summary(
  id INTEGER PRIMARY KEY CHECK (id = 1),
  text TEXT,
  up_to_sha TEXT,
  updated_at INTEGER
)

embeddings(
  fact_id INTEGER PRIMARY KEY REFERENCES facts(id),
  vec BLOB                   -- sqlite-vec
)
```

**Fact kinds:** `capability_added`, `capability_changed`, `capability_removed`, `architectural_decision`, `data_model_change`, `external_integration`, `bugfix`, `refactor`, `ops`.

## Pipeline

### 1. Walk

`git log --reverse --first-parent` from the last watermark SHA. Sequential per commit — per-commit analysis depends on the rolling summary, which depends on prior commits.

### 2. Per-commit extract

For each commit, one LLM call (Sonnet 4.6):

**Cached (static) portion of the prompt:**
- System prompt describing the fact schema and extraction rules.
- Current list of known subsystems with descriptions.

**Variable portion:**
- Commit SHA, author, timestamp, message.
- Filtered diff (excludes lockfiles, generated files, and files over a size threshold).
- Current rolling summary (≤ 2k tokens).

**Response (structured output):**
- `facts: [{kind, subsystem, summary, detail, evidence_quote, confidence}, ...]`
- `subsystem_updates: [{name, description}, ...]` — new or refined.
- `rolling_summary_delta: string` — what to add/change in the summary.

Each response is validated against a Pydantic model; invalid responses are retried once, then logged and skipped.

### 3. Accumulate

- Insert facts. Upsert subsystems. Apply `rolling_summary_delta` to rebuild `rolling_summary` (with a size ceiling; oldest details compact first).
- Compute embedding for each new fact's `summary + detail`; insert into `embeddings`.
- Bump watermark.

### 4. Rollup (separate command)

`gitbi rollup` triggers Opus 4.7 to (re)synthesize markdown docs from the cumulative fact table:

- `capabilities.md` — current-state capability catalog, each bullet cites the commits that introduced or last modified it.
- `architecture.md` — subsystem-by-subsystem structural overview.
- `changelog.md` — human-readable timeline grouped by release-ish boundaries (date-based buckets; no release detection in v1).
- `subsystems/<name>.md` — one per subsystem.

Rollups read the whole fact table (prompt-cached) plus a diff of changes since the last rollup.

### 5. Retrieve & answer

`gitbi ask "<q>"` and the MCP `ask` tool:

- Hybrid retrieval: BM25 over `facts.summary + detail` (SQLite FTS5) + vector search via sqlite-vec. Merge with RRF.
- Top-K facts become the answer prompt context, along with the referenced commit messages.
- Model (Sonnet 4.6) composes a grounded answer with citations: `[SHA7](commit-sha)` for each claim.
- Refuses to answer when retrieval confidence is below a threshold, instead of hallucinating.

## CLI

```
gitbi init <repo-path>                    # create .gitbi/, write config.toml
gitbi ingest [--since SHA] [--limit N]    # run pipeline; resumable; respects --budget-usd
gitbi rollup [--only capabilities|...]    # regenerate markdown docs
gitbi ask "<question>" [--json]           # one-shot answer with citations
gitbi status                              # watermark, counts, cost, cache-hit rate
gitbi mcp                                 # start MCP server over stdio
```

Config (`config.toml`) controls: model IDs, budget caps, file excludes, max diff size per commit, rolling summary token ceiling.

## MCP surface

Tools:
- `ask(question: str) -> {answer, citations}`
- `get_doc(kind: "capabilities" | "architecture" | "changelog" | "subsystem", name?: str) -> markdown`
- `list_subsystems() -> [{name, description}]`
- `find_capability(query: str) -> [{summary, first_seen_sha, last_touched_sha}]`

## Cost and failure handling

- Hard cap via `--budget-usd` on `ingest`; stops cleanly at the next commit boundary when exceeded.
- Per-commit LLM call is its own SQLite transaction. On failure: log to `.gitbi/logs/`, set `commits.status = 'skipped'` with `skip_reason`, continue. Never poison the walker.
- All Anthropic calls retry with exponential backoff on transient errors; no retry on 4xx validation.
- `gitbi status` surfaces: commits processed, skipped, total cost, cache-hit-token ratio.
- Re-ingesting a commit (explicit flag) overwrites its prior facts atomically.

## Testing

- Unit tests for:
  - git walker (reverse traversal, watermark resume, shallow/rebased edge cases),
  - fact schema + Pydantic validation,
  - hybrid retrieval + RRF merge,
  - rolling summary compaction logic,
  - SQLite migrations.
- Integration test: a synthetic ~30-commit fixture repo + a mocked Anthropic client returning deterministic fact payloads. Verifies end-to-end ingestion, rollup, and `ask`.
- Manual smoke: point at a real repo of Lucas's choice.

No real-LLM tests in CI.

## Open questions (to resolve during planning, not blocking)

- Exact rolling-summary compaction strategy (token-budget-triggered vs. every-N-commits).
- Whether to derive "release boundaries" from tags for the changelog, or keep strict date buckets in v1.
- Whether the CLI should expose a `watch` mode for new commits, or stay manual.

## Done criteria (v1)

- `gitbi init && gitbi ingest && gitbi rollup && gitbi ask "..."` runs end-to-end on a real repo.
- Outputs under `.gitbi/docs/` are coherent and citations resolve to real commits.
- MCP server is usable from Claude Code and answers questions grounded in the fact table.
- Cost cap and failure handling verified on the fixture repo.
