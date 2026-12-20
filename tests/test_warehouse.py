"""Exercise the production SQL with synthetic CMS rows and no downloaded files."""

import unittest
from pathlib import Path

import duckdb

SQL = Path(__file__).resolve().parents[1] / "warehouse"


class WarehouseTest(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(duckdb.connect(":memory:"))
        self.db.execute("""
            CREATE TABLE jurisdictions(code VARCHAR PRIMARY KEY);
            INSERT INTO jurisdictions VALUES ('PA'), ('DC');
            CREATE TABLE landing (
                file_year INTEGER, source_sha VARCHAR, csv_record BIGINT,
                rpt_rec_num VARCHAR, "Provider CCN" VARCHAR, "Hospital Name" VARCHAR,
                City VARCHAR, "State Code" VARCHAR, "Zip Code" VARCHAR, County VARCHAR,
                "CCN Facility Type" VARCHAR, "Type of Control" VARCHAR, "Rural Versus Urban" VARCHAR,
                "Fiscal Year Begin Date" VARCHAR, "Fiscal Year End Date" VARCHAR,
                "Net Patient Revenue" VARCHAR, "Less Total Operating Expense" VARCHAR,
                "Net Income from Service to Patients" VARCHAR, "Total Other Income" VARCHAR,
                "Total Other Expenses" VARCHAR, "Net Income" VARCHAR, "Cost of Charity Care" VARCHAR,
                "Cost of Uncompensated Care" VARCHAR, "Number of Beds" VARCHAR
            );
        """)
        self.rows = []

    def add(self, ccn, *, kind="STH", state="PA", year=2024, report_id=None,
            start="01/01/2024", end="12/31/2024", revenue=100, expense=100, service=0, net=0):
        ordinal = 1 + sum(r[0] == year for r in self.rows)
        self.rows.append((year, f"hash-{year}", ordinal, report_id or str(ordinal), ccn,
                          "Example Hospital", None, state, "00123", None, kind, None, None,
                          start, end, revenue, expense, service, None, None, net, None, None, None))

    def build(self):
        placeholders = ", ".join("?" for _ in self.rows[0])
        self.db.executemany(f"INSERT INTO landing VALUES ({placeholders})", self.rows)
        self.db.execute("""
            CREATE TABLE editions AS SELECT file_year, source_sha, count(*) AS source_rows
            FROM landing GROUP BY file_year, source_sha
        """)
        self.db.execute((SQL / "reports.sql").read_text("utf-8"))

    def failures(self):
        checks = self.db.execute((SQL / "checks.sql").read_text("utf-8")).fetchall()
        return {name: count for name, count in checks if count}

    def test_break_even_is_neither_loss_nor_positive_net(self):
        self.add("000001")
        self.add("000002", expense=110, service=-10, net=0)
        self.add("000003", expense=110, service=-10, net=1)
        self.add("000004", state="DC", expense=110, service=-10, net=-1)
        self.add("000005", state="DC", expense=90, service=10, net=-1)
        self.add("000006", kind="CAH", revenue=4_000_000_000, expense=4_000_000_000, net=2)
        self.build()
        self.assertCountEqual(self.db.execute("""
            SELECT kind, region, n, service_loss, net_loss, recovery FROM indicators
        """).fetchall(), [
            ("STH", "PA", 3, 2, 0, 1), ("STH", "DC", 2, 1, 2, 0), ("STH", "US", 5, 3, 2, 1),
            ("CAH", "PA", 1, 0, 0, 0), ("CAH", "US", 1, 0, 0, 0),
        ])
        self.assertEqual(self.failures(), {})

    def test_duplicate_scope_precedes_income_screen(self):
        self.add("000001")
        self.add("000001", state="DC", net=None)
        self.add("000002")
        self.add("000002", end="03/31/2024")
        self.add("000002", state="PR")
        self.add("000002", kind="CAH")
        self.add("000002", kind="RH")
        self.add("000002", year=2023, start="01/01/2023", end="12/31/2023")
        self.build()
        self.assertEqual(self.db.execute("""
            SELECT disposition FROM reports ORDER BY file_year DESC, csv_record
        """).fetchall(), [
            ("Multiple full reports",), ("Multiple full reports",), ("Included",),
            ("Nonstandard duration",), ("Outside 50 states and DC",), ("Included",),
            ("Other hospital type",), ("Included",),
        ])
        self.assertEqual(self.failures(), {})

    def test_inclusive_fiscal_periods_and_source_keys(self):
        self.add("001234", start="10/01/2023", end="09/30/2024")
        self.add("001235", end="12/30/2024")
        self.add("001236", end="12/29/2024")
        self.add("001237", end="01/01/2025")
        self.build()
        self.assertEqual(self.db.execute("""
            SELECT ccn, csv_record, days, disposition FROM reports ORDER BY csv_record
        """).fetchall(), [
            ("001234", 1, 366, "Included"), ("001235", 2, 365, "Included"),
            ("001236", 3, 364, "Nonstandard duration"), ("001237", 4, 367, "Nonstandard duration"),
        ])
        self.assertEqual(self.failures(), {})

    def test_missing_values_and_one_dollar_discrepancy(self):
        for ccn, value in enumerate([None, 0, -1]):
            self.add(f"01000{ccn}", revenue=value)
        self.add("020001", service=None)
        self.add("020002", net=None)
        self.add("020003", expense=None)
        self.add("030001", service=-1)
        self.build()
        self.assertEqual(dict(self.db.execute("""
            SELECT disposition, count(*) FROM reports GROUP BY disposition
        """).fetchall()), {
            "Missing or nonpositive revenue": 3,
            "Incomplete income statement": 3,
            "Service income mismatch": 1,
        })
        self.assertEqual(self.db.execute("SELECT count(*) FROM indicators").fetchone(), (0,))

    def test_bad_key_and_wrong_fiscal_year_block_publication(self):
        self.add("01234")
        self.add("000002", start="09/30/2023", end="09/29/2024")
        self.build()
        self.assertEqual(self.failures(), {
            "missing report key or invalid reporting period": 1,
            "incorrect CMS reporting year": 1,
        })

    def test_report_id_must_be_unique_within_edition(self):
        self.add("001234", report_id="7")
        self.add("001235", report_id="7")
        with self.assertRaises(duckdb.ConstraintException):
            self.build()
