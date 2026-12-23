"""Cross-edition controls for the inpatient history and published example."""
import copy
import json
import unittest

import duckdb

from pipeline import inpatient as h
from pipeline import inpatient_receipt as receipt


class HistoryReview(unittest.TestCase):
    """Run on the public source checkout without original archives."""

    def setUp(self):
        self.raw = h.SELECTOR.read_bytes()
        self.bundle = receipt.decode(self.raw)
        self.meta = self.bundle["manifest"]
        self.view = self.bundle["view"]

    def test_portable_editions_and_stale_parent(self):
        parent = h.claims.receipt.decode(h.claims.SELECTOR.read_bytes())["id"]
        assets = {"site/inpatient-release.js": self.raw}
        for name in list(self.meta["files"]) + [p for p, _ in receipt.shards(self.meta)]:
            assets[name] = (h.ROOT / name).read_bytes()
        self.assertEqual(receipt.verify_portable(assets, parent), self.bundle["id"])
        with self.assertRaises(ValueError):
            receipt.decode(self.raw, "previous")
        name = next(receipt.shards(self.meta))[0]
        assets[name] += b"!"
        with self.assertRaisesRegex(ValueError, "artifact"):
            receipt.verify_portable(assets, parent)

    def test_changed_overview_and_path_rejected(self):
        changed = copy.deepcopy(self.bundle)
        changed["view"]["years"][0]["providers"] += 1
        with self.assertRaises(ValueError):
            receipt.decode(receipt.script(receipt.PREFIX, changed))
        with self.assertRaises(ValueError):
            list(receipt.shards({"shards": {"../../2014": "1"*64}}))
        with self.assertRaises(ValueError):
            h.attach(None, "../wrong")

    def test_annual_totals_against_independent_controls(self):
        controls = json.loads((h.ROOT / h.inpatient_capture.LOCK).read_bytes())["controls"]
        self.assertEqual([r["year"] for r in self.view["years"]], list(range(2013, 2025)))
        for row in self.view["years"]:
            year = row["year"]
            provider, service = (controls[f"{k}-{year}"] for k in ("provider", "service"))
            self.assertEqual(row["discharges"], provider["Tot_Dschrgs"])
            self.assertEqual(row["disclosed"], service["Tot_Dschrgs"])
            self.assertEqual(row["medicare"], provider["Tot_Mdcr_Pymt_Amt"])
            self.assertEqual(row["providers"], row["aligned"]+row["offsets"]+row["unavailable"])
            self.assertAlmostEqual(row["payment_per_discharge"], row["medicare"]/row["priced_cases"])
        self.assertEqual(sum(r["missing_payments"] for r in self.view["years"]), 20)
        self.assertEqual([x["year"] for x in self.view["exceptions"]], [2015, 2017, 2021, 2024])

    def test_fiscal_replay_and_calendar_sensitivity(self):
        rows = self.view["study"]
        def scenario(unit, cutoff=100, period="FY", cohort="all"):
            result, = [x for x in rows if (x["weighting"],x["cutoff"],x["period"],x["cohort"]) ==
                       (unit, cutoff, period, cohort)]
            return result
        self.assertEqual(scenario("hospital")["round_first"], 70_516_410)
        self.assertEqual(scenario("stay")["round_first"], 57_180_405)
        self.assertEqual(scenario("hospital",99)["low_hospitals"], 1252)
        self.assertEqual(scenario("hospital",period="CY")["low_cases"], 59816)
        x = scenario("stay",cohort="aligned")
        self.assertEqual(x["low_hospitals"]+x["high_hospitals"], 428)
        self.assertIsNone(scenario("stay")["low_margin"])
        self.assertEqual(self.view["crosswalk"], {"shared":2679,"switched":60})


class RetainedHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        meta = receipt.decode(h.SELECTOR.read_bytes())
        if not (h.HOME / meta["id"]).is_dir():
            raise unittest.SkipTest("Requires retained local history products")
        cls.db = cls.enterClassContext(duckdb.connect())
        cls.key, cls.meta = h.attach(cls.db)

    def test_replay_projection_and_controls(self):
        controls = json.loads((h.ROOT / h.inpatient_capture.LOCK).read_bytes())["controls"]
        h.reconcile(self.db, controls)
        view, shards = h.project(self.db)
        self.assertEqual(receipt.pack(view), (h.HOME / self.key / "overview.json").read_bytes())
        self.assertEqual({y:h.capture.digest(data) for y,data in shards.items()}, self.meta["shards"])

    def test_price_fields_and_calendar_scope(self):
        self.assertEqual(self.db.execute("""SELECT count(*) FROM inpatient_finance
            WHERE medicare IS NULL AND avg_medicare IS NULL""").fetchone(), (20,))
        self.assertEqual(self.db.execute("""SELECT count(*) FROM inpatient_service
            WHERE avg_medicare=0""").fetchone(), (2,))
        self.assertEqual(self.db.execute("""SELECT count(*) FROM inpatient_finance
            WHERE detail_status='review' AND coverage IS NULL""").fetchone(), (4,))

    def test_recalculate_fiscal_gap_without_sql(self):
        # Independently recompute the paper's hypothetical from released
        # hospital rows. National totals must never enter this denominator.
        rows = self.db.sql("""SELECT discharges,avg_medicare FROM claims_legacy_service
            WHERE fiscal_year=2014 AND drg='470'""").fetchall()
        low = [(n,p) for n,p in rows if n<=100]
        high = [(n,p) for n,p in rows if n>100]
        self.assertEqual(sum(n==100 for n,p in low),11)
        for weighted, expected in [(False,70516410),(True,57180405)]:
            def mean(group):
                weights = [(n if weighted else 1, p) for n,p in group]
                return sum(n*p for n,p in weights)/sum(n for n,p in weights)
            self.assertEqual(round(mean(low)-mean(high))*sum(n for n,p in low),expected)
