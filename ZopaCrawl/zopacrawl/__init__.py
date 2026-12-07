"""ZopaCrawl — bounded educational HTTPS crawler, semantic engine, SDK, and MCP server."""
from .core import Crawler, CrawlError, PolicyError, Response, RetryableHTTPError, Source, load_sources, permit
from .sdk import ZopaCrawlClient
from .store import Store, tick

__version__ = '0.2.0'
__all__ = [
    '__version__',
    'Crawler',
    'CrawlError',
    'PolicyError',
    'Response',
    'RetryableHTTPError',
    'Source',
    'Store',
    'ZopaCrawlClient',
    'load_sources',
    'permit',
    'tick',
]
