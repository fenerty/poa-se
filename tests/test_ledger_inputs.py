"""The reference pages need source receipts without row-level research data."""
import json
from unittest import TestCase

from pipeline import ledger_inputs as ledger


class LedgerInputTests(TestCase):
    def setUp(self):
        self.mission = dict(id="m", built="a", inputs=dict(finance="atlas"), stats=dict(filings=3),
                            pay=dict(stats=dict(matched=2), records=["omit"]), sites=["omit"])
        self.study = dict(id="s", built="b", inputs=dict(mission="m", atlas="atlas"), stats=dict(n=1),
                          rows=["omit"], overlaps={"omit": 1})
        self.panel = dict(id="p", built="c", inputs=dict(study="s"), stats=dict(rows=1),
                          sources=[{"name": "</script>", "sha256": "abc"}], events=["omit"])
        self.parents = (self.mission, self.study, self.panel, "atlas")

    def test_receipts_survive_without_analytical_rows(self):
        blob = ledger.encode(ledger.projection(*self.parents))
        ledger.verify(blob, *self.parents)
        self.assertNotIn(b"<", blob)
        self.assertNotIn(b"omit", blob)
        data = json.loads(blob.split(b" = ", 1)[1][:-2])
        self.assertEqual(data["mission"]["pay"]["stats"]["matched"], 2)
        self.assertEqual(data["study"]["overlapCount"], 1)
        self.assertEqual(data["panel"]["sources"], self.panel["sources"])

    def test_rejects_edited_receipts(self):
        blob = ledger.encode(ledger.projection(*self.parents))
        self.panel["sources"][0]["sha256"] = "new"
        with self.assertRaisesRegex(ValueError, "Outdated ledger"):
            ledger.verify(blob, *self.parents)

    def test_rejects_mixed_parent_releases(self):
        for obj, key in ((self.mission, "finance"), (self.study, "mission"),
                         (self.study, "atlas"), (self.panel, "study")):
            with self.subTest(parent=key):
                saved = obj["inputs"][key]
                obj["inputs"][key] = "different"
                with self.assertRaisesRegex(ValueError, "Inconsistent ledger parents"):
                    ledger.projection(*self.parents)
                obj["inputs"][key] = saved
