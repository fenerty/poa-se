"""Independent source checks for the reviewed register extension."""
import csv
import json
import unittest
from collections import Counter
from datetime import date, timedelta
from pipeline import geisinger as geo


class Geisinger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = geo.run(verify=True)
        cls.events = {e["id"]: e for e in cls.data["events"]}

    def test_scope(self):
        legacy = geo.assignment("site/watch-data.js", "MOC_WATCH")
        self.assertTrue(set(self.events).isdisjoint(e["id"] for e in legacy["events"]))
        rows = list(self.events.values())
        self.assertEqual(len({r["url"] for r in rows}), 12)
        self.assertEqual(sum("reporting" in r for r in rows),3)
        self.assertIsNone(self.events["geisinger-president-2024"]["effective"])
        self.assertEqual(self.events["geisinger-president-2024"]["reporting"]["published"],"2024-06-13")
        self.assertEqual(len({r["ccn"] for r in rows}), 6)
        self.assertEqual(Counter(r["scope"] for r in rows), {"system":7,"hospital":2,"regional":3})
        self.assertEqual(Counter(r["date_basis"] for r in rows), {"scheduled":4,"affiliation":1,"undated":7})
        for r in rows:
            self.assertTrue(r["locator"] and r["publisher"])
            self.assertIsNone(r["changes_shared"])
            if r["event_type"] == "role_observation":
                self.assertIsNone(r["effective"])
            if not r["effective"]:
                self.assertEqual(r["periods"], [])
        self.assertEqual(self.events["geisinger-central-2024"]["related_ccns"], ["390006"])
        self.assertEqual(self.events["geisinger-moosic-2023"]["ccn"], "394059")
        self.assertEqual(self.events["geisinger-rehab-2025"]["ccn"], "393047")

    @unittest.skipUnless((geo.ROOT / "data/raw/cms").is_dir(), "Requires data/raw/cms")
    def test_locators_against_raw_cms_files(self):
        locators = {(r["year"], r["record"]): r for e in self.events.values() for r in e["cms_records"]}
        for src in json.loads((geo.ROOT / "config/cms.lock.json").read_bytes())["editions"]:
            if not any(y == src["year"] for y, _ in locators):
                continue
            with (geo.ROOT / src["path"]).open(encoding=src["encoding"], newline="") as stream:
                for index, row in enumerate(csv.DictReader(stream), 1):
                    loc = locators.pop((src["year"], index), None)
                    if loc:
                        for name, key in [("Provider CCN","ccn"),("Hospital Name","name"),("City","city"),("State Code","state")]:
                            self.assertEqual(row[name].strip(), loc[key])
        self.assertFalse(locators)

    def test_periods_skip_event_day(self):
        closing = self.events["geisinger-risant-2024"]
        self.assertEqual(closing["effective"], "2024-03-31")
        self.assertEqual(closing["publication_date"], "2024-04-02")
        self.assertEqual([p["report"] for p in closing["periods"]], ["795382", "820613"])
        self.assertIsNone(self.events["geisinger-president-2024"]["effective"])
        self.assertEqual([p["side"] for p in self.events["geisinger-medical-2025"]["periods"]], ["before"])
        for row in self.events.values():
            for p in row["periods"]:
                change = date.fromisoformat(row["effective"])
                days = (change - date.fromisoformat(p["last"]) if p["side"] == "before"
                        else date.fromisoformat(p["first"]) - change)
                self.assertLessEqual(timedelta(days=1), days)
                self.assertLessEqual(days, timedelta(days=366))


if __name__ == "__main__":
    unittest.main()
