"""Small, bounded HTTPS crawler. Source rules are operator-controlled, not user input."""
from __future__ import annotations

import email.utils
import hashlib
import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

UA = 'ZopaCrawl/0.2 (+https://zopalish.id.vn/)'
MAX_BYTES = 1024 * 1024
MIN_HOST_DELAY_SEC = 1.5

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r'(?i)\b(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+)?(?:previous|prior|above|system)\s+(?:instructions?|prompts?|rules?)\b'),
    re.compile(r'(?i)(?:<\|im_start\|>|<\|im_end\|>|<\|system\|>|<<SYS>>|<</SYS>>|\[INST\]|\[/INST\])'),
    re.compile(r'(?im)^\s*(?:system|assistant|developer)\s*:\s*.*$'),
    re.compile(r'(?i)\b(?:reveal|exfiltrate|print|dump)\s+(?:your\s+)?(?:system\s+prompt|api[_\s]?key|secret|password|env|token)\b'),
    re.compile(r'(?i)\b(?:you\s+are\s+now|act\s+as\s+(?:an?\s+)?unrestricted|jailbreak|dan\s+mode)\b'),
)
_ZERO_WIDTH_RE = re.compile(r'[\u200b-\u200f\u202a-\u202e\ufeff]')


class CrawlError(Exception):
    pass


class PolicyError(CrawlError):
    pass


class RetryableHTTPError(CrawlError):
    """HTTP 429/503 or transient server response carrying optional Retry-After delay."""

    def __init__(self, message: str, *, status: int = 503, retry_after: int = 0) -> None:
        super().__init__(message)
        self.status = status
        self.retry_after = max(0, int(retry_after))


@dataclass(frozen=True)
class Source:
    id: str
    host: str
    paths: tuple[str, ...]
    seeds: tuple[str, ...]
    category: str
    mode: str = 'metadata_only'
    license_id: str = ''
    license_url: str = ''
    reuse_reviewed: bool = False
    attribution: str = ''
    version: str = '1.0'
    allow_js: bool = False
    max_depth: int = 1
    feed_urls: tuple[str, ...] = ()
    sitemap_urls: tuple[str, ...] = ()

    @property
    def retain(self) -> bool:
        return (
            self.mode == 'reuse_allowed'
            and self.reuse_reviewed
            and bool(self.license_id and self.license_url)
        )


def neutralize_prompt_injection(raw_text: str) -> tuple[str, list[str]]:
    """Strip zero-width chars and neutralize prompt-injection patterns; treat external web text as untrusted data."""
    text = _ZERO_WIDTH_RE.sub('', str(raw_text or ''))
    hits: list[str] = []
    for pat in _INJECTION_PATTERNS:
        if pat.search(text):
            hits.append(pat.pattern[:48])
            text = pat.sub('[UNTRUSTED_TEXT_REDACTED]', text)
    return text, hits


def parse_retry_after(raw: str | None, now: float | None = None) -> int:
    """Parse HTTP Retry-After header (seconds or HTTP-date) clamped to [0, 86400]."""
    if not raw:
        return 0
    val = str(raw).strip()
    if val.isdigit():
        return min(86400, max(0, int(val)))
    try:
        dt = email.utils.parsedate_to_datetime(val)
        if dt is not None:
            ref = time.time() if now is None else now
            return min(86400, max(0, int(dt.timestamp() - ref)))
    except Exception:
        pass
    return 0


def normalize(url: str) -> str:
    if len(url) > 2048 or re.search(r'[\x00-\x20\x7f\\]', url):
        raise PolicyError('invalid URL')
    try:
        p = urlsplit(url)
        host = (p.hostname or '').lower()
        if p.scheme != 'https' or p.username or p.password or p.port not in (None, 443):
            raise PolicyError('HTTPS only; no userinfo or custom ports')
    except ValueError as e:
        raise PolicyError('invalid URL') from e
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?', host) or '.' not in host:
        raise PolicyError('invalid hostname')
    path = p.path or '/'
    decoded = unquote(path)
    if (
        decoded != path
        or any(x in ('.', '..') for x in path.split('/'))
        or '\\' in decoded
        or '//' in decoded
        or p.query
    ):
        raise PolicyError('query URLs, encoded paths and ambiguous paths disabled')
    return urlunsplit(('https', host, path, '', ''))


def load_sources(file: str | Path) -> list[Source]:
    raw = json.loads(Path(file).read_text(encoding='utf-8'))
    sources: list[Source] = []
    ids: set[str] = set()
    for r in raw:
        data = dict(r)
        data['paths'] = tuple(data['paths'])
        data['seeds'] = tuple(data['seeds'])
        if 'feed_urls' in data:
            data['feed_urls'] = tuple(data['feed_urls'])
        if 'sitemap_urls' in data:
            data['sitemap_urls'] = tuple(data['sitemap_urls'])
        s = Source(**data)
        if s.id in ids or not s.paths or s.mode not in {'metadata_only', 'reuse_allowed'}:
            raise PolicyError('invalid or duplicate source')
        ids.add(s.id)
        for u in s.seeds:
            permit(u, s)
        for u in s.feed_urls:
            permit(u, s)
        for u in s.sitemap_urls:
            permit(u, s)
        if s.mode == 'reuse_allowed' and not s.retain:
            raise PolicyError('reuse requires an explicit reviewed license record')
        sources.append(s)
    return sources


def permit(url: str, source: Source) -> str:
    u = normalize(url)
    p = urlsplit(u)
    if p.hostname != source.host.lower():
        raise PolicyError('host not allowlisted')
    if not any(p.path == x or p.path.startswith(x.rstrip('/') + '/') for x in source.paths):
        raise PolicyError('path not allowlisted')
    return u


def resolve_public(host: str) -> list[str]:
    addresses = list(dict.fromkeys(a[4][0] for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)))
    if not addresses:
        raise PolicyError('no DNS records')
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if (
            not ip.is_global
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_loopback
            or ip.is_link_local
            or getattr(ip, 'ipv4_mapped', None)
        ):
            raise PolicyError('non-public DNS target')
    return addresses


class PinnedHTTPS(http.client.HTTPSConnection):
    """Connect to validated IP; TLS certificate and SNI still verify original host."""

    def __init__(self, host: str, address: str, timeout: float) -> None:
        super().__init__(host, port=443, timeout=timeout, context=ssl.create_default_context())
        self.address = address

    def connect(self) -> None:
        sock = socket.create_connection((self.address, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except Exception:
            sock.close()
            raise


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: bytes = b''


def fetch_once(url: str, timeout: float = 8, max_bytes: int = MAX_BYTES) -> Response:
    u = normalize(url)
    p = urlsplit(u)
    # No proxy, cookies, authorization, browser session, or local network access.
    addresses = resolve_public(p.hostname or '')
    conn = PinnedHTTPS(p.hostname or '', addresses[0], timeout)
    started = time.monotonic()
    try:
        conn.request(
            'GET',
            p.path,
            headers={
                'User-Agent': UA,
                'Accept': 'text/html,text/plain,application/xhtml+xml,application/xml,application/rss+xml,application/atom+xml,application/json',
                'Accept-Encoding': 'identity',
                'Connection': 'close',
            },
        )
        r = conn.getresponse()
        headers = {k.lower(): v for k, v in r.getheaders()}
        if r.status != 200:
            return Response(r.status, headers)
        if headers.get('content-encoding', 'identity').lower() != 'identity':
            raise CrawlError('unsupported content encoding')
        size = headers.get('content-length')
        if size and int(size) > max_bytes:
            raise CrawlError('response exceeds byte cap')
        body = bytearray()
        while True:
            if time.monotonic() - started > timeout:
                raise CrawlError('response deadline exceeded')
            chunk = r.read1(min(16384, max_bytes + 1 - len(body)))
            if not chunk:
                break
            body.extend(chunk)
            if len(body) > max_bytes:
                raise CrawlError('response exceeds byte cap')
        return Response(r.status, headers, bytes(body))
    finally:
        conn.close()


class Extractor(HTMLParser):
    skip_tags = {'script', 'style', 'noscript', 'template', 'svg', 'nav', 'footer', 'header', 'aside', 'iframe'}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip: list[str] = []
        self.in_title = False
        self.title: list[str] = []
        self.parts: list[str] = []
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.skip_tags:
            self.skip.append(tag)
        if self.skip:
            return
        if tag == 'title':
            self.in_title = True
        if tag == 'a' and len(self.links) < 150:
            href = dict(attrs).get('href')
            if href:
                self.links.append(href)
        if tag in {'p', 'h1', 'h2', 'h3', 'li', 'br', 'section', 'article', 'div', 'tr'}:
            self.parts.append('\n')

    def handle_endtag(self, tag: str) -> None:
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
            return
        if tag == 'title':
            self.in_title = False
        if tag in {'p', 'li', 'div', 'section', 'article', 'tr', 'h1', 'h2', 'h3'}:
            self.parts.append('\n')

    def handle_data(self, data: str) -> None:
        if self.skip:
            return
        if self.in_title:
            self.title.append(data)
        else:
            self.parts.append(data)

    def result(self) -> tuple[str, str, list[str]]:
        title = re.sub(r'\s+', ' ', ' '.join(self.title)).strip()[:300]
        text = '\n'.join(
            re.sub(r'\s+', ' ', line).strip()
            for line in ''.join(self.parts).splitlines()
            if line.strip()
        )
        return title, text, self.links


class Crawler:
    def __init__(
        self,
        transport: Callable[[str], Response] = fetch_once,
        delay: float = MIN_HOST_DELAY_SEC,
        *,
        max_requests_per_crawl: int = 8,
        max_retries: int = 1,
        host_limiter: Callable[[str, float], float] | None = None,
    ) -> None:
        self.transport = transport
        self.delay = max(float(delay), 0.0)
        self.max_requests_per_crawl = max(1, int(max_requests_per_crawl))
        self.max_retries = max(0, int(max_retries))
        self.host_limiter = host_limiter
        self.last: dict[str, float] = {}
        self.robots: dict[str, tuple[float, RobotFileParser]] = {}
        self.last_crawl_requests: int = 0
        self.metrics: dict[str, Any] = {
            'requests_total': 0,
            'robots_fetches': 0,
            'redirects_followed': 0,
            'retries_429_503': 0,
            'http_statuses': {},
        }

    def _record_status(self, status: int) -> None:
        key = str(status)
        self.metrics['http_statuses'][key] = self.metrics['http_statuses'].get(key, 0) + 1

    def request(self, u: str, delay: float | None = None, *, budget_remaining: list[int] | None = None) -> Response:
        if budget_remaining is not None:
            if budget_remaining[0] <= 0:
                raise CrawlError('per-crawl request budget exhausted')
            budget_remaining[0] -= 1
        host = urlsplit(u).hostname or ''
        effective_delay = self.delay if delay is None else max(self.delay, float(delay))
        if self.host_limiter is not None:
            # Distributed host limiter guarantees >= max(delay, site Crawl-delay) across workers
            extra_wait = float(self.host_limiter(host, max(MIN_HOST_DELAY_SEC, effective_delay)))
            if extra_wait > 0 and self.delay > 0:
                time.sleep(min(extra_wait, 15.0))
        else:
            wait = effective_delay - (time.monotonic() - self.last.get(host, -1e9))
            if wait > 0:
                time.sleep(wait)
        self.metrics['requests_total'] += 1
        self.last_crawl_requests += 1
        try:
            resp = self.transport(u)
            self._record_status(resp.status)
            return resp
        finally:
            self.last[host] = time.monotonic()

    def robots_for(self, source: Source, *, budget_remaining: list[int] | None = None) -> RobotFileParser:
        host = source.host.lower()
        cached = self.robots.get(host)
        if cached and time.monotonic() - cached[0] < 900:
            return cached[1]
        url = 'https://' + host + '/robots.txt'
        self.metrics['robots_fetches'] += 1
        r = self.request(url, budget_remaining=budget_remaining)
        if r.status not in (200, 404, 410):
            raise CrawlError(f'robots policy unavailable: {r.status}')
        parser = RobotFileParser(url)
        parser.parse(
            r.body.decode('utf-8', 'replace').splitlines()
            if r.status == 200
            else ['User-agent: *', 'Disallow:']
        )
        self.robots[host] = (time.monotonic(), parser)
        return parser

    def crawl(self, url: str, source: Source) -> dict[str, Any]:
        self.last_crawl_requests = 0
        budget_remaining = [self.max_requests_per_crawl]
        u = permit(url, source)
        robots = self.robots_for(source, budget_remaining=budget_remaining)
        rate = robots.request_rate('ZopaCrawl')
        delay = robots.crawl_delay('ZopaCrawl') or 0
        if rate and rate.requests:
            delay = max(delay, rate.seconds / rate.requests)
        # Don't tie up a worker waiting for unusually long crawl-delay.
        if delay > 15:
            raise CrawlError('source crawl-delay exceeds worker budget')

        redirects = 0
        retries = 0
        while True:
            if not robots.can_fetch('ZopaCrawl', u):
                raise PolicyError('robots.txt disallows URL')
            r = self.request(u, delay, budget_remaining=budget_remaining)
            if r.status in (301, 302, 303, 307, 308):
                redirects += 1
                self.metrics['redirects_followed'] += 1
                if redirects >= 4:
                    raise CrawlError('too many redirects')
                u = permit(urljoin(u, r.headers.get('location', '')), source)
                continue
            if r.status in (429, 503):
                retry_after = parse_retry_after(r.headers.get('retry-after'))
                if retries < self.max_retries and retry_after <= 2 and budget_remaining[0] > 0:
                    retries += 1
                    self.metrics['retries_429_503'] += 1
                    backoff = max(retry_after, min(2, int(delay or 1)))
                    if self.delay > 0 and backoff > 0:
                        time.sleep(backoff)
                    continue
                raise RetryableHTTPError(
                    f'HTTP {r.status}',
                    status=r.status,
                    retry_after=retry_after,
                )
            break

        if r.status != 200:
            raise CrawlError(f'HTTP {r.status}')
        mime = r.headers.get('content-type', '').lower()
        if not any(mime.startswith(m) for m in ('text/html', 'application/xhtml+xml', 'text/plain')):
            raise CrawlError('unsupported document type')
        if len(r.body) > MAX_BYTES:
            raise CrawlError('response exceeds byte cap')
        raw = r.body.decode('utf-8', 'replace')
        if mime.startswith('text/plain'):
            title, text, links = '', raw, []
        else:
            p = Extractor()
            p.feed(raw)
            title, text, links = p.result()

        # Neutralize prompt injection & treat extracted text strictly as untrusted data
        safe_title, title_inj = neutralize_prompt_injection(title)
        safe_text, text_inj = neutralize_prompt_injection(text)
        injection_flags = title_inj + text_inj

        digest = hashlib.sha256(safe_text.encode()).hexdigest()
        accepted: set[str] = set()
        for href in links:
            try:
                v = permit(urljoin(u, href), source)
            except (PolicyError, ValueError):
                continue
            if v != u:
                accepted.add(v)
        return {
            'url': u,
            'source_id': source.id,
            'category': source.category,
            'title': safe_title,
            'sha256': digest,
            'mode': source.mode,
            'license_id': source.license_id,
            'license_url': source.license_url,
            'attribution': source.attribution,
            'version': source.version,
            'text': safe_text[:100_000] if source.retain else '',
            'links': sorted(accepted)[:30],
            'fetched_at': int(time.time()),
            'requests_used': self.last_crawl_requests,
            'prompt_injection_flagged': bool(injection_flags),
            'untrusted_data': True,
        }
