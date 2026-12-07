"""SQLite reference queue with clean connection closing, fencing tokens, host rate limits, and telemetry."""
from __future__ import annotations

import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .core import MIN_HOST_DELAY_SEC, CrawlError, PolicyError, RetryableHTTPError, permit

SCHEMA = '''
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
'''


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        with self.connect() as db:
            db.executescript(SCHEMA)
            self._migrate_runtime_columns(db)

    @staticmethod
    def _migrate_runtime_columns(db: sqlite3.Connection) -> None:
        cols = {row[1] for row in db.execute('PRAGMA table_info(crawl_runtime)').fetchall()}
        migrations = {
            'fencing_token': 'ALTER TABLE crawl_runtime ADD COLUMN fencing_token INTEGER NOT NULL DEFAULT 0',
            'requests_total': 'ALTER TABLE crawl_runtime ADD COLUMN requests_total INTEGER NOT NULL DEFAULT 0',
            'success_total': 'ALTER TABLE crawl_runtime ADD COLUMN success_total INTEGER NOT NULL DEFAULT 0',
            'error_total': 'ALTER TABLE crawl_runtime ADD COLUMN error_total INTEGER NOT NULL DEFAULT 0',
            'robots_blocks': 'ALTER TABLE crawl_runtime ADD COLUMN robots_blocks INTEGER NOT NULL DEFAULT 0',
            'license_blocks': 'ALTER TABLE crawl_runtime ADD COLUMN license_blocks INTEGER NOT NULL DEFAULT 0',
            'last_checkpoint': 'ALTER TABLE crawl_runtime ADD COLUMN last_checkpoint INTEGER NOT NULL DEFAULT 0',
            'last_error': "ALTER TABLE crawl_runtime ADD COLUMN last_error TEXT DEFAULT ''",
        }
        for col, stmt in migrations.items():
            if col not in cols:
                db.execute(stmt)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        c = sqlite3.connect(self.path, timeout=3)
        c.row_factory = sqlite3.Row
        try:
            with c:
                yield c
        finally:
            c.close()

    def presence(self, ttl: int = 90, now: int | None = None) -> None:
        now_i = int(time.time()) if now is None else int(now)
        with self.connect() as db:
            db.execute(
                'UPDATE crawl_runtime SET active_until=max(active_until,?) WHERE id=1',
                (now_i + min(120, max(1, ttl)),),
            )

    def seed(self, sources: list[Any], now: int | None = None) -> None:
        now_i = int(time.time()) if now is None else int(now)
        with self.connect() as db:
            for s in sources:
                for u in s.seeds:
                    db.execute(
                        'INSERT OR IGNORE INTO crawl_jobs(url,source_id,depth,due) VALUES(?,?,0,?)',
                        (permit(u, s), s.id, now_i),
                    )

    def acquire_host_slot(self, host: str, min_delay: float = MIN_HOST_DELAY_SEC, now: float | None = None) -> float:
        """Distributed per-host rate limit reservation returning seconds caller should wait."""
        now_f = time.monotonic() if now is None else float(now)
        delay = max(MIN_HOST_DELAY_SEC, float(min_delay))
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT next_allowed_at FROM crawl_hosts WHERE host=?', (host,)).fetchone()
            next_at = float(row['next_allowed_at']) if row else 0.0
            wait = max(0.0, next_at - now_f)
            base = max(now_f, next_at)
            db.execute(
                'INSERT INTO crawl_hosts(host, next_allowed_at) VALUES(?, ?) '
                'ON CONFLICT(host) DO UPDATE SET next_allowed_at=excluded.next_allowed_at',
                (host, base + delay),
            )
            return wait

    def acquire(self, now: int, budget: int = 30, cooldown: int = 60) -> str | None:
        token = uuid.uuid4().hex
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            r = db.execute('SELECT * FROM crawl_runtime WHERE id=1').fetchone()
            used = r['used'] if r['day'] == now // 86400 else 0
            if r['active_until'] <= now or r['lease_until'] > now or r['next_tick'] > now or used >= budget:
                return None
            new_fence = int(r['fencing_token'] or 0) + 1
            db.execute(
                'UPDATE crawl_runtime SET lease_token=?,fencing_token=?,lease_until=?,next_tick=?,day=?,used=? WHERE id=1',
                (token, new_fence, now + 300, now + cooldown, now // 86400, used),
            )
        return token

    def get_fencing_token(self) -> int:
        with self.connect() as db:
            row = db.execute('SELECT fencing_token FROM crawl_runtime WHERE id=1').fetchone()
            return int(row['fencing_token'] or 0) if row else 0

    def claim(self, token: str, now: int, budget: int, fencing_token: int | None = None) -> dict[str, Any] | None:
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            r = db.execute('SELECT * FROM crawl_runtime WHERE id=1').fetchone()
            fence_ok = fencing_token is None or int(r['fencing_token'] or 0) == int(fencing_token)
            if (
                not fence_ok
                or r['lease_token'] != token
                or r['lease_until'] <= now
                or r['active_until'] <= now
                or r['used'] >= budget
            ):
                return None
            job = db.execute(
                "SELECT * FROM crawl_jobs WHERE due<=? AND status IN ('pending','retry') ORDER BY due,url LIMIT 1",
                (now,),
            ).fetchone()
            if job is None:
                return None
            # Retry if the process crashes mid-request; do not lose the URL.
            db.execute(
                "UPDATE crawl_jobs SET due=?,attempts=attempts+1,status='retry' WHERE url=?",
                (now + 3600, job['url']),
            )
            db.execute('UPDATE crawl_runtime SET used=used+1 WHERE id=1')
            return dict(job)

    def finish(
        self,
        token: str,
        job: dict[str, Any],
        doc: dict[str, Any],
        now: int,
        max_depth: int = 1,
        fencing_token: int | None = None,
    ) -> bool:
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            lease = db.execute('SELECT lease_token,lease_until,fencing_token FROM crawl_runtime WHERE id=1').fetchone()
            fence_ok = fencing_token is None or int(lease['fencing_token'] or 0) == int(fencing_token)
            if not fence_ok or lease['lease_token'] != token or lease['lease_until'] <= now:
                return False
            # Same source + same normalized content: store a reference rather than a second copy.
            duplicate = db.execute(
                'SELECT url FROM crawl_pages WHERE source_id=? AND sha256=? AND url<>? ORDER BY fetched_at LIMIT 1',
                (doc['source_id'], doc['sha256'], doc['url']),
            ).fetchone()
            payload = dict(doc)
            if duplicate:
                payload['duplicate_of'] = duplicate['url']
                payload['text'] = ''
            payload.pop('links', None)
            payload['review_status'] = 'candidate_only' if payload.get('text') else 'metadata_only'
            db.execute(
                'INSERT INTO crawl_pages VALUES(?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET '
                'source_id=excluded.source_id,title=excluded.title,sha256=excluded.sha256,'
                'payload=excluded.payload,fetched_at=excluded.fetched_at',
                (
                    doc['url'],
                    doc['source_id'],
                    doc['title'],
                    doc['sha256'],
                    json.dumps(payload, ensure_ascii=False),
                    now,
                ),
            )
            db.execute(
                "UPDATE crawl_jobs SET status='pending',due=?,attempts=0,error='' WHERE url=?",
                (now + 86400, job['url']),
            )
            req_used = max(1, int(doc.get('requests_used') or 1))
            extra_reqs = max(0, req_used - 1)
            db.execute(
                'UPDATE crawl_runtime SET used=used+?, requests_total=requests_total+?, '
                'success_total=success_total+1, last_checkpoint=? WHERE id=1',
                (extra_reqs, req_used, now),
            )
            if job['depth'] < max_depth:
                for u in doc.get('links', [])[:15]:
                    # Cap total queued URLs per source to avoid unbounded discovery.
                    count = db.execute(
                        'SELECT count(*) FROM crawl_jobs WHERE source_id=?', (job['source_id'],)
                    ).fetchone()[0]
                    if count >= 150:
                        break
                    db.execute(
                        'INSERT OR IGNORE INTO crawl_jobs(url,source_id,depth,due) VALUES(?,?,?,?)',
                        (u, job['source_id'], job['depth'] + 1, now + 60),
                    )
            return True

    def fail(
        self,
        token: str,
        job: dict[str, Any],
        error: Exception,
        now: int,
        fencing_token: int | None = None,
    ) -> None:
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            lease = db.execute('SELECT lease_token,fencing_token FROM crawl_runtime WHERE id=1').fetchone()
            fence_ok = fencing_token is None or int(lease['fencing_token'] or 0) == int(fencing_token)
            if not fence_ok or lease['lease_token'] != token:
                return
            terminal = isinstance(error, PolicyError)
            status = 'blocked' if terminal else 'retry'
            delay = min(86400, 900 * 2 ** min(job['attempts'], 6))
            if isinstance(error, RetryableHTTPError) and error.retry_after > 0:
                delay = max(delay, min(86400, error.retry_after))
            # Never persist remote response bodies or credentials in logs.
            msg = str(error)[:160] if isinstance(error, CrawlError) else type(error).__name__
            is_robots = 1 if 'robots' in msg.lower() else 0
            is_license = 1 if 'license' in msg.lower() else 0
            db.execute(
                'UPDATE crawl_jobs SET status=?,due=?,error=? WHERE url=?',
                (status, now + delay, msg, job['url']),
            )
            db.execute(
                'UPDATE crawl_runtime SET error_total=error_total+1, robots_blocks=robots_blocks+?, '
                'license_blocks=license_blocks+?, last_error=?, last_checkpoint=? WHERE id=1',
                (is_robots, is_license, msg, now),
            )

    def release(self, token: str, fencing_token: int | None = None) -> None:
        with self.connect() as db:
            if fencing_token is None:
                db.execute(
                    "UPDATE crawl_runtime SET lease_token='',lease_until=0 WHERE id=1 AND lease_token=?",
                    (token,),
                )
            else:
                db.execute(
                    "UPDATE crawl_runtime SET lease_token='',lease_until=0 WHERE id=1 AND lease_token=? AND fencing_token=?",
                    (token, int(fencing_token)),
                )

    def search(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        # SQL parameters; simple local metadata/content search, not a web-wide search engine.
        q = query.strip().lower()[:160]
        if not q:
            return []
        with self.connect() as db:
            rows = db.execute(
                'SELECT payload FROM crawl_pages WHERE instr(lower(title),?)>0 OR instr(lower(payload),?)>0 '
                'ORDER BY fetched_at DESC LIMIT ?',
                (q, q, min(50, max(1, limit))),
            ).fetchall()
        return [json.loads(x[0]) for x in rows]

    def export(self) -> Iterator[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute('SELECT payload FROM crawl_pages ORDER BY url').fetchall()
        for row in rows:
            yield json.loads(row[0])

    def status(self) -> dict[str, Any]:
        with self.connect() as db:
            r = dict(
                db.execute(
                    'SELECT active_until,fencing_token,next_tick,day,used,requests_total,'
                    'success_total,error_total,robots_blocks,license_blocks,last_checkpoint,last_error '
                    'FROM crawl_runtime WHERE id=1'
                ).fetchone()
            )
            r['jobs'] = {
                row[0]: row[1]
                for row in db.execute('SELECT status,count(*) FROM crawl_jobs GROUP BY status').fetchall()
            }
            r['pages'] = db.execute('SELECT count(*) FROM crawl_pages').fetchone()[0]
            return r


def tick(
    store: Store,
    sources: list[Any],
    crawler: Any,
    clock: Any = time.time,
    max_pages: int = 3,
    daily_budget: int = 30,
    resource_ok: Any = lambda: True,
) -> dict[str, Any]:
    if not resource_ok():
        return {'processed': 0, 'reason': 'resource_guard'}
    source_map = {s.id: s for s in sources}
    token = store.acquire(int(clock()), daily_budget)
    if not token:
        return {'processed': 0, 'reason': 'inactive_busy_cooldown_or_budget'}
    fence = store.get_fencing_token()
    processed = 0
    errors = 0
    try:
        for _ in range(min(3, max(0, max_pages))):
            if not resource_ok():
                break
            job = store.claim(token, int(clock()), daily_budget, fencing_token=fence)
            if not job:
                break
            try:
                source = source_map.get(job['source_id'])
                if not source:
                    raise PolicyError('source no longer registered')
                doc = crawler.crawl(job['url'], source)
                if store.finish(token, job, doc, int(clock()), fencing_token=fence):
                    processed += 1
                else:
                    break
            except Exception as e:
                store.fail(token, job, e, int(clock()), fencing_token=fence)
                errors += 1
    finally:
        store.release(token, fencing_token=fence)
    return {'processed': processed, 'errors': errors, 'fencing_token': fence}
