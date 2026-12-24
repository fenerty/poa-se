"""Test the two replay populations, the width diagnostic, and its receipts."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline import interval_width as w


class WidthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = {k: (w.ROOT / k).read_bytes() for k in (*w.INPUTS, w.RECEIPT, w.OUTPUT)}
        cls.rows = json.loads(cls.assets[w.OUTPUT][len(w.PREFIX):-2])["rows"]

    def test_receipt_and_aggregate_only(self):
        w.verify_public(self.assets)
        for k, content in self.assets.items():
            with self.assertRaises(ValueError):
                w.verify_public({**self.assets, k: content + b"x"})
        self.assertEqual(len(self.rows), 12)
        self.assertEqual({r["measure"] for r in self.rows}, set(w.base.MEASURES))
        self.assertEqual(sum(r["n"] for r in self.rows), 28514)
        self.assertEqual(sum(r["matched"] for r in self.rows), 26533)
        for r in self.rows:
            self.assertEqual(set(r), {"measure", "n", "may_logit", "august_logit", "matched",
                                      "matched_may", "matched_august", "earlier", "mixed"})
            for key in ("earlier", "mixed"):
                self.assertEqual(set(r[key]), set(w.WIDTHS))

    def test_same_intervals_and_direction(self):
        for r in self.rows:
            before, after = r["earlier"], r["mixed"]
            truth = before["observed_tenths"]
            self.assertEqual(truth, after["observed_tenths"])
            self.assertGreater(after["width_tenths"], before["width_tenths"])
            improved = not r["measure"].startswith("READM") or r["measure"] == "READM_30_CABG"
            self.assertEqual(after["absolute_tenths"] < before["absolute_tenths"], improved)
            self.assertEqual(abs(after["width_tenths"] - truth) < abs(before["width_tenths"] - truth), improved)
            self.assertEqual(r["matched_august"] > r["matched_may"], improved)
            self.assertEqual(r["august_logit"] > r["may_logit"], improved)

    def test_same_provider_check_omits_unmatched(self):
        rows = [("A", "", 50, 4, 3, 5), ("B", "", 100, 4, 2, 6)]
        matched = w.matched(rows, rows[1:])
        self.assertEqual(matched["matched"], 1)
        self.assertEqual(matched["matched_may"], matched["matched_august"])
        with self.assertRaises(ValueError):
            w.matched(rows + rows, rows)
        with self.assertRaises(ValueError):
            w.matched(rows[:1], rows[1:])

    def test_reject_changed_simulation_and_widths(self):
        reference = {"earlier": dict(lower=0, upper=0, both=0, error_tenths=2, width_r=0.6)}
        header = "," + ",".join((*w.base.FIELDS, *w.WIDTHS)) + "\n"
        line = "earlier,1,0,0,0,2,0.6,10,12,2,0,1\n"
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "fixture.csv"
            p.write_text(header + line)
            self.assertEqual(w.compare(p, 1, 10, reference)["earlier"]["above"], 1)
            for changed in ("", line + line, line.replace("0.6", "0.5"), line.replace(",12,", ",14,")):
                p.write_text(header + changed)
                with self.assertRaises(ValueError):
                    w.compare(p, 1, 10, reference)
            with self.assertRaises(ValueError):
                w.check_code([p, p])
