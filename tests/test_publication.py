"""Checks for a charge reconciliation and provider-period publication joins."""
from decimal import Decimal
from unittest import TestCase

import duckdb

from pipeline.portable import assignment
from pipeline.publication import inspect, unique_periods, value, SQL, ROOT


class PublicationTests(TestCase):
    def test_component_and_complement(self):
        parts={"G2/01700/003":[4000500,1],"G2/01800/003":[2500000,2],
               "G2/02702/003":[1499500,3],"G2/02800/003":[8000000,4],
               "G2/01700/001":[4000500,5],"G2/02702/000":["description",6]}
        self.assertEqual(inspect(parts,8000000,4000000),("review",["G2/01700/003"]))
        self.assertEqual(inspect(parts,8000000,4000001),("tested",[]))
        self.assertEqual(inspect(parts,8000000,8000000),("tested",[]))
        self.assertEqual(inspect(parts,8000001,4000000)[0],"unreconciled")
        self.assertEqual(inspect(parts,None,4000000)[0],"outside")
        self.assertEqual(inspect({},8000000,4000000)[0],"insufficient_components")

    def test_markers(self):
        self.assertEqual(value("NA"),(None,"invalid"))
        self.assertEqual(value("."),(None,"missing"))
        self.assertEqual(value(Decimal(0)),(0,None))
        for bad in (None,"n/a",Decimal("0.50")):
            with self.assertRaises(ValueError):
                value(bad)

    def test_ambiguous_dates(self):
        with duckdb.connect() as db:
            db.sql("CREATE TABLE test AS SELECT '001234' ccn, 1 period_start, 2 period_end")
            self.assertEqual(unique_periods(db,"test"),1)
            db.sql("INSERT INTO test SELECT * FROM test")
            with self.assertRaises(ValueError):
                unique_periods(db,"test")

    def test_period_drives_link(self):
        with duckdb.connect() as db:
            db.sql("""CREATE TABLE published AS SELECT '001234' ccn, 'AZ' state, 2023 fiscal_year,
                    1 period_start, n period_end, 0 income, NULL::VARCHAR income_marker, 1 expenses,
                    2 charges, NULL::BIGINT revenue, 'invalid' revenue_marker FROM range(2,4) t(n);
                    CREATE TABLE screened AS SELECT '001234' ccn, 'AZ' state, 2022 file_year,
                    1 period_start, 2 period_end, 0 income, 1 expenses, 2 charges, 3 net,
                    '818' report, 5 rpt_row, 'tested' screen_status, NULL previous_signals""")
            db.execute((ROOT/SQL).read_text(encoding="utf8"))
            self.assertEqual(db.sql("SELECT income_check,revenue_check FROM publication ORDER BY period_end").fetchall(),
                             [("exact","invalid"),("unlinked","unlinked")])
            self.assertEqual(db.sql("SELECT records,linked,retained_exact FROM annual").fetchone(),(2,1,1))

    def test_coverage(self):
        d=assignment("publication-data.js")
        scan=d["scan"]
        self.assertEqual(sum(scan["counts"].values()),86216)
        self.assertEqual(scan["tested"],81551)
        self.assertEqual(scan["hits"],[dict(report="818621",keys=["G2/01700/003"])])
        self.assertEqual([y["fiscal_year"] for y in d["annual"]],list(range(2011,2025)))
        for k,n in (("records",64375),("linked",62610),("income_exact",61043),
                    ("revenue_exact",61124),("four_exact",60623),("retained",16),("retained_exact",15)):
            self.assertEqual(sum(y[k] for y in d["annual"]),n,k)
        self.assertEqual(d["annual"][-1]["check_income"],119470529885)
        for counts in d["coverage"].values():
            self.assertEqual(sum(counts.values()),64375)

    def test_annual_reconciliation(self):
        d=assignment("publication-data.js")["case"]
        a,b=d["years"]
        self.assertEqual([a["csv_row"],b["csv_row"]],[2086,196])
        self.assertEqual([a["publication"]["sheet_row"],b["publication"]["sheet_row"]],[2384,2385])
        self.assertEqual([a["tax"]["patient"],b["tax"]["patient"]],[148509683,158386722])
        self.assertEqual([a["tax"]["facility_row"],b["tax"]["facility_row"]],[749,770])
        self.assertEqual(a["cells"]["G2/00100/001"],[804839000,3746403])
        self.assertEqual(a["gross"]-a["charges"],804839001)
        self.assertEqual(a["income"]-d["delta"],11713386)
        self.assertEqual(b["gross"]-b["charges"],-401)
        for key,prior,latest,rate in (("asFiled",951165684,155764152,-83.6),("once",146326684,155764152,6.4),
                                      ("returns",148509683,158386722,6.7)):
            row=d["trends"][key]
            self.assertEqual((row["before"],row["after"]),(prior,latest))
            self.assertEqual(round(row["pct"],1),rate)
            self.assertAlmostEqual(row["pct"],(latest-prior)/prior*100,places=6)
