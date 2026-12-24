"""Guard the R experiment independently of the earlier label scenarios."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline import interval_join as study


class JoinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = {k: (study.ROOT / k).read_bytes() for k in (*study.INPUTS, study.OUTPUT)}
        cls.data = json.loads(cls.assets[study.OUTPUT][len(study.PREFIX):-2])

    def test_public_receipt_and_coverage(self):
        study.verify_public(self.assets)
        for k in (*study.INPUTS, study.OUTPUT):
            with self.assertRaises(ValueError):
                study.verify_public({**self.assets, k: self.assets[k] + b" "})
        rows = self.data["rows"]
        self.assertEqual(len(rows), 26)
        self.assertEqual({(r["measure"], r["training"], r["target"]) for r in rows},
                         {(m, t, u) for m in (*study.MEASURES, study.CONTROL) for t, u in study.PERIODS})
        self.assertEqual(self.data["draws"], 4500)
        for r in rows:
            self.assertEqual(set(r), {"measure", "training", "target", "n", *study.METHODS})
            for method in study.METHODS:
                self.assertEqual(set(r[method]), set(study.FIELDS) - {"n"})

    def test_original_selection_and_endpoint_errors(self):
        rows = self.data["rows"]
        august = [r for r in rows if r["target"] == study.AUG and r["measure"] in study.MEASURES]
        may = [r for r in rows if r["target"] == study.MAY and r["measure"] in study.MEASURES]
        self.assertEqual(len(august), 12)
        for group, n, both, errors in (
            (august, 28514, [851, 379, 732, 603], [175991, 363410, 198984, 212805]),
            (may, 27695, [407, 1393, 417, 440], [325531, 112827, 328547, 319513]),
        ):
            self.assertEqual(sum(r["n"] for r in group), n)
            for field, expected in (("both", both), ("error_tenths", errors)):
                self.assertEqual([sum(r[k][field] for r in group) for k in study.METHODS], expected)
        def closest(r):
            return min(study.METHODS, key=lambda k: r[k]["error_tenths"])
        self.assertTrue(all(closest(r) == "revised" for r in may))
        self.assertTrue(all(r["earlier"]["error_tenths"] < min(
            r[m]["error_tenths"] for m in ("revised", "random")) for r in august))
        self.assertEqual({r["measure"] for r in august if closest(r) != "earlier"},
                         {"READM_30_AMI", "MORT_30_AMI", "MORT_30_COPD"})

    def test_reject_extra_fields_bad_counts_and_missing_assignments(self):
        header = "," + ",".join(study.FIELDS) + "\n"
        data = "".join(f"{k},3,2,2,1,4,0.2\n" for k in study.METHODS)
        with TemporaryDirectory() as folder:
            p = Path(folder) / "test.out"
            p.write_text(header + data)
            self.assertEqual(study.read_result(p, 3)["earlier"]["both"], 1)
            for text in (header + data + data, header + data.replace(",3,", ",5,"),
                         header + data.replace(",1,4,", ",3,4,"),
                         header + data.replace(",1,4,", ",0,4,"),
                         "id" + header + data, header, header + data.replace("0.2", "NaN")):
                p.write_text(text)
                with self.assertRaises(ValueError):
                    study.read_result(p, 3)
