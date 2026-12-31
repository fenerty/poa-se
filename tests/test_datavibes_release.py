"""Exercise the real Pages selection and file promotion with synthetic upstream commits."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline import datavibes as dv, datavibes_release as release, pages


OLD, NEW = "a" * 40, "b" * 40


def bundle(revision, _inputs=None):
    assets = {name: (name + revision).encode() for name in (dv.JS, dv.CSS)}
    hashes = {name: dv.digest(data) for name, data in assets.items()}
    assets[dv.LOCK] = json.dumps(dict(repository=dv.ORIGIN, commit=revision, sha256=hashes)).encode()
    return assets


class Release(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.output = self.root / "edition"
        catalog = b'<link href="vendor/datavibes-editor.css?v=0"><script src="vendor/datavibes-editor.js?v=0"></script>'
        self.before = dv.candidate(bundle(OLD), catalog)
        pages._write(self.root / "src", self.before)
        self.enterContext(patch.object(dv, "ROOT", self.root / "src"))
        self.enterContext(patch.object(release, "WORK", self.root / ".work"))
        self.enterContext(patch.object(pages, "collect", return_value=(None, self.before.copy())))
        self.enterContext(patch.object(pages.public_warehouse, "assets", return_value={}))
        self.enterContext(patch.object(pages.duckdb_wasm, "assets", return_value={}))
        self.enterContext(patch.object(pages, "assemble", side_effect=lambda assets, *_: assets))
        self.enterContext(patch.object(dv, "bundle", side_effect=bundle))
        self.enterContext(patch.object(release, "checkout", side_effect=self.checkout))
        self.enterContext(patch.object(release, "runner", side_effect=lambda source, _: source / "cli"))
        self.dbt = self.enterContext(patch.object(release, "build_dbt"))
        self.preflight = self.enterContext(patch.object(release, "preflight"))
        self.head = self.enterContext(patch.object(release, "head", return_value=NEW))
        self.validate = self.enterContext(patch.object(release.datavibes_import, "validate"))
        self.smoke = self.enterContext(patch.object(release, "smoke", side_effect=self.inspect))
        self.log = self.enterContext(patch("builtins.print"))
        self.attempts = []

    def checkout(self, revision, source, repo):
        self.attempts.append(revision)
        pages._write(source, {name: revision.encode() for name in dv.FILES})

    def read(self, folder):
        return {key: (folder / key).read_bytes() for key in self.before}

    def inspect(self, source, staged, offline):
        self.assertEqual(self.read(dv.ROOT), self.before)
        self.assertFalse(self.output.exists())
        self.assertEqual(self.read(staged), self.read(offline))
        self.assertEqual(dv.verify_public(self.read(staged)), (source / "LICENSE").read_text())

    def test_default_updates_only_after_validation(self):
        pages.build(self.output)
        self.assertEqual(self.attempts, [NEW])
        self.dbt.assert_called_once()
        self.preflight.assert_called_once_with(bundle(NEW)[dv.JS])
        self.validate.assert_called_once()
        self.smoke.assert_called_once()
        self.assertEqual(dv.verify_public(self.read(self.output)), NEW)
        self.assertEqual(self.read(dv.ROOT), self.read(self.output))

    def test_broken_highlighter_revalidates_pin_before_import(self):
        self.preflight.side_effect = [ValueError("missing marker scanner"), None]
        pages.build(self.output)
        self.assertEqual(self.attempts, [NEW, OLD])
        self.assertEqual(self.preflight.call_count, 2)
        self.validate.assert_called_once()
        self.smoke.assert_called_once()
        self.assertIn("missing marker scanner", str(self.log.call_args_list))
        self.assertEqual(self.read(self.output), self.before)

    def test_broken_importer_revalidates_pin(self):
        self.validate.side_effect = [ValueError("incompatible importer"), None]
        pages.build(self.output)
        self.assertEqual(self.attempts, [NEW, OLD])
        self.dbt.assert_called_once()
        self.assertEqual(self.validate.call_count, 2)
        self.assertIn("incompatible importer", str(self.log.call_args_list))
        self.assertEqual(self.read(self.output), self.before)

    def test_failed_browser_check_discards_entire_candidate(self):
        self.smoke.side_effect = [subprocess.CalledProcessError(1, "node"), None]
        pages.build(self.output)
        self.assertEqual(self.attempts, [NEW, OLD])
        self.assertEqual(self.validate.call_count, 2)
        self.assertEqual(self.read(self.output), self.before)
        self.assertFalse(list(self.root.glob(".stage-pages-*")))

    def test_generated_editor_gets_the_same_local_path_check_as_zip(self):
        def with_local_path(revision, inputs):
            assets = bundle(revision)
            if revision == NEW:
                assets[dv.JS] += b"file:" + b"/" * 3 + b"example"
                lock = json.loads(assets[dv.LOCK])
                lock["sha256"][dv.JS] = dv.digest(assets[dv.JS])
                assets[dv.LOCK] = json.dumps(lock).encode()
            return assets
        with patch.object(dv, "bundle", side_effect=with_local_path):
            pages.build(self.output)
        self.assertIn("Local-only path", str(self.log.call_args_list))
        self.assertEqual(self.read(self.output), self.before)
        self.smoke.assert_called_once()

    def test_unavailable_github_uses_pin_with_checks(self):
        self.head.side_effect = OSError("offline")
        pages.build(self.output)
        self.assertEqual(self.attempts, [OLD])
        self.validate.assert_called_once()
        self.smoke.assert_called_once()
        self.assertEqual(self.read(self.output), self.before)

    def test_failing_pin_stops_without_output(self):
        self.validate.side_effect = ValueError("broken")
        with self.assertRaisesRegex(ValueError, "broken"):
            pages.build(self.output)
        self.assertEqual(self.attempts, [NEW, OLD])
        self.assertEqual(self.read(dv.ROOT), self.before)
        self.assertFalse(self.output.exists())

    def test_current_pin_is_validated_once(self):
        self.head.return_value = OLD
        pages.build(self.output)
        self.assertEqual(self.attempts, [OLD])
        self.validate.assert_called_once()
        self.smoke.assert_called_once()

    def test_bad_dbt_build_never_falls_back(self):
        self.dbt.side_effect = ValueError("dbt failed")
        with self.assertRaisesRegex(ValueError, "dbt failed"):
            pages.build(self.output)
        self.assertEqual(self.attempts, [])
        self.assertFalse(self.output.exists())

    def test_failed_final_rename_restores_all_files(self):
        with patch.object(Path, "rename", side_effect=OSError("busy")), self.assertRaisesRegex(OSError, "busy"):
            pages.build(self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual(self.read(dv.ROOT), self.before)

    def test_reproduction_does_not_run_release_or_change_sources(self):
        pages.build(self.output, reproduce=True)
        self.dbt.assert_not_called()
        self.head.assert_not_called()
        self.assertEqual(self.read(self.output), self.before)
        self.assertEqual(self.read(dv.ROOT), self.before)
