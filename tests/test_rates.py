"""Guard the earlier SAS evidence and the distinction between trim scenarios."""
from unittest import TestCase

from pipeline.portable import assignment


class RatesTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rates = assignment("payments-data.js")["rates"]
        cls.later = {r["ccn"]: r for r in assignment("ancillary-data.js")["payment"]["records"]}

    def test_prior_reports(self):
        r = self.rates
        self.assertEqual((r["reports"],r["providers"],r["columns"]), (6002,5930,5527))
        self.assertEqual([m["report"] for m in r["records"]], ["715401","720931"])
        for m in r["records"]:
            later = self.later[m["ccn"]]
            self.assertEqual(m["later_report"],later["report"])
            self.assertLess(m["processed"],r["snapshot"])
            self.assertLess(r["snapshot"],later["processed"])
            for k in ("begin","end","filed"):
                self.assertEqual(m[k],later[k])
            self.assertEqual(m["filed"]["ucc"],later["years"][2])
            self.assertEqual(m["inpatient"],later["cells"][f'C0/{m["line"]:03}00/006'][0])

    def test_sensitivity(self):
        self.assertEqual((self.rates["base"], self.rates["short"]), (4080,3084))
        scripps, temecula = self.rates["records"]
        for row in (scripps,temecula):
            tests = row["tests"]
            self.assertEqual(len({(x["short_only"],x["positive_d3_required"]) for x in tests}),4)
            for x in tests:
                self.assertEqual(x["trimmed"],abs(x["score"]) > 3)
                self.assertLess(x["retained"],x["tested"])
                self.assertGreater(x["d3"],0)
        self.assertEqual([x["trimmed"] for x in scripps["tests"]],[True]*4)
        self.assertEqual([x["trimmed"] for x in temecula["tests"]],[False,False,False,True])
