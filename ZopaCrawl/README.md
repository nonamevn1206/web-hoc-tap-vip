# ZopaCrawl

Small, bounded, SSRF-safe educational HTTPS crawler, semantic engine, Python SDK, and stdio MCP server built for Zopalish V24.3.

## Features

- **Strict Egress & SSRF Protection (`zopacrawl.core`)**: HTTPS-only, rejects userinfo/custom ports/query strings/path traversal, resolves DNS once and pins the validated public IP (`PinnedHTTPS`), verifies TLS SNI/certificates, respects `robots.txt` & `Crawl-delay`, enforces `1 MiB` response body caps, full request budget counting (including `robots.txt` and redirects), `Retry-After` / `429` / `503` backoff, distributed per-host rate limiting (`>= 1.5s`), and prompt-injection neutralization.
- **Durable Queue & Fencing (`zopacrawl.store`)**: SQLite queue with clean connection closing on Windows & Linux, monotonic `fencing_token` lease protection, crash recovery, deduplication, and telemetry counters.
- **Discovery (`zopacrawl.discovery`)**: Safe XML sitemap & sitemap-index parser (rejects `<!DOCTYPE`/`<!ENTITY`), RSS 2.0 & Atom 1.0 feed parser, bounded link discovery, and allowlisted public OER catalog OpenSearch (`wikimedia_simple`, `wikimedia_en`, `wiktionary_en`).
- **Content Extractors (`zopacrawl.extractors`)**: HTML to Markdown & structured JSON (metadata, OpenGraph, headings, tables, image/audio/video media), PDF (`pypdf`), DOCX (`python-docx`), and optional OCR hook with magic-byte/MIME validation and artifact quarantine.
- **Optional JS Rendering (`zopacrawl.js_render`)**: Strictly gated by `allow_js=True` policy and resource guard, with clean fallback when Playwright or RAM is unavailable.
- **Semantic & Knowledge Graph (`zopacrawl.semantic`)**: Exact SHA-256 + 3-shingle Jaccard + TF-IDF cosine dedup, pure-Python BM25 search, 0–100 source quality scoring, strict license verification (defaults to `metadata_only`, never auto-promotes free sites), and SQLite Knowledge Graph (`kg_entities`, `kg_edges`).
- **Python SDK & Stdio MCP Server (`zopacrawl.sdk`, `zopacrawl.mcp_server`)**: `ZopaCrawlClient` and pure-stdlib JSON-RPC 2.0 MCP server (`initialize`, `tools/list`, `tools/call`).

## Running Tests

```bash
python -m unittest discover -s tests -v
```
