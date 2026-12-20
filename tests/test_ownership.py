"""Offline tests for organization-level hospital CHOW transactions."""
import csv
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline import ownership


def event(code="CH", old="010001", new="010001", **changes):
    row = dict.fromkeys(ownership.HEADER, "")
    row.update({"CHOW TYPE CODE": code, "CHOW TYPE TEXT": ownership.TYPES[code],
                "EFFECTIVE DATE": "11/15/2024"})
    for side, number in [("BUYER", new), ("SELLER", old)]:
        row.update({f"ENROLLMENT ID - {side}": "O20000000000001",
                    f"ASSOCIATE ID - {side}": "0000001234", f"CCN - {side}": number,
                    f"ORGANIZATION NAME - {side}": "Test, Inc", f"ENROLLMENT STATE - {side}": "AL"})
    return {**row, **changes}


def source(*rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, ownership.HEADER)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("cp1252")


class OwnershipTests(unittest.TestCase):
    def test_event_grain_and_code_distinctions(self):
        original = source(event("CH"), event("AM", old="010002"),
                          event("AM", old="010003"), event("CO", old="010004A", new="01Z004"))
        payload, counts = ownership.normalize(original)
        rows = list(csv.DictReader(io.StringIO(payload.decode())))
        self.assertEqual(counts["by_type"], {"CH": 1, "AM": 2, "CO": 1})
        self.assertEqual([r["source_record"] for r in rows], ["1", "2", "3", "4"])
        self.assertEqual([r["buyer_ccn"] for r in rows[:3]], ["010001"] * 3)
        self.assertEqual(rows[-1]["seller_ccn"], "010004A")
        self.assertEqual(rows[-1]["buyer_associate_id"], "0000001234")
        self.assertEqual(rows[-1]["effective_date"], "2024-11-15")
        self.assertEqual(rows[-1]["buyer_name"], "Test, Inc")
        self.assertEqual(rows[-1]["seller_npi"], "")

    def test_type_comes_from_cms_even_when_the_numbers_behave_unusually(self):
        _, counts = ownership.normalize(source(event("AM"), event("CH", old="010002")))
        self.assertEqual(counts["same_ccn_by_type"], {"AM": 1, "CH": 0, "CO": 0})

    def test_contract_rejects_unexpected_input(self):
        for raw in [source(), b"PERSON,ROLE\n", source(event(**{"CHOW TYPE TEXT": "MERGER"})),
                    source(event(**{"CHOW TYPE CODE": "XX"})), source(event(old="123")),
                    source(event(**{"ORGANIZATION NAME - BUYER": ""})),
                    source(event(**{"EFFECTIVE DATE": "02/30/2024"})),
                    source(event(**{"EFFECTIVE DATE": "12/31/2015"}))]:
            with self.subTest(raw=raw[:24]), self.assertRaises(ValueError):
                ownership.normalize(raw)

    def test_verify_offline_and_restore(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        lock = json.loads((ownership.ROOT / ownership.LOCK).read_text(encoding="utf-8"))
        raw = source(event())
        result, lock["counts"] = ownership.normalize(raw)
        for data, item in [(raw, lock["editions"][0]), (result, lock["output"])]:
            item.update(rows=1, bytes=len(data), sha256=ownership.digest(data))
        self.enterContext(patch.object(ownership, "ROOT", root))
        path = root / ownership.LOCK
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(lock), encoding="utf-8")
        with patch.object(ownership, "get", return_value=raw) as get:
            with self.assertRaises(FileNotFoundError):
                ownership.run(verify=True)
            self.assertEqual(ownership.run(fetch=True), lock["counts"])
            self.assertEqual(ownership.run(verify=True), lock["counts"])
            get.assert_called_once_with(ownership.URL)
            (root / ownership.OUTPUT).write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                ownership.run(verify=True)
            lock["editions"][0]["url"] = "https://example.org/other.csv"
            path.write_text(json.dumps(lock), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "source, path or edition"):
                ownership.run(fetch=True)

    def test_pinned_source_when_available(self):
        if not (ownership.ROOT / ownership.RAW).exists():
            self.skipTest("Run pipeline/ownership.py --fetch for local data checks")
        stats = ownership.run(verify=True)
        self.assertEqual(stats["by_type"], {"CH": 663, "AM": 116, "CO": 0})
        self.assertEqual(stats["unique_ccns"], 891)
        with (ownership.ROOT / ownership.OUTPUT).open(encoding="utf-8", newline="") as stream:
            sales = [r for r in csv.DictReader(stream)
                     if r["buyer_ccn"] == "360112" and r["effective_date"] == "2022-03-01"]
        self.assertEqual(len(sales), 4)
