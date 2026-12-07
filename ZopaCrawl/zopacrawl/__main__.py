import argparse
import json

from .core import Crawler, load_sources
from .mcp_server import serve_stdio
from .sdk import ZopaCrawlClient
from .store import Store, tick


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description='ZopaCrawl — bounded educational source crawler')
    p.add_argument('--db', default='zopacrawl.sqlite3')
    p.add_argument('--sources', default='sources.json')
    s = p.add_subparsers(dest='cmd', required=True)
    for cmd in ('seed', 'presence', 'tick', 'status', 'export', 'mcp'):
        s.add_parser(cmd)
    q = s.add_parser('search')
    q.add_argument('query')
    a = p.parse_args(argv)

    if a.cmd == 'mcp':
        serve_stdio(ZopaCrawlClient(db_path=a.db, sources_path=a.sources))
        return

    db = Store(a.db)
    if a.cmd == 'seed':
        db.seed(load_sources(a.sources))
        out = db.status()
    elif a.cmd == 'presence':
        db.presence()
        out = db.status()
    elif a.cmd == 'tick':
        out = tick(db, load_sources(a.sources), Crawler())
    elif a.cmd == 'status':
        out = db.status()
    elif a.cmd == 'search':
        out = db.search(a.query)
    else:
        for item in db.export():
            print(json.dumps(item, ensure_ascii=False))
        return
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
