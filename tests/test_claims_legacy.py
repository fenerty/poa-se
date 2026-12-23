"""Independent checks on the historical, fiscal-year Medicare inpatient files."""
import csv
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import duckdb

from pipeline import claims_legacy as legacy


class LegacySourceTest(unittest.TestCase):
    def test_inventory_keeps_alternate_grains_and_calendar_years_separate(self):
        entries = legacy.sources()
        self.assertEqual(len(entries), 15)
        self.assertEqual(len({e["sha256"] for e in entries}), 15)
        for e in entries:
            if "kind" not in e:
                self.assertEqual(e["id"], "legacy-methodology")
                continue
            self.assertIn(e["member"], e["members"])
            self.assertNotIn("STATE", e["member"].upper())
            if e["fiscal_year"] <= 2013:
                self.assertEqual(e["controls"]["drgs"], 100)
            else:
                self.assertGreater(e["controls"]["drgs"], 100)
        self.assertEqual(set(legacy.ORDER), {"claims_legacy_service", "claims_legacy_national"})

    def _bad_member(self, data, reason):
        # A different ZIP can have the right column count and a valid hash.
        # Check ordinal handling, not just successful decompression.
        member = "Summary_DRG100_FY2013.csv"
        header = "DRG Definition,Total Discharges,Average Covered Charges,Average Total Payments,Average Medicare Payments\n"
        payload = (header + data).encode()
        entry = dict(id="legacy-summary-2013", fiscal_year=2013, kind="summary",
                     member=member, members=[member], member_sha256=sha256(payload).hexdigest(),
                     url=legacy.BASE + "inpatient_summary_2013_csv.zip", rows=1, trailing_empty=1)
        with TemporaryDirectory() as tmp, duckdb.connect(":memory:") as db:
            path = Path(tmp) / "test.zip"
            with ZipFile(path, "w") as z:
                z.writestr(member, payload)
            with self.assertRaisesRegex(ValueError, reason):
                legacy._stage(db, entry, path, Path(tmp) / "test.csv")

    def test_cannot_discard_misplaced_blanks_or_a_real_trailing_record(self):
        row = "039 - Example,25,100,80,60\n"
        for contents in (",,,,\n" + row, row + row, row + ",,,,60\n", row):
            with self.subTest(contents=contents):
                self._bad_member(contents, "invalid trailer")


class LegacyRecountTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = {e["id"]: e for e in legacy.sources()}
        if not all((legacy.ROOT / e["path"]).is_file() for e in cls.sources.values()):
            raise unittest.SkipTest("Requires retained historical CMS originals")
        cls.db = duckdb.connect(":memory:")
        cls.addClassCleanup(cls.db.close)
        cls.checks = legacy.build(cls.db)

    def test_recount_every_volume_and_weighted_dollar_value_from_original_csv(self):
        years = json.loads(json.dumps(self.checks))["years"]
        self.assertEqual([r["fiscal_year"] for r in years], list(range(2011, 2018)))
        self.assertEqual(sum(r["rows"] for r in years), 1272552)
        self.assertEqual(sum(r["national_drgs"] for r in years), 3282)
        for e in self.sources.values():
            if "kind" not in e:
                continue
            table = "claims_legacy_service" if e["kind"] == "service" else "claims_legacy_national"
            empty = n = volume = 0
            weighted = [Decimal(0)] * 3
            with ZipFile(legacy.ROOT / e["path"]) as z, z.open(e["member"]) as member:
                records = csv.reader(io.TextIOWrapper(member, encoding="utf-8", newline=""))
                next(records)
                for row in records:
                    if not any(row):
                        empty += 1
                        continue
                    n += 1
                    cases = int(row[-4].replace(",", ""))
                    volume += cases
                    for i, field in enumerate(row[-3:]):
                        weighted[i] += cases * Decimal(field.strip().removeprefix("$").replace(",", ""))
            self.assertEqual(empty, 4147 if e["id"] == "legacy-service-2013" else 0)
            actual = self.db.execute(f"""SELECT count(*), sum(discharges), sum(avg_charge * discharges),
                sum(avg_total * discharges), sum(avg_medicare * discharges)
                FROM {table} WHERE edition = ? AND member = ?""", [e["id"], e["member"]]).fetchone()
            self.assertEqual(actual, (n, volume, *weighted), e["id"])

    def test_2014_joint_replacement_denominators_and_locators(self):
        service = self.db.sql("""SELECT count(*), sum(discharges), min(source_row)
            FROM claims_legacy_service WHERE fiscal_year = 2014 AND drg = '470'""").fetchone()
        self.assertEqual(service, (2702, 458259, 132398))
        national = self.db.sql("""SELECT starts::VARCHAR, ends::VARCHAR, drg_scope, discharges,
                source_row, avg_charge, avg_total, avg_medicare
            FROM claims_legacy_national WHERE fiscal_year = 2014 AND drg = '470'""").fetchone()
        self.assertEqual(national, ("2013-10-01", "2014-09-30", "all", 459510, 2,
                                   Decimal("55995.62589"), Decimal("14999.0943"), Decimal("12218.58597")))
        self.assertEqual(national[3] - service[1], 1251)

    def test_padding_precision_and_source_location(self):
        row = self.db.sql("""SELECT raw_ccn, ccn, drg, drg_scope, avg_medicare
            FROM claims_legacy_service WHERE fiscal_year=2011 AND source_row=2""").fetchone()
        self.assertEqual(row, ("10001", "010001", "039", "top100", Decimal("4763.736264")))
        row = self.db.sql("""SELECT avg_charge, avg_total, avg_medicare
            FROM claims_legacy_service WHERE fiscal_year=2016 AND source_row=2""").fetchone()
        self.assertEqual(row, (Decimal("1016806.46"), Decimal("296937"), Decimal("150139.69")))
        self.assertEqual(self.db.sql("""SELECT count(*) FROM claims_legacy_service
            WHERE length(zip) <> 5 OR length(ccn) <> 6 OR length(drg) <> 3
               OR discharges <= 10""").fetchone()[0], 0)
