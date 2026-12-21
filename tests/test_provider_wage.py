"""Protect exact wage-file joins, filing vintages and fractional dollar evidence."""
from copy import deepcopy
from io import BytesIO
from unittest import TestCase, skipUnless
from zipfile import ZipFile

import duckdb

from pipeline import medicare, provider_wage as wage


class WageExceptions(TestCase):
    def test_cents_are_never_rounded_to_whole_dollars(self):
        self.assertEqual(wage._hundredths("8923123.52"), 892312352)
        with self.assertRaises(ValueError):
            wage._hundredths("8923123.521")

    def test_only_a_full_reconciliation_explains_revision(self):
        start = dict(first_day="2023-01-01", last_day="2023-12-31", created="2024-07-10",
                     mac="12001", name="Single provider", benefits_cents=100, other_cents=20,
                     salary_cents=480, wages_cents=600, dietary_cents=0, dietary_hours="0.00",
                     hours_hundredths=2000)
        after = dict(start, salary_cents=537, wages_cents=657, dietary_cents=57,
                     hours_hundredths=2020, dietary_hours="0.20")
        history = [start, after, dict(after)]
        self.assertEqual(wage._revision(history), 57)
        for k, v in (("dietary_cents",56), ("mac","01011"), ("dietary_hours","0.21"),
                     ("last_day","2023-12-10"), ("benefits_cents",101)):
            with self.subTest(k=k), self.assertRaises(ValueError):
                changed = deepcopy(history)
                changed[1][k] = changed[2][k] = v
                wage._revision(changed)
        with self.assertRaisesRegex(ValueError, "post-January"):
            wage._revision([start, start, after])

    def test_same_dollars_do_not_override_period_or_contractor(self):
        with duckdb.connect() as db:
            db.execute("""CREATE TABLE wage_reports AS SELECT * FROM (VALUES
                ('ctearly','early','050757','1',DATE '2023-01-01',DATE '2023-12-31',1,43,44,6,10,DATE '2024-07-03'),
                ('hcris-2023','current','050757','2',DATE '2023-01-01',DATE '2023-12-10',2,17,20,6,10,DATE '2026-08-05')
            ) AS r(edition,vintage,ccn,report,first_day,last_day,rpt_row,row5,row6,benefits,wages,created)""")
            raw = BytesIO()
            with ZipFile(raw, "w") as z:
                z.writestr("test_rpt.csv", "1,4,050757,,,,,,,,,01011\n")
            first = dict(first_day="2023-01-01", last_day="2023-12-31", created="2024-07-03",
                         benefits_cents=600, wages_cents=1000, mac="01011")
            early, latest = wage._filings(db,"050757",first,raw)
            self.assertEqual((early["days"],latest["days"]), (365,344))
            with self.assertRaisesRegex(ValueError,"contractor"):
                wage._filings(db,"050757",dict(first,mac="1011"),raw)
            with self.assertRaises(ValueError):
                wage._filings(db,"050757",dict(first,last_day="2023-12-10"),raw)
            db.execute("INSERT INTO wage_reports SELECT * FROM wage_reports WHERE edition='ctearly'")
            with self.assertRaises(ValueError):
                wage._filings(db,"050757",first,raw)

    @skipUnless((medicare.HOME/"selected.json").exists(), "Full Medicare workspace")
    def test_local_wage_exceptions_conserve_both_rows(self):
        with duckdb.connect() as db:
            medicare.attach(db)
            result = wage.build(db)
            self.assertEqual(result["count"], 2)
            ca, pa = result["cases"]
            self.assertEqual(ca["ownership"]["buyer_ccn"], "050025")
            self.assertEqual(ca["termination"], ca["ownership"]["effective"])
            self.assertLess(pa["termination"], pa["early"]["first_day"])
            self.assertEqual((ca["qies_row"],pa["qies_row"]),(1345,9376))
            self.assertIsNone(pa["early"]["detail"]["dietary_cents"])
            self.assertEqual(pa["early"]["detail"]["contractor"], "12001")
            self.assertEqual(pa["history"][0]["dietary_cents"], 0)
            self.assertEqual(pa["history"][0]["wages_cents"], 854150500)
            self.assertEqual(pa["history"][-1]["dietary_cents"], 38161852)
            self.assertEqual(db.sql("""SELECT ccn, wages_cents, delta_cents, adjusted_cents
                FROM wage_exceptions ORDER BY ccn""").fetchall(),
                [("050757",6261920900,0,6038467709), ("390081",892312352,38161852,892056882)])
            self.assertEqual(db.sql("""SELECT count(*) FROM wage_exceptions
                JOIN identity_checks USING (ccn, first_day, last_day)""").fetchone()[0], 0)
