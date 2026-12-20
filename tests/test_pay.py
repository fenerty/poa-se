"""CEO-role selection, fiscal windows, compensation reconciliation and public output."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline import pay


def pair():
    keys = {"NAME_PERS": "example executive", "TITLE": "president & ceo"}
    v = dict(keys, TABLE_ID="v1", POS_OFF_X="X", POS_FORMER_X=None,
             COMP_ORG=0, COMP_RLTD=150, COMP_OTH=30)
    j = dict(keys, TABLE_ID="j9", BASE_ORG=0, BONUS_ORG=0, OTH_ORG=0,
             DEFERRED_ORG=0, BENFIT_ORG=0, TOT_ORG=0, BASE_RLTD=100, BONUS_RLTD=35,
             OTH_RLTD=15, DEFERRED_RLTD=20, BENFIT_RLTD=10, TOT_RLTD=180)
    return v, j


class PayTest(unittest.TestCase):
    def test_same_amounts_are_counted_only_once(self):
        v, j = pair()
        status, matched = pay.role([v], [j])
        self.assertEqual(status, "Matched")
        self.assertEqual(matched, dict(org=0, related=150, other=30, total=180,
                                       part_vii_id="v1", schedule_j_id="j9", j_org=0, j_related=180))
        self.assertNotIn("example executive", json.dumps(matched))

    def test_explicit_zero_is_distinct_from_absence(self):
        v, j = pair()
        for k in pay.VII:
            v[k] = 0
        for k in pay.J:
            j[k] = 0
        self.assertEqual(pay.role([v], [j])[1]["total"], 0)
        for record, keys in ((v, pay.VII), (j, pay.J)):
            for key in keys:
                with self.subTest(key=key), patch.dict(record, {key: None}):
                    self.assertEqual(pay.role([v], [j]), ("Missing compensation detail", None))

    def test_qualifying_officer_and_explicit_title_are_required(self):
        v, j = pair()
        for title in ("President", "Director", "CFO", "Former CEO", "Interim CEO",
                      "Chief executive", "Co-CEO", "Assistant to the CEO", "CEO through 6/24"):
            with self.subTest(title=title):
                self.assertIsNone(pay.role([dict(v, TITLE=title)], [dict(j, TITLE=title)])[1])
        for field in ({"POS_OFF_X": None}, {"POS_FORMER_X": "X"}):
            self.assertIsNone(pay.role([v | field], [j])[1])
        title = "Chief Executive Officer"
        self.assertEqual(pay.role([dict(v, TITLE=title)], [dict(j, TITLE=title)])[0], "Matched")

    def test_never_choose_between_candidates_or_combine_people(self):
        v, j = pair()
        for vs, js in [
            ([v], []), ([v], [dict(j, NAME_PERS="different")]),
            ([v], [dict(j, TITLE="ceo")]), ([v], [dict(j, NAME_PERS="")]),
            ([v, dict(v, NAME_PERS="second")], [j]), ([v], [j, j]),
            ([v, dict(v, TITLE="board")], [j]), ([v], [j, dict(j, TITLE="board")]),
        ]:
            self.assertIsNone(pay.role(vs, js)[1])

    def test_equal_grand_total_cannot_hide_a_payer_swap(self):
        v, j = pair()
        moved = dict(v, COMP_ORG=150, COMP_RLTD=0)
        self.assertEqual(pay.role([moved], [j]), ("Reportable compensation differs", None))
        self.assertEqual(pay.role([v], [dict(j, TOT_RLTD=181)])[0], "Schedule J components differ")
        self.assertEqual(pay.role([dict(v, COMP_OTH=33)], [j])[0], "Other compensation differs")

    def test_cohort_excludes_group_revisions_and_missing_amounts(self):
        one = dict(ORG_EIN="01", TAX_PERIOD_BEGIN_DATE="2024-01-01", TAX_PERIOD_END_DATE="2024-12-31",
                   RETURN_TAXPER_DAYS="366", RETURN_TYPE="990", RETURN_GROUP_X="FALSE",
                   RETURN_AMENDED_X="FALSE", RETURN_PARTIAL_X="FALSE", SH_01_TOT_EXP_TOT_COM_BEN="90",
                   SH_01_TOT_REV_DIRECT_OFFSET="25", SH_01_TOT_EXP_NET_COM_BEN="65",
                   SH_01_FA_EXP_NET_COM_BEN="0", SH_01_MEDICAID_EXP_NET_COM_BEN="10")
        records = {"old": one, "amend": dict(one, RETURN_AMENDED_X="TRUE"),
                   "group": dict(one, ORG_EIN="02", RETURN_GROUP_X="TRUE"),
                   "missing": dict(one, ORG_EIN="03", SH_01_FA_EXP_NET_COM_BEN=""),
                   "partial": dict(one, ORG_EIN="04", RETURN_PARTIAL_X="TRUE")}
        self.assertEqual(pay.comparable(records, dict.fromkeys(records, 2)), {"amend"})
        records["second"] = records["amend"]
        self.assertEqual(pay.comparable(records, dict.fromkeys(records, 1)), set())

    def test_percentiles_and_recurring_observations(self):
        vals = [(name, dict(total=n, org=0, related=n)) for name, n in
                [("x", 800), ("x", 800), ("y", 30), ("z", 0)]]
        self.assertEqual(pay.distribution(vals), dict(n=4, median=415, p25=0, p75=800,
                         related_positive=3, org_zero=4, repeated_name_filings=2))
        self.assertIsNone(pay.distribution([])["median"])

    def test_verify_never_fetches_and_bad_bytes_stay_out(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        lock = json.loads((pay.ROOT / pay.LOCK).read_bytes())
        scope = json.loads((pay.ROOT / "config/nonprofit.lock.json").read_bytes())
        (root / "config").mkdir()
        for e in scope["editions"]:
            if e["id"] in lock["schedule_h"]:
                path = root / e["path"]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixture")
                e.update(sha256=pay.capture.digest(b"fixture"), bytes=7)
                lock["schedule_h"][e["id"]] = e["sha256"]
        (root / "config/nonprofit.lock.json").write_text(json.dumps(scope), encoding="utf-8")
        (root / pay.LOCK).write_text(json.dumps(lock), encoding="utf-8")
        with patch.object(pay, "ROOT", root), patch.object(pay.capture, "get", return_value=b"bad") as get:
            with self.assertRaises(FileNotFoundError):
                pay.run(verify=True)
            get.assert_not_called()
            with self.assertRaisesRegex(ValueError, "Publisher bytes changed"):
                pay.run(fetch=True)
            self.assertFalse((root / pay.RAW).exists())

    def test_locked_summary_if_present(self):
        if not (pay.ROOT / pay.OUTPUT).exists():
            self.skipTest("Local pay summary not built")
        with patch.object(pay.capture, "get", side_effect=AssertionError("Unexpected network access")):
            summary = pay.run(verify=True)
        stats = summary["stats"]
        self.assertEqual(sum(stats["reasons"].values()), len(summary["by_filing"]))
        self.assertEqual(stats["all"]["n"] - stats["all"]["repeated_name_filings"], stats["no_repeats"]["n"])
        self.assertEqual((stats["matched"], stats["all"]["n"], stats["single"]["n"]), (909, 563, 468))
        anchor = summary["by_filing"]["OID-202601349349309360"]["role"]
        self.assertEqual([anchor[k] for k in ("org", "related", "other", "total")],
                         [0, 1153506, 134777, 1288283])
        for row in summary["by_filing"].values():
            self.assertEqual(row["role"] is not None, row["status"] == "Matched")
            if row["role"]:
                self.assertEqual(set(row["role"]), set(anchor))
                self.assertEqual(row["role"]["j_org"] + row["role"]["j_related"], row["role"]["total"])
