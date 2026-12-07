CREATE TABLE IF NOT EXISTS crawl_jobs(
    url TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    depth INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    due INTEGER NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    error TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS crawl_pages(
    url TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    title TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    payload TEXT NOT NULL,
    fetched_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS crawl_pages_hash ON crawl_pages(source_id, sha256);
CREATE INDEX IF NOT EXISTS crawl_jobs_due ON crawl_jobs(status, due);
CREATE TABLE IF NOT EXISTS crawl_runtime(
    id INTEGER PRIMARY KEY CHECK(id=1),
    active_until INTEGER NOT NULL DEFAULT 0,
    lease_token TEXT DEFAULT '',
    fencing_token INTEGER NOT NULL DEFAULT 0,
    lease_until INTEGER NOT NULL DEFAULT 0,
    next_tick INTEGER NOT NULL DEFAULT 0,
    day INTEGER NOT NULL DEFAULT 0,
    used INTEGER NOT NULL DEFAULT 0,
    requests_total INTEGER NOT NULL DEFAULT 0,
    success_total INTEGER NOT NULL DEFAULT 0,
    error_total INTEGER NOT NULL DEFAULT 0,
    robots_blocks INTEGER NOT NULL DEFAULT 0,
    license_blocks INTEGER NOT NULL DEFAULT 0,
    last_checkpoint INTEGER NOT NULL DEFAULT 0,
    last_error TEXT DEFAULT ''
);
INSERT OR IGNORE INTO crawl_runtime(id) VALUES(1);
CREATE TABLE IF NOT EXISTS crawl_hosts(
    host TEXT PRIMARY KEY,
    next_allowed_at REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS kg_entities(
    entity_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    source_url TEXT DEFAULT '',
    license_id TEXT DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    updated_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS kg_edges(
    edge_id TEXT PRIMARY KEY,
    src_id TEXT NOT NULL,
    rel TEXT NOT NULL,
    dst_id TEXT NOT NULL,
    weight REAL NOT NULL DEFAULT 1.0,
    source_url TEXT DEFAULT '',
    updated_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS kg_edges_src ON kg_edges(src_id);
CREATE INDEX IF NOT EXISTS kg_edges_dst ON kg_edges(dst_id);
