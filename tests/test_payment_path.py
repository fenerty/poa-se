"""Guard both payment versions, cross-period splits and potential overclaims."""
from unittest import TestCase

from pipeline.portable import assignment


class PaymentPathTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=assignment("payments-data.js")
        cls.dsh=cls.data["dsh"]
        cls.years=[cls.dsh["all_three"],*cls.dsh["years"][1:]]

    def test_operating_file(self):
        matches={(v["year"],v["ccn"]):v for v in self.data["psf"]}
        self.assertEqual(len(matches),7)
        self.assertEqual(sum(len(v["effective"]) for v in matches.values()),21)
        for y in self.years:
            for r in y["records"]:
                m=matches[y["year"],r["ccn"]]
                self.assertEqual(m["effective"][0],str(y["year"]-1)+"-10-01")
                self.assertEqual(m["claim_cents"],r["claim_cents"])
                self.assertLess(r["claim_cents"],r["joint_claim_cents"])

    def test_no_double_counting(self):
        self.assertEqual(sum(y["delta_cents"] for y in self.years),37274103)
        self.assertEqual(sum(y["others_cents"] for y in self.years),-37274168)
        self.assertEqual(sum(y["lower"] for y in self.years),6896)
        for y in self.years:
            self.assertEqual(y["lower"]+y["higher"]+y["same"]+len(y["records"]),y["recipients"])
        filings={r["ccn"]:r for r in self.data["filings"]}
        for ccn,r in filings.items():
            self.assertEqual([p["days"] for p in r["parts"]],[365] if ccn=="050324" else [92,273])
            self.assertEqual(sum(p["prorated"] for p in r["parts"]),r["amount"])
            self.assertLess(abs(r["residual_cents"]),200)
        self.assertEqual([r["exact_day_residual"] for r in filings["050007"]["parts"]],[1,-1])

    def test_no_attribution(self):
        a,b=self.data["controls"]
        self.assertFalse(a["eligible"])
        self.assertEqual(a["ucc"],a["filed"])
        self.assertTrue(b["eligible"])
        self.assertNotEqual(b["ucc"],b["filed"])
        self.assertEqual(self.data["history"]["ratios"],["0.993","0.588"])
        self.assertEqual(sum(abs(r["gap"])>=1000000 for r in self.data["aspirus"]["reports"]),13)
        self.assertEqual(self.data["aspirus"]["national"]["million"],334)
