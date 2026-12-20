"""No external network, production files or active snapshot required."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import duckdb
from pipeline import financial_monitor as monitor


class Response(io.BytesIO):
    def __init__(self, url, data, size, modified):
        super().__init__(data)
        self.url = url
        self.status = 200
        self.headers = {"Content-Length": str(size), "Last-Modified": modified}

    def geturl(self):
        return self.url


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(monitor, "ROOT", self.root))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.get = self.enterContext(patch.object(monitor, "urlopen", side_effect=self.request))
        self.pins = {}
        for year in range(2011, 2025):
            url = monitor.ORIGIN + f"HOSP10FY{year}.ZIP"
            body = str(year).encode()
            self.pins[url] = dict(year=year, url=url, sha256=sha256(body).hexdigest(), bytes=len(body),
                                  last_modified="Mon, 05 Oct 2026 23:47:58 GMT")
        self.lock = self.root / monitor.LOCK
        self.lock.parent.mkdir()
        self.original = json.dumps(dict(editions=list(self.pins.values()))).encode()
        self.lock.write_bytes(self.original)
        self.report = self.root / monitor.LATEST

    def request(self, req, timeout):
        pin = self.pins[req.full_url]
        return Response(req.full_url, str(pin["year"]).encode(), pin["bytes"], pin["last_modified"])

    def test_cheap_observation(self):
        self.assertEqual(monitor.main([]), 0)
        head = json.loads(self.report.read_bytes())
        self.assertEqual((head["mode"], head["checked"], head["hashes_verified"]), ("head", 14, 0))
        self.assertEqual(head["downloaded_bytes"], 0)
        self.assertTrue(all(row["sha256"] is None for row in head["editions"]))
        self.assertEqual({c.args[0].get_method() for c in self.get.call_args_list}, {"HEAD"})
        self.assertEqual(self.lock.read_bytes(), self.original)
        self.assertEqual({p for p in self.root.rglob("*") if p.is_file()}, {self.lock, self.report})

    def test_headers_change_or_missing(self):
        def respond(req, timeout):
            res = self.request(req, timeout)
            if "2024" in res.url:
                res.headers.pop("Content-Length")
            if "2011" in res.url:
                res.headers["Last-Modified"] = "Mon, 19 Oct 2026 23:47:58 GMT"
            return res

        self.get.side_effect = respond
        self.assertEqual(monitor.main([]), 2)
        head = json.loads(self.report.read_bytes())
        self.assertEqual(head["changed_years"], [2011, 2024])
        self.assertEqual(head["editions"][0]["changes"], ["last_modified"])
        self.assertEqual(head["editions"][-1]["changes"], ["bytes"])

    def test_same_size_revision_only_detected_by_full_hash(self):
        def respond(req, timeout):
            res = self.request(req, timeout)
            if "2023" in res.url:
                res.write(b"new!")
                res.seek(0)
            return res

        self.get.side_effect = respond
        self.assertEqual(monitor.main([]), 0)
        self.assertEqual(monitor.main(["--full"]), 2)
        check = json.loads(self.report.read_bytes())
        self.assertEqual((check["downloaded_bytes"], check["hashes_verified"]), (56, 13))
        self.assertEqual(check["changed_years"], [2023])
        self.assertEqual(check["editions"][-2]["changes"], ["sha256"])
        self.assertEqual(self.lock.read_bytes(), self.original)

    def test_partial_and_failed_checks(self):
        def respond(req, timeout):
            if "2023" in req.full_url:
                raise TimeoutError("private response detail")
            res = self.request(req, timeout)
            if "2024" in req.full_url:
                res.truncate(2)
            return res

        self.get.side_effect = respond
        self.assertEqual(monitor.main(["--full"]), 1)
        check = json.loads(self.report.read_bytes())
        self.assertEqual((check["checked"], check["hashes_verified"]), (12, 12))
        self.assertNotIn("private", self.report.read_text())
        self.assertEqual(self.lock.read_bytes(), self.original)

    def test_unexpected_url_fails_before_network(self):
        self.lock.write_bytes(self.original.replace(b"downloads.cms.gov", b"example.invalid"))
        self.assertEqual(monitor.main([]), 1)
        self.get.assert_not_called()

    def candidate(self, mutation):
        current = self.root / monitor.CURRENT
        current.parent.mkdir(parents=True)
        revised = self.root / "candidate.parquet"
        with duckdb.connect() as db:
            db.execute("""CREATE TABLE reports AS SELECT y AS year, (y+600000)::VARCHAR AS report,
                '010001' AS ccn, make_date(y,1,1) AS "begin", make_date(y,12,31) AS "end",
                '1' AS status, make_date(y+1,6,1) AS processed, 1 AS rpt_row,
                120 AS gross, 20 AS allowances, 100 AS net, 90 AS expenses, 10 AS service,
                1 AS other_income, NULL::INTEGER AS other_expense, 11 AS income, 20 AS beds
                FROM range(2011,2025) t(y)""")
            db.execute("UPDATE reports SET expenses=110, service=-10, income=-9 WHERE year=2011")
            db.table("reports").to_parquet(str(current))
            if mutation:
                db.execute(mutation)
            db.table("reports").to_parquet(str(revised))
        raw = current.read_bytes()
        pin = dict(path=monitor.CURRENT.as_posix(), bytes=len(raw), sha256=sha256(raw).hexdigest())
        (self.root / monitor.PIN).write_text(json.dumps(dict(current=pin)), encoding="utf8")
        return current, revised

    def test_local_revisions_include_recent_years(self):
        current, revised = self.candidate("""
            UPDATE reports SET other_expense=0 WHERE year=2022;
            UPDATE reports SET net=90, service=0, income=1, allowances=30 WHERE year=2023;
            UPDATE reports SET report='929999',status='5',net=80,service=-10,income=-9,allowances=40
              WHERE year=2024;
        """)
        immutable = {p: p.read_bytes() for p in (current, revised, self.root / monitor.PIN)}
        result = monitor.candidate(revised)
        self.assertEqual(result["status"], "review")
        self.assertEqual(len(result["annual"]), 14)
        totals = result["total"]
        self.assertEqual([totals[k] for k in ("paired", "id_changed", "status_changed", "financial_changed",
                                             "completeness_changed", "dollar_changed")], [14, 1, 1, 3, 1, 2])
        self.assertEqual((totals["service_delta"], totals["service_absolute_delta"]), (-30, 30))
        self.assertEqual([totals[k] for k in ("loss_flip", "sign_flip", "income_flip", "income_sign_flip")],
                         [1, 1, 1, 1])
        self.assertEqual(result["annual"][-1]["sign_flip"], 1)
        self.assertEqual(result["examples"][0]["candidate_report"], "929999")
        self.assertEqual(monitor.main(["--against", str(revised)]), 2)
        self.assertEqual(monitor.main(["--compare", str(current)]), 0)
        self.assertFalse(self.report.exists())
        self.assertEqual(immutable, {p: p.read_bytes() for p in immutable})
        self.get.assert_not_called()

    def test_different_periods_and_ambiguity_are_never_paired(self):
        _, revised = self.candidate("""
            UPDATE reports SET "begin"=make_date(2023,2,1) WHERE year=2023;
            INSERT INTO reports SELECT * REPLACE ('939999' AS report) FROM reports WHERE year=2024;
        """)
        counts = monitor.candidate(revised)["total"]
        self.assertEqual([counts[k] for k in ("paired", "added", "withdrawn", "ambiguous_rows")], [12, 1, 1, 3])
        self.assertEqual((counts["current_rows"], counts["candidate_rows"]), (14, 15))
        self.get.assert_not_called()

    def test_missing_year_or_modified_baseline_fails(self):
        current, revised = self.candidate("DELETE FROM reports WHERE year=2024")
        with self.assertRaisesRegex(ValueError, "years"):
            monitor.candidate(revised)
        current.write_bytes(b"invalid local input")
        self.assertEqual(monitor.main(["--against", str(revised)]), 1)
        self.get.assert_not_called()

    def test_crossing_zero_is_distinct_from_crossing_into_loss(self):
        _, revised = self.candidate("""
            UPDATE reports SET expenses=100, service=0, income=0 WHERE year=2011;
            UPDATE reports SET expenses=110, service=-10, income=-9 WHERE year=2023;
        """)
        summary = monitor.candidate(revised)["total"]
        self.assertEqual((summary["loss_flip"], summary["sign_flip"]), (2, 1))
        self.assertEqual((summary["income_flip"], summary["income_sign_flip"]), (2, 1))
        self.assertEqual(summary["margin_5pp"], 2)
        self.get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
