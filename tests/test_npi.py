"""Offline tests for hospital identity evidence, independent of the matching rules."""
import csv
import io
import json
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from pipeline import npi


PRIMARY = (b"ENROLLMENT ID,CCN,NPI,MULTIPLE NPI FLAG,ORGANIZATION NAME,DOING BUSINESS AS NAME,"
           b"ADDRESS LINE 1,ADDRESS LINE 2,CITY,STATE,ZIP CODE\n"
           b"A,010001,1234567890,Y,North,North General,1 MAIN ST,,Town,AL,12345\n"
           b"B,010001A,1234567890,N,North,,2 MAIN ST,,Town,AL,12345\n")
EXTRA = b"ENROLLMENT ID,NPI\nA,1234567891\n"
NAMES = b"5,1234567890,The North,3,03/04/2019\n6,1234567890,Old North,4,04/04/2020\n"
REGISTRY = (b"1,1234567890,2,,North,<UNAVAIL>,6,1 MAIN ST,,Town,AL,12345,04/01/2008,06/30/2025,,\n"
            b"2,1234567891,,,,,,,,,,,,,01/01/2025,\n")


class ProviderTests(unittest.TestCase):
    def test_grain_dates_and_ambiguity(self):
        links = list(npi.pecos_links(PRIMARY, EXTRA))
        result, counts = npi.normalize(links, REGISTRY, NAMES)
        rows = list(csv.DictReader(io.StringIO(result.decode())))
        self.assertEqual(counts["shared_npis"], 1)
        self.assertEqual(counts["deactivated_npis"], 1)
        self.assertEqual({r["ccn"] for r in rows}, {"010001", "010001A"})
        self.assertEqual({r["shared_ccns"] for r in rows if r["npi"] == "1234567890"}, {"2"})
        self.assertEqual({r["source"] for r in rows if r["npi_role"] == "additional"}, {"PECOS"})
        self.assertEqual({r["name_kind"] for r in rows}, {"legal", "dba", "former"})
        self.assertNotIn("<UNAVAIL>", result.decode())
        first = next(r for r in rows if r["name"] == "The North")
        self.assertEqual((first["source_record"], first["npi_record"], first["name_created"]),
                         ("5", "1", "2019-03-04"))

    def test_no_imputed_relationships(self):
        with self.assertRaisesRegex(ValueError, "flag mismatch"):
            list(npi.pecos_links(PRIMARY, EXTRA.replace(b"A,", b"X,")))
        with self.assertRaisesRegex(ValueError, "missing enrollment"):
            list(npi.pecos_links(PRIMARY, EXTRA + b"X,1234567892\n"))
        with self.assertRaisesRegex(ValueError, "Invalid NPI"):
            list(npi.pecos_links(PRIMARY, EXTRA.replace(b"1234567891", b"000")))
        with self.assertRaisesRegex(ValueError, "duplicate registry"):
            npi.normalize(list(npi.pecos_links(PRIMARY, EXTRA)), REGISTRY * 2, NAMES)

    def test_archive_filter_quoted_csv_and_record_number(self):
        header = b'"NPI","name","code","date"\n'
        body = header + b'"1234567891","East","3",""\n"1234567890","North, East","5",""\n'
        with ZipFile(io.BytesIO(), "w") as z:
            z.writestr("names.csv", body)
            meta = dict(member="names.csv", member_bytes=len(body), rows=2,
                        retained_rows=1, header_sha256=npi.digest(header))
            result = npi.subset(z, "othername", meta, {b"1234567890"})
            self.assertEqual(result, b'2,1234567890,"North, East",5,\n')
            with self.assertRaisesRegex(ValueError, "count changed"):
                npi.subset(z, "othername", meta, set())

    def test_reject_changed_download(self):
        target = Path(self.enterContext(TemporaryDirectory())) / "test.csv"
        item = dict(url=npi.URLS["enrollments"], bytes=3, sha256=npi.digest(b"abc"), path="test.csv")
        with patch.object(npi.urllib.request, "urlopen") as call:
            resp = call.return_value.__enter__.return_value
            resp.status = 200
            resp.geturl.return_value = item["url"]
            resp.read.side_effect = [b"abd", b""]
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                npi.restore(item, target)
        self.assertFalse(target.exists())

    def test_pinned_campus_addresses(self):
        lock = json.loads((npi.ROOT / npi.LOCK).read_text(encoding="utf-8"))
        npi.validate(lock)
        if not (npi.ROOT / npi.OUTPUT).exists():
            self.skipTest("Run pipeline/npi.py --fetch to check local names")
        npi.verify_file(npi.ROOT / npi.OUTPUT, lock["output"])
        with (npi.ROOT / npi.OUTPUT).open(encoding="utf-8", newline="") as f:
            names = [r for r in csv.DictReader(f) if r["ccn"] == "390100" and r["source"] == "NPPES"]
        self.assertIn(("1104875103", "LANCASTER"), {(r["npi"], r["city"]) for r in names})
        self.assertIn(("1245571942", "PARKESBURG"), {(r["npi"], r["city"]) for r in names})
