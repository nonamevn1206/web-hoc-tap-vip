import sys, tempfile, unittest, json, socket
from pathlib import Path
from unittest.mock import patch

_ROOT = str(Path(__file__).resolve().parents[1])
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from zopacrawl.core import Source,Crawler,Response,PolicyError,CrawlError,permit,resolve_public,normalize,load_sources
from zopacrawl.store import Store,tick

BASE='https://example.org/learn'
S=Source('s','example.org',('/learn',),(BASE,),'IELTS')
OPEN=Source('s','example.org',('/learn',),(BASE,),'IELTS','reuse_allowed','CC0-1.0','https://creativecommons.org/publicdomain/zero/1.0/',True)
class Fake:
    def __init__(self, robots='User-agent: *\nDisallow:', pages=None):
        self.calls=[];self.robots=robots;self.pages=pages or {}
    def __call__(self,url):
        self.calls.append(url)
        if url.endswith('/robots.txt'):return Response(200,{'content-type':'text/plain'},self.robots.encode())
        return self.pages.get(url,Response(200,{'content-type':'text/html'},b'<title>Grammar guide</title><script>bad()</script><p>Grammar practice.</p><a href="/learn/next">Next</a><a href="https://bad.example/learn">No</a>'))
class CrawlerTests(unittest.TestCase):
    def test_metadata_only(self):
        f=Fake();d=Crawler(f,0).crawl(BASE,S)
        self.assertEqual(d['title'],'Grammar guide');self.assertEqual(d['text'],'');self.assertEqual(d['links'],[BASE+'/next']);self.assertEqual(len(d['sha256']),64)
    def test_reviewed_license(self):
        d=Crawler(Fake(),0).crawl(BASE,OPEN);self.assertIn('Grammar practice',d['text']);self.assertNotIn('bad()',d['text'])
    def test_unreviewed_not_retained(self):
        s=Source('s','example.org',('/learn',),(BASE,),'IELTS','reuse_allowed','CC0','https://example.org/license',False)
        self.assertEqual(Crawler(Fake(),0).crawl(BASE,s)['text'],'')
    def test_robot_denies(self):
        f=Fake('User-agent: *\nDisallow: /learn')
        with self.assertRaises(PolicyError):Crawler(f,0).crawl(BASE,S)
        self.assertEqual(len(f.calls),1)
    def test_url_restrictions(self):
        for u in ('http://example.org/learn','https://example.org.evil.test/learn','https://example.org/learning','https://example.org/learn/../admin','https://example.org/learn/%2e%2e','https://example.org/learn?q=1','https://foo@example.org/learn','https://example.org:8000/learn'):
            with self.subTest(u=u),self.assertRaises(PolicyError):permit(u,S)
    def test_redirect_offsite(self):
        f=Fake(pages={BASE:Response(302,{'location':'https://evil.example/learn'})})
        with self.assertRaises(PolicyError):Crawler(f,0).crawl(BASE,S)
        self.assertEqual(len(f.calls),2)
    def test_bad_mime(self):
        with self.assertRaises(CrawlError):Crawler(Fake(pages={BASE:Response(200,{'content-type':'application/pdf'},b'PDF')}),0).crawl(BASE,S)
    def test_dns_private_block(self):
        with patch('socket.getaddrinfo',return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1',443))]):
            with self.assertRaises(PolicyError):resolve_public('example.org')
    def test_dns_mixed_block(self):
        with patch('socket.getaddrinfo',return_value=[(2,1,6,'',('8.8.8.8',443)),(2,1,6,'',('169.254.169.254',443))]):
            with self.assertRaises(PolicyError):resolve_public('example.org')
    def test_dns_public(self):
        with patch('socket.getaddrinfo',return_value=[(2,1,6,'',('8.8.8.8',443))]):self.assertEqual(resolve_public('example.org'),['8.8.8.8'])
    def test_size_limit(self):
        f=Fake(pages={BASE:Response(200,{'content-type':'text/html'},b'x'*(1024*1024+1))})
        with self.assertRaises(CrawlError):Crawler(f,0).crawl(BASE,S)
    def test_source_registry(self):
        sources=load_sources(Path(__file__).parents[1]/'sources.json')
        self.assertGreaterEqual(len(sources),11)
        by_id={s.id:s for s in sources}
        for official in ('ielts-official','bc-ielts','cambridge-ielts','ets-toeic','bc-aptis','cambridge-qualifications','oer-discovery'):
            self.assertIn(official,by_id)
            self.assertEqual(by_id[official].mode,'metadata_only')
            self.assertFalse(by_id[official].retain)
        self.assertTrue(by_id['simple-wiki-oer'].retain)
        self.assertEqual(by_id['simple-wiki-oer'].license_id,'CC-BY-SA-4.0')
class WorkerTests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory(); self.db=Store(Path(self.tmp.name)/'db.sqlite3');self.db.seed([OPEN],1000);self.fake=Fake();self.c=Crawler(self.fake,0)
    def tearDown(self):self.tmp.cleanup()
    def test_idle_no_fetch(self):
        self.assertEqual(tick(self.db,[OPEN],self.c,lambda:1000)['processed'],0);self.assertFalse(self.fake.calls)
    def test_presence_and_export(self):
        self.db.presence(now=1000);self.assertEqual(tick(self.db,[OPEN],self.c,lambda:1000)['processed'],1)
        r=self.db.search('grammar');self.assertEqual(len(r),1);self.assertEqual(r[0]['review_status'],'candidate_only');self.assertEqual(len(list(self.db.export())),1)
        self.assertEqual(tick(self.db,[OPEN],self.c,lambda:1001)['processed'],0)
    def test_single_lease(self):
        self.db.presence(now=1000);t=self.db.acquire(1000);self.assertTrue(t);self.assertIsNone(self.db.acquire(1001));self.db.release(t)
    def test_resource_guard(self):
        self.db.presence(now=1000);self.assertEqual(tick(self.db,[OPEN],self.c,lambda:1000,resource_ok=lambda:False)['reason'],'resource_guard');self.assertFalse(self.fake.calls)
    def test_budget(self):
        self.db.presence(now=1000);tick(self.db,[OPEN],self.c,lambda:1000,daily_budget=1)
        self.db.presence(now=1061);self.assertEqual(tick(self.db,[OPEN],self.c,lambda:1061,daily_budget=1)['processed'],0)
    def test_dedup(self):
        self.db.presence(now=1000);tick(self.db,[OPEN],self.c,lambda:1000)
        self.db.presence(now=1061);tick(self.db,[OPEN],self.c,lambda:1061)
        a=list(self.db.export());self.assertEqual(len(a),2);self.assertEqual(a[1]['duplicate_of'],BASE);self.assertEqual(a[1]['text'],'')
    def test_failure_retry(self):
        self.db.presence(now=1000);bad=Crawler(Fake(pages={BASE:Response(429,{})}),0)
        self.assertEqual(tick(self.db,[OPEN],bad,lambda:1000)['errors'],1);self.assertEqual(self.db.status()['jobs'],{'retry':1})
    def test_crash_recovery(self):
        self.db.presence(now=1000);t=self.db.acquire(1000);self.assertTrue(self.db.claim(t,1000,30));self.db.presence(now=4601)
        t2=self.db.acquire(4601);self.assertTrue(t2);self.assertTrue(self.db.claim(t2,4601,30))
if __name__=='__main__':unittest.main()
