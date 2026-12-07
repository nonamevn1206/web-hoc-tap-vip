"""Stdlib JSON-RPC 2.0 stdio MCP Server for ZopaCrawl."""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from . import __version__
from .core import CrawlError
from .sdk import ZopaCrawlClient

MCP_TOOLS: list[dict[str, Any]] = [
    {
        'name': 'zopacrawl_scrape',
        'description': 'Scrape a single allowlisted HTTPS URL respecting robots.txt and license policy.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'url': {'type': 'string'},
                'source_id': {'type': 'string'},
            },
            'required': ['url'],
        },
    },
    {
        'name': 'zopacrawl_crawl',
        'description': 'Run one bounded crawl tick over seeded allowlisted sources.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'source_id': {'type': 'string'},
                'max_pages': {'type': 'integer', 'default': 3},
                'daily_budget': {'type': 'integer', 'default': 30},
            },
        },
    },
    {
        'name': 'zopacrawl_sitemap',
        'description': 'Fetch and parse an allowlisted XML sitemap or sitemap index.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'url': {'type': 'string'},
                'source_id': {'type': 'string'},
                'limit': {'type': 'integer', 'default': 50},
            },
            'required': ['url'],
        },
    },
    {
        'name': 'zopacrawl_search',
        'description': 'Search an allowlisted legal public OER catalog (e.g. wikimedia_simple).',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'query': {'type': 'string'},
                'catalog': {'type': 'string', 'default': 'wikimedia_simple'},
                'limit': {'type': 'integer', 'default': 5},
            },
            'required': ['query'],
        },
    },
    {
        'name': 'zopacrawl_semantic_search',
        'description': 'Run BM25 semantic search over locally crawled ZopaCrawl pages.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'query': {'type': 'string'},
                'limit': {'type': 'integer', 'default': 10},
            },
            'required': ['query'],
        },
    },
    {
        'name': 'zopacrawl_status',
        'description': 'Inspect ZopaCrawl queue, telemetry, budget, and Knowledge Graph stats.',
        'inputSchema': {
            'type': 'object',
            'properties': {},
        },
    },
]


class MCPServer:
    """Pure-stdlib JSON-RPC 2.0 MCP server."""

    def __init__(self, client: ZopaCrawlClient) -> None:
        self.client = client

    def handle_request(self, req: dict[str, Any]) -> dict[str, Any] | None:
        req_id = req.get('id')
        method = req.get('method', '')
        params = req.get('params') or {}

        if method == 'notifications/initialized':
            return None
        if method == 'ping':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {}}
        if method == 'initialize':
            return {
                'jsonrpc': '2.0',
                'id': req_id,
                'result': {
                    'protocolVersion': '2024-11-05',
                    'capabilities': {'tools': {}},
                    'serverInfo': {'name': 'zopacrawl-mcp', 'version': __version__},
                },
            }
        if method == 'tools/list':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {'tools': MCP_TOOLS}}
        if method == 'tools/call':
            name = str(params.get('name') or '')
            args = params.get('arguments') or {}
            try:
                data = self._dispatch_tool(name, args)
                return {
                    'jsonrpc': '2.0',
                    'id': req_id,
                    'result': {
                        'content': [{'type': 'text', 'text': json.dumps(data, ensure_ascii=False)}],
                        'isError': False,
                    },
                }
            except Exception as exc:
                msg = str(exc) if isinstance(exc, CrawlError) else f'{type(exc).__name__}: {exc}'
                return {
                    'jsonrpc': '2.0',
                    'id': req_id,
                    'result': {
                        'content': [{'type': 'text', 'text': json.dumps({'error': msg}, ensure_ascii=False)}],
                        'isError': True,
                    },
                }

        if req_id is None:
            return None
        return {
            'jsonrpc': '2.0',
            'id': req_id,
            'error': {'code': -32601, 'message': f'Method not found: {method}'},
        }

    def _dispatch_tool(self, name: str, args: dict[str, Any]) -> Any:
        if name == 'zopacrawl_scrape':
            return self.client.scrape(str(args['url']), source_id=args.get('source_id'))
        if name == 'zopacrawl_crawl':
            return self.client.crawl(
                source_id=args.get('source_id'),
                max_pages=int(args.get('max_pages', 3)),
                daily_budget=int(args.get('daily_budget', 30)),
            )
        if name == 'zopacrawl_sitemap':
            return self.client.sitemap(
                str(args['url']),
                source_id=args.get('source_id'),
                limit=int(args.get('limit', 50)),
            )
        if name == 'zopacrawl_search':
            return self.client.search(
                str(args['query']),
                catalog=str(args.get('catalog', 'wikimedia_simple')),
                limit=int(args.get('limit', 5)),
            )
        if name == 'zopacrawl_semantic_search':
            return self.client.semantic_search(
                str(args['query']),
                limit=int(args.get('limit', 10)),
            )
        if name == 'zopacrawl_status':
            return self.client.status()
        raise ValueError(f'Unknown tool: {name}')


def serve_stdio(client: ZopaCrawlClient) -> None:
    srv = MCPServer(client)
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            resp = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error'}}
            sys.stdout.write(json.dumps(resp) + '\n')
            sys.stdout.flush()
            continue
        resp = srv.handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + '\n')
            sys.stdout.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description='ZopaCrawl stdio MCP server')
    parser.add_argument('--db', default='zopacrawl.sqlite3')
    parser.add_argument('--sources', default=None)
    args = parser.parse_args()
    client = ZopaCrawlClient(db_path=args.db, sources_path=args.sources)
    serve_stdio(client)


if __name__ == '__main__':
    main()
