# gitbi

Walks a git repo commit-by-commit with an LLM, extracts structured facts,
and maintains a queryable knowledge base plus auto-generated product docs.
Single-user, local, two supported providers (Anthropic or Google).

## Install

```bash
uv sync
```

Set whichever provider key you plan to use:

```bash
# Anthropic (default)
export ANTHROPIC_API_KEY=sk-ant-...

# or Google Gemini
export GEMINI_API_KEY=...   # (GOOGLE_API_KEY also works)
```

## Usage

```bash
# one-time per repo (creates .gitbi/ alongside the target repo)
uv run gitbi init /path/to/repo

# ingest commits (resumable, respects --budget-usd)
uv run gitbi ingest --repo /path/to/repo --budget-usd 5

# generate living docs
uv run gitbi rollup --repo /path/to/repo
# now read .gitbi/docs/capabilities.md etc.

# ask a question grounded in the fact table
uv run gitbi ask "What does the billing subsystem do?" --repo /path/to/repo

# counts, watermark, total cost
uv run gitbi status --repo /path/to/repo

# expose as MCP server (wire into Claude Code or any MCP client)
uv run gitbi mcp --repo /path/to/repo
```

## Choosing a provider

Edit `.gitbi/config.toml` in the target repo after `gitbi init`:

```toml
# Anthropic (default)
provider = "anthropic"
extract_model = "claude-sonnet-4-6"
rollup_model = "claude-opus-4-7"
answer_model = "claude-sonnet-4-6"

# Google Gemini
provider = "google"
extract_model = "gemini-2.5-flash-lite"
rollup_model = "gemini-2.5-flash-lite"
answer_model = "gemini-2.5-flash-lite"
```

Embeddings are always local (fastembed, `BAAI/bge-small-en-v1.5`, no API key).

## How it works

See `docs/superpowers/specs/2026-04-16-gitbi-design.md` for the design and
`docs/superpowers/plans/2026-04-16-gitbi-v1.md` for the implementation plan.

## Development

```bash
uv run pytest -q        # full test suite
uv run ruff check .     # lint
```
