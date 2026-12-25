"""Check the published dbt replay without requiring dbt or a private target."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline import dbt_replay as replay, financial_receipt, public_warehouse as public


class MaineDbtReplay(unittest.TestCase):
    def setUp(self):
        self.assets = {name: (replay.ROOT / name).read_bytes()
                       for name in (*replay.SOURCES, replay.FINANCE, replay.OUTPUT)}
        self.raw = self.assets[replay.OUTPUT]
        self.data = json.loads(self.raw[len(replay.PREFIX):-2])

    def test_public_receipt(self):
        self.assertEqual(replay.verify_public(self.assets), public.RELEASES["financial"])
        self.assertEqual(set(self.data), {"release", "dbt_version", "source_sha256", "sql"})
        self.assertTrue(self.raw.startswith(replay.PREFIX) and self.raw.endswith(b";\n"))
        self.assertNotRegex(self.data["sql"], r"read_parquet|\.\./|\{\{|\{%|\.parquet|\bmemory\b")
        self.assertLessEqual(len(self.data["sql"]), 16000)

    def test_source_release_and_result_are_individually_bound(self):
        for path in (*replay.SOURCES, replay.OUTPUT):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Changed dbt"):
                replay.verify_public({**self.assets, path: self.assets[path] + b" "})
        other = financial_receipt.decode(self.assets[replay.FINANCE])
        other["manifest"]["parents"]["medicare"] = "0" * 16
        swapped = financial_receipt.encode(other["manifest"], other["view"])
        with self.assertRaisesRegex(ValueError, "Different financial release"):
            replay.verify_public({**self.assets, replay.FINANCE: swapped})

    def test_reject_inconsistent_or_failed_build(self):
        meta = dict(adapter_type="duckdb", project_name="poa_se", invocation_id="build-a", dbt_version="1.12.0")
        model, test = "model.poa_se.maine_revenue", "test.poa_se.maine_worksheet"
        manifest = dict(metadata=meta, nodes={test: dict(depends_on=dict(nodes=[model]))})
        results = [dict(unique_id=model, status="success"), dict(unique_id=test, status="pass", failures=1)]
        with TemporaryDirectory() as directory:
            target = Path(directory)
            (target / "manifest.json").write_text(json.dumps(manifest))
            for invocation, error in (("build-b", "matching artifacts"), ("build-a", "zero failing")):
                run = dict(args=dict(which="build"), metadata=dict(meta, invocation_id=invocation), results=results)
                (target / "run_results.json").write_text(json.dumps(run))
                with self.subTest(invocation=invocation), self.assertRaisesRegex(ValueError, error):
                    replay.build(target, self.assets)

    @unittest.skipUnless((public.HOME / "manifest.json").is_file(), "Requires the Pages warehouse")
    def test_public_parquet_passes_and_one_dollar_change_fails(self):
        import duckdb

        replay.verify_public(self.assets)
        manifest = public.read_file(public.HOME, "manifest.json")
        self.assertEqual(sha256(manifest).hexdigest(), public.MANIFEST_SHA256)
        with duckdb.connect() as db:
            db.execute("CREATE SCHEMA warehouse")
            db.execute("SET schema='warehouse'")
            for table in json.loads(manifest)["tables"]:
                if table["name"] not in ("financial_reports", "financial_pairs", "financial_cells"):
                    continue
                paths = []
                for part in table["files"]:
                    data = public.read_file(public.HOME, part["name"])
                    self.assertEqual(sha256(data).hexdigest(), part["sha256"])
                    paths.append(str(public.HOME / part["name"]))
                db.read_parquet(paths).create_view(table["name"])
            sql = self.data["sql"]
            actual = db.execute(sql)
            self.assertEqual([col[0] for col in actual.description], ["report_id", "failure"])
            self.assertEqual(actual.fetchall(), [])
            control = replay.map_once(sql, "6783996949", "6783996950")
            self.assertEqual(db.execute(control).fetchall(), [("Maine", "Population or revenue changed")])
