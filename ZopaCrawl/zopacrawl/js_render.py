"""Optional JS rendering gated strictly by allow_js=True policy and resource guard."""
from __future__ import annotations

import importlib
from typing import Any, Callable
from urllib.parse import urlsplit

from .core import PolicyError, Source, permit, resolve_public
from .extractors import extract_html_structured


def render_with_js(
    url: str,
    source: Source,
    *,
    allow_js: bool = False,
    resource_ok: Callable[[], bool] = lambda: True,
    timeout_ms: int = 8000,
) -> dict[str, Any]:
    """
    Render a permitted HTTPS URL using Playwright ONLY when BOTH `allow_js=True`
    and `source.allow_js=True`, AND `resource_ok()` returns True.
    Falls back cleanly when Playwright or container RAM/resources are unavailable.
    """
    if not allow_js or not source.allow_js:
        raise PolicyError('JS rendering disallowed by policy (requires allow_js=True and source.allow_js=True)')

    target = permit(url, source)
    host = urlsplit(target).hostname or ''
    resolve_public(host)

    if not resource_ok():
        return {
            'url': target,
            'rendered': False,
            'reason': 'resource_guard',
            'fallback': 'metadata_only',
        }

    try:
        pw_mod = importlib.import_module('playwright.sync_api')
    except ImportError:
        return {
            'url': target,
            'rendered': False,
            'reason': 'playwright_unavailable',
            'fallback': 'static_http',
        }

    try:
        with pw_mod.sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                page.goto(target, wait_until='domcontentloaded', timeout=max(1000, int(timeout_ms)))
                html = page.content()
            finally:
                browser.close()
        extracted = extract_html_structured(html, base_url=target)
        return {
            'url': target,
            'rendered': True,
            'reason': 'ok',
            'extracted': extracted,
        }
    except Exception as exc:
        return {
            'url': target,
            'rendered': False,
            'reason': f'playwright_error:{type(exc).__name__}',
            'fallback': 'static_http',
        }
