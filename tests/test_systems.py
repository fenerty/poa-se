"""Offline checks for the AHRQ hospital affiliation bridge."""
import csv
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline import systems


HEADER = b"ccn,health_sys_id,health_sys_name\n"
SAMPLE = HEADER + (
    b'010099,HSI00000001,"Example, North"\n'
    b'010099,HSI00000002,Example South\n'
    b'33009F,,\n'
)


class SystemsTest(unittest.TestCase):
    def test_duplicate_ccns_and_empty_links_survive(self):
        data, stats = systems.normalize(SAMPLE)
        rows = list(csv.DictReader(io.StringIO(data.decode())))
        self.assertEqual(stats, dict(rows=3, unique_ccns=2, linked_rows=2,
                                     unlinked_rows=1, unique_system_ids=2))
        self.assertEqual([r["ccn"] for r in rows], ["010099", "010099", "33009F"])
        self.assertEqual([r["system_id"] for r in rows], ["HSI00000001", "HSI00000002", ""])
        self.assertEqual(rows[0]["system_name"], "Example, North")
        self.assertEqual(rows[2]["source_record"], "HospitalRanker CSV row 4")
        self.assertTrue(all(not r["hospital_name"] and r["year"] == "2023" for r in rows))

    def test_schema_and_field_contract(self):
        for data in [b"<html>Access denied</html>", HEADER, HEADER + b"1234,,\n",
                     HEADER + b"010099,HSI00000001,\n", HEADER + b"010099,,Name\n",
                     HEADER + b"010099,2,Name\n", HEADER + b"010099,,extra,field\n"]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                systems.normalize(data)

    def fixture(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        lock = json.loads((systems.ROOT / systems.LOCK).read_text(encoding="utf-8"))
        self.enterContext(patch.object(systems, "ROOT", root))
        bridge, lock["counts"] = systems.normalize(SAMPLE)
        for item, raw in [(lock, SAMPLE), (lock["output"], bridge)]:
            item.update(bytes=len(raw), sha256=systems.digest(raw))
        path = root / systems.LOCK
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(lock), encoding="utf-8")
        return root, lock

    def test_restore_verify_and_detect_changed_output(self):
        root, lock = self.fixture()
        with patch.object(systems, "get", return_value=SAMPLE) as fetch:
            with self.assertRaises(FileNotFoundError):
                systems.run(verify=True)
            systems.run(fetch=True)
            systems.run(fetch=True)
            self.assertEqual(systems.run(verify=True), lock["counts"])
            fetch.assert_called_once_with(lock["url"])
            (root / systems.BRIDGE).write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                systems.run(verify=True)
            self.assertEqual((root / systems.BRIDGE).read_bytes(), b"altered")

    def test_bad_download_never_becomes_a_cached_file(self):
        root, _ = self.fixture()
        with patch.object(systems, "get", return_value=SAMPLE.replace(b"North", b"South")):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                systems.run(fetch=True)
        self.assertFalse((root / systems.RAW).exists())
        self.assertFalse((root / systems.BRIDGE).exists())

    def test_reject_floating_mirror_or_changed_edition(self):
        _, lock = self.fixture()
        for edit in (dict(year=2024), dict(url=lock["url"].replace(lock["url"].split("/")[5], "main")),
                     dict(path="data/raw/other.csv"), dict(publisher_url="https://example.org/")):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                systems.validate_lock({**lock, **edit})

    def test_lancaster_in_pinned_extract_if_available(self):
        source = systems.ROOT / systems.RAW
        if not source.is_file():
            self.skipTest("Run pipeline/systems.py --fetch for local source checks")
        lock = json.loads((systems.ROOT / systems.LOCK).read_text(encoding="utf-8"))
        data = source.read_bytes()
        systems.verify_bytes(data, lock)
        bridge, counts = systems.normalize(data)
        systems.verify_bytes(bridge, lock["output"])
        self.assertEqual(counts, lock["counts"])
        rows = list(csv.DictReader(io.StringIO(bridge.decode())))
        penn = [r for r in rows if r["system_id"] == "HSI00000820"]
        self.assertEqual(len(penn), 9)
        lancaster, = [r for r in penn if r["ccn"] == "390100"]
        self.assertEqual(lancaster["system_name"], "University of Pennsylvania Health System")
        self.assertEqual(lancaster["source_record"], "HospitalRanker CSV row 2515")
