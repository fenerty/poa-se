"""Test a local, nonpublishing agent entry point and stale evidence handling."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pipeline import agent_review as review


class Review(TestCase):
    def test_identify_missing_and_drift(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root/"config").mkdir()
            raw = root/"data/raw/origins"
            raw.mkdir(parents=True)
            (raw/"two.csv").write_bytes(b"new")
            files = [dict(path="data/raw/origins/"+name, bytes=3, sha256=sha256(b"old").hexdigest())
                     for name in ("one.csv", "two.csv")]
            lock = root/"config/origins.lock.json"
            lock.write_text(json.dumps(dict(editions=files)))
            self.assertEqual(review.check_group("origins", root)["issues"],
                             [{"row":1,"state":"missing_or_indirect"},{"row":2,"state":"changed"}])
            for invalid in ("data/raw/origins/../secret", files[1]["path"]):
                files[0]["path"] = invalid
                lock.write_text(json.dumps(dict(editions=files)))
                with self.assertRaises(ValueError):
                    review.check_group("origins", root)

    def test_current_and_stale_receipts(self):
        keys = ["triage", "triage-simulation", "agent-suggestion", "agent-receipt"]
        assets = {p:(review.ROOT/p).read_bytes() for p in (review.REVIEW+k+".json" for k in keys)}
        self.assertEqual(review.review_packets(assets)["decision"], "await_human_review")
        for path in assets:
            with self.assertRaises(ValueError):
                review.review_packets({**assets, path:b"{}"})

    def test_independent_groups_and_blocked_release(self):
        with patch.object(review, "check_group", side_effect=[ValueError(), *([{"issues":[]}] * (len(review.LOCKS)-1))]), \
                patch.object(review.portable, "collect", side_effect=OSError("do not expose paths")):
            data = review.report()
        self.assertEqual(data["blocked"], ["origins", "portable"])
        self.assertEqual(data["status"], "blocked")
        self.assertFalse(data["applied"] or data["published"])
        self.assertNotIn("do not expose", json.dumps(data))
        self.assertEqual(len(data["groups"]), len(review.LOCKS)-1)
