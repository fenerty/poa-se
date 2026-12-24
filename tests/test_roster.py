"""Guard the simulation population, grid, and unchanged scoring cohort."""
import json
import unittest

from pipeline import roster as study


class RosterTests(unittest.TestCase):
    def test_order_and_reporting_status(self):
        common = {"Measure ID": "M", "Start Date": "start", "End Date": "end"}
        national = {**common, "National Rate": "8.0", "Number of Hospitals Better": "0",
                    "Number of Hospitals Same": "2", "Number of Hospitals Worse": "0",
                    "Number of Hospitals Too Few": "2"}
        hidden = {**common, "Facility ID": "001", "Compared to National": study.SMALL,
                  "Denominator": "", "Score": "", "Higher Estimate": "", "Lower Estimate": "",
                  "Footnote": "1, 29"}
        omitted = {**hidden, "Facility ID": "002", "Compared to National": "Not Available"}
        public = {**hidden, "Facility ID": "003", "Compared to National": "No Different Than the National Rate",
                  "Denominator": "25", "Score": "8", "Lower Estimate": "7", "Higher Estimate": "9"}
        stats, mask = study.roster([hidden, omitted, public], national, 3)
        self.assertEqual(mask, [0, 1])
        self.assertEqual(stats, dict(n=1, small=1, gap=1, small_gap=1, excluded=1, rate=8.0))
        for rows in ([hidden, hidden, public], [omitted, hidden, public],
                     [{**hidden, "Score": "8"}, omitted, public], [hidden, omitted],
                     [hidden, omitted, {**public, "Denominator": "24"}],
                     [hidden, omitted, {**public, "End Date": "other"}]):
            with self.assertRaises(ValueError):
                study.roster(rows, national, 3)

    @classmethod
    def setUpClass(cls):
        cls.assets = {k: (study.ROOT / k).read_bytes() for k in (*study.INPUTS, study.OUTPUT)}
        cls.rows = json.loads(cls.assets[study.OUTPUT][len(study.PREFIX):-2])["rows"]

    def test_reviewed_artifact(self):
        study.verify_public(self.assets)
        for k, data in self.assets.items():
            with self.assertRaises(ValueError):
                study.verify_public({**self.assets, k: data + b" "})
        with self.assertRaisesRegex(ValueError, "Coverage differs"):
            study.collect(None, {}, self.assets)

    def test_fixed_denominator_and_aggregate_only(self):
        self.assertEqual(len(self.rows), 24)
        for date, gaps, both, errors in (
            (study.base.AUG, (469, 1055), 729, 148378),
            (study.base.MAY, (601, 1320), 403, 371229),
        ):
            panel = [r for r in self.rows if r["target"] == date]
            self.assertEqual({r["measure"] for r in panel}, set(study.base.MEASURES))
            size, n, small = study.EXPECTED[date]
            self.assertEqual(tuple(sum(r[k] for r in panel) for k in ("n", "small", "gap", "small_gap")),
                             (n, small, *gaps))
            self.assertEqual(sum(r["mixed"]["both"] for r in panel), both)
            self.assertEqual(sum(r["mixed"]["error_tenths"] for r in panel), errors)
            for r in panel:
                self.assertEqual(set(r), {"measure", "target", "n", "small", "gap", "small_gap", "excluded",
                                          "rate", "counts", "placements", *study.CONTROLS})
                self.assertEqual(r["n"] + r["small"] + r["excluded"], size)
                self.assertEqual((len(r["counts"]), len(r["placements"])),
                                 (24, 12) if date == study.base.AUG else (0, 0))
                for item in [r[k] for k in study.CONTROLS] + r["counts"] + r["placements"]:
                    self.assertEqual(set(item), set(study.base.FIELDS) - {"n"})
                    self.assertTrue(0 <= item["both"] <= min(item["lower"], item["upper"]) <= r["n"])

    def test_complete_august_sensitivity(self):
        rows = [r for r in self.rows if r["target"] == study.base.AUG]
        self.assertTrue(all(r["placements"][0] == r["moved"] for r in rows))
        errors = [sum(r["counts"][i]["error_tenths"] for r in rows) for i in range(24)]
        pairs = [sum(r["counts"][i]["both"] for r in rows) for i in range(24)]
        self.assertEqual(sum(e < 175991 for e in errors), 23)
        self.assertEqual((min(pairs), max(pairs)), (632, 765))
        for r in rows:
            if r["measure"] == "COMP_HIP_KNEE":
                self.assertTrue(all(item["both"] > 30 for item in r["counts"]))
            if r["measure"] == "READM_30_HIP_KNEE":
                self.assertTrue(all(item["both"] < 96 for item in r["counts"]))
