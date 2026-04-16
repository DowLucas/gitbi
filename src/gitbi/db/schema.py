SCHEMA_V1 = [
    """CREATE TABLE IF NOT EXISTS schema_version (
        version INTEGER PRIMARY KEY,
        applied_at INTEGER NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS commits (
        sha TEXT PRIMARY KEY,
        parent_sha TEXT,
        author TEXT,
        ts INTEGER,
        message TEXT,
        files_json TEXT,
        status TEXT NOT NULL DEFAULT 'pending',
        skip_reason TEXT,
        processed_at INTEGER,
        model TEXT,
        cost_usd REAL DEFAULT 0,
        cache_hit_tokens INTEGER DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS facts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        commit_sha TEXT NOT NULL REFERENCES commits(sha),
        kind TEXT NOT NULL,
        subsystem TEXT,
        summary TEXT NOT NULL,
        detail TEXT,
        evidence_quote TEXT,
        confidence REAL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_facts_commit ON facts(commit_sha)",
    "CREATE INDEX IF NOT EXISTS idx_facts_subsystem ON facts(subsystem)",
    """CREATE TABLE IF NOT EXISTS subsystems (
        name TEXT PRIMARY KEY,
        description TEXT,
        first_seen_sha TEXT,
        updated_at INTEGER
    )""",
    """CREATE TABLE IF NOT EXISTS rollups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL,
        markdown TEXT NOT NULL,
        source_commit_range TEXT,
        generated_at INTEGER NOT NULL,
        model TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS rolling_summary (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        text TEXT NOT NULL DEFAULT '',
        up_to_sha TEXT,
        updated_at INTEGER
    )""",
    "INSERT OR IGNORE INTO rolling_summary (id, text) VALUES (1, '')",
    """CREATE VIRTUAL TABLE IF NOT EXISTS facts_fts USING fts5(
        summary, detail, content='facts', content_rowid='id'
    )""",
    """CREATE TRIGGER IF NOT EXISTS facts_ai AFTER INSERT ON facts BEGIN
        INSERT INTO facts_fts(rowid, summary, detail)
        VALUES (new.id, new.summary, coalesce(new.detail, ''));
    END""",
    """CREATE TRIGGER IF NOT EXISTS facts_ad AFTER DELETE ON facts BEGIN
        INSERT INTO facts_fts(facts_fts, rowid, summary, detail)
        VALUES ('delete', old.id, old.summary, coalesce(old.detail, ''));
    END""",
    """CREATE VIRTUAL TABLE IF NOT EXISTS embeddings USING vec0(
        fact_id INTEGER PRIMARY KEY,
        embedding float[384]
    )""",
]
