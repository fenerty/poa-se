"""Independent checks of the attribution boundaries and published calculations."""
from fractions import Fraction
import unittest

from pipeline import research_trace as trace


class TraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = trace.run()
        cls.rows = {r["report"]:r for r in cls.d["rows"]}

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

    def test_overlap_gap_or_disagreement_rejected(self):
        rec = dict(fy_bgn_dt="2014-01-01",fy_end_dt="2014-12-31",netpatrev="42",rpt_rec_num="1",line=2)
        for group in ([rec,rec],[dict(rec,fy_bgn_dt="2014-01-02")],[rec]):
            with self.assertRaises(ValueError):
                trace.annual(2014,group,"1",dict(nreports=len(group),netpatrev="41"))

    def test_drift(self):
        with self.assertRaises(ValueError):
            trace.check(b"updated",dict(bytes=7,sha256="0"*64))
