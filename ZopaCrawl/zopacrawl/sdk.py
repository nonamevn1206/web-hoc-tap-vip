"""High-level Python SDK for ZopaCrawl."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable

from .core import Crawler, PolicyError, Response, Source, fetch_once, load_sources
from .discovery import parse_feed, parse_sitemap_xml, search_public_catalog
from .js_render import render_with_js
from .semantic import BM25Index, KnowledgeGraphStore, score_source_quality
from .store import Store, tick


class ZopaCrawlClient:
    """Ergonomic Python client wrapping ZopaCrawl crawling, discovery, search, and Knowledge Graph."""

    def __init__(
        self,
        *,
        db_path: str | Path = 'zopacrawl.sqlite3',
        sources_path: str | Path | None = None,
        sources: list[Source] | None = None,
        transport: Callable[[str], Response] = fetch_once,
        delay: float = 1.5,
        allow_js: bool = False,
    ) -> None:
        self.store = Store(db_path)
        self.kg = KnowledgeGraphStore(db_path)
        if sources is not None:
            self.sources = list(sources)
        elif sources_path is not None:
            self.sources = load_sources(sources_path)
        else:
            default_sources = Path(__file__).resolve().parents[1] / 'sources.json'
            self.sources = load_sources(default_sources) if default_sources.exists() else []
        self.allow_js = bool(allow_js)
        self.crawler = Crawler(
            transport=transport,
            delay=delay,
            host_limiter=lambda host, d: self.store.acquire_host_slot(host, d),
        )

    def _resolve_source(self, url: str, source_id: str | None = None) -> Source:
        if source_id:
            for s in self.sources:
                if s.id == source_id:
                    return s
            raise PolicyError(f'unknown source_id: {source_id}')
        for s in self.sources:
            try:
                from .core import permit

                permit(url, s)
                return s
            except PolicyError:
                continue
        raise PolicyError('URL does not match any allowlisted source')

    def scrape(self, url: str, *, source_id: str | None = None, use_js: bool = False) -> dict[str, Any]:
        source = self._resolve_source(url, source_id)
        if use_js:
            js_res = render_with_js(url, source, allow_js=self.allow_js)
            if js_res.get('rendered'):
                doc = js_res['extracted']
                doc.update({'url': url, 'source_id': source.id, 'category': source.category})
                doc['quality'] = score_source_quality(doc)
                self.kg.ingest_document(doc)
                return doc
        doc = self.crawler.crawl(url, source)
        doc['quality'] = score_source_quality(doc)
        self.kg.ingest_document(doc)
        return doc

    def crawl(
        self,
        *,
        source_id: str | None = None,
        max_pages: int = 3,
        daily_budget: int = 30,
        now: int | None = None,
        ensure_presence: bool = False,
    ) -> dict[str, Any]:
        selected = [s for s in self.sources if source_id is None or s.id == source_id]
        if not selected:
            raise PolicyError('no matching sources')
        ts = int(time.time()) if now is None else int(now)
        self.store.seed(selected, now=ts)
        if ensure_presence:
            self.store.presence(now=ts)
        res = tick(self.store, selected, self.crawler, clock=lambda: ts, max_pages=max_pages, daily_budget=daily_budget)
        for page in self.store.export():
            self.kg.ingest_document(page, now=ts)
        return res

    def sitemap(self, url: str, *, source_id: str | None = None, limit: int = 100) -> dict[str, Any]:
        source = self._resolve_source(url, source_id)
        robots = self.crawler.robots_for(source)
        if not robots.can_fetch('ZopaCrawl', url):
            raise PolicyError('robots.txt disallows sitemap URL')
        resp = self.crawler.request(url)
        if resp.status != 200:
            raise PolicyError(f'sitemap HTTP {resp.status}')
        return parse_sitemap_xml(resp.body, source=source, limit=limit)

    def rss(self, url: str, *, source_id: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
        source = self._resolve_source(url, source_id)
        robots = self.crawler.robots_for(source)
        if not robots.can_fetch('ZopaCrawl', url):
            raise PolicyError('robots.txt disallows feed URL')
        resp = self.crawler.request(url)
        if resp.status != 200:
            raise PolicyError(f'feed HTTP {resp.status}')
        return parse_feed(resp.body, source=source, limit=limit)

    def search(self, query: str, *, catalog: str = 'wikimedia_simple', limit: int = 5) -> list[dict[str, Any]]:
        return search_public_catalog(query, catalog=catalog, limit=limit)

    def semantic_search(self, query: str, *, limit: int = 10) -> list[dict[str, Any]]:
        docs = list(self.store.export())
        idx = BM25Index()
        idx.index_documents(docs)
        return idx.search(query, limit=limit)

    def graph_neighbors(self, entity_id: str, *, depth: int = 1, limit: int = 25) -> dict[str, Any]:
        return self.kg.neighbors(entity_id, depth=depth, limit=limit)

    def status(self) -> dict[str, Any]:
        st = self.store.status()
        st['kg'] = self.kg.stats()
        st['sources_count'] = len(self.sources)
        return st
