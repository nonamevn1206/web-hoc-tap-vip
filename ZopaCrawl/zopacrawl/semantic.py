"""Semantic dedup, BM25/TF-IDF search, quality scoring, license verification, and SQLite Knowledge Graph."""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

_WORD_RE = re.compile(r"[A-Za-z0-9']+")
_STOPWORDS: frozenset[str] = frozenset({
    'the', 'and', 'for', 'with', 'that', 'this', 'from', 'are', 'was', 'were',
    'have', 'has', 'had', 'not', 'but', 'you', 'your', 'can', 'will', 'into',
})

VERIFIED_OPEN_LICENSES: frozenset[str] = frozenset({
    'cc0-1.0',
    'cc0',
    'public-domain',
    'pd',
    'cc-by-3.0',
    'cc-by-4.0',
    'cc-by-sa-3.0',
    'cc-by-sa-4.0',
    'mit',
    'apache-2.0',
    'odbl-1.0',
})


def normalize_for_hash(text: str) -> str:
    return re.sub(r'\s+', ' ', str(text or '')).strip().lower()


def sha256_normalized(text: str) -> str:
    return hashlib.sha256(normalize_for_hash(text).encode('utf-8')).hexdigest()


def tokenize(text: str) -> list[str]:
    return [
        tok.lower()
        for tok in _WORD_RE.findall(str(text or ''))
        if len(tok) >= 2 and tok.lower() not in _STOPWORDS
    ]


def text_shingles(text: str, k: int = 3) -> set[str]:
    words = normalize_for_hash(text).split()
    if not words:
        return set()
    if len(words) < k:
        return {' '.join(words)}
    return {' '.join(words[i : i + k]) for i in range(len(words) - k + 1)}


def jaccard_similarity(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / float(len(a | b))


def cosine_similarity(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
    if not vec_a or not vec_b:
        return 0.0
    dot = sum(val * vec_b.get(tok, 0.0) for tok, val in vec_a.items())
    norm_a = math.sqrt(sum(v * v for v in vec_a.values()))
    norm_b = math.sqrt(sum(v * v for v in vec_b.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class SemanticDeduplicator:
    """Exact SHA-256 + 3-shingle Jaccard + TF-cosine semantic deduplicator."""

    def __init__(self) -> None:
        self._hashes: dict[str, str] = {}
        self._items: list[tuple[str, set[str], dict[str, float]]] = []

    @staticmethod
    def _tf_vec(text: str) -> dict[str, float]:
        counts = Counter(tokenize(text))
        total = float(sum(counts.values()) or 1)
        return {k: v / total for k, v in counts.items()}

    def check(
        self,
        text: str,
        *,
        jaccard_threshold: float = 0.72,
        cosine_threshold: float = 0.90,
    ) -> dict[str, Any]:
        digest = sha256_normalized(text)
        if digest in self._hashes:
            return {'duplicate': True, 'reason': 'exact_sha256', 'matched_id': self._hashes[digest], 'score': 1.0}
        sh = text_shingles(text)
        vec = self._tf_vec(text)
        for doc_id, prev_sh, prev_vec in self._items:
            jacc = jaccard_similarity(sh, prev_sh)
            if jacc >= jaccard_threshold:
                return {'duplicate': True, 'reason': 'shingle_jaccard', 'matched_id': doc_id, 'score': round(jacc, 4)}
            cos = cosine_similarity(vec, prev_vec)
            if cos >= cosine_threshold and len(sh) >= 5 and len(prev_sh) >= 5:
                return {'duplicate': True, 'reason': 'tfidf_cosine', 'matched_id': doc_id, 'score': round(cos, 4)}
        return {'duplicate': False, 'reason': 'unique', 'matched_id': '', 'score': 0.0}

    def add(self, doc_id: str, text: str) -> None:
        digest = sha256_normalized(text)
        self._hashes[digest] = doc_id
        self._items.append((doc_id, text_shingles(text), self._tf_vec(text)))


class BM25Index:
    """Pure-Python BM25 + TF-IDF lexical/semantic search index."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self._docs: list[dict[str, Any]] = []
        self._doc_tfs: list[Counter[str]] = []
        self._doc_lens: list[int] = []
        self._df: Counter[str] = Counter()
        self._avg_len: float = 0.0

    def index_documents(self, docs: list[dict[str, Any]]) -> int:
        self._docs = []
        self._doc_tfs = []
        self._doc_lens = []
        self._df = Counter()
        for doc in docs:
            blob = f"{doc.get('title', '')} {doc.get('category', '')} {doc.get('text', '')}"
            toks = tokenize(blob)
            tf = Counter(toks)
            self._docs.append(doc)
            self._doc_tfs.append(tf)
            self._doc_lens.append(len(toks))
            for tok in tf:
                self._df[tok] += 1
        n = len(self._docs)
        self._avg_len = (sum(self._doc_lens) / float(n)) if n else 1.0
        return n

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        q_toks = tokenize(query)
        if not q_toks or not self._docs:
            return []
        n_docs = len(self._docs)
        scored: list[tuple[float, dict[str, Any]]] = []
        for idx, doc in enumerate(self._docs):
            tf_map = self._doc_tfs[idx]
            dl = self._doc_lens[idx] or 1
            score = 0.0
            for qt in q_toks:
                f = tf_map.get(qt, 0)
                if f <= 0:
                    continue
                df = self._df.get(qt, 0)
                idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
                denom = f + self.k1 * (1.0 - self.b + self.b * (dl / (self._avg_len or 1.0)))
                score += idf * ((f * (self.k1 + 1.0)) / denom)
            if score > 0.0:
                item = dict(doc)
                item['bm25_score'] = round(score, 4)
                scored.append((score, item))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [it for _, it in scored[: max(1, min(50, limit))]]


def score_source_quality(doc: dict[str, Any]) -> dict[str, Any]:
    """Compute a deterministic 0-100 source quality score."""
    title = str(doc.get('title') or '').strip()
    text = str(doc.get('text') or '').strip()
    lic = verify_license(doc)

    score = 0
    if len(title) >= 5:
        score += 15
    if len(text) >= 1200:
        score += 35
    elif len(text) >= 300:
        score += 25
    elif len(text) >= 80:
        score += 12
    elif doc.get('mode') == 'metadata_only':
        score += 10

    if lic['verified_open_license']:
        score += 25
    elif doc.get('license_id') or doc.get('mode') == 'metadata_only':
        score += 10

    headings = doc.get('headings') or []
    if headings:
        score += 10
    if not doc.get('prompt_injection_flagged'):
        score += 10
    if doc.get('sha256'):
        score += 5

    clamped = max(0, min(100, score))
    return {
        'score': clamped,
        'tier': 'high' if clamped >= 75 else ('medium' if clamped >= 45 else 'low'),
        'license_verified': lic['verified_open_license'],
    }


def verify_license(record: dict[str, Any]) -> dict[str, Any]:
    """
    Strict license verification.
    Default mode is ALWAYS `metadata_only`. NEVER auto-promotes free sites to `reuse_allowed`.
    """
    mode = str(record.get('mode') or 'metadata_only').strip().lower()
    license_id = str(record.get('license_id') or '').strip()
    license_url = str(record.get('license_url') or '').strip()
    attribution = str(record.get('attribution') or '').strip()
    retrieved_at = int(record.get('retrieved_at') or record.get('fetched_at') or 0)
    version = str(record.get('version') or '1.0').strip()
    reuse_reviewed = bool(record.get('reuse_reviewed', False))

    norm_lic = license_id.lower().replace(' ', '-')
    open_ok = norm_lic in VERIFIED_OPEN_LICENSES and license_url.startswith('https://')
    effective_mode = (
        'reuse_allowed'
        if (mode == 'reuse_allowed' and reuse_reviewed and open_ok and bool(attribution))
        else 'metadata_only'
    )
    return {
        'effective_mode': effective_mode,
        'retain_text': effective_mode == 'reuse_allowed',
        'verified_open_license': open_ok,
        'license_id': license_id,
        'license_url': license_url,
        'attribution': attribution,
        'retrieved_at': retrieved_at,
        'version': version,
        'reason': 'ok' if effective_mode == 'reuse_allowed' else 'metadata_only_default_or_unreviewed',
    }


KG_SCHEMA = '''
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
'''


class KnowledgeGraphStore:
    """SQLite-backed lightweight educational Knowledge Graph."""

    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        with self.connect() as db:
            db.executescript(KG_SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=3)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def upsert_entity(
        self,
        entity_id: str,
        name: str,
        entity_type: str,
        *,
        source_url: str = '',
        license_id: str = '',
        metadata: dict[str, Any] | None = None,
        now: int | None = None,
    ) -> None:
        ts = int(time.time()) if now is None else int(now)
        with self.connect() as db:
            db.execute(
                'INSERT INTO kg_entities(entity_id, name, entity_type, source_url, license_id, metadata_json, updated_at) '
                'VALUES(?,?,?,?,?,?,?) ON CONFLICT(entity_id) DO UPDATE SET '
                'name=excluded.name, entity_type=excluded.entity_type, source_url=excluded.source_url, '
                'license_id=excluded.license_id, metadata_json=excluded.metadata_json, updated_at=excluded.updated_at',
                (entity_id, name[:200], entity_type[:64], source_url, license_id, json.dumps(metadata or {}), ts),
            )

    def upsert_edge(
        self,
        src_id: str,
        rel: str,
        dst_id: str,
        *,
        weight: float = 1.0,
        source_url: str = '',
        now: int | None = None,
    ) -> None:
        ts = int(time.time()) if now is None else int(now)
        edge_id = hashlib.sha256(f'{src_id}|{rel}|{dst_id}'.encode('utf-8')).hexdigest()[:24]
        with self.connect() as db:
            db.execute(
                'INSERT INTO kg_edges(edge_id, src_id, rel, dst_id, weight, source_url, updated_at) '
                'VALUES(?,?,?,?,?,?,?) ON CONFLICT(edge_id) DO UPDATE SET '
                'weight=excluded.weight, source_url=excluded.source_url, updated_at=excluded.updated_at',
                (edge_id, src_id, rel[:64], dst_id, float(weight), source_url, ts),
            )

    def ingest_document(self, doc: dict[str, Any], *, now: int | None = None) -> dict[str, Any]:
        ts = int(time.time()) if now is None else int(now)
        url = str(doc.get('url') or '')
        if not url:
            return {'entities': 0, 'edges': 0}
        doc_id = 'doc:' + hashlib.sha256(url.encode('utf-8')).hexdigest()[:16]
        cat = str(doc.get('category') or 'GENERAL').upper()
        cat_id = f'category:{cat}'
        src_id = f"source:{doc.get('source_id', 'unknown')}"
        lic_id = str(doc.get('license_id') or '')

        self.upsert_entity(doc_id, str(doc.get('title') or url), 'document', source_url=url, license_id=lic_id, now=ts)
        self.upsert_entity(cat_id, cat, 'category', now=ts)
        self.upsert_entity(src_id, str(doc.get('source_id', 'unknown')), 'source', license_id=lic_id, now=ts)
        self.upsert_edge(doc_id, 'IN_CATEGORY', cat_id, source_url=url, now=ts)
        self.upsert_edge(doc_id, 'FROM_SOURCE', src_id, source_url=url, now=ts)
        entities_added = 3
        edges_added = 2

        text = f"{doc.get('title', '')} {doc.get('text', '')}"
        for cefr in ('A1', 'A2', 'B1', 'B2', 'C1', 'C2'):
            if re.search(rf'\b{cefr}\b', text):
                cefr_id = f'cefr:{cefr}'
                self.upsert_entity(cefr_id, cefr, 'cefr_level', now=ts)
                self.upsert_edge(doc_id, 'TARGETS_CEFR', cefr_id, source_url=url, now=ts)
                entities_added += 1
                edges_added += 1

        return {'doc_id': doc_id, 'entities': entities_added, 'edges': edges_added}

    def neighbors(self, entity_id: str, *, depth: int = 1, limit: int = 25) -> dict[str, Any]:
        lim = max(1, min(100, int(limit)))
        visited: set[str] = {entity_id}
        frontier: list[str] = [entity_id]
        edges_out: list[dict[str, Any]] = []
        with self.connect() as db:
            for _ in range(max(1, min(3, int(depth)))):
                if not frontier:
                    break
                next_frontier: list[str] = []
                for eid in frontier:
                    rows = db.execute(
                        'SELECT src_id, rel, dst_id, weight, source_url FROM kg_edges '
                        'WHERE src_id=? OR dst_id=? LIMIT ?',
                        (eid, eid, lim),
                    ).fetchall()
                    for r in rows:
                        edges_out.append(dict(r))
                        other = r['dst_id'] if r['src_id'] == eid else r['src_id']
                        if other not in visited:
                            visited.add(other)
                            next_frontier.append(other)
                frontier = next_frontier[:lim]
            placeholders = ','.join('?' for _ in visited)
            ent_rows = db.execute(
                f'SELECT entity_id, name, entity_type, source_url, license_id FROM kg_entities WHERE entity_id IN ({placeholders})',
                tuple(visited),
            ).fetchall()
        return {
            'root': entity_id,
            'entities': [dict(r) for r in ent_rows],
            'edges': edges_out[:lim],
        }

    def stats(self) -> dict[str, int]:
        with self.connect() as db:
            ent = db.execute('SELECT count(*) FROM kg_entities').fetchone()[0]
            edges = db.execute('SELECT count(*) FROM kg_edges').fetchone()[0]
            return {'entities': int(ent), 'edges': int(edges)}
