"""Exercise the CLI contract without needing Chromium, dbt, or private files."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline import datavibes_import as dv


class MaineImport(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.scratch = root / ".work" / "private"
        self.scratch.mkdir(parents=True)
        self.test = self.scratch / "maine/dbt-import/gold.maine_worksheet_exceptions.sql"
        self.original = b"select 6783996949\r\n"
        self.report = dict(ok=True, matchedRun=True, models=1, tests=1, run=dict(status="succeeded", tasks=[
            dict(kind="dbt", output="silver.maine_revenue", status="succeeded"),
            dict(kind="test", output="gold.maine_worksheet_exceptions", status="succeeded"),
        ]))
        self.control = dict(ok=False, checks=[dict(name="maine_worksheet", passed=False)])
        self.calls = []
        self.enterContext(patch.object(dv, "ROOT", root))
        self.enterContext(patch.object(dv, "_stage"))
        self.enterContext(patch.object(subprocess, "run", side_effect=self.cli))

    def cli(self, args, **options):
        self.assertGreater(options["timeout"], 0)
        self.assertTrue(options["capture_output"])
        self.calls.append(args[2])
        if args[2] == "dbt":
            self.test.parent.mkdir()
            self.test.write_bytes(self.original)
            payload = self.report
        elif self.test.read_bytes() == self.original:
            payload = dict(ok=True, checks=[dict(name="maine_worksheet", passed=True)])
        else:
            self.assertEqual(self.test.read_bytes(), b"select 6783996950\r\n")
            if self.control is None:
                raise subprocess.TimeoutExpired(["private-artifact"], options["timeout"])
            payload = self.control
        return subprocess.CompletedProcess(args, 0 if payload["ok"] else 1, json.dumps(payload))

    def validate(self):
        dv.validate(Path("datavibes.cjs"), Path("target"), self.scratch)

    def test_pass_and_control_restore_the_original_sql(self):
        self.validate()
        self.assertEqual(self.calls, ["dbt", "validate", "validate"])
        self.assertEqual(self.test.read_bytes(), self.original)

    def test_skipped_test_is_not_a_pass(self):
        self.report["run"]["tasks"][1]["status"] = "skipped"
        with self.assertRaisesRegex(ValueError, "expected Maine model"):
            self.validate()

    def test_missing_run_match(self):
        self.report["matchedRun"] = False
        with self.assertRaisesRegex(ValueError, "expected Maine model"):
            self.validate()

    def test_changed_report_shape_rejects_the_candidate(self):
        self.report["run"]["tasks"][1]["output"] = {"view": dv.EXCEPTIONS}
        with self.assertRaisesRegex(ValueError, "expected Maine model"):
            self.validate()

    def test_unrelated_failure_is_not_the_expected_control(self):
        self.control["checks"][0]["name"] = "other"
        with self.assertRaisesRegex(ValueError, "one-dollar control"):
            self.validate()
        self.assertEqual(self.test.read_bytes(), self.original)

    def test_timeout_is_private_and_restores_original_sql(self):
        self.control = None
        with self.assertRaisesRegex(ValueError, "^datavibes validate timed out$"):
            self.validate()
        self.assertEqual(self.test.read_bytes(), self.original)

    def test_nonempty_scratch_stays_untouched(self):
        (self.scratch / "existing").touch()
        with self.assertRaisesRegex(ValueError, "empty private"):
            self.validate()
        self.assertFalse((self.scratch / "maine").exists())
