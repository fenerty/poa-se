"""Offline contract and evidence checks for the manually reviewed event register."""
import csv
import json
from collections import defaultdict
from datetime import date
from pathlib import Path
import unittest
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
REGISTER = json.loads((ROOT / "config/leadership-events.json").read_text(encoding="utf-8"))
EVENTS = REGISTER["events"]
BY_ID = {event["id"]: event for event in EVENTS}
SOURCES = {
    "ihpl.llu.edu", "scholarsrepository.llu.edu", "news.llu.edu",
    "www.aspirus.org", "www.unitypoint.org", "www.beaconhealthsystem.org",
    "www.luminishealth.org", "www.adena.org", "news.vumc.org",
    "www.lifepointhealth.net", "wvumedicine.org", "medicine.wvu.edu",
    "www.prweb.com", "www.rochesterregional.org",
}


class LeadershipEvents(unittest.TestCase):
    def test_primary_sources_and_grain(self):
        self.assertEqual(len(BY_ID), len(EVENTS))
        keys = {(e["ccn"], e["role"], e["effective"], e["url"]) for e in EVENTS}
        self.assertEqual(len(keys), len(EVENTS))
        for e in EVENTS:
            with self.subTest(event=e["id"]):
                self.assertRegex(e["id"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
                self.assertIn(e["scope"], {"hospital", "multi_hospital", "regional", "system"})
                self.assertIn(e["event_type"], {
                    "ceo_transition", "confirmation", "role_expansion", "interim",
                    "president_transition", "regional_transition", "affiliation", "announcement",
                })
                for field in ("title", "hospital", "detail", "source_type", "role"):
                    self.assertTrue(e[field].strip())
                url = urlsplit(e["url"])
                self.assertEqual(url.scheme, "https")
                self.assertIn(url.hostname, SOURCES)
                self.assertGreater(len(url.path), 1)
                if "support_url" in e:
                    self.assertEqual(urlsplit(e["support_url"]).scheme, "https")
                    self.assertIn(urlsplit(e["support_url"]).hostname, SOURCES)
                self.assertIn(e["changes_shared"], (None, True, False))
                if e["changes_shared"] is not None:
                    self.assertIs(type(e["changes_shared"]), bool)
                    self.assertTrue(e["related_ccns"])
                    self.assertIn(e["scope"], {"multi_hospital", "regional"})
                    self.assertTrue(e["effective"])
                if e["reporting_year"] is not None:
                    self.assertIs(type(e["reporting_year"]), int)
                    self.assertIn(e["reporting_year"], range(2011, 2025))
                if e["event_type"] in {"announcement", "affiliation", "confirmation"}:
                    self.assertIsNone(e["changes_shared"])

    def test_dates_preserve_source_precision(self):
        self.assertGreaterEqual(sum(e["event_type"] == "ceo_transition" and bool(e["effective"])
                                    for e in EVENTS), 6)
        for e in EVENTS:
            with self.subTest(event=e["id"]):
                for key in ("announcement_date", "publication_date", "effective", "checked"):
                    value = e[key]
                    if value is not None:
                        self.assertEqual(date.fromisoformat(value).isoformat(), value)
                        self.assertLessEqual(value, e["checked"])
                self.assertLessEqual(e["checked"], REGISTER["checked"])
                basis = e["date_basis"]
                self.assertIn(basis, {"appointment", "immediate", "agreement", "affiliation", "undated"})
                self.assertEqual(e["effective"] is None, basis == "undated")
                if basis == "immediate":
                    self.assertEqual(e["effective"], e["announcement_date"])
                if basis == "undated":
                    self.assertIsNotNone(e["publication_date"])
                    self.assertIn(e["event_type"], {"affiliation", "announcement"})
                if e["event_type"] == "announcement":
                    self.assertIsNone(e["effective"])
                if e["event_type"] == "ceo_transition":
                    self.assertIn(basis, {"appointment", "immediate"})
                    self.assertIn(e["scope"], {"hospital", "multi_hospital", "system"})

    def test_reporting_and_real_appointments_stay_separate(self):
        llu = [e for e in EVENTS if e["ccn"] == "050327"]
        self.assertEqual({e["reporting_year"] for e in llu}, {2013})
        self.assertIsNone(BY_ID["llu-childrens-2014"]["effective"])
        self.assertEqual(BY_ID["llu-interim-2014"]["effective"], "2014-07-01")
        self.assertIsNone(BY_ID["llu-interim-2014"]["changes_shared"])
        self.assertEqual(BY_ID["rochester-system-2022"]["scope"], "system")
        self.assertIsNone(BY_ID["llu-medical-center-2014"]["effective"])
        self.assertIsNone(BY_ID["llu-trustees-2021"]["effective"])
        interim = BY_ID["llu-interim-2021"]
        self.assertEqual(interim["effective"], "2021-10-25")
        self.assertEqual(interim["event_type"], "interim")
        self.assertIsNone(interim["changes_shared"])
        self.assertEqual(BY_ID["riverview-aspirus-2015"]["reporting_year"], 2019)
        self.assertEqual(BY_ID["riverview-aspirus-2015"]["effective"], "2015-03-03")
        self.assertIsNone(BY_ID["three-rivers-beacon-2021"]["effective"])

    def test_concurrent_assignments_and_management_levels(self):
        local, market = BY_ID["kershaw-local-2019"], BY_ID["kershaw-market-2019"]
        self.assertEqual((local["scope"], market["scope"]), ("hospital", "regional"))
        for e in (local, market):
            self.assertEqual(e["ccn"], "420048")
            self.assertEqual(e["effective"], "2019-08-13")
            self.assertEqual(e["publication_date"], "2019-08-14")
        self.assertEqual(local["event_type"], "confirmation")
        self.assertEqual(BY_ID["wetzel-joint-2018"]["date_basis"], "agreement")
        self.assertIsNone(BY_ID["parkview-ennis-2020"]["changes_shared"])
        self.assertEqual(BY_ID["wetzel-president-2021"]["event_type"], "president_transition")
        self.assertIs(BY_ID["grant-interim-2022"]["changes_shared"], True)
        self.assertEqual(BY_ID["grant-interim-2022"]["related_ccns"], ["511321"])

    def test_facility_evidence(self):
        records = defaultdict(dict)
        for e in EVENTS:
            ccns = [e["ccn"], *e["related_ccns"]]
            self.assertEqual(len(ccns), len(set(ccns)))
            self.assertEqual(ccns, [r["ccn"] for r in e["cms_records"]])
            for r in e["cms_records"]:
                self.assertRegex(r["ccn"], r"^\d{6}$")
                self.assertGreater(r["record"], 0)
                self.assertEqual(r["year"], int((e["effective"] or e["publication_date"])[:4]))
                locator = records[r["year"]]
                self.assertEqual(locator.setdefault(r["record"], r), r)
        self.assertTrue(records)

    def test_cms_rows_when_raw_editions_are_available(self):
        editions = json.loads((ROOT / "config/cms.lock.json").read_text(encoding="utf-8"))["editions"]
        by_year = {e["year"]: e for e in editions}
        wanted = defaultdict(dict)
        for event in EVENTS:
            for r in event["cms_records"]:
                wanted[r["year"]][r["record"]] = r
        for year, required in wanted.items():
            edition = by_year[year]
            path = ROOT / edition["path"]
            if not path.is_file():
                self.skipTest("Restore locked CMS files for the source row check")
            with path.open(encoding=edition["encoding"], newline="") as stream:
                for index, row in enumerate(csv.DictReader(stream), 1):
                    if index in required:
                        r = required.pop(index)
                        self.assertEqual(
                            (row["Provider CCN"], row["Hospital Name"], row["City"], row["State Code"]),
                            (r["ccn"], r["name"], r["city"], r["state"]),
                            (year, index),
                        )
            self.assertFalse(required, f"Missing cost report rows for {year}")


if __name__ == "__main__":
    unittest.main()
