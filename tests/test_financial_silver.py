"""Check the financial projection on small fixtures and the pinned local editions."""
from hashlib import file_digest
from itertools import islice
import json
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import duckdb

from pipeline import financial_silver as silver, medicare


class FinancialFixtures(unittest.TestCase):
    """Runs without any original downloads or selected warehouse."""

    def setUp(self):
        self.db = self.enterContext(duckdb.connect(config={"threads": 1}))
        self.enterContext(patch.object(silver, "_members", return_value=[
            ("observed", 2022, "x_NMRC.csv", "x_ALPHA.csv")]))
        # Same 2022 report in two archives. Only the current one supplies cells.
        self.db.execute("""
            CREATE TABLE editions AS SELECT * FROM (VALUES
                ('observed', 2022, 'current', 1, 'x_RPT.csv', 'recent'),
                ('older', 2022, 'early', 1, 'old_RPT.csv', 'prior')
            ) AS e(edition, year, vintage, reports, rpt, sha256);
            CREATE TABLE atlas_reports AS SELECT 2022 AS file_year, '001234' AS ccn,
                DATE '2022-01-01' AS starts, DATE '2022-12-31' AS ends,
                '001' AS report_id, 1 AS csv_record, 'Included' AS disposition,
                'atlas' AS source_sha, 100 AS revenue, 90 AS expense,
                10 AS service_income, 0 AS net_income;
            CREATE TABLE statement_reports AS SELECT file_year AS year, ccn,
                starts AS "begin", ends AS "end", report_id AS report, 1 AS rpt_row,
                '1' AS status, DATE '2023-11-01' AS processed, NULL::BIGINT AS gross,
                NULL::BIGINT AS allowances, revenue AS net, expense AS expenses,
                service_income AS service, NULL::BIGINT AS other_income,
                NULL::BIGINT AS other_expense, net_income AS income,
                '{"G2/02702/000":["Café",1],"G2/02702/001":[-5,1],
                  "G3/00300/001":[100,2],"G3/00400/001":[90,3],"G3/00500/001":[10,4],
                  "G3/02300/001":[-10,5],"G3/02900/001":[0,6],"S3/01400/002":[11,7]}' AS cells
            FROM atlas_reports;
            CREATE TABLE filings AS SELECT edition, vintage, s.year, report, ccn,
                "begin" AS first_day, "end" AS last_day, rpt_row, status, processed
            FROM statement_reports s CROSS JOIN editions;
        """)

    def test_source_scope_text_zero_and_absent(self):
        checks = silver.build(self.db)
        self.assertEqual(checks["cells"], 7)
        self.assertEqual(self.db.execute("""
            SELECT edition, decision, csv_record, csv_row, rpt_member, rpt_row, statement_sha
            FROM financial_pairs""").fetchall(), [("observed", "exact", 1, 2, "x_RPT.csv", 1, "recent")])
        self.assertEqual(self.db.execute("""
            SELECT col, amount, text_value, member, source_row FROM financial_cells
            WHERE worksheet='G2' AND line='02702' ORDER BY col""").fetchall(),
            [("000", None, "Café", "x_ALPHA.csv", 1), ("001", -5, None, "x_NMRC.csv", 1)])
        self.assertEqual(self.db.execute("""
            SELECT line, amount FROM financial_cells
            WHERE line IN ('00100','02300','02900') ORDER BY line""").fetchall(),
            [("02300", -10), ("02900", 0)])

    def test_changed_version_keeps_both_values(self):
        self.db.execute("UPDATE atlas_reports SET report_id='002', net_income=NULL")
        checks = silver.build(self.db)
        self.assertEqual(self.db.execute("""
            SELECT pairing, decision, service_fields_differ, net_income_differs, net_income, income
            FROM financial_pairs""").fetchone(), ("different_id", "compare_only", False, True, None, 0))
        year, = checks["by_year"]
        self.assertEqual((year["atlas"]["net_income_count"], year["statement"]["income_count"]), (0, 1))

    def test_one_sided_tie_retains_all_candidates_once(self):
        self.db.execute("""
            INSERT INTO atlas_reports SELECT * REPLACE ('002' AS report_id, 2 AS csv_record)
            FROM atlas_reports""")
        checks = silver.build(self.db)
        self.assertEqual(checks["pairing"], {"ambiguous": 3})
        self.assertEqual(self.db.execute("""
            SELECT count(atlas_id), count(statement_id), sum(revenue), sum(net),
                   count(net_income_differs), countif(decision='ambiguous')
            FROM financial_pairs""").fetchone(), (2, 1, 200, 100, 0, 3))

    def test_changed_period_never_uses_same_id(self):
        self.db.execute("UPDATE atlas_reports SET ends=DATE '2022-12-30'")
        silver.build(self.db)
        self.assertEqual(self.db.execute("""
            SELECT pairing, decision, edition, csv_row, rpt_row FROM financial_pairs ORDER BY pairing
        """).fetchall(), [("atlas_only", "unmatched", None, 2, None),
                           ("statement_only", "unmatched", "observed", None, 1)])

    def test_reject_changed_header(self):
        self.db.execute("UPDATE filings SET status='5' WHERE vintage='current'")
        with self.assertRaisesRegex(ValueError, "filing identity"):
            silver.build(self.db)

    def test_reject_duplicate_member_row(self):
        self.db.execute("UPDATE statement_reports SET cells=replace(cells,'[90,3]','[90,2]')")
        with self.assertRaisesRegex(ValueError, "Duplicate financial_cells"):
            silver.build(self.db)

    def test_reject_different_value_in_statement(self):
        self.db.execute("UPDATE statement_reports SET expenses=91")
        with self.assertRaisesRegex(ValueError, "G-3 cells"):
            silver.build(self.db)

    def test_reject_disagreement_on_same_id(self):
        self.db.execute("UPDATE atlas_reports SET net_income=NULL")
        with self.assertRaisesRegex(ValueError, "Unsafe financial pairing"):
            silver.build(self.db)


ROOT = silver.ROOT
ATLAS = "8444ff6172dc2394"
SUMMARY = ROOT / "data/releases" / ATLAS / "reports.parquet"
STATEMENTS = ROOT / "data/raw/national/reports.parquet"


@unittest.skipUnless(SUMMARY.is_file() and STATEMENTS.is_file() and
                     (medicare.HOME / "selected.json").is_file(), "Requires the local parent releases")
class RetainedFinancialEditions(unittest.TestCase):
    def test_annual_coverage_and_worksheet_locators(self):
        db = self.enterContext(duckdb.connect(config={"threads": 1}))
        medicare.attach(db, medicare.selected_id())
        manifest = json.loads((ROOT / "site/data" / ATLAS / "manifest.json").read_bytes())
        current = json.loads((ROOT / "config/revisions.lock.json").read_bytes())["current"]
        for view, path, item in (("atlas_reports", SUMMARY, manifest["warehouse"][SUMMARY.name]),
                                 ("statement_reports", STATEMENTS, current)):
            with path.open("rb") as stream:
                self.assertEqual(file_digest(stream, "sha256").hexdigest(), item["sha256"])
            db.read_parquet(str(path)).create_view(view)
        checks = silver.build(db)
        self.assertEqual(json.loads(json.dumps(checks)), checks)
        self.assertEqual([checks[k] for k in ("reports", "statements", "pairs", "cells")],
                         [86212, 86216, 86218, 2941625])
        self.assertEqual(checks["pairing"], dict(atlas_only=2, statement_only=6, same_id=82027,
                                                 different_id=4183))
        self.assertEqual([y["differing_amounts"] for y in checks["by_year"]],
                         [0, 0, 0, 0, 0, 0, 0, 2, 3, 2, 6, 7, 11, 34])
        self.assertEqual(db.execute("""SELECT worksheet, count(amount), count(text_value)
            FROM financial_cells GROUP BY 1 ORDER BY 1""").fetchall(),
            [("G2", 1165098, 68042), ("G3", 1330542, 377943)])
        self.assertEqual(db.execute("""SELECT count(*), sum(revenue), sum(service_income)
            FROM financial_pairs WHERE disposition='Included'""").fetchone(),
            (61603, 13486736186033, -244833263437))
        # Check selected physical G-2 and G-3 rows against the compressed source.
        # Counting lines in the original member is independent of the extractor.
        path, expected_hash, member = db.execute("""
            SELECT path, sha256, member FROM editions WHERE edition='hcris-2022'""").fetchone()
        rows = db.execute("""
            SELECT source_row, worksheet, line, col, amount FROM financial_cells
            WHERE edition='hcris-2022' AND report='800403' AND col='001'
              AND ((worksheet='G2' AND line IN ('01800','02702')) OR
                   (worksheet='G3' AND line BETWEEN '00100' AND '00500'))
            ORDER BY source_row""").fetchall()
        self.assertEqual([r[0] for r in rows], [7399690, 7399694, *range(7399703, 7399708)])
        self.assertEqual([r[-1] for r in rows[:2]], [1179340387, 1179340387])
        with (ROOT / path).open("rb") as stream:
            self.assertEqual(file_digest(stream, "sha256").hexdigest(), expected_hash)
        with ZipFile(ROOT / path) as archive, archive.open(member) as stream:
            start = rows[0][0]
            raw = list(islice(stream, start - 1, rows[-1][0]))
        for pos, sheet, line, col, value in rows:
            self.assertEqual(raw[pos-start].decode("ascii").strip(),
                             f"800403,{sheet}00000,{line},{col}00,{value}")
