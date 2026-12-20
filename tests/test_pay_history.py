"""Independent fixtures for title-era differences and conservative historical role flags."""
from collections import Counter
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline import pay_history as history


def tables():
    officer = dict(NAME_PERS="example person", TITLE="president & ceo", TABLE_ID="V3",
                   POS_OFF_X="X", POS_FORMER_X=None, COMP_ORG="20", COMP_RLTD="100", COMP_OTH="10")
    j = dict(NAME_PERS="example person", TITLE="president & ceo", TABLE_ID="J6",
             BASE_ORG="20", BONUS_ORG="0", OTH_ORG="0", DEFERRED_ORG="0", BENFIT_ORG="0", TOT_ORG="20",
             BASE_RLTD="80", BONUS_RLTD="15", OTH_RLTD="5", DEFERRED_RLTD="6", BENFIT_RLTD="4", TOT_RLTD="110")
    return officer, j


def observation(oid, ein, year=2024, **changes):
    v, j = tables()
    header = dict(oid=oid, ein=ein, begin=f"{year}-01-01", end=f"{year}-12-31", pay_eligible="1",
                  pay_reason="")
    return history.observation([v], [j], year, header | changes)


class HistoricalRolesTest(unittest.TestCase):
    def test_older_schedule_j_requires_a_unique_same_name_and_matching_payers(self):
        v, j = tables()
        j["TITLE"] = ""
        self.assertEqual(history.reconcile(v, [j], False)[0], "Matched")
        self.assertEqual(history.reconcile(v, [j], True)[0], "No CEO title on Schedule J")
        self.assertIsNone(history.reconcile(v, [j, j], False)[1])
        self.assertIsNone(history.reconcile(v, [dict(j, NAME_PERS="different")], False)[1])
        self.assertIsNone(history.reconcile(v, [dict(j, BENFIT_RLTD=None)], False)[1])
        self.assertIsNone(history.reconcile(dict(v, COMP_ORG="100", COMP_RLTD="20"), [j], False)[1])
        self.assertIsNone(history.reconcile(dict(v, COMP_OTH="9"), [j], False)[1])

    def test_part_vii_role_never_comes_from_a_weak_or_ambiguous_title(self):
        v, _ = tables()
        for value in ("President", "interim CEO", "deputy CEO", "former CEO"):
            self.assertIsNone(history.single_officer([dict(v, TITLE=value)])[1])
        for rows in ([dict(v, NAME_PERS="")], [dict(v, POS_OFF_X=None)], [dict(v, POS_FORMER_X="X")],
                     [v, dict(v, NAME_PERS="second")], [v, dict(v, TITLE="trustee")]):
            self.assertIsNone(history.single_officer(rows)[1])

    def test_pay_and_identity_are_blanked_on_excluded_periods(self):
        for case in ("Group return", "Partial or short period", "Superseded original", "Unresolved revisions"):
            r = observation("x", "1", pay_eligible="0", pay_reason=case)
            self.assertEqual(r["status"], case)
            self.assertEqual(r["role_status"], "Matched")
            self.assertNotIn("pay", r)
            self.assertNotIn("_person", r)
        self.assertNotIn("pay", observation("x", "1", end="2024-12-30"))

    def test_same_label_over_time_is_not_a_cross_year_peer(self):
        cases = [observation("Z", "001", 2011), observation("B", "001"), observation("C", "002")]
        first, second, third = history.assign(list(reversed(cases)))
        self.assertEqual(first["person"], second["person"])
        self.assertNotEqual(first["group_id"], second["group_id"])
        self.assertEqual(second["group_id"], third["group_id"])
        self.assertEqual(first["shared"], 0)
        self.assertEqual(second["shared"], 1)
        self.assertEqual(third["same_split"], 1)
        self.assertEqual([first["j_title_schema"], third["j_title_schema"]], [0, 1])
        self.assertNotIn("example person", json.dumps(cases))

    def test_repeat_count_is_distinct_employers_and_does_not_span_years(self):
        cases = [observation("A", "001"), observation("B", "001"), observation("C", "002")]
        for row in history.assign(cases):
            self.assertEqual((row["other_eins"], row["name_other_eins"]), (1, 1))
        own = history.assign([observation("A", "001"), observation("B", "001")])
        self.assertEqual([r["shared"] for r in own], [0, 0])

    def test_reallocated_dollars_can_match_pooled_but_not_strict_components(self):
        a, b, c = [observation(k, k) for k in "ABC"]
        b["_lines"] = b["_lines"][::-1]
        c["_lines"] = ((19, 1, 0, 0, 0), c["_lines"][1])
        history.assign([a, b, c])
        self.assertEqual((a["shared"], b["shared"]), (1, 1))
        self.assertNotIn("same_split", b)
        self.assertEqual(c["repeat"], 1)
        self.assertNotIn("shared", c)
        self.assertEqual(c["other_eins"], 0)

    def test_name_only_cannot_count_as_a_positive_peer_or_a_zero(self):
        v, j = tables()
        a = observation("A", "01")
        b = history.observation([v], [], 2024, dict(oid="B", ein="02", begin="2024-01-01",
                                                    end="2024-12-31", pay_eligible="1"))
        history.assign([a, b])
        self.assertEqual((b["vii_only_pay"], b["name_person"]), (130, a["person"]))
        self.assertNotIn("pay", b)
        self.assertNotIn("person", b)
        self.assertNotIn("shared", a)
        c = history.observation([dict(v, COMP_OTH="11")], [j], 2024, b)
        self.assertNotIn("vii_only_pay", c)

    def test_changed_download_is_not_installed(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        lock = json.loads((history.ROOT / history.LOCK).read_bytes())
        history.validate(lock)
        with patch.object(history, "ROOT", root), patch.object(history.capture, "get", return_value=b"bad") as get:
            with self.assertRaises(FileNotFoundError):
                history.prepare(lock["editions"][0], False)
            get.assert_not_called()
            with self.assertRaisesRegex(ValueError, "Changed source"):
                history.prepare(lock["editions"][0], True)
            self.assertFalse((root / lock["editions"][0]["path"]).exists())
        lock["editions"][0]["url"] = "https://example.com/file"
        with self.assertRaisesRegex(ValueError, "Wrong compensation source"):
            history.validate(lock)

    def test_locked_panel_if_present(self):
        source = history.ROOT / history.OUTPUT
        if not source.is_file():
            self.skipTest("Restore historical pay outputs first")
        lock = json.loads((history.ROOT / history.LOCK).read_bytes())
        history.pay.verify_file(source, lock["output"])
        with source.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f, strict=True))
        self.assertEqual(len(rows), len({r["oid"] for r in rows}))
        eligible = [r for r in rows if r["pay_eligible"] == "1"]
        self.assertEqual(len(eligible), len({(r["ein"], r["year"]) for r in eligible}))
        self.assertEqual(Counter(r["status"] for r in rows), lock["counts"]["statuses"])
        groups = Counter(r["group_id"] for r in rows if r["group_id"])
        current = json.loads((history.ROOT / "data/raw/pay/summary.json").read_bytes())["by_filing"]
        for r in eligible:
            if r["shared"]:
                self.assertEqual(int(r["other_eins"]), groups[r["group_id"]] - 1)
                self.assertEqual(r["shared"] == "1", groups[r["group_id"]] > 1)
                self.assertGreater(int(r["pay"]), 0)
            if r["year"] == "2024":
                role = current[r["oid"]]["role"]
                self.assertEqual(role is not None, r["status"] == "Matched")
                if role:
                    self.assertEqual(str(role["total"]), r["pay"])
                    for field in ("part_vii_id", "schedule_j_id", "org", "related", "other", "j_org", "j_related"):
                        self.assertEqual(str(role[field]), r[field])
