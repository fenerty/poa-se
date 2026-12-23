"""Presentation measures, source locators, and safeguards against false reversals."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

import duckdb

from pipeline import financial_gold as gold


ROOT = Path(__file__).resolve().parents[1]
ATLAS = ROOT / "data/releases/8444ff6172dc2394/reports.parquet"
STATEMENTS = ROOT / "data/raw/national/reports.parquet"
COVERAGE = (ROOT / "warehouse/financial_coverage.sql").read_text(encoding="utf-8")


class GoldTest(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(duckdb.connect(":memory:"))

    def _fixture(self):
        """The larger hospital loses 10%, the smaller one earns 60%."""
        self.db.execute("""
            CREATE TABLE financial_reports AS
            SELECT 2022 AS file_year, 'STH' AS kind, 'ME' AS state,
                   DATE '2021-10-01' AS starts, DATE '2022-09-30' AS ends, 10 AS beds, *
            FROM (VALUES ('200033', '800403', 1, 100,  40,  60,  65, 'Included'),
                         ('200009', '111111', 2, 500, 550, -50, -51, 'Included'),
                         ('200010', '222222', 3, 700, 100, 600, 600, 'Other hospital type')
            ) t(ccn, report_id, csv_record, revenue, expense, service_income, net_income, disposition);
            CREATE TABLE financial_pairs AS
            SELECT file_year, ccn, starts, ends, report_id AS atlas_id, csv_record,
                   CASE WHEN csv_record=2 THEN '999999' ELSE report_id END AS statement_id,
                   csv_record + 20 AS rpt_row, 'current' AS edition,
                   CASE WHEN csv_record=2 THEN 'different_id' ELSE 'same_id' END AS pairing,
                   csv_record=2 AS service_fields_differ, revenue AS net,
                   CASE WHEN csv_record=2 THEN 560 ELSE expense END AS expenses,
                   revenue - expenses AS service FROM financial_reports;
            CREATE TABLE financial_cells AS SELECT * FROM
                (VALUES ('current', '800403', 'G2', '01800', '001', 75,  'M', 1),
                        ('current', '800403', 'G2', '02702', '001', 75,  'M', 2),
                        ('current', '800403', 'G2', '02702', '003', 75,  'M', 3),
                        ('other',   '800403', 'G2', '02702', '001', 75,  'M', 4)
                ) t(edition, report, worksheet, line, col, amount, member, source_row);
            CREATE TABLE gold_publication AS SELECT 1 AS rank, 'id' AS publisher_id,
                '200033' AS ccn, 'A' AS label, 100 AS published_revenue, 10 AS beds,
                30 AS discharges, '800403' AS summary_id, '800403' AS worksheet_id,
                2 AS summary_row, 25 AS state_revenue, 87 AS state_b_page, 39 AS state_a_page;
        """)

    def test_ratio_of_totals_unchanged_membership_and_zero_boundary(self):
        self._fixture()
        self.db.execute(gold.SQL.read_text(encoding="utf-8"))
        self.assertEqual(self.db.sql("""SELECT reports, same_id, different_id, service_losses,
            net_losses, pooled_margin FROM financial_dashboard WHERE region='ME'""").fetchone(),
            (2, 1, 1, 1, 1, 10 / 600))
        self.assertEqual(self.db.sql("""SELECT reports, changed, atlas_margin, statement_margin,
            reversal FROM financial_comparisons""").fetchone(), (2, 1, 10 / 600, 0, False))
        self.assertEqual(self.db.sql("""SELECT scenario, reports, revenue, expense, service_income,
            service_losses, pooled_margin FROM financial_maine ORDER BY scenario""").fetchall(), [
                ("as_filed", 2, 600, 590, 10, 1, 10 / 600),
                ("count_once", 2, 525, 590, -65, 2, -65 / 525),
                ("omit_report", 1, 500, 550, -50, 1, -50 / 500)])

    def test_no_borrowed_cell_or_geographic_tie_break(self):
        self._fixture()
        # Another edition and the column 3 total both have the expected value.
        # Neither supplies a missing inpatient amount. A revenue tie even
        # outside Maine and outside eligibility prevents a unique match.
        self.db.execute("""
            UPDATE financial_cells SET amount = NULL WHERE source_row = 2;
            UPDATE financial_reports SET state = 'OH', revenue = 100 WHERE csv_record = 3;
        """)
        self.db.execute(gold.SQL.read_text(encoding="utf-8"))
        self.assertEqual(self.db.sql("SELECT count(*) FROM financial_maine").fetchone(), (0,))
        self.assertEqual(self.db.sql("SELECT count(*) FROM financial_ranking").fetchone(), (0,))

    @unittest.skipUnless(ATLAS.is_file() and STATEMENTS.is_file(), "Requires retained local Parquet")
    def test_retained_release_and_publication(self):
        for source in gold.sources():
            path = ROOT / source["path"]
            if not path.is_file():
                self.skipTest("Requires retained publication inputs")
            self.assertEqual(sha256(path.read_bytes()).hexdigest(), source["sha256"])
        # Exercise the shared period join and only the two cells from the
        # original projection, independent of the release writer.
        db = self.db
        db.read_parquet(str(ATLAS)).create_view("atlas_reports")
        db.read_parquet(str(STATEMENTS)).create_view("statement_reports")
        db.execute("CREATE TEMP TABLE financial_pairs AS SELECT *, 'test' AS edition FROM ("
                   + COVERAGE + ")")
        db.execute("""
            CREATE TEMP VIEW financial_reports AS FROM atlas_reports;
            CREATE TEMP VIEW financial_statements AS SELECT * EXCLUDE(cells), 'test' AS edition
                FROM statement_reports;
            CREATE TEMP TABLE financial_cells AS
            SELECT 'test' AS edition, report, 'G2' AS worksheet, split_part(j.key, '/', 2) AS line,
                   '001' AS col, (j.value ->> 0)::BIGINT AS amount, 'NMRC' AS member,
                   (j.value ->> 1)::INTEGER AS source_row
            FROM (SELECT * FROM statement_reports WHERE report='800403') s, json_each(s.cells) j
            WHERE j.key IN ('G2/01800/001', 'G2/02702/001');
        """)
        checks = gold.build(db)
        self.assertEqual(json.loads(json.dumps(checks))["lead_swing"], 999803288)
        self.assertEqual(db.sql("""SELECT rank, ccn, atlas_id, statement_id, summary_row,
            state_b_page FROM financial_ranking WHERE atlas_id <> statement_id ORDER BY rank""").fetchall(),
            [(2, "200009", "791705", "843226", 1972, 47), (9, "200001", "791264", "842201", 1897, None)])
        self.assertEqual(db.sql("""SELECT round(pooled_margin * 100, 2)
            FROM financial_maine ORDER BY scenario""").fetchall(), [(1.0,), (-19.83,), (-19.40,)])
        self.assertEqual(db.sql("""SELECT reports, round(atlas_margin * 100, 2),
            round(statement_margin * 100, 2) FROM financial_comparisons
            WHERE reversal""").fetchall(), [(248, 0.77, -0.66)])
        for table, order in gold.ORDER.items():
            self.assertEqual(db.sql(f"""SELECT count(*) FROM (SELECT {order} FROM {table}
                GROUP BY {order} HAVING count(*) > 1)""").fetchone(), (0,))
        db.execute("DELETE FROM financial_ranking WHERE rank = 10")
        with self.assertRaisesRegex(ValueError, "ranking coverage"):
            gold._validate(db, checks["ranking_total"])
