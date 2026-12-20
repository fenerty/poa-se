"""No live requests. Recompute the public pilot and exercise a disposable newsroom."""
from contextlib import redirect_stdout
from datetime import date
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline import news


G, H = news.SOURCES.values()
DATE = "2026-12-20T10:00:00Z"
ARTICLE = b"""<h1>Robin Gray assumes role as president of Henry Ford Example Hospital</h1>
<div class="news-date">May\n26,\n2026</div><div class="news-desc"><p>
Robin Gray serves as president, effective June 1, 2026. Unpublished fixture text.</p></div>"""


def xml(*urls):
    rows = [f"<url><loc>{url}</loc><lastmod>2026-07-12</lastmod></url>" for url in urls]
    return ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(rows)+'</urlset>').encode()


def fixture(url, limit):
    if url == G[0]:
        raw = xml(G[1]+"2026/11/10/01/00/ceo-steps-down")
    elif url == H[0]:
        raw = xml(H[1]+"2026/07/new-president")
    else:
        raw = ARTICLE
    return raw, dict(bytes=len(raw),sha256=news.digest(raw),captured_at=DATE)


class Discovery(unittest.TestCase):
    def test_index_deduplicates_and_keeps_only_dated_news(self):
        valid = G[1]+"2024/01/20/01/50/ceo-retiring"
        raw = xml(valid,valid+"?src=abc",valid+"#fragment",valid+"/",
                  G[1]+"2023/12/ceo",G[1]+"2027/01/ceo","https://another.example/news/2026/10/ceo")
        self.assertEqual(news.index(raw,"Geisinger",date(2026,12,20)),[[valid,"2026-07-12"]])
        for raw in (xml(), b"<!DOCTYPE root><urlset/>", b"<sitemapindex/>"):
            with self.assertRaises(ValueError):
                news.index(raw,"Geisinger",date(2026,12,20))

    def test_departures_roles_and_truncated_department(self):
        for word in ("resigns","stepping-down","steps-down","retirement","retires","departure"):
            self.assertEqual(news.signal("president-"+word),"Departure")
        self.assertEqual(news.signal("interim-ceo"),"Interim")
        self.assertEqual(news.signal("new-chief-medical-officer"),"Appointment")
        for title in ("academic-chair-of-medicine-depart","president-award","teamsters-president","new-tower"):
            self.assertIsNone(news.signal(title))

    def test_publication_and_effective_dates_are_distinct(self):
        fields = news.article(ARTICLE)
        self.assertEqual(fields["person"],"Robin Gray")
        self.assertEqual(fields["scope"],"Hospital")
        self.assertEqual(fields["published"],"2026-05-26")
        self.assertEqual(fields["effective"],"2026-06-01")
        self.assertIsNone(news.article(ARTICLE.replace(b"June 1, 2026",b"today"))["effective"])
        self.assertNotIn("Unpublished",str(fields))

    def test_compare_distinguishes_changed_url_semantics_and_added_leads(self):
        r = dict(url="article",person="Robin Gray",sha256="old")
        old = {"article":r}
        self.assertEqual(news.compare([dict(r,sha256="new")],old)["changed"],[])
        self.assertEqual(news.compare([dict(r,role="CEO"),dict(url="new")],old),
                         dict(changed=["article"],added=["new"],missing=[]))
        self.assertEqual(news.compare([],old)["missing"],["article"])

    def test_selected_inbox_replays(self):
        result = news.verify()
        self.assertEqual(len({r["url"] for r in result["leads"]}),len(result["leads"]))
        self.assertFalse(any("ccn" in r or "body" in r for r in result["leads"]))


class Candidate(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(news,"ROOT",Path(tmp.name)))
        self.enterContext(patch.object(news,"now",return_value=DATE))
        self.download = self.enterContext(patch.object(news,"fetch",side_effect=fixture))
        news.write(news.NOTES,b"[]")
        self.poll()
        news.select(news.read(news.PENDING)["id"])

    def poll(self):
        with patch("sys.argv",["news.py","--poll"]), redirect_stdout(io.StringIO()):
            return news.main()

    def pinned(self):
        return [(news.ROOT/name).read_bytes() for name in [news.ACTIVE,news.SCRIPT,news.LOCK,news.NOTES]]

    def test_second_run_preserves_inputs_and_event_files(self):
        before = self.pinned()
        self.assertEqual(self.poll(),0)
        d = news.read(news.PENDING)
        self.assertEqual(d["changes"],dict(added=[],missing=[],changed=[]))
        self.assertEqual(before,self.pinned())
        self.assertEqual(len(d["leads"]),2)
        self.assertNotIn("Unpublished",json.dumps(d))
        self.assertFalse(any(news.ROOT.rglob("*event*")))
        with self.assertRaises(ValueError):
            news.select("wrong")
        news.select(d["id"])
        with self.assertRaises(ValueError):
            news.select(d["id"])

    def test_fetch_failure_cannot_replace_selected_inbox(self):
        before = self.pinned()
        self.download.side_effect = TimeoutError("private exception detail")
        self.assertEqual(self.poll(),1)
        d = news.read(news.PENDING)
        self.assertNotIn("private",str(d))
        with self.assertRaises(ValueError):
            news.select(d["id"])
        self.assertEqual(before,self.pinned())

    def test_interstitial_not_an_announcement(self):
        def changed(url,limit):
            raw, meta = fixture(url,limit)
            return (b"<h1>Captcha challenge</h1>",meta) if raw == ARTICLE else (raw,meta)
        self.download.side_effect = changed
        self.assertEqual(self.poll(),1)
        d = news.read(news.PENDING)
        with self.assertRaises(ValueError):
            news.select(d["id"])

    def test_modified_public_bytes_fail_verification(self):
        news.write(news.SCRIPT,self.pinned()[1]+b"\n")
        with self.assertRaises(ValueError):
            news.verify()

    def test_queue_limit(self):
        def many(url,limit):
            raw, meta = fixture(url,limit)
            if url == H[0]:
                raw = xml(*(H[1]+f"2026/07/new-president-{i}" for i in range(20)))
            return raw,meta
        self.download.side_effect = many
        self.download.reset_mock()
        d = news.observe()
        self.assertEqual(self.download.call_count,2+news.MAX_ARTICLES)
        self.assertEqual(sum(r["method"]=="Article parser" for r in d["leads"]),news.MAX_ARTICLES)
        self.assertEqual(len(d["leads"]),21)
        second = news.observe(d)
        self.assertEqual(sum(r.get("cached",False) for r in second["leads"]),news.MAX_ARTICLES)
        self.assertEqual(sum(r["method"]=="Article parser" for r in second["leads"]),2*news.MAX_ARTICLES)
        third = news.observe(second)
        self.assertEqual(sum(r["method"]=="Article parser" for r in third["leads"]),20)
        self.assertEqual(news.observe(third)["changes"],dict(added=[],missing=[],changed=[]))
