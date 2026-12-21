"""Checks on the wage bridge and the portable evidence. Source replay is a separate command."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from pipeline import reconciliation as rec, wage_bridge as wb, wage_transition


def evidence():
    js = (rec.ROOT/"site/reconciliation-data.js").read_bytes()
    return json.loads(js.split(b" = ", 1)[1].rstrip(b";\r\n"))


class BridgeTests(TestCase):
    def test_signed_exclusion_does_not_double_count_benefits(self):
        self.assertEqual(wb.subtotal({100: 1400, 1000: 300, 1700: 200, 1600: 600, 400: 90}), 1300)
        self.assertEqual(wb.subtotal({1500: 400, 1501: 300, 1502: 200, 1601: 100}), 900)
        self.assertEqual([wb.line_text(n) for n in [100, 401, 2550]], ["1", "4.01", "25.50"])

    def test_preserve_hours_and_nulls_on_zero_effect(self):
        early = {(2, 1500, 4): (700, 1), (2, 1500, 5): (500, 2)}
        later = {(2, 1501, 4): (700, 8), (2, 1501, 5): (500, 9)}
        amounts = dict.fromkeys(wb.LINES, 0)
        amounts[1501] = 700
        raw = list(wb.components(early, later, amounts, {1501: 499}))
        self.assertEqual([c["line"] for c in raw], ["15", "15.01"])
        self.assertIsNone(raw[0]["latest"])
        self.assertEqual(raw[0]["corrected"], 0)
        self.assertEqual(raw[1]["latest_hours_row"], 9)
        self.assertEqual(sum(c["effect"] for c in raw), 0)
        self.assertFalse(wb.legacy_loss({}, {}, later, raw, []))

    def test_compensating_differences_do_not_pass_benefit_control(self):
        total = dict(wages=500, benefits=100, report="1")
        with self.assertRaisesRegex(ValueError, "benefits"):
            wb.verify_effects([], "latest", total, dict(wages=500, benefits=90))

    def test_missing_later_report_uses_earlier_reference(self):
        changes = list(wb.components({(2, 1000, 4): (130, 6)}, None, dict.fromkeys(wb.LINES, 0), {}))
        self.assertEqual(changes[0]["effect"], 130)
        self.assertIsNone(changes[0]["latest_row"])
        self.assertFalse(wb.legacy_loss({}, None, None, changes, []))

    def test_absence_differs_from_explicit_zero_and_reallocation(self):
        early = dict(wages=500, hours=92, benefits=15)
        late = dict(wages=300, hours=90, benefits=15)
        final = dict(early, legacy=200, legacy_hours=2)
        changed = [dict(line="15", early=200, early_hours=2)]
        self.assertTrue(wb.legacy_loss(early, late, {}, changed, [final]))
        for coord in (1500, 1501, 1502):
            self.assertFalse(wb.legacy_loss(early, late, {(2, coord, 4): (0, 20)}, changed, [final]))
        self.assertFalse(wb.legacy_loss(early, dict(late, hours=91), {}, changed, [final]))

    def test_manifest_rejects_corrupted_table(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            info = {"tables": {name: dict(bytes=1, sha256="bad") for name in rec.ORDER}}
            for name in rec.ORDER:
                (folder/(name+".parquet")).write_bytes(b"X")
            (folder/"manifest.json").write_bytes(rec.medicare.packed(info))
            with self.assertRaisesRegex(ValueError, "Changed table"):
                rec.validate(folder, rec.medicare.fingerprint(info))

    def test_all_provider_rows_and_scope(self):
        d = evidence()
        rec.check_scope(d)
        self.assertEqual(len({r["ccn"] for r in d["rows"]}), 119)
        self.assertEqual(sum(h is None for r in d["rows"] for h in r["history"]), 3)
        for r in d["rows"]:
            self.assertEqual(sum(c["effect"] for c in r["components"]), r["gap"])
            self.assertEqual(r["history"][-1]["wages"] - (r["latest"] or r["early"])["wages"], r["gap"])
            for key in ("early", "latest"):
                if r[key]:
                    wb.verify_effects(r["components"], key, r[key], r["history"][-1])
        d["rows"][0]["gap"] += 1
        with self.assertRaisesRegex(ValueError, "large wage"):
            rec.check_scope(d)

    def test_all_legacy_providers_including_agreements(self):
        d = evidence()
        controls = {r["ccn"]: r for r in d["transitions"]}
        self.assertEqual(len(controls), 54)
        self.assertEqual(sum(x["outcome"] == "moved" for x in controls.values()), 25)
        self.assertEqual({x for x,r in controls.items() if r["outcome"]=="absent"},
                         {r["ccn"] for r in d["rows"] if r["legacy_only"]})
        self.assertEqual(controls["050761"]["outcome"], "changed")
        self.assertEqual(controls["050136"]["outcome"], "kept")
        self.assertEqual(controls["240036"]["outcome"], "moved")
        self.assertNotEqual(controls["240036"]["hours"], controls["240036"]["latest"]["hours"])
        self.assertEqual(len(set(controls) - {r["ccn"] for r in d["rows"]}), 25)
        with self.assertRaisesRegex(ValueError, "Unlocated"):
            wage_transition.classify({}, dict(line=None, pay=0, hours=None))

    def test_uw_and_negative_controls(self):
        d = evidence()
        by = {r["ccn"]: r for r in d["rows"]}
        self.assertTrue(by["500008"]["legacy_only"])
        self.assertEqual(by["500008"]["components"][0]["early_row"], 14305247)
        self.assertFalse(by["190317"]["legacy_only"])
        self.assertFalse(by["050761"]["legacy_only"])
        self.assertEqual(by["390081"]["gap"], 38161852)
        self.assertIsNone(by["390081"]["latest"])
        self.assertEqual(by["050308"]["history"][0]["wages"], by["050308"]["early"]["wages"])
        self.assertEqual(by["050308"]["history"][1]["wages"], by["050308"]["latest"]["wages"]-2640475900)
        self.assertEqual(d["followup"]["uw"]["replay_cents"], 119240862620)
        self.assertEqual(d["related"]["500008"]["gap_cents"], 779823900)
