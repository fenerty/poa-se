"""Exercise the Pages boundary without requiring a private release checkout."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline import financial_receipt, inpatient_receipt, pages


class PagesEdition(unittest.TestCase):
    def setUp(self):
        parents = dict(financial="financial", claims="claims")
        manifest = dict(**parents, schema=1, view_sha256=sha256(b"{}").hexdigest())
        release = financial_receipt.fingerprint(manifest)
        selector = inpatient_receipt.script(inpatient_receipt.PREFIX, dict(id=release, manifest=manifest, view={}))
        self.portable = {
            **{name: (pages.datavibes.ROOT / name).read_bytes()
               for name in (pages.datavibes.JS, pages.datavibes.CSS, pages.datavibes.LOCK,
                            pages.dbt_replay.OUTPUT, pages.dbt_replay.FINANCE, *pages.dbt_replay.SOURCES)},
            "START.html": b"offline", "READ ME.txt": b"offline",
            "site/catalog.html": (
                b'<head><script defer src="catalog-data.js?v=b8ffc6c5"></script>'
                b'<script defer src="vendor/sql-wasm-inline.js"></script>'
                b'<script defer src="catalog-engine.js"></script>'
                b'<script defer src="offline-metrics.js"></script>'
                b'<script defer src="duckdb.js?v=1"></script></head>'
            ),
            "site/financial.html": b"<head></head>",
            "site/claims.html": b"<head></head>",
            "site/paired.html": b"<head></head>",
            **{"site/" + name.decode(): b"offline only" for name in pages.SNAPSHOT},
            "site/vendor/sql-js-license.md": b"license",
            "site/inpatient-release.js": selector,
            "site/warehouse-client.js": pages.public_warehouse.MANIFEST_SHA256.encode(),
            "site/duckdb.js": " ".join(pages.duckdb_wasm.PINS.values()).encode(),
        }
        self.part = "inpatient_service-2014-0123456789abcdef.parquet"
        self.meta = dict(**parents, release=release, tables=[dict(files=[dict(name=self.part)])])
        self.warehouse = {"manifest.json": json.dumps(self.meta).encode(), self.part: b"projection"}
        self.runtime = {name: b"module" for name in pages.RUNTIME}

    def assemble(self):
        return pages.assemble(self.portable, self.warehouse, self.runtime)

    def test_hosted_only_and_checksums(self):
        edition = self.assemble()
        self.assertIn(pages.META, edition["site/catalog.html"])
        self.assertNotIn(pages.META, self.portable["site/catalog.html"])
        self.assertEqual(edition[pages.WAREHOUSE + self.part], b"projection")
        self.assertEqual(edition[pages.ENGINE + "duckdb-eh.wasm.gz"], b"module")
        self.assertTrue({"START.html", "READ ME.txt"}.isdisjoint(edition))
        self.assertIn(b'<base href="./site/financial.html">', edition["index.html"])
        self.assertEqual(json.loads(edition.pop("checksums.json")),
                         {path: sha256(data).hexdigest() for path, data in edition.items()})

    def test_only_duckdb_is_published(self):
        template = self.portable["site/catalog.html"]
        hosted = pages.hosted_catalog(template)
        edition = self.assemble()
        for name in pages.SNAPSHOT:
            self.assertNotIn("site/"+name.decode(), edition)
            self.assertNotIn(name, hosted)
        for page in ("index.html", "site/financial.html", "site/paired.html", "site/catalog.html"):
            self.assertEqual(pages.CLIENT in edition[page], page == "site/catalog.html")
            self.assertIn(pages.META, edition[page])
            self.assertNotIn(b"catalog-engine.js", edition[page])
        self.assertIn(b'warehouse-metrics.js',hosted)
        self.assertIn(b'dbt-replay.js',hosted)
        self.assertIn(b'national-metrics.js',hosted)
        self.assertIn(b'<script defer src="duckdb.js?v=1"></script>', hosted)
        for change in (b"other.js", b"catalog-data.js"):
            with self.assertRaisesRegex(ValueError, "catalog scripts"):
                pages.hosted_catalog(template.replace(b"catalog-engine.js", change))
        with self.assertRaisesRegex(ValueError, "catalog template"):
            pages.hosted_catalog(hosted)

    def test_stage_only_after_all_checks_and_never_overwrite(self):
        # Mock the two verified byte selectors, never the output directory.
        with (
            TemporaryDirectory() as folder,
            patch.object(pages, "collect", return_value=(None, self.portable)),
            patch("pipeline.public_warehouse.assets", return_value=self.warehouse),
            patch("pipeline.duckdb_wasm.assets", return_value=self.runtime),
            patch("builtins.print"),
        ):
            output = Path(folder) / "edition"
            with patch.dict(self.warehouse, {"unexpected": b"private"}), self.assertRaises(ValueError):
                pages.build(output, reproduce=True)
            self.assertFalse(output.exists())
            pages.build(output, reproduce=True)
            written = {path.relative_to(output).as_posix(): path.read_bytes()
                       for path in output.rglob("*") if path.is_file()}
            self.assertEqual(written, self.assemble())
            with self.assertRaises(FileExistsError):
                pages.build(output, reproduce=True)

    def test_runtime_is_pinned_and_does_not_copy_siblings(self):
        runtime = pages.duckdb_wasm
        with TemporaryDirectory() as folder, patch.object(runtime, "HOME", Path(folder).resolve()):
            pins = {name: sha256(data).hexdigest() for name, data in self.runtime.items()}
            for name, data in self.runtime.items():
                (runtime.HOME / name).write_bytes(data)
            (runtime.HOME / "unlisted.txt").write_bytes(b"private")
            with patch.object(runtime, "PINS", pins):
                self.assertEqual(runtime.assets(), self.runtime)
                (runtime.HOME / "bindings.js").write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    runtime.assets()

    def test_stale_warehouse(self):
        for field in ("release", "claims", "financial"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "different releases"):
                self.warehouse["manifest.json"] = json.dumps({**self.meta, field: "stale"}).encode()
                self.assemble()

    def test_browser_and_builder_agree_on_hashes(self):
        for path in ("site/warehouse-client.js", "site/duckdb.js"):
            with self.subTest(path=path), patch.dict(self.portable, {path: b"stale"}):
                with self.assertRaisesRegex(ValueError, "digest"):
                    self.assemble()

    def test_deny_missing_unlisted_and_indirect_assets(self):
        for name in ("source.parquet", "../worksheet.parquet", self.part):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "warehouse filenames"):
                with patch.dict(self.warehouse):
                    if name == self.part:
                        self.warehouse.pop(name)
                    else:
                        self.warehouse[name] = b"unreviewed"
                    self.assemble()
        for name in ("../worker.js", r"..\copy.js", "C:/runtime.js"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "DuckDB-Wasm filenames"):
                with patch.dict(self.runtime, {name: b"extra"}):
                    self.assemble()
        with patch.dict(self.portable, {"site/old.parquet": b"unexpected"}):
            with self.assertRaisesRegex(ValueError, "portable selection"):
                self.assemble()

    def test_size_limits_include_hosted_assets(self):
        with patch.object(pages, "SITE_LIMIT", sum(map(len, self.assemble().values())) - 1):
            with self.assertRaisesRegex(ValueError, "Pages site limit"):
                self.assemble()
        with patch.object(pages, "FILE_LIMIT", 1024):
            self.runtime["duckdb-eh.wasm.gz"] = bytes(1025)
            with self.assertRaisesRegex(ValueError, "Git file limit"):
                self.assemble()
