"""Independent PHC4 spot checks using the public filings and published comparisons."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

import duckdb


ROOT = Path(__file__).resolve().parents[1]


class Phc4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((ROOT/"config/phc4.lock.json").read_bytes())
        script = (ROOT/"site/phc4-data.js").read_bytes()
        cls.data = json.loads(script.removeprefix(b"window.MOC_PHC4 = ").removesuffix(b";\n"))

    @unittest.skipUnless((ROOT / "data/raw/phc4").is_dir(), "Requires data/raw/phc4")
    def test_publisher_identity(self):
        for path,h in self.data["inputs"].items():
            self.assertEqual(sha256((ROOT/path).read_bytes()).hexdigest(),h)
        for source in self.lock["editions"]+[self.lock["filing"]]:
            data = (ROOT/source["path"]).read_bytes()
            self.assertEqual((len(data),sha256(data).hexdigest()),(source["bytes"],source["sha256"]))
        self.assertEqual([q["published"] for q in self.data["editions"]],["2025-07-17","2026-06-11"])

    @unittest.skipUnless((ROOT / "data/raw/phc4").is_dir(), "Requires data/raw/phc4")
    def test_geisinger_filing(self):
        doc = ET.parse(ROOT/self.lock["filing"]["path"])
        self.assertEqual(doc.findtext(".//{*}Filer/{*}EIN"), "240795959")
        f = self.data["filing"]
        self.assertEqual((f["begin"],f["end"],f["group"]),("2024-01-01","2024-12-31","A"))
        facility = doc.findall(".//{*}IRS990ScheduleH/{*}HospitalFacilitiesGrp")
        self.assertEqual([v.findtext(".//{*}BusinessNameLine1Txt") for v in facility], f["facilities"])
        self.assertEqual(len(facility),2)
        self.assertTrue(all(v.findtext("{*}FacilityReportingGroupCd")=="A" for v in facility))
        self.assertEqual((f["program"],f["healthcare"]),(1975446934,1970379780))
        total = doc.find(".//{*}TotalCommunityBenefitsGrp")
        self.assertEqual(int(total.findtext("{*}NetCommunityBenefitExpnsAmt")),f["benefit"])
        self.assertEqual((f["benefit"],f["cost"]-f["offset"],f["assistance"]),(131575243,131575243,10746671))
        self.assertEqual(f["percent"],7.5)
        self.assertEqual(round(100*f["benefit"]/f["expenses"],2),f["percent"])

    @unittest.skipUnless((ROOT / "data/raw/national").is_dir(), "Requires data/raw/national")
    def test_missing_period_not_imputed(self):
        data = self.data
        self.assertEqual((len(data["rows"]),len(data["unmatched"])),(2,8))
        self.assertEqual({v["ccn"] for v in data["rows"]},{"391306"})
        self.assertEqual({v["ccn"] for v in data["unmatched"]},{"390003","390006","390048","390270"})
        with duckdb.connect() as db:
            db.read_parquet(str(ROOT/"data/raw/national/reports.parquet")).create_view("cms")
            for r in data["rows"]+data["unmatched"]:
                [(ccn,begin,end,net,expense)] = db.execute("""
                    select ccn, "begin"::varchar, "end"::varchar, net, expenses from cms where report=?
                """,[r["report"]]).fetchall()
                self.assertEqual((ccn,begin,end),(r["ccn"],r["begin"],r["end"]))
                self.assertIn(1,r["footnotes"])
                if ccn=="391306":
                    self.assertEqual((begin,end),(f"{r['phc4_year']-1}-01-01",f"{r['phc4_year']-1}-12-31"))
                    self.assertEqual((net,expense),(r["net"],r["expenses"]))
                else:
                    self.assertTrue(end.endswith("-06-30"))
                    self.assertNotIn("cms_margin",r)
                    self.assertNotIn("benefit",r)
                    self.assertNotIn("audit_net",r)

    def test_patient_ratio_vs_operating_margin(self):
        for r, vals in zip(self.data["rows"],[(20657451,24053531,20917961,-16.44,-14.99,-12.82),
                                               (17731764,24987508,18366206,-40.92,-36.05,-35.59)],strict=True):
            patient,expense,revenue,phc4,operating,total = vals
            self.assertEqual((r["audit_net"],r["audit_expenses"],r["audit_operating_revenue"]),vals[:3])
            self.assertEqual(r["expenses"]+1,expense)
            self.assertEqual(r["net"],20081179)
            self.assertEqual(r["phc4_operating"],phc4)
            self.assertAlmostEqual(100*(1-expense/patient),r["audit_patient_margin"])
            self.assertAlmostEqual(100*(1-expense/revenue),r["audit_operating_margin"])
            self.assertEqual(round(r["audit_patient_margin"],2),phc4)
            self.assertEqual(round(r["audit_operating_margin"],2),operating)
            self.assertEqual(r["phc4_total"],total)
            self.assertNotEqual(round(r["audit_total_margin"],2),total)
            self.assertNotEqual(round(patient/1e6),r["phc4_net_m"])

    @unittest.skipUnless(importlib.util.find_spec("pypdf"),"Optional PDF source check requires pypdf")
    @unittest.skipUnless((ROOT / "data/raw/phc4").is_dir(), "Requires data/raw/phc4")
    def test_original_tables(self):
        from pypdf import PdfReader
        for e, source, margin, row, comparison in zip(self.data["editions"],(23,22),(24,23),
                ("$20 $20 $19 $17 6.70% $24", "$17 $20 $20 $19 -3.84% $25"),
                ("-16.44% -12.82%","-40.92% -35.59%"),strict=True):
            pdf = PdfReader(ROOT/e["path"])
            for p, phrase in [(source,row),(margin,comparison)]:
                self.assertIn("Endless Mountains 1 "+phrase," ".join(pdf.pages[p-1].extract_text().split()))
        self.assertIn("Geisinger Danville 1, 5 $1,819 $1,690 $1,457 $1,385 10.45% $1,694",
                      " ".join(pdf.pages[18].extract_text().split()))


if __name__=="__main__":
    unittest.main()
