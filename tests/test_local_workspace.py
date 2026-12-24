"""Exercise the opt-in catalog on loopback, without starting a persistent service."""
from http.client import HTTPConnection
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import duckdb

from pipeline import local_workspace as workspace


class SessionChecks(unittest.TestCase):
    """Use a tiny table even in a source-only checkout."""

    @classmethod
    def setUpClass(cls):
        folder = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.path = Path(folder) / "session.duckdb"
        with duckdb.connect(str(cls.path)) as db:
            db.execute("CREATE SCHEMA warehouse")
            db.execute("CREATE TABLE warehouse.numbers AS SELECT i FROM range(201) t(i)")
        metadata = {"release": "small", "tables": []}
        cls.http = cls.enterClassContext(workspace.server(cls.path, metadata))
        thread = threading.Thread(target=cls.http.serve_forever)
        thread.start()
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(cls.http.shutdown)

    def request(self, name, body=None, prefix=None, **headers):
        prefix = self.http.prefix if prefix is None else prefix
        method = "GET" if body is None else "POST"
        conn = HTTPConnection("127.0.0.1", self.http.server_port, timeout=10)
        try:
            conn.request(method, prefix + name, body=body, headers=headers)
            response = conn.getresponse()
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
            return response.status, response.read()
        finally:
            conn.close()

    def test_local_assets_and_origin(self):
        code, body = self.request("site/catalog.html")
        self.assertEqual(code, 200)
        self.assertLess(body.index(b"local-meta.js"), body.index(b"catalog.js"))
        for file in (b"catalog-data.js", b"sql-wasm-inline.js", b"catalog-engine.js"):
            self.assertNotIn(file, body)
        self.assertTrue(self.request("site/local-meta.js")[1].startswith(b"window.POA_LOCAL = "))
        bundle = self.request("site/workspace-files.js?v=workspace1")[1]
        from pipeline import workspace as files
        for entry in json.loads(bundle[len(files.PREFIX):-2]):
            self.assertIn(entry["path"], files.FILES)
            self.assertEqual(self.request(entry["path"]), (200, entry["text"].encode("utf-8")))
        self.assertEqual(self.request("site/local-meta.js", prefix="/wrong/")[0], 404)
        self.assertEqual(self.request("site/catalog.js", Host="outside.invalid")[0], 404)
        for forbidden in ("../PLAN.md", "site/../PLAN.md", "site/%2e%2e/PLAN.md",
                          "pipeline/agent_review.py", "site/query", "session.duckdb"):
            self.assertEqual(self.request(forbidden)[0], 404)

    def test_post_and_request_bounds(self):
        origin = "http://" + self.http.host
        query = workspace.encode({"sql": "SELECT sum(i) AS n FROM warehouse.numbers"})
        headers = {"Content-Type": "application/json"}
        for incoming in (headers, dict(headers, Origin="https://outside.invalid")):
            self.assertEqual(self.request("site/query", query, **incoming)[0], 403)
        headers["Origin"] = origin
        for bad in (b"[]", b"{", b"{}", b"x" * (workspace.MAX_POST + 1),
                    workspace.encode({"sql": "a" * 16_001})):
            self.assertEqual(self.request("site/query", bad, **headers)[0], 400)
        self.assertEqual(self.request("site/query", query, Origin=origin)[0], 400)
        with self.http.capacity:
            self.assertEqual(self.request("site/query", query, **headers)[0], 429)
        code, data = self.request("site/query", query, **headers)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(data)["rows"], [[20100]])

    def test_parser_and_access(self):
        settings = workspace.select(self.path, """SELECT current_setting('lock_configuration'),
            current_setting('enable_external_access'), current_setting('autoinstall_known_extensions'),
            current_setting('autoload_known_extensions'), current_setting('python_enable_replacements')""")
        self.assertEqual(settings["rows"], [[True, False, False, False, False]])
        for statement in ("SELECT 1; SELECT 2", "DROP TABLE warehouse.numbers", "INSTALL httpfs",
                          "SET enable_external_access=true", "PRAGMA version", "ATTACH ':memory:' AS x",
                          "WITH a AS (SELECT 1) DELETE FROM warehouse.numbers",
                          "SELECT * FROM read_csv_auto('unavailable.csv')",
                          "SELECT * FROM range(1) AS t(i), (SELECT " + ",".join(["1"] * 50) + ")"):
            with self.subTest(statement=statement), self.assertRaises((ValueError, duckdb.Error)):
                workspace.select(self.path, statement)
        self.assertEqual(workspace.select(self.path, "SELECT count(*) FROM warehouse.numbers")["rows"], [[201]])

    def test_display_bounds_and_values(self):
        data = workspace.select(self.path, "-- rows\nWITH a AS (SELECT * FROM warehouse.numbers) SELECT * FROM a ORDER BY i")
        self.assertTrue(data["more"])
        self.assertEqual(data["rows"], [[i] for i in range(200)])
        values = workspace.select(self.path, """SELECT '000123' AS id, NULL AS val, 0 AS val,
            ';' AS semicolon, 9007199254740993 AS large, 0.12345678901234567891 AS exact""")
        self.assertFalse(values["more"])
        self.assertEqual(values["fields"][1:3], ["val", "val"])
        self.assertEqual(values["rows"], [["000123", None, 0, ";", "9007199254740993", "0.12345678901234567891"]])

    def test_worker_deadline(self):
        # Shorten the production deadline and exercise actual process teardown.
        with patch.object(workspace, "TIMEOUT", 0.05):
            result = workspace.run_query(self.path, "SELECT sum(sin(i)) FROM range(1000000000) t(i)")
        self.assertIn("Stopped", result["error"])


@unittest.skipUnless(all((workspace.ROOT / path).is_dir() for path in (
                     "data/inpatient/fe51b73094277b21", "data/outpatient/bronze", "data/psps",
                     "data/benchmark/bronze", "data/enrollment", "data/geography")),
                     "Requires the private warehouse and all its parents")
class WarehouseChecks(unittest.TestCase):
    def test_only_reconciled_products_are_queryable(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.duckdb"
            data = workspace.materialize(path)
            self.assertEqual(data["release"], "fe51b73094277b21")
            self.assertEqual(len(data["tables"]), 53)
            self.assertEqual(sum(t["count"] for t in data["tables"]), 12_327_138)
            # The local schema retains the five fields withheld from Pages.
            self.assertEqual(sum(len(t["columns"]) for t in data["tables"]), 815)
            activity = next(t for t in data["tables"] if t["name"] == "joint_activity")
            self.assertEqual(set(activity["parents"]), {"warehouse.inpatient_geo", "warehouse.outpatient_geo"})
            names = {"warehouse." + t["name"] for t in data["tables"]}
            for t in data["tables"]:
                self.assertEqual(t["schema"], "warehouse")
                self.assertTrue(set(t["parents"]) <= names)
                self.assertEqual(len(t["rows"]), min(t["count"], 5))
                self.assertEqual(len(t["columns"]), len(t["rows"][0]))
            loaded = workspace.select(path, """SELECT table_schema || '.' || table_name
                FROM information_schema.tables WHERE table_schema = 'warehouse' AND table_type = 'BASE TABLE'""")
            self.assertEqual({row[0] for row in loaded["rows"]}, names)
            self.assertEqual(workspace.select(path, """SELECT count(*) FROM information_schema.tables
                WHERE table_schema != 'warehouse' OR table_type != 'BASE TABLE'""")["rows"], [[0]])
            self.assertEqual(workspace.run_query(path, """SELECT count(*), sum(discharges),
                count(*) FILTER (WHERE fiscal_status='aligned') FROM warehouse.inpatient_finance""")["rows"],
                             [[38594, 102841783, 14825]])
            self.assertEqual(workspace.select(path, """SELECT reports, service_losses, round(pooled_margin*100,2)
                FROM warehouse.financial_dashboard WHERE region='ME' AND kind='STH' AND file_year=2022""")["rows"],
                             [[17, 16, 1.0]])
            self.assertEqual(workspace.select(path, """SELECT code, units FROM warehouse.joint_activity
                WHERE year=2024 AND geo_level='National' ORDER BY code""")["rows"],
                             [["27130", 112568], ["27447", 204851], ["470", 64419], ["522", 42552]])
            self.assertEqual(workspace.select(path, """SELECT sum(submitted), sum(suppressed)
                FROM warehouse.claims_psps WHERE year=2024 AND setting='ASC'""")["rows"], [[70455, 945]])
            self.assertEqual(workspace.select(path, """SELECT count(score), count(low_estimate)
                FROM warehouse.quality_intervals
                WHERE measure='COMP_HIP_KNEE' AND revision='2026-09-30'""")["rows"], [[1706, 0]])
            self.assertEqual(workspace.select(path, """SELECT actual_pc, standardized_pc
                FROM warehouse.medicare_geography
                WHERE year=2024 AND geography='CA'""")["rows"], [[17054.45, 13253.86]])
        self.assertFalse(path.exists())
