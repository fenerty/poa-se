"""Public inpatient service grain, precision, coverage and locator checks."""
import csv
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import duckdb

from pipeline import claims_service as service


class ClaimsServiceTest(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(duckdb.connect(":memory:"))
        self.sample = ["010001", "Example, Hospital", "Town", "1 Road", "01", "01234",
                       "AL", "1", "Metropolitan", "003", "Example", "11", "100", "110", "50"]

    def _load(self, *rows):
        path = Path(self.enterContext(TemporaryDirectory())) / "example.csv"
        with path.open("w", newline="", encoding="utf-8") as stream:
            csv.writer(stream).writerows([service.HEADER, *rows])
        return service._load(self.db, path)

    def test_weight_disclosed_discharges_and_keep_source_codes(self):
        # Two codes can share one label and payments can exceed charges.
        # The second group has twice the volume. A plain mean would be 65.
        second = self.sample[:9] + ["004", "Example", "22", "100", "110", "80.0000001"]
        result = self._load(self.sample, second)
        self.assertEqual(result["medicare_weighted"], "2310.0000022")
        self.assertEqual(result["drgs"], 2)
        self.assertEqual(self.db.sql("""SELECT ccn, drg, zip, state_fips, source_row
            FROM claims_service ORDER BY source_row""").fetchall(), [
                ("010001", "003", "01234", "01", 2), ("010001", "004", "01234", "01", 3)])
        n, avg, total, charge = self.db.sql("""SELECT discharges, avg_medicare, avg_total, avg_charge
            FROM claims_service_summary""").fetchone()
        self.assertEqual((n, total, charge), (33, 110, 100))
        self.assertAlmostEqual(avg, 2310.0000022 / 33, places=10)

    def test_reject_duplicate_provider_service(self):
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            self._load(self.sample, self.sample)

    def test_do_not_round_pad_or_coerce_bad_values(self):
        for position, value in [(0, "10001"), (9, "3"), (11, ""), (11, "11.5"),
                                (12, "-1"), (13, "1.00000001"), (14, "*")]:
            with self.subTest(position=position, value=value), duckdb.connect(":memory:") as db:
                self.db = db
                row = self.sample.copy()
                row[position] = value
                with self.assertRaisesRegex(ValueError, "missing field"):
                    self._load(row)

    def test_no_groups_at_or_below_the_published_threshold(self):
        self.sample[11] = "10"
        with self.assertRaisesRegex(ValueError, "suppression threshold"):
            self._load(self.sample)

    def test_retained_edition_against_independent_csv_reader(self):
        paths = {r["id"]: service.ROOT / r["path"] for r in service.sources()}
        if not all(path.is_file() for path in paths.values()):
            self.skipTest("Requires retained CMS inpatient service originals")
        result = service.build(self.db)
        self.assertEqual(json.loads(json.dumps(result))["year"], 2024)
        self.assertEqual((result["rows"], result["providers"], result["drgs"], result["discharges"]),
                         (145879, 2906, 540, 4952481))
        # Recount all discharges independently. For one provider, compare
        # every unrounded amount, source row and all three weighted averages.
        count = 0
        records = []
        with paths["service-2024"].open("r", newline="", encoding="utf-8") as stream:
            for i, row in enumerate(csv.DictReader(stream), 2):
                volume = int(row["Tot_Dschrgs"])
                count += volume
                if row["Rndrng_Prvdr_CCN"] == "200033":
                    records.append((i, row["DRG_Cd"], volume, Decimal(row["Avg_Mdcr_Pymt_Amt"]),
                                    Decimal(row["Avg_Tot_Pymt_Amt"]), Decimal(row["Avg_Submtd_Cvrd_Chrg"])))
        self.assertEqual(count, result["discharges"])
        self.assertEqual(records, self.db.sql("""SELECT source_row, drg, discharges, avg_medicare,
            avg_total, avg_charge FROM claims_service WHERE ccn='200033' ORDER BY source_row""").fetchall())
        n = sum(r[2] for r in records)
        weighted = [sum(r[2] * r[i] for r in records) for i in (3, 4, 5)]
        totals = self.db.sql("""SELECT drgs, discharges, medicare_weighted, total_weighted, charge_weighted,
            avg_medicare, avg_total, avg_charge FROM claims_service_summary WHERE ccn='200033'""").fetchone()
        self.assertEqual(totals[:5], (len(records), n, *weighted))
        for actual, value in zip(totals[5:], weighted, strict=True):
            self.assertAlmostEqual(actual, float(value / n), places=8)
