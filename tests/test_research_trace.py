"""Independent checks of the attribution boundaries and published calculations."""
import csv
from fractions import Fraction
import json
import unittest

from pipeline import research_trace as trace


class TraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The published extract is available even when the original archive is absent.
        cls.d = json.loads(trace.OUTPUT.read_bytes().removeprefix(b"window.MOC_TRACE = ").rstrip(b";\r\n"))
        cls.rows = {r["report"]:r for r in cls.d["rows"]}

    @unittest.skipUnless((trace.ROOT / "data/raw/research-trace").is_dir(), "Original research sources")
    def test_rebuild_from_originals(self):
        # run() verifies byte equality with the selected release.
        self.assertEqual(trace.run()["id"], self.d["id"])

    def test_crosswalk(self):
        expected = {
            "800403":("200033",69475,2049507129,62703),
            "742827":("050327",14550,6414278253,12660),
            "627251":("121300",39455,75194169,19598),
            "830141":("521357",171268,129903088,60139),
            "759366":("520066",168709,129903088,60044),
            "605672":("191326",66587,35018312,20535),
            "639627":("191326",66588,24724003,26618),
            "663909":("191326",66589,28350273,32680),
        }
        self.assertEqual(expected,{k:(r["ccn"],r["line"],r["net"],r["panel_line"]) for k,r in self.rows.items()})
        self.assertEqual({"830141":"735346"},{k:r["external_report"] for k,r in self.rows.items()
                                              if k!=r["external_report"]})

    def test_calendar(self):
        self.assertEqual(len({(r["ccn"],a["year"]) for r in self.rows.values() for a in r["annual"]}),12)
        for r in self.rows.values():
            self.assertEqual(sum(Fraction(a["days"],a["period_days"]) for a in r["annual"]),1)
            for a in r["annual"]:
                self.assertEqual(sum(p["days"] for p in a["parts"]),366 if a["year"]==2016 else 365)
                total = sum(Fraction(p["net"]*p["days"],p["period_days"]) for p in a["parts"])
                self.assertAlmostEqual(a["net"],float(total),places=4)
        maine = self.rows["800403"]["annual"]
        self.assertAlmostEqual(maine[0]["net"],(893632033*273+2049507129*92)/365,places=4)
        self.assertAlmostEqual(maine[1]["net"],(2049507129*273+925629153*92)/365,places=4)
        self.assertEqual(self.rows["627251"]["annual"][0]["period_days"],366)
        self.assertLess(self.rows["759366"]["annual"][1]["net"],0)

    def test_rank_and_evidence(self):
        board = self.d["ranking"]
        self.assertEqual((board["before"],board["after"]),(1,2))
        self.assertEqual(board["second"],1711879407)
        self.assertEqual(board["alternative"],870166743)
        by_id = {s["id"]:s for s in self.d["sources"]}
        self.assertEqual({v["id"] for v in self.d["files"]},set(by_id))
        self.assertEqual(by_id["dallas"]["tier"],"citation")
        self.assertEqual(by_id["zenodo"]["tier"],"panel")
        self.assertEqual(self.rows["830141"]["directory"]["year"],2022)
        self.assertEqual(self.rows["830141"]["year"],2021)

    def test_ten_hospital_ranking(self):
        # Transcribed from Fig. 1. CMS row numbers here count the header as row 1.
        expected = [
            ("1862",2049507129,15934,352,"200033",2944,"800403","800403"),
            ("1848",1711879407,26532,639,"200009",1972,"791705","843226"),
            ("1854",559762533,8863,186,"200039",4903,"826639","826639"),
            ("1839",396858898,7897,187,"200024",1973,"791708","791708"),
            ("1873",352291829,6467,140,"200019",5840,"833074","833074"),
            ("1849",213641452,4174,93,"200021",6014,"837000","837000"),
            ("1874",197145596,2216,54,"200020",2841,"799880","799880"),
            ("1840",196330702,3913,140,"200034",1898,"791266","791266"),
            ("1864",176766959,3634,99,"200001",1897,"791264","842201"),
            ("1856",171625226,2492,81,"200063",4399,"820107","820107"),
        ]
        board = self.d["ranking"]
        entries = board["entries"]
        self.assertEqual(expected,[(r["publisher_id"],r["net"],r["discharges"],r["beds"],r["ccn"],
                                    r["line"],r["report"],r["worksheet_report"]) for r in entries])
        self.assertEqual([r["rank"] for r in entries],list(range(1,11)))
        self.assertEqual((entries[0]["begin"],entries[0]["end"]),("2021-10-01","2022-09-30"))
        self.assertEqual(len({(r["begin"],r["end"]) for r in entries}),3)
        self.assertEqual(board["first"]-board["repeated"],board["alternative"]-1)
        self.assertEqual(sum(r["net"] for r in entries),6025809731)
        self.assertEqual(sum(r["net"] for r in entries[1:])+board["alternative"],4846469345)
        self.assertEqual(board["summary"]["rows"],6069)
        path = trace.ROOT/"site"/"data"/board["atlas"]/"2022.js"
        atlas = json.loads(path.read_bytes().split(b" = ",1)[1][:-2])
        self.assertEqual(len(atlas), board["summary"]["rows"])
        for r in entries:
            matches = [row for row in atlas if row[7] == r["net"]]
            self.assertEqual(len(matches), 1)
            data, = [row for row in atlas if row[11] == r['report']]
            self.assertEqual(matches, [data])
            self.assertEqual((data[0],data[5],data[6],data[7],data[11],data[12]+1),
                             (r["ccn"],r["begin"],r["end"],r["net"],r["report"],r["line"]))

    @unittest.skipUnless((trace.ROOT / "data/raw/cms").is_dir(), "Original Medicare summary")
    def test_matches_against_original_csv(self):
        board = self.d["ranking"]
        with (trace.ROOT/board["summary"]["path"]).open(encoding="utf-8-sig",newline="") as f:
            summary = list(csv.DictReader(f))
        for r in board["entries"]:
            matches = [i for i,v in enumerate(summary,2) if v["Net Patient Revenue"]==str(r["net"])]
            self.assertEqual(matches,[r["line"]])

    def test_two_state_reports_reverse_the_lead(self):
        board = self.d["ranking"]
        pair = board["state_pair"]
        # Transcribed from Report B pp. 87 and 47, checked together on Report A p. 39.
        self.assertEqual((pair["year"],pair["first"],pair["second"]),(2022,870166743,1532342309))
        self.assertEqual((pair["gap"],pair["swing"]),(-662175566,999803288))
        self.assertEqual(board["first"]-board["second"],337627722)
        self.assertEqual(pair["first"]+pair["second"],2402509052)
        deltas = [board[k]-pair[k] for k in ("first","second")]
        self.assertEqual(deltas,[1179340386,179537098])
        self.assertEqual(deltas[0]-deltas[1],pair["swing"])
        # The original test replaces only Eastern Maine. It must remain a separate result.
        self.assertEqual(board["alternative"]-board["second"],-841712664)
        self.assertEqual([(v["report"],v["pages"],v["published"]) for v in pair["sources"]],
                         [("B",[87,47],"2023-12-19"),("A",[39],"2026-10-19")])
        locked = json.loads((trace.ROOT/"config/eastern-maine.json").read_bytes())["sources"]
        for src,meta in zip(pair["sources"],locked[:2],strict=True):
            for key in ("path","captured_at","bytes","sha256"):
                self.assertEqual(src[key],meta[key])
            self.assertEqual(src["url"],meta["url"].split("#")[0])

    def test_state_pair_rejects_wrong_hospital_or_period(self):
        first,second = self.d["ranking"]["entries"][:2]
        maine = json.loads((trace.ROOT/"config/eastern-maine.json").read_bytes())
        for wrong in (dict(second,ccn="200033"),dict(second,end="2022-12-31")):
            with self.assertRaisesRegex(ValueError,"period"):
                trace.state_pair(maine,first,wrong)

    @unittest.skipUnless((trace.ROOT / "data/raw/national").is_dir(), "Original state accounts")
    def test_state_pair_rejects_wrong_digest(self):
        first,second = self.d["ranking"]["entries"][:2]
        maine = json.loads((trace.ROOT/"config/eastern-maine.json").read_bytes())
        for i in range(2):
            with self.subTest(pdf=i),self.assertRaisesRegex(ValueError,"Changed input"):
                sources = maine["sources"].copy()
                sources[i] = dict(sources[i],sha256="0"*64)
                trace.state_pair(dict(maine,sources=sources),first,second)

    def test_state_pdf_columns_and_exact_hospital_labels(self):
        years = range(2021,2026)
        header = "Hospital FY 2021 FY 2022 FY 2023 FY 2024 FY 2025"
        row = "Maine Medical Center 11 22 33 44 55"
        neighbor = "Central "+row
        self.assertEqual(trace.state_value([header,neighbor,row],"Maine Medical Center",years),22)
        for lines in ([header,neighbor],[header,row,row],[header.replace("2022","2021"),row],
                      [header,row.replace("22","22.0")],[header,row.removesuffix(" 55")]):
            with self.subTest(lines=lines),self.assertRaises(ValueError):
                trace.state_value(lines,"Maine Medical Center",years)

    @unittest.skipUnless((trace.ROOT / "data/raw/research-trace").is_dir(), "Captured ranking")
    def test_reject_changed_article(self):
        source = next(f for f in self.d["files"] if f["id"]=="definitive")
        text = trace.source(source).decode("utf-8")
        for old,new in [("April 2024","June 2024"),("Jun 10th","Jun 17th"),
                        ("# of staffed beds","licensed beds"),("1,711,879,407","2,049,507,129"),
                        (">1848",">1862"),("15,934","15.934")]:
            with self.subTest(old=old),self.assertRaises(ValueError):
                trace.published_entries(text.replace(old,new))

    def test_reject_ambiguous_or_conflicting_matches(self):
        rows = self.d["ranking"]["entries"]
        reviewed = json.loads(trace.LOCK.read_bytes())["ranking"]["reviewed_hospitals"]
        header = ("rpt_rec_num,Provider CCN,State Code,City,Net Patient Revenue,Number of Beds,"
                  "Total Discharges (V + XVIII + XIX + Unknown),Fiscal Year Begin Date,Fiscal Year End Date\n")
        one = "800403,200033,ME,BANGOR,2049507129,352,15934,10/01/2021,09/30/2022\n"
        for body,reason in [(one+one.replace("800403","800404").replace(",ME,",",NY,"),"ambiguous revenue"),
                            (one.replace("200033","200009"),"identity"),
                            (one.replace("15934","15935"),"count mismatch"),
                            (one.replace("352","353"),"count mismatch"),(one,"worksheet period")]:
            with self.subTest(reason=reason),self.assertRaisesRegex(ValueError,reason):
                trace.match_ranking(rows,reviewed,header+body,body.count("\n"),{"200033":[]})

    def test_overlap_gap_or_disagreement_rejected(self):
        rec = dict(fy_bgn_dt="2014-01-01",fy_end_dt="2014-12-31",netpatrev="42",rpt_rec_num="1",line=2)
        for group in ([rec,rec],[dict(rec,fy_bgn_dt="2014-01-02")],[rec]):
            with self.assertRaises(ValueError):
                trace.annual(2014,group,"1",dict(nreports=len(group),netpatrev="41"))

    def test_drift(self):
        with self.assertRaises(ValueError):
            trace.check(b"updated",dict(bytes=7,sha256="0"*64))
