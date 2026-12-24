"""Protect the hospital replays' populations, units, and worksheet evidence."""
from copy import deepcopy
import json
import unittest

from pipeline import hospital_studies as studies


class HospitalStudiesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        names = (*studies.INPUTS, studies.RECEIPT, studies.OUTPUT)
        cls.assets = {k: (studies.ROOT / k).read_bytes() for k in names}
        cls.data = json.loads(cls.assets[studies.OUTPUT][len(studies.PREFIX):-2])

    def test_source_and_result_receipts(self):
        studies.verify_public(self.assets)
        for key, content in self.assets.items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                studies.verify_public({**self.assets, key: content + b"x"})
        parts = dict(studies.queries(self.assets))
        self.assertEqual(set(parts), set(self.data) - {"id"})
        self.assertTrue(all(len(sql) < 15000 for sql in parts.values()))

    def test_charges_payment_and_medicare_are_distinct(self):
        groups = {r["drg"]: r for r in self.data["groups"]}
        self.assertEqual(len(groups), 60)
        r = groups["192"]
        self.assertEqual((r["reporting_providers"], r["discharges"], r["source_row"]), (2671, 48, 27800))
        self.assertEqual((r["first_charges"], r["first_total"], r["first_medicare"]), (23, 0, 0))
        self.assertEqual((r["charge_rank"], r["total_rank"], r["medicare_rank"]), (1, 497, 820))
        self.assertEqual((r["charge_usd"], r["total_usd"], r["medicare_usd"]), (99689.65, 5690.19, 4045.83))
        # A rank below first place does not imply below-average payment.
        first = [row for row in groups.values() if row["charge_rank"] == 1]
        self.assertEqual((len(first), r["high_total"], r["high_medicare"]), (23, 23, 23))
        for row in first:
            self.assertLessEqual(max(row["total_rank"], row["medicare_rank"]),
                                 row["reporting_providers"] // 2)
        r = groups["069"]
        self.assertEqual((r["discharges"], r["source_row"], r["times_total"], r["times_medicare"]),
                         (11, 9118, 23.61, 28.12))
        self.assertEqual(self.data["forefront"], [
            dict(hospitals=3337, stays=6975318, mean_ratio=3.77, sd=1.83, low=0.42,
                 high=16.23, below_one=35, below_one_medicare=21)
        ])

    def test_calendar_totals_and_filing_rows(self):
        series = self.data["timeline"]
        self.assertEqual(len(series), 12)
        for r in series:
            self.assertEqual((r["starts"], r["ends"]), (f"{r['year']}-01-01", f"{r['year']}-12-31"))
            self.assertEqual(r["net_patient_revenue"] - r["expense"], r["service_income"])
            self.assertEqual(round(r["charges"] / r["total_payment"], 2), r["charge_to_total"])
        self.assertEqual(sum(r["service_income"] < 0 for r in series), 9)
        self.assertEqual([r["year"] for r in series if r["worksheet_status"] != "exact"], [2020, 2023])
        last = series[-1]
        self.assertEqual((last["ratio_rank"], last["peers_including_self"], last["discharges"]), (5, 3044, 1007))
        self.assertEqual((last["charges"], last["total_payment"], last["medicare"]), (299222069, 17888580, 14345745))
        first, final = self.data["filings"]
        self.assertEqual((first["report_id"], first["source_row"], first["patient_service_income"]),
                         ("811001", 18421885, 9311461))
        self.assertEqual((final["report_id"], final["source_row"], final["patient_service_income"]),
                         ("811731", 2372800, -69128190))
        self.assertEqual(final["patient_service_income"], last["service_income"])
        self.assertEqual(final["net_income"], last["net_income"])

    def test_transitions_and_pre_pandemic_controls(self):
        panel = self.data["income"]
        self.assertEqual([(r["year"], r["exact_only"]) for r in panel],
                         [(y, x) for y in range(2017, 2021) for x in (0, 1)])
        broad = [r for r in panel if not r["exact_only"]]
        self.assertEqual([(r["providers"], r["both_declined"], r["higher_net_income"]) for r in broad],
                         [(1067, 298, 64), (1067, 298, 38), (1067, 381, 104), (1067, 860, 375)])
        for past, now in zip(broad, broad[1:]):
            self.assertEqual(past["stays"], now["prior_stays"])
            self.assertEqual(past["margin_pct"], now["prior_margin_pct"])
        for r in panel:
            if r["year"] < 2020:
                self.assertIsNone(r["line_recorded"])
            self.assertAlmostEqual(r["share_pct"], 100 * r["higher_net_income"] / r["both_declined"], delta=0.00051)
        current = broad[-1]
        self.assertEqual((current["prior_stays"], current["stays"]), (3206696, 2675257))
        self.assertEqual((current["prior_margin_pct"], current["margin_pct"], current["change_points"]),
                         (1.714, -4.710, -6.424))

    def test_worksheet_coverage_and_signed_entries(self):
        keys = ("providers", "both_declined", "higher_net_income", "same_report", "line_recorded",
                "positive_funding", "funding_at_least_increase")
        self.assertEqual([tuple(r[k] for k in keys) for r in self.data["income"] if r["year"] == 2020],
                         [(1067, 860, 375, 316, 274, 273, 233), (896, 705, 301, 301, 259, 258, 224)])
        providers = {r["ccn"]: r for r in self.data["funding"]}
        self.assertEqual(len(providers), 375)
        self.assertEqual(providers["330094"]["funding"], -856395)
        self.assertEqual(providers["010024"]["source_row"], 14867464)
        self.assertEqual(sum(r["funding"] is None for r in providers.values()), 101)
        # A fabricated zero changes the meaning of a missing line. It must
        # fail even if the count of strictly positive entries stays fixed.
        changed = deepcopy(self.data)
        row = next(r for r in changed["funding"] if r["funding"] is None)
        row["funding"] = 0
        with self.assertRaisesRegex(ValueError, "funding evidence"):
            studies.check_projection(changed)

    @unittest.skipUnless((studies.PUBLIC / "manifest.json").is_file(), "Requires public Parquet files")
    def test_full_replay_from_pinned_warehouse(self):
        self.assertEqual(studies.build(self.assets), self.assets[studies.OUTPUT])
