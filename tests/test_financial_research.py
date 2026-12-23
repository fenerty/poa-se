"""Independent controls for the Exhibit 3 warehouse projection."""
from decimal import Decimal
import json
from unittest import TestCase, skipUnless

import duckdb

from pipeline import financial_research as research


class ResearchTests(TestCase):
    def test_crosswalk_checks_each_row_in_context(self):
        mapping = research.inv.load(research.inv.LOCK)["exhibit"]
        # Synthetic labels match the reviewed shorthand, not the publisher text.
        text = "Exhibit 3\n" + "\n".join(
            f"{i} {name} (test) Sample, {state} Nonprofit {beds:,} $1,000 ${amount:.1f}m"
            for i, (_, name, state, beds, amount) in enumerate(mapping, 1))
        self.assertEqual(research._exhibit(text, mapping)[1][1], "050108")
        for edit in [text.replace("WI Nonprofit", "IL Nonprofit"),
                     text.replace("302.5m", "302.6m"),
                     text.replace("1,295", "1,296"),
                     text.replace("Norton", "Other"),
                     text.replace("10 Carle", "9 Carle")]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                research._exhibit(edit, mapping)
        with self.assertRaises(ValueError):
            research._exhibit(text, [mapping[0], *mapping[:-1]])

    def _fixture(self):
        db = self.enterContext(duckdb.connect())
        research._tables(db)
        # Same provider, period and report number. Distinguish both editions
        # and only use G-3 column 001. Line 23 is absent in the older release.
        db.execute("""
            CREATE TABLE financial_cells AS SELECT * FROM financial_history;
            INSERT INTO financial_exhibit VALUES
              (1, '050108', 'Fixture', 'CA', 200, 1000000, 'study', 5, 'test');
            INSERT INTO financial_research_editions (edition,edition_order)
              VALUES ('old',1), ('cms-2013',2);
            INSERT INTO financial_research_reports
              SELECT edition,'123','050108','2013-01-01','2013-12-31',10,'1','2014-01-01',200,70
              FROM financial_research_editions;
            INSERT INTO financial_history
              SELECT 'old','123','G3',l,'001',a,NULL,'nmrc',n
              FROM (VALUES ('00100',3000000,11), ('00200',1000000,12), ('00300',2000000,13),
                           ('00400',950001,14), ('00500',1049999,15)) v(l,a,n);
            INSERT INTO financial_cells SELECT * REPLACE ('cms-2013' AS edition)
              FROM financial_history;
            INSERT INTO financial_cells VALUES
              ('cms-2013','123','G3','02300','001',10,NULL,'nmrc',23),
              ('cms-2013','123','G2','02300','001',500,NULL,'nmrc',24),
              ('cms-2013','123','G3','02300','002',500,NULL,'nmrc',25),
              ('other','123','G3','02300','001',500,NULL,'nmrc',26);
        """)
        return db

    def test_edition_and_rounding(self):
        db = self._fixture()
        db.execute(research.SQL.read_text("utf-8"))
        rows = db.execute("""SELECT profit, matches, appropriations, appropriations_row
                             FROM financial_replication ORDER BY edition_order""").fetchall()
        self.assertEqual(rows, [(1049999, True, None, None), (1050009, False, 10, 23)])

    def test_explicit_zero_retains_locator(self):
        db = self._fixture()
        db.execute("UPDATE financial_cells SET amount=0 WHERE source_row=23")
        db.execute(research.SQL.read_text("utf-8"))
        self.assertEqual(db.execute("""SELECT profit, appropriations, appropriations_row
            FROM financial_replication WHERE edition='cms-2013'""").fetchone(), (1049999, 0, 23))

    def test_incomplete_or_ambiguous_cells_cannot_score(self):
        for statement in (
            "DELETE FROM financial_cells WHERE line='00300'",
            "UPDATE financial_cells SET amount=NULL WHERE source_row=23",
            "INSERT INTO financial_cells SELECT * FROM financial_cells WHERE source_row=13",
        ):
            with self.subTest(statement=statement):
                db = self._fixture()
                db.execute(statement)
                db.execute(research.SQL.read_text("utf-8"))
                self.assertEqual(db.execute("""SELECT profit, matches FROM financial_replication
                                            ORDER BY edition_order""").fetchall(),
                                 [(1049999, True), (None, None)])


@skipUnless((research.ROOT / "data/raw/national/reports.parquet").exists()
            and all((research.ROOT / r["path"]).exists() for r in
                    [*research.sources(), research._fy2013("config/worksheet.lock.json")]),
            "Requires the retained Exhibit 3 files and national projection")
class ResearchReplayTests(TestCase):
    def test_four_archives_against_prior_release(self):
        db = self.enterContext(duckdb.connect())
        projection = research.ROOT / "data/raw/national/reports.parquet"
        db.read_parquet(str(projection)).create_view("reports")
        # Unnest the current edition independently of the warehouse builder.
        db.execute("""
            CREATE TABLE financial_statements AS
            SELECT * EXCLUDE (cells), 'cms-2013' AS edition FROM reports WHERE year=2013;
            CREATE TABLE financial_cells AS
            SELECT 'cms-2013' AS edition, report, 'G3' AS worksheet, split_part(j.key,'/',2) AS line,
                   '001' AS col, (j.value->>0)::BIGINT AS amount, NULL::VARCHAR AS text_value,
                   'HOSP10_2013_nmrc.csv' AS member, (j.value->>1)::INTEGER AS source_row
            FROM (SELECT report, cells FROM reports WHERE year=2013) r, json_each(r.cells) j
            WHERE j.key LIKE 'G3/%/001';
        """)
        checks = research.build(db)
        self.assertEqual(checks["matches"], [10, 9, 7, 7])
        self.assertEqual(checks["history_cells"], 156)
        selected = json.loads(research.inv.OUTPUT.read_bytes().split(b" = ", 1)[1].strip()[:-1])
        reference = []
        for i, row in enumerate(selected["paper"]["rows"], 1):
            for j, archive in enumerate(row["versions"], 1):
                cells = archive["cells"]
                reference.append((i, j, row["ccn"], archive["report"], archive["rpt"],
                                  int(Decimal(str(row["amount"])) * 1_000_000),
                                  archive["profit"], archive["match"], cells["3"][1],
                                  cells["4"][1], cells.get("23", [None, None])[1]))
        query = """SELECT exhibit_row, edition_order, ccn, report, rpt_row, published_dollars,
                          profit, matches, net_row, expenses_row, appropriations_row
                   FROM financial_replication ORDER BY exhibit_row, edition_order"""
        self.assertEqual(db.execute(query).fetchall(), reference)
        db.execute("""UPDATE financial_research_reports SET period_end=period_end-1
                      WHERE edition='nber-2015-7' AND ccn='520087'""")
        with self.assertRaisesRegex(ValueError, "Historical period"):
            research._check_periods(db)
