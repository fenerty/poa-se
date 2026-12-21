"""General-fund cross-checks and scope controls on the fixed hospital roster."""
from pathlib import Path
from unittest import TestCase, skipUnless

from pipeline.aspirus_proof import verify

ROOT = Path(__file__).resolve().parents[1]


@skipUnless((ROOT / "data/raw/aspirus-proof").is_dir(), "Aspirus source documents")
class AspirusTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof = verify()
        cls.rows = {r["ccn"]:r for r in cls.proof["reports"]}

    def test_children_and_totals(self):
        self.assertEqual(len(self.rows), 17)
        self.assertEqual(sum(r["income"] for r in self.rows.values()), -1748028948)
        self.assertEqual(sum(r["opening"] is None for r in self.rows.values()), 5)
        self.assertEqual(sum(abs(r["gap"]) > 1 for r in self.rows.values()), 16)
        self.assertEqual(sum(abs(r["gap"]) >= 1000000 for r in self.rows.values()), 13)
        for r in self.rows.values():
            self.assertEqual(r["assets"]-r["liabilities"], r["balance"])
            self.assertEqual(r["balance"]-r["closing"], r["gap"])
            self.assertEqual(r["income"], r["g3"])

    def test_two_different_bridges(self):
        d, l = self.rows["240047"], self.rows["241308"]
        self.assertEqual((d["status"], l["status"]), ("1","1"))
        self.assertEqual(d["opening"], d["prior_closing"])
        self.assertEqual(d["balance"]-d["opening"], -22676145)
        self.assertEqual(d["locators"]["g3"], 12017851)
        self.assertEqual(l["prior_closing"], 40144099)
        self.assertIsNone(l["opening"])
        self.assertNotIn("opening", l["locators"])
        self.assertEqual(self.proof["duluth_tie_income"], 2904672)
        self.assertEqual(self.proof["tax_income"], 49806390)
        self.assertEqual(d["assets"]-self.proof["tax"]["240047"]["assets"], 2)
        self.assertEqual(l["assets"]-self.proof["tax"]["241308"]["assets"], -12477324)

    def test_national_denominator(self):
        n = self.proof["national"]
        self.assertEqual((n["total"],n["comparable"],n["missing"]), (6113,5799,314))
        self.assertEqual((n["exact"],n["within_one"],n["million"]), (5004,5158,334))
        self.assertEqual(sum(n["by_status"].values()), n["million"])
        self.assertEqual(n["by_status"]["3"], 1)
        self.assertEqual(n["audited"]["status"], "3")
        self.assertEqual(n["audited"]["closing"]-n["audited"]["balance"], 3487969)
