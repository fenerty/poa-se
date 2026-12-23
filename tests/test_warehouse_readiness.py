"""Read-only feasibility checks. Never select or rewrite a release."""
import hashlib
import json
from pathlib import Path
import unittest

import duckdb


ROOT = Path(__file__).resolve().parents[1]
SQL = (ROOT / "warehouse/financial_coverage.sql").read_text(encoding="utf-8")
ATLAS = "8444ff6172dc2394"
SUMMARY = ROOT / "data/releases" / ATLAS / "reports.parquet"
STATEMENTS = ROOT / "data/raw/national/reports.parquet"


class CoverageTest(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(duckdb.connect(":memory:"))

    def test_ties_missing_values_and_dates(self):
        self.db.execute("""
            CREATE TABLE atlas_reports AS SELECT 2024 AS file_year, '001234' AS ccn,
                DATE '2024-01-01' AS starts, DATE '2024-12-31' AS ends,
                'a' AS report_id, 1 AS csv_record, 'Included' AS disposition,
                100 AS revenue, 90 AS expense, 10 AS service_income, 0 AS net_income;
            CREATE TABLE statement_reports AS SELECT file_year AS year, ccn,
                starts AS "begin", ends AS "end", 'b' AS report, 5 AS rpt_row,
                revenue AS net, expense AS expenses, service_income AS service,
                NULL::INTEGER AS income FROM atlas_reports;
        """)
        self.db.sql(SQL).create_view("coverage")
        # A missing value differs from a reported zero, even when service amounts agree.
        self.assertEqual(self.db.sql("""SELECT pairing, service_fields_differ, net_income_differs
            FROM coverage""").fetchone(), ("different_id", False, True))
        self.db.execute("UPDATE statement_reports SET \"end\" = DATE '2024-12-30'")
        self.assertEqual(self.db.sql("SELECT pairing, net_income_differs FROM coverage ORDER BY 1").fetchall(),
                         [("atlas_only", None), ("statement_only", None)])
        self.db.execute("""
            UPDATE statement_reports SET "end" = DATE '2024-12-31';
            INSERT INTO statement_reports SELECT * REPLACE ('c' AS report) FROM statement_reports;
        """)
        # Preserve the single summary and both unpaired candidates without repeating dollars.
        self.assertEqual(self.db.sql("""SELECT count(*), count(atlas_id), count(statement_id),
            sum(revenue), sum(net), count(service_fields_differ) FROM coverage""").fetchone(),
                         (3, 1, 2, 100, 200, 0))

    @unittest.skipUnless(SUMMARY.is_file() and STATEMENTS.is_file(), "Requires retained local Parquet")
    def test_retained_financial_releases(self):
        manifest = json.loads((ROOT / "site/data" / ATLAS / "manifest.json").read_bytes())
        statement = json.loads((ROOT / "config/revisions.lock.json").read_bytes())["current"]
        self.assertEqual(manifest["id"], ATLAS)
        self.assertEqual(ROOT / statement["path"], STATEMENTS)
        for name, path, info in (("atlas_reports", SUMMARY, manifest["warehouse"][SUMMARY.name]),
                                 ("statement_reports", STATEMENTS, statement)):
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), info["sha256"])
            self.db.read_parquet(str(path)).create_view(name)
        self.db.execute("CREATE TEMP TABLE coverage AS " + SQL)
        for source, key, columns in (
            ("atlas_reports", "atlas_id", "revenue,expense,service_income,net_income"),
            ("statement_reports", "statement_id", "net,expenses,service,income"),
        ):
            sums = ", ".join(f"sum({c}), count({c})" for c in columns.split(","))
            before = self.db.sql(f"SELECT count(*), {sums} FROM {source}").fetchone()
            after = self.db.sql(f"SELECT count({key}), {sums} FROM coverage").fetchone()
            self.assertEqual(before, after)
        results = self.db.sql("""
            SELECT pairing, count(*), count(*) FILTER (WHERE disposition = 'Included'),
                count(*) FILTER (WHERE service_fields_differ OR net_income_differs),
                count(*) FILTER (WHERE disposition = 'Included' AND service_fields_differ),
                count(*) FILTER (WHERE disposition = 'Included' AND (service_fields_differ OR net_income_differs))
            FROM coverage GROUP BY pairing ORDER BY pairing
        """).fetchall()
        self.assertEqual(results, [
            ("atlas_only", 2, 0, 0, 0, 0), ("different_id", 4183, 3584, 65, 62, 63),
            ("same_id", 82027, 58019, 0, 0, 0), ("statement_only", 6, 0, 0, 0, 0)])
        self.assertEqual(self.db.sql("""SELECT count(*), count_if(service_fields_differ OR net_income_differs)
            FROM coverage WHERE file_year = 2023 AND pairing = 'different_id'""").fetchone(), (963, 11))
        self.assertEqual(self.db.sql("""SELECT count(*), count_if(pairing = 'same_id'),
            sum(revenue), sum(service_income) FROM coverage WHERE file_year = 2022 AND disposition = 'Included'
            AND atlas_id IN (SELECT report_id FROM atlas_reports WHERE file_year = 2022
                             AND state = 'ME' AND kind = 'STH')""").fetchone(), (17, 15, 6783996949, 67672867))
