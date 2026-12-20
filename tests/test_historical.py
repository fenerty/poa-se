"""Offline fixtures for the two CMS archive editions."""

import csv
import io
import json
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline import historical as h


HEADER = b"Facility ID,Facility Name,Address,City/Town,State,ZIP Code,Unused\r\n"
ROW = b'00001A,"SAMPLE, HOSPITAL", 2 MAIN ROAD ,CITY,MA,01234,ignore\r\n'


def metadata(data, path):
    return {"path": path.as_posix(), "bytes": len(data), "sha256": h.digest(data)}


def fixture(stamp, body=HEADER + ROW):
    with io.BytesIO() as buffer:
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("Other.csv", b"unrelated")
            archive.writestr(h.MEMBER, body)
        raw = buffer.getvalue()
    filename = f"hospitals_{stamp}.zip"
    row = dict(id=f"cms-hgi-{stamp}", as_of=stamp, publisher_date=stamp, rows=1,
               url=h.ARCHIVE + filename, captured_at="2026-12-20T01:26:51+00:00",
               **metadata(raw, h.RAW / filename),
               member=dict(name=h.MEMBER, encoding="utf-8-sig",
                           **metadata(body, h.RAW / f"directory_{stamp}.csv")))
    return row, raw


class HistoricalTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(h, "ROOT", self.root))
        self.entries, self.zips = zip(*(fixture(stamp) for stamp in h.DATES))
        self.expected, self.counts = h.normalize((e, HEADER + ROW) for e in self.entries)
        self.lock = dict(editions=self.entries, counts=self.counts,
                         output=dict(columns=list(h.FIELDS), **metadata(self.expected, h.OUTPUT)))
        h.save(self.root / h.LOCK, json.dumps(self.lock).encode())

    def test_same_ccn_in_two_editions_preserves_both_observations(self):
        rows = list(csv.DictReader(io.StringIO(self.expected.decode())))
        self.assertEqual(self.counts, {"rows": 2, "unique_ccns": 1})
        self.assertEqual([r["as_of"] for r in rows], list(h.DATES))
        for e, r in zip(self.entries, rows):
            self.assertEqual(list(r.values()), [
                "00001A", "SAMPLE, HOSPITAL", "2 MAIN ROAD", "CITY", "MA",
                "01234", "1", e["as_of"], e["id"]
            ])

    def test_duplicate_key_in_one_edition_and_malformed_locations_rejected(self):
        for bad in [HEADER + ROW * 2, HEADER + ROW.replace(b"01234", b"1234"),
                    HEADER + ROW.replace(b"00001A", b"1A"), HEADER + ROW.replace(b"CITY", b""),
                    HEADER.replace(b"City/Town", b"Different") + ROW]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                h.normalize([(self.entries[0], bad)])

    def test_verify_is_offline_and_rebuild_recovers_missing_csv(self):
        with patch.object(h, "download", side_effect=self.zips) as get:
            with self.assertRaises(FileNotFoundError):
                h.run(verify=True)
            get.assert_not_called()
            self.assertEqual(h.run(fetch=True), self.counts)
            self.assertEqual(get.call_count, 2)
            target = self.root / h.OUTPUT
            target.unlink()
            with self.assertRaises(FileNotFoundError):
                h.run(verify=True)
            self.assertFalse(target.exists())
            h.run()
            self.assertEqual(target.read_bytes(), self.expected)
            self.assertEqual(h.run(verify=True), self.counts)
            self.assertEqual(get.call_count, 2)

    def test_corrupt_source_prevents_partial_install(self):
        with patch.object(h, "download", side_effect=[self.zips[0], self.zips[1] + b"!"]):
            with self.assertRaisesRegex(ValueError, "mismatch"):
                h.run(fetch=True)
        self.assertFalse((self.root / h.RAW).exists())
        self.entries[0]["member"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "mismatch"):
            h.extract(self.zips[0], self.entries[0])

    def test_reject_unexpected_source_and_preserve_modified_file(self):
        with patch.object(h, "download", side_effect=self.zips):
            h.run(fetch=True)
        bad = self.root / self.entries[0]["member"]["path"]
        bad.write_bytes(b"local changes")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            h.run(fetch=True)
        self.assertEqual(bad.read_bytes(), b"local changes")
        self.entries[0]["url"] = "https://example.org/wrong.zip"
        with self.assertRaisesRegex(ValueError, "archive details"):
            h.validate(self.lock)


if __name__ == "__main__":
    unittest.main()
