"""Check payment vintages, mergers and conserved pools without requiring the raw archives."""
from decimal import Decimal
from unittest import TestCase

from pipeline.dsh_years import _weights
from pipeline.portable import assignment


class PaymentYearsTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = assignment("payments-data.js")["dsh"]
        cls.years = cls.data["years"]

    def test_latest_worksheets(self):
        self.assertEqual([(r["year"],r["edition"],r["recipients"]) for r in self.years], [
            (2025,"IFC FY2025",2398), (2026,"Data",2364), (2027,"CN FY 2027",2274)])
        self.assertEqual(self.data["recipients"],7036)
        for y in self.years:
            self.assertEqual([r["ucc"] for r in y["records"]],[4996579,4041087])
        self.assertEqual([r["published_cents"] for r in self.years[0]["records"]],[108023241,70595263])
        self.assertEqual([r["claim_cents"] for r in self.years[-1]["records"]],[20363,39474])
        self.assertEqual([r["joint_claim_cents"] for r in self.years[-1]["records"]],[21496,40531])
        self.assertEqual([(r["ccn"],r["eligible"],r["ucc"]) for r in self.years[-1]["ny"]],
                         [("330182",False,10445053),("330286",True,17868008)])

    def test_merged_component(self):
        mills = self.data["mills"]
        self.assertEqual([r["match"] for r in mills["editions"]],[False,False,True])
        self.assertEqual([r["own"] for r in mills["editions"]],[7712854,7712854,7700647])
        row = self.data["all_three"]["records"][2]
        self.assertEqual(row["ccn"],"050007")
        self.assertEqual(row["ucc"]-mills["filed"]["ucc"],17251)
        self.assertEqual(row["joint_ucc"]-mills["digit"]["ucc"],17251)
        self.assertEqual((row["claim_cents"],row["joint_claim_cents"]),(34308,36805))

    def test_replacement_not_addition(self):
        three = self.data["all_three"]
        self.assertEqual([r["delta_cents"] for r in self.years],[7576224,10258551,10668220])
        self.assertEqual(self.data["delta_cents"],28502995)
        self.assertEqual(three["delta_cents"],16347332)
        self.assertEqual(self.data["combined_cents"],37274103)
        self.assertEqual(three["delta_cents"] + sum(y["delta_cents"] for y in self.years[1:]),
                         self.data["combined_cents"])
        for y in self.years+[three]:
            self.assertEqual(y["lower"]+y["same"]+y["higher"]+len(y["records"]),y["recipients"])
            self.assertEqual(sum(r["joint_cents"]-r["published_cents"] for r in y["records"]),y["delta_cents"])
            self.assertEqual(y["delta_cents"]+y["others_cents"],
                             y["joint"]["residual_cents"]-y["published"]["residual_cents"])

    def test_pool_changes_only_cents(self):
        years = {"A":[1,2,3],"B":[1,2,3],"C":[0,0,0]}
        weights,cents,summary = _weights(years,417)
        self.assertEqual(weights["A"],Decimal("0.5"))
        self.assertEqual(cents,{"A":20850,"B":20850,"C":0})
        self.assertEqual(summary["residual_cents"],0)
        self.assertEqual(_weights(years,800)[0],weights)
