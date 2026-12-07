"""Discovery helpers: Sitemap XML, RSS/Atom feeds, bounded link discovery, and allowlisted public catalog search."""
from __future__ import annotations

import json
import re
import time
import urllib.parse
from typing import Any, Callable
from urllib.parse import urljoin, urlsplit

from .core import (
    MAX_BYTES,
    UA,
    CrawlError,
    PinnedHTTPS,
    PolicyError,
    Response,
    Source,
    neutralize_prompt_injection,
    permit,
    resolve_public,
)

try:
    from defusedxml import ElementTree as SafeET  # type: ignore
except ImportError:  # pragma: no cover
    import xml.etree.ElementTree as SafeET  # type: ignore

_DOCTYPE_RE = re.compile(rb'<!(?:DOCTYPE|ENTITY)\b', re.IGNORECASE)

PUBLIC_CATALOG_ENDPOINTS: dict[str, dict[str, str]] = {
    'wikimedia_simple': {
        'host': 'simple.wikipedia.org',
        'path': '/w/api.php',
        'license_id': 'CC-BY-SA-4.0',
        'license_url': 'https://creativecommons.org/licenses/by-sa/4.0/',
        'attribution': 'Simple English Wikipedia contributors (CC BY-SA 4.0)',
    },
    'wikimedia_en': {
        'host': 'en.wikipedia.org',
        'path': '/w/api.php',
        'license_id': 'CC-BY-SA-4.0',
        'license_url': 'https://creativecommons.org/licenses/by-sa/4.0/',
        'attribution': 'English Wikipedia contributors (CC BY-SA 4.0)',
    },
    'wiktionary_en': {
        'host': 'en.wiktionary.org',
        'path': '/w/api.php',
        'license_id': 'CC-BY-SA-4.0',
        'license_url': 'https://creativecommons.org/licenses/by-sa/4.0/',
        'attribution': 'Wiktionary contributors (CC BY-SA 4.0)',
    },
}


def _parse_xml_safe(raw_xml: bytes | str) -> Any:
    data = raw_xml.encode('utf-8', 'replace') if isinstance(raw_xml, str) else bytes(raw_xml)
    if len(data) > MAX_BYTES:
        raise CrawlError('XML payload exceeds byte cap')
    if _DOCTYPE_RE.search(data):
        raise PolicyError('XML DOCTYPE/ENTITY declarations are forbidden')
    try:
        return SafeET.fromstring(data)
    except Exception as exc:
        raise CrawlError(f'invalid XML: {type(exc).__name__}') from exc


def _local_tag(tag: str) -> str:
    return tag.rsplit('}', 1)[-1].lower() if '}' in tag else tag.lower()


def parse_sitemap_xml(
    xml_data: bytes | str,
    *,
    source: Source | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    """Parse XML urlset or sitemapindex, optionally filtering URLs against an allowlisted Source."""
    root = _parse_xml_safe(xml_data)
    root_name = _local_tag(root.tag)
    urls: list[str] = []
    sitemaps: list[str] = []
    rejected: list[str] = []

    if root_name == 'sitemapindex':
        for child in root:
            if _local_tag(child.tag) != 'sitemap':
                continue
            for sub in child:
                if _local_tag(sub.tag) == 'loc' and sub.text:
                    loc = sub.text.strip()
                    if source is not None:
                        try:
                            sitemaps.append(permit(loc, source))
                        except PolicyError:
                            rejected.append(loc)
                    else:
                        sitemaps.append(loc)
                    if len(sitemaps) >= limit:
                        break
    elif root_name == 'urlset':
        for child in root:
            if _local_tag(child.tag) != 'url':
                continue
            for sub in child:
                if _local_tag(sub.tag) == 'loc' and sub.text:
                    loc = sub.text.strip()
                    if source is not None:
                        try:
                            urls.append(permit(loc, source))
                        except PolicyError:
                            rejected.append(loc)
                    else:
                        urls.append(loc)
                    if len(urls) >= limit:
                        break
    else:
        raise CrawlError(f'unsupported sitemap root tag: {root_name}')

    return {
        'kind': root_name,
        'urls': urls[:limit],
        'sitemaps': sitemaps[:limit],
        'rejected_count': len(rejected),
    }


def parse_feed(
    xml_data: bytes | str,
    *,
    source: Source | None = None,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Parse RSS 2.0 or Atom 1.0 feed into normalized, prompt-injection-neutralized items."""
    root = _parse_xml_safe(xml_data)
    root_name = _local_tag(root.tag)
    items: list[dict[str, Any]] = []

    if root_name == 'rss':
        channel = next((c for c in root if _local_tag(c.tag) == 'channel'), root)
        nodes = [c for c in channel if _local_tag(c.tag) == 'item']
        for node in nodes[:limit]:
            title = ''
            link = ''
            pub = ''
            summary = ''
            for ch in node:
                t = _local_tag(ch.tag)
                txt = (ch.text or '').strip()
                if t == 'title':
                    title = txt
                elif t == 'link':
                    link = txt
                elif t in ('pubdate', 'date', 'published'):
                    pub = txt
                elif t in ('description', 'summary', 'encoded'):
                    summary = txt
            items.append(_normalize_feed_entry(title, link, pub, summary, source))
    elif root_name == 'feed':
        nodes = [c for c in root if _local_tag(c.tag) == 'entry']
        for node in nodes[:limit]:
            title = ''
            link = ''
            pub = ''
            summary = ''
            for ch in node:
                t = _local_tag(ch.tag)
                txt = (ch.text or '').strip()
                if t == 'title':
                    title = txt
                elif t == 'link':
                    href = ch.attrib.get('href', '').strip()
                    rel = ch.attrib.get('rel', 'alternate')
                    if href and (not link or rel == 'alternate'):
                        link = href
                elif t in ('updated', 'published'):
                    pub = txt
                elif t in ('summary', 'content'):
                    summary = txt
            items.append(_normalize_feed_entry(title, link, pub, summary, source))
    else:
        raise CrawlError(f'unsupported feed root tag: {root_name}')

    return [it for it in items if it is not None]


def _normalize_feed_entry(
    title: str,
    link: str,
    published: str,
    summary: str,
    source: Source | None,
) -> dict[str, Any] | None:
    clean_title, _ = neutralize_prompt_injection(title)
    clean_summary, _ = neutralize_prompt_injection(summary[:1000])
    permitted = True
    final_url = link
    if source is not None:
        try:
            final_url = permit(link, source)
        except PolicyError:
            permitted = False
            return None
    return {
        'title': clean_title[:300],
        'url': final_url,
        'published': published[:80],
        'summary': clean_summary,
        'permitted': permitted,
        'untrusted_data': True,
    }


def discover_links(
    base_url: str,
    raw_links: list[str],
    source: Source,
    *,
    max_links: int = 30,
) -> list[str]:
    """Resolve and strictly permit discovered links against the Source allowlist."""
    base = permit(base_url, source)
    accepted: list[str] = []
    seen: set[str] = {base}
    for href in raw_links:
        try:
            resolved = permit(urljoin(base, href), source)
        except (PolicyError, ValueError):
            continue
        if resolved not in seen:
            seen.add(resolved)
            accepted.append(resolved)
        if len(accepted) >= max_links:
            break
    return accepted


def _fetch_catalog_json(host: str, path_with_query: str, timeout: float = 8.0) -> Response:
    addresses = resolve_public(host)
    conn = PinnedHTTPS(host, addresses[0], timeout)
    started = time.monotonic()
    try:
        conn.request(
            'GET',
            path_with_query,
            headers={
                'User-Agent': UA,
                'Accept': 'application/json',
                'Accept-Encoding': 'identity',
                'Connection': 'close',
            },
        )
        r = conn.getresponse()
        headers = {k.lower(): v for k, v in r.getheaders()}
        if r.status != 200:
            return Response(r.status, headers)
        body = bytearray()
        while True:
            if time.monotonic() - started > timeout:
                raise CrawlError('catalog search timeout exceeded')
            chunk = r.read1(min(16384, MAX_BYTES + 1 - len(body)))
            if not chunk:
                break
            body.extend(chunk)
            if len(body) > MAX_BYTES:
                raise CrawlError('catalog response exceeds byte cap')
        return Response(r.status, headers, bytes(body))
    finally:
        conn.close()


def search_public_catalog(
    query: str,
    *,
    catalog: str = 'wikimedia_simple',
    limit: int = 5,
    transport: Callable[[str, str], Response] | None = None,
) -> list[dict[str, Any]]:
    """
    Search an allowlisted legal public OER catalog API (e.g. Wikimedia OpenSearch).
    NEVER bypasses CAPTCHA/paywall and NEVER scrapes SERPs against Terms of Service.
    """
    spec = PUBLIC_CATALOG_ENDPOINTS.get(catalog)
    if not spec:
        raise PolicyError(f'catalog not allowlisted: {catalog}')
    q = re.sub(r'\s+', ' ', str(query or '')).strip()[:120]
    if not q:
        return []
    lim = max(1, min(int(limit), 10))
    params = urllib.parse.urlencode({
        'action': 'opensearch',
        'search': q,
        'limit': lim,
        'namespace': 0,
        'format': 'json',
    })
    path_q = f"{spec['path']}?{params}"
    fetcher = transport or (lambda h, pq: _fetch_catalog_json(h, pq))
    resp = fetcher(spec['host'], path_q)
    if resp.status != 200:
        raise CrawlError(f'catalog search HTTP {resp.status}')
    payload = json.loads(resp.body.decode('utf-8', 'replace'))
    if not isinstance(payload, list) or len(payload) < 4:
        return []

    titles = payload[1] if isinstance(payload[1], list) else []
    descriptions = payload[2] if isinstance(payload[2], list) else []
    urls = payload[3] if isinstance(payload[3], list) else []

    results: list[dict[str, Any]] = []
    for idx, raw_url in enumerate(urls[:lim]):
        u_str = str(raw_url or '').strip()
        p = urlsplit(u_str)
        if p.scheme != 'https' or (p.hostname or '').lower() != spec['host']:
            continue
        raw_title = str(titles[idx] if idx < len(titles) else '')
        raw_desc = str(descriptions[idx] if idx < len(descriptions) else '')
        clean_title, _ = neutralize_prompt_injection(raw_title)
        clean_desc, _ = neutralize_prompt_injection(raw_desc)
        results.append({
            'catalog': catalog,
            'title': clean_title[:200],
            'description': clean_desc[:500],
            'url': u_str,
            'license_id': spec['license_id'],
            'license_url': spec['license_url'],
            'attribution': spec['attribution'],
            'untrusted_data': True,
        })
    return results
