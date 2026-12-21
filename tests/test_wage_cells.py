"""Offline controls for extraction by filing version and S-3 worksheet coordinate."""
from decimal import Decimal
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

import duckdb

from pipeline import wage_cells


class ScanTests(TestCase):
    def test_source_lines_explicit_zero_sublines_and_last_record(self):
        data = (b"5,G300000,00100,00100,100\r\n"
                b"6,S300002,01500,00400,112\r\n"
                b"5,S300002,01501,00400,0\r\n"
                b"5,S300002,01502,00500,21.06\r\n"
                b"5,S300003,00600,00300,-11.1\r\n"
                b"5,S300004,00400,00100,260")
        rows = list(wage_cells._scan(BytesIO(data), {"5"}, block=7))
        self.assertEqual([(r["nmrc"], r["part"], r["line"], r["col"], r["amount"]) for r in rows],
                         [(3, 2, 1501, 4, "0"), (4, 2, 1502, 5, "21.06"),
                          (5, 3, 600, 3, "-11.1"), (6, 4, 400, 1, "260")])

    def test_precision_and_coordinate_fail_closed(self):
        for raw in (b"0.001", b"1000000000000000000", b"", b"NaN", b"1e5", b"1,500"):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "precision"):
                list(wage_cells._scan(BytesIO(b"5,S300003,00600,00500," + raw), {"5"}))
        with self.assertRaisesRegex(ValueError, "coordinate"):
            list(wage_cells._scan(BytesIO(b"5,S300003,00600,00501,1"), {"5"}))

    def test_repeated_source_cell_is_not_summed(self):
        raw = b"5,S300003,00600,00400,2\n" * 2
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            list(wage_cells._scan(BytesIO(raw), {"5"}))


class WageCellJoinTests(TestCase):
    def setUp(self):
        self.db = duckdb.connect()
        self.addCleanup(self.db.close)
        self.db.execute("""
            CREATE TABLE wage_reports AS SELECT * FROM (VALUES
             ('ctearly','1','030001',20230101,20231231,1,10,100),
             ('hcris-2023','1','030001',20230101,20231231,2,20,101),
             ('ctearly','2','030001',20230102,20231231,3,20,110),
             ('ctearly','3','030002',20230101,20231231,4,30,120),
             ('hcris-2023','4','030002',20230101,20231230,5,30,120))
             AS t(edition,report,ccn,first_day,last_day,rpt_row,benefits,wages);
            CREATE TABLE wage_lineage AS SELECT 10+rpt_row AS puf_row, *,
                benefits*100 AS filed_benefits_cents, wages*100 AS filed_wages_cents,
                0 AS benefit_delta_cents, IF(report IN ('1','3'), -100, 0) AS wage_delta_cents
                FROM wage_reports WHERE edition='hcris-2023' OR report='3';
            CREATE TABLE editions AS SELECT edition,2023 AS year,'hash' AS sha256,2 AS bytes,
                 'path' AS path,'RPT' AS rpt,'NMRC' AS member FROM (SELECT DISTINCT edition FROM wage_reports);
            CREATE TABLE worksheet_cells AS SELECT edition,report,3 AS part,600 AS line,
                4 AS col,wages AS amount,rpt_row+5 AS nmrc FROM wage_reports""")

    def test_report_ids_repeat_across_editions_and_exact_periods_only(self):
        targets = wage_cells._reports(self.db)
        self.assertEqual(set(targets["ctearly"]), {"1", "3"})
        self.assertEqual(set(targets["hcris-2023"]), {"1"})
        self.assertEqual(targets["ctearly"]["1"][-1], 1)
        self.assertEqual(targets["hcris-2023"]["1"][-1], 2)

    def test_duplicate_early_period_is_blocked(self):
        self.db.execute("UPDATE wage_reports SET first_day=20230101 WHERE report='2'")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            wage_cells._reports(self.db)

    def test_exact_amounts_and_zeroes_survive_the_load(self):
        def example(item):
            rows = []
            for report, (_, _, _, source_row) in sorted(item["targets"].items()):
                wages = {1: "100", 2: "101", 4: "120"}[source_row]
                rows.append(dict(report=report, part=3, line=600, col=4, amount=wages, nmrc=source_row+5))
            rows.append(dict(report="1", part=2, line=1501, col=5, amount="0", nmrc=22))
            rows.append(dict(report="1", part=2, line=1502, col=5, amount="998812.19", nmrc=23))
            return rows

        with patch.object(wage_cells, "_read", side_effect=example):
            result = wage_cells.extract(self.db)
        self.assertEqual((result["reports"], result["cells"]), (3, 7))
        self.assertEqual([r["zeroes"] for r in result["editions"]], [1, 1])
        self.assertEqual(self.db.execute("SELECT sum(value) FROM wage_cells WHERE col=5").fetchone(),
                         (Decimal("1997624.38"),))

    def test_changed_amount_is_blocked(self):
        self.db.execute("UPDATE wage_lineage SET filed_wages_cents=0 WHERE report='1'")
        with self.assertRaisesRegex(ValueError, "lineage"):
            wage_cells._reports(self.db)

    def test_amount_and_locator_reconciliation(self):
        self.db.execute("""CREATE TABLE wage_cells AS SELECT edition,report,part,line,col,
            amount::DECIMAL(20,2) AS value,nmrc FROM worksheet_cells WHERE report IN ('1','3');
            INSERT INTO wage_cells VALUES ('ctearly','1',2,1501,5,21006.19,77)""")
        wage_cells._reconcile(self.db)
        self.assertEqual(self.db.execute("SELECT value FROM wage_cells WHERE col=5").fetchone(),
                         (Decimal("21006.19"),))
        self.db.execute("UPDATE wage_cells SET nmrc=99 WHERE edition='ctearly' AND report='1' AND col=4")
        with self.assertRaisesRegex(ValueError, "locators"):
            wage_cells._reconcile(self.db)
