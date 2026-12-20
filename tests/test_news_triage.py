"""Offline handoff and agent response tests. No network, model or mutable review files."""
from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch

from pipeline import news
from pipeline import news_triage as triage


class NewsTriage(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.active = news.verify()

    def test_manual_observations_are_retained_separately(self):
        with patch.object(news, "fetch", side_effect=AssertionError), patch.object(news, "write", side_effect=AssertionError):
            result = triage.render("replay")
            self.assertEqual(result, triage.render("replay"))
        p = result["packet"]
        self.assertFalse(p["simulated"])
        self.assertEqual(p["status"], "review")
        self.assertEqual(p["counts"], {"manual_annotation":5,"date_conflict":1})
        task, = (t for t in p["tasks"] if t.get("lead")=="ba03da653e2171c7")
        self.assertEqual(task["observed"]["published"], "2025-01-23")
        self.assertEqual(task["observed"]["effective"], "2025-03-24")
        self.assertEqual(task["observed"]["method"], "Manual reading")
        self.assertFalse(result["audit"]["applied"])
        self.assertEqual(result["audit"]["actor"], "example")

    def test_synthetic_timeout_cannot_change_selected_data(self):
        d = triage.render("simulation")
        self.assertEqual(d["packet"]["status"], "blocked")
        self.assertEqual(d["packet"]["tasks"][0]["reason"], "TimeoutError")
        self.assertTrue(d["audit"]["simulated"])
        self.assertEqual(d["audit"]["action"], "retry_later")
        self.assertEqual(news.verify(), self.active)

    def candidate(self, candidate):
        original = news.read
        def read(name):
            if name == news.PENDING:
                if candidate is None:
                    raise FileNotFoundError
                return candidate
            return original(name)
        with patch.object(news, "read", side_effect=read):
            return triage.packet("candidate")

    def test_poll_failure_and_broken_inputs(self):
        self.assertEqual(self.candidate(None)["counts"], {"candidate_missing":1})
        changed = triage.simulate(self.active)
        self.assertEqual(self.candidate(changed)["counts"]["article_failed"], 1)
        changed["parent"] = "stale"
        changed["id"] = news.digest(news.encode({k:v for k,v in changed.items() if k!="id"}))[:16]
        self.assertEqual(self.candidate(changed)["counts"], {"candidate_invalid":1})
        with patch.object(news,"verify",side_effect=ValueError("private stack trace")):
            broken = triage.packet("candidate")
        self.assertEqual(broken["counts"], {"baseline_invalid":1})
        self.assertNotIn("private", str(broken))

    def test_missed_sitemap_is_not_mass_departure(self):
        d = deepcopy(self.active)
        directory = d["sources"][0]
        directory.update(index=[], error="private detail")
        d["leads"] = [r for r in d["leads"] if r["publisher"]!=directory["publisher"]]
        d["parent"] = self.active["id"]
        d["id"] = news.digest(news.encode({k:v for k,v in d.items() if k!="id"}))[:16]
        p = self.candidate(d)
        self.assertEqual(p["counts"]["directory_failed"],1)
        self.assertNotIn("review_change", p["counts"])
        self.assertNotIn("private detail", str(p))

    def test_constrained_response_is_a_receipt_only(self):
        d = triage.render("replay")
        answer = dict(d["example"],actor="agent")
        receipt = triage.render("replay", news.encode(answer))
        self.assertFalse(receipt["applied"])
        self.assertFalse(receipt["tests_executed_by_validator"])
        self.assertEqual(receipt["decision"], "await_human_review")
        self.assertEqual(receipt["suggestion_sha256"], news.digest(news.encode(answer)))
        for change in [{"packet":"stale"},{"task":"unknown"},{"actor":"example"},{"decision":"accepted"},
                       {"action":"publish"},{"command":"run"},{"evidence":"https://example.org"},{"check":None}]:
            with self.assertRaises(ValueError):
                triage.validate(d["packet"], {**answer,**change})
        for raw in [b'{"task":"same","task":"twice"}', b" " * 4097, b"[]", b"null"]:
            with self.assertRaises(ValueError):
                triage.render("replay", raw)
        with self.assertRaises(ValueError):
            triage.render("simulation", json.dumps(answer).encode())
