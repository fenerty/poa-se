"""Check the recorded SQL exercise with only the public review files."""
import json
import unittest
from unittest.mock import patch

from pipeline import dbt_replay as dbt, maine_job_record as record


class MaineJobRecord(unittest.TestCase):
    def setUp(self):
        self.assets = {name: (dbt.ROOT / name).read_bytes() for name in
                       (*dbt.SOURCES, dbt.FINANCE, dbt.OUTPUT, record.OUTPUT)}

    def test_reviewed_outcomes_and_fields(self):
        self.assertEqual(record.verify_public(self.assets), "594e952b3ec457b4")
        raw = self.assets[record.OUTPUT]
        data = json.loads(raw[len(record.PREFIX):-2])
        self.assertEqual(raw, record.PREFIX + json.dumps(data, separators=(",", ":")).encode() + b";\n")
        self.assertEqual(set(data), {"release", "revision", "date", "runs"})
        self.assertEqual((data["release"], data["revision"], data["date"]),
                         (record.RELEASE, record.REVISION, "2026-12-31"))
        expected = {"passed": ["passed"] * 6, "partial": ["reused"] * 3 + ["passed"] * 3,
                    "failed": ["passed"] * 5 + ["failed"]}
        self.assertEqual(list(data["runs"]), list(expected))
        for label, run in data["runs"].items():
            self.assertEqual(set(run), {"id", "ms", "tasks"})
            self.assertEqual([t["status"] for t in run["tasks"]], expected[label])
            self.assertTrue(all(set(t) == {"status", "ms"} for t in run["tasks"]))
            self.assertGreaterEqual(run["ms"], sum(t["ms"] for t in run["tasks"]))

    def test_reject_changed_review_inputs(self):
        for name in (record.OUTPUT, dbt.OUTPUT, dbt.TEST):
            with self.subTest(name=name), self.assertRaises(ValueError):
                record.verify_public({**self.assets, name: self.assets[name] + b" "})
        with patch.object(record, "RELEASE", "0" * 16), self.assertRaisesRegex(ValueError, "financial release"):
            record.verify_public(self.assets)
        with patch.object(record, "SQL_SHA256", "0" * 64), self.assertRaisesRegex(ValueError, "different dbt SQL"):
            record.verify_public(self.assets)
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            record.build(b"{}", self.assets)
