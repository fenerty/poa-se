"""Checks for the filing-level shared leadership evidence. No hospital outcomes are tested."""
from hashlib import sha256
import json
import unittest

from pipeline import leadership


ZERO = (0, 0, 0, 0, 0)
BASE = (100, 20, 5, 4, 1)


def classified(rows):
    filings, roles, systems = {}, {}, {}
    for oid, ein, name, payer_a, payer_b, ids in rows:
        filings[oid] = {"ein": ein, "amended": False}
        roles[oid] = (name, (payer_a, payer_b))
        systems[oid] = set(ids)
    return leadership.classify(filings, roles, systems)


def filing(oid, **overrides):
    return dict(oid=oid, ein="012345678", starts="2024-07-01", ends="2025-06-30", group_return=False,
                partial=False, comparison="Comparable", amended=False) | overrides


def mission(*rows):
    decisions = {r["oid"]: {"status": "Matched", "role": {"total": 100}} for r in rows}
    return {"filings": rows, "pay": {"by_filing": decisions, "stats": {"all": {"n": 1}}}}


class LeadershipTest(unittest.TestCase):
    def test_only_the_resolving_amendment_can_enter(self):
        original = filing("old", comparison="Superseded original")
        replacement = filing("new", amended=True)
        selected = leadership.cohort(mission(original, replacement))
        self.assertEqual(selected, {"new": replacement})
        for other in (filing("old"), dict(original, amended=True)):
            with self.assertRaises(ValueError):
                leadership.cohort(mission(other, replacement))
        with self.assertRaises(ValueError):
            leadership.cohort(mission(original, original))

    def test_missing_roles_are_outside_denominator(self):
        m = mission(filing("match"), filing("unknown", ein="02"), filing("excluded", ein="03",
                    group_return=True, comparison="Group return"))
        m["pay"]["by_filing"]["unknown"] = {"status": "Multiple CEO titles", "role": None}
        self.assertEqual(set(leadership.cohort(m)), {"match"})

    def test_repeated_employer_is_not_cross_employer_evidence(self):
        sample = classified([("a", "01", "sample one", BASE, ZERO, ["A"]),
                             ("b", "01", "sample one", BASE, ZERO, ["A"])])
        for key in ("repeat", "shared", "components", "same_split", "system"):
            self.assertEqual(sample["stats"][key], 0)
        self.assertEqual(sample["by_filing"]["a"]["pay_eins"], 1)

    def test_positive_total_and_exact_name_are_required(self):
        sample = classified([("a", "01", "sample one", ZERO, ZERO, []),
                             ("b", "02", "sample one", ZERO, ZERO, []),
                             ("c", "03", "sample one", BASE, ZERO, []),
                             ("d", "04", "sample two", BASE, ZERO, [])])
        self.assertEqual(sample["stats"]["repeat"], 3)
        self.assertEqual(sample["stats"]["shared"], 0)
        self.assertEqual(len({r["pay_cluster"] for r in sample["by_filing"].values()}), 4)

    def test_payer_swaps_and_component_differences(self):
        sample = classified([("a", "01", "sample", BASE, ZERO, ["A"]),
                             ("b", "02", "sample", ZERO, BASE, ["A"]),
                             ("c", "03", "sample", ZERO, BASE, ["B"]),
                             ("d", "04", "sample", (90, 30, 5, 4, 1), ZERO, [])])
        entries = sample["by_filing"]
        self.assertEqual(sample["stats"]["shared"], 4)
        self.assertEqual(sample["stats"]["components"], 3)
        self.assertEqual(sample["stats"]["same_split"], 2)
        self.assertTrue(entries["a"]["system"])
        self.assertTrue(entries["a"]["system_conflict"])
        self.assertFalse(entries["a"]["same_split"])
        self.assertTrue(entries["b"]["same_split"])
        self.assertTrue(entries["c"]["system_conflict"])
        self.assertFalse(entries["d"]["components"])
        self.assertFalse(entries["d"]["system_conflict"])

    def test_indirect_peer_does_not_supply_an_affiliation(self):
        sample = classified([("a", "01", "sample", BASE, ZERO, ["A", "B"]),
                             ("b", "02", "sample", ZERO, BASE, ["A"]),
                             ("c", "03", "sample", ZERO, BASE, [])])
        self.assertEqual(sample["stats"]["system"], 0)
        self.assertEqual(sample["stats"]["system_conflict"], 0)
        self.assertEqual(sample["by_filing"]["a"]["system_count"], 2)
        self.assertIsNone(sample["by_filing"]["a"]["system_id"])

    def test_labels_depend_on_membership_only(self):
        sample = [("b", "01", "sample one", BASE, ZERO, ["A"]),
                  ("c", "02", "sample two", BASE, ZERO, ["A"]),
                  ("a", "03", "sample one", BASE, ZERO, ["A"])]
        out = classified(sample)
        self.assertEqual(out, classified(reversed(sample)))
        self.assertEqual(out, classified([(i, e, "z" if n == "sample one" else "a", a, b, ids)
                                          for i, e, n, a, b, ids in sample]))
        serialized = json.dumps(out)
        for name in ("sample one", "sample two"):
            self.assertNotIn(name, serialized)
            self.assertNotIn(sha256(name.encode()).hexdigest(), serialized)

    def test_locked_inputs_if_present(self):
        root = leadership.ROOT
        path = root / "site/mission-data.js"
        if not path.exists() or not all((root / "data/raw/pay" / name).is_file()
                                        for name in leadership.pay.FILES.values()):
            self.skipTest("Build the local mission and restore the public pay extracts first")
        text = path.read_text("utf-8").strip()
        current = json.loads(text.removeprefix("window.MOC_MISSION = ").removesuffix(";"))
        result = leadership.derive(current)
        self.assertEqual(result["stats"], {
            "n": 563, "eins": 563, "amended": 10, "repeat": 199, "shared": 194, "components": 189,
            "same_split": 162, "name_groups": 54, "pay_groups": 53, "component_groups": 51,
            "split_groups": 41, "mapped": 223, "shared_mapped": 97, "system": 85,
            "system_groups": 26, "system_conflict": 9, "conflict_groups": 2,
        })
        self.assertEqual(len(result["by_filing"]), 563)
        for row in result["by_filing"].values():
            self.assertGreaterEqual(row["name_eins"], row["pay_eins"])
            self.assertGreaterEqual(row["pay_eins"], row["component_eins"])
            self.assertGreaterEqual(row["component_eins"], row["split_eins"])
            if row["system"] or row["system_conflict"]:
                self.assertTrue(row["shared"] and row["system_id"])
