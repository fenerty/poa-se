"""Offline revision tests, with no dependency on external downloads."""
from datetime import date
import io
import json
import unittest
from unittest.mock import patch

import duckdb
from pipeline import revisions as r


class Tests(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect(config={"threads": "1"})
        self.addCleanup(self.db.close)
        schema = ", ".join(f'"{k}" {v}' for k, v in r.TYPES.items() if k == "rpt_row" or not k.endswith("_row"))
        for table in ("archive", "latest"):
            self.db.execute(f"CREATE TABLE {table} ({schema})")

    def insert(self, table, report, **changes):
        row = dict(year=2016, report=report, ccn="012345", begin=date(2015, 10, 1), end=date(2016, 9, 30),
                   status="1", processed=date(2017, 1, 1), rpt_row=1, gross=200, allowances=100, net=100,
                   expenses=101, service=-1, other_income=None, other_expense=None, income=-1, beds=20)
        row.update(changes)
        self.db.execute(f"INSERT INTO {table} VALUES ({','.join('?' for _ in row)})", list(row.values()))

    def test_versions_and_zero(self):
        self.insert("archive", "1")
        self.insert("latest", "2", status="3", expenses=100, service=0, income=0, other_income=0)
        r.compare(self.db)
        got = self.db.execute("""SELECT id_changed,status_changed,comparable,loss_flip,sign_flip,
            completeness_changed,old_margin,margin_delta,income_flip FROM comparisons""").fetchone()
        self.assertEqual(got, (True, True, True, True, False, True, -1, 1, True))

    def test_changed_amounts_on_same_id_and_invalid_arithmetic(self):
        self.insert("archive", "1")
        self.insert("latest", "1", service=999999)
        r.compare(self.db)
        self.assertEqual(self.db.execute("""SELECT id_changed,financial_changed,comparable,loss_flip,
             margin_delta,service_delta FROM comparisons""").fetchone(), (False, True, False, None, None, 1000000))

    def test_competing_periods_have_no_fanout(self):
        for i in range(2):
            self.insert("archive", str(i))
        for i in range(3):
            self.insert("latest", str(i + 3))
        r.compare(self.db)
        self.assertEqual(self.db.execute("""SELECT match,count(*),count(report),count(old_report),
            count(id_changed),count(net_delta) FROM comparisons GROUP BY match""").fetchall(),
            [("ambiguous", 5, 3, 2, 0, 0)])

    def test_shifted_date_not_reconciled_by_same_id(self):
        self.insert("archive", "1")
        self.insert("latest", "1", end=date(2016, 9, 29))
        r.compare(self.db)
        self.assertEqual(self.db.execute("SELECT match FROM comparisons ORDER BY match").fetchall(),
                         [("added",), ("withdrawn",)])

    def test_duplicate_report(self):
        self.insert("archive", "1")
        self.insert("archive", "1")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            r.compare(self.db)

    def test_record_boundaries(self):
        raw = (b"9,G300000,00100,00100,4000000001\r\n9,G300000,02400,00100,100\n"
               b"9,G300000,00500,00100,-93\n9,S300001,01400,00200,0")
        for n in (1, 4, 15, 1024):
            self.assertEqual(list(r.amounts(io.BytesIO(raw), n)),
                             [("9", "gross", 4000000001, 1), ("9", "service", -93, 3), ("9", "beds", 0, 4)])

    def test_no_network_during_verification(self):
        with patch.object(r.urllib.request, "urlopen") as fetch:
            with self.assertRaises(ValueError):
                r.run(fetch=True, verify=True)
            fetch.assert_not_called()

    @unittest.skipUnless((r.ROOT / r.OUTPUT).exists(), "Local revision comparison required")
    def test_real_revisions(self):
        lock = json.loads((r.ROOT / r.LOCK).read_bytes())
        r.verify_file(r.OUTPUT, lock["output"])
        self.db.read_parquet(str(r.ROOT / r.OUTPUT)).create("comparisons")
        self.assertEqual(r.counts(self.db), lock["counts"])
        self.assertEqual(self.db.execute("""SELECT old_report,report,old_beds,beds,service_delta,financial_changed
            FROM comparisons WHERE year=2014 AND ccn='050327'""").fetchone(),
            ("621835", "742827", 746, 323, 0, False))
        self.assertEqual(self.db.execute("SELECT count(*) FROM comparisons WHERE year=2022 AND old_report IS NOT NULL")
                         .fetchone()[0], 57)
