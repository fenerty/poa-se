"""Part VI line 6 extraction tests, all offline."""
import csv
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree

from pipeline import narratives


def example(*records, year="2024", oid="OID-123456789012345678"):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=narratives.HEADER)
    writer.writeheader()
    for reference, explanation in records:
        writer.writerow(dict(OBJECTID=oid, TAX_YEAR=year, SH_06_RETURN_REFERENCE=reference,
                             SH_06_EXPLANATION_TEXT=explanation))
    return stream.getvalue().encode("utf-8-sig")


class NarrativesTest(unittest.TestCase):
    def test_complete_reference_variants(self):
        for ref in ["  PART VI, LINE   6:", "Pt. VI Ln. 6", "Schedule H, Part VI, Line 6",
                    "SCHEDULE H, PART VI; QUESTION 6", "PART VI, ITEM 6",
                    "PART VI, LINE 6 (CON'T):", "PART VI, LINE 6 (continuation):",
                    "Part VI Line 6 - Affilated Health Care System",
                    "Part VI, 6. Affiliated Health Care System cont.",
                    "Part VI, Line 6 - Description of Affiliated System"]:
            with self.subTest(reference=ref):
                self.assertEqual(narratives.classify(ref), "part_vi_line_6")
        for ref in ["Affiliated health care system", "6. Affiliated Healthcare System:",
                    "SCHEDULE H, PART VI - AFFILIATED HEALTH CARE SYSTEMS"]:
            with self.subTest(reference=ref):
                self.assertEqual(narratives.classify(ref), "affiliation_heading")

    def test_exclude_wrong_parts_multi_line_and_ambiguous_labels(self):
        for ref in ["PART I, LINE 6A", "PART VI, LINE 6A:", "Part VI Line 6(b)",
                    "Part VI Line 16", "Part VI Line 60", "Part VI Line 6.1",
                    "Part VI Line 6 & 7", "Part VI Lines 2, 4, 5, and 6",
                    "FORM 990, PART VI, LINE 6", "Part VI, Line 5",
                    "Schedule H, Part I, Line 6a Affiliated Health Care System",
                    "Schedule H, Part V, Section B, Line 16a FAP website",
                    "Part VI Line 6 unrelated question", "Line 6", ""]:
            with self.subTest(reference=ref):
                self.assertNotIn(narratives.classify(ref), {"part_vi_line_6", "affiliation_heading"})

    def test_no_inference_from_text_and_no_deduplication(self):
        rows = example(("Part I Line 7", "See Part VI line 6"),
                       ("PART VI, LINE 6:", "Example, Incorporated\nEast"),
                       ("PART VI, LINE 6 (CONTINUED):", "Example, Incorporated\nEast"),
                       ("PART VI, LINE 6:", " "),
                       ("6. Affiliated Health Care System:", "N/A"))
        result, counts = narratives.normalize(rows)
        rendered = list(csv.DictReader(io.StringIO(result.decode(), newline="")))
        self.assertEqual([row["source_record"] for row in rendered], ["2", "3", "5"])
        self.assertEqual(rendered[0]["description"], "Example, Incorporated\nEast")
        self.assertEqual(rendered[2]["description"], "N/A")
        self.assertEqual(counts["included_oids"], 1)
        self.assertEqual(counts["multiple_rows_oids"], 1)
        self.assertEqual(counts["included_rows"] + counts["excluded_rows"], 5)
        self.assertEqual(counts["reasons"]["empty_description"], 1)

    def test_bad_source_or_edition(self):
        for raw in [b"<html>", example(), example(("Part VI Line 6", "Text"), year="2023"),
                    example(("Part VI Line 6", "Text"), oid="not-an-object-id"), example() + b"x\n"]:
            with self.assertRaises(ValueError):
                narratives.normalize(raw)

    def test_download_cap_with_or_without_content_length(self):
        with patch.object(narratives, "MAX_BYTES", 4), patch.object(
                narratives.urllib.request, "urlopen") as open_url:
            response = open_url.return_value.__enter__.return_value
            response.status = 200
            response.geturl.return_value = narratives.URL
            response.headers = {"Content-Length": "5"}
            with self.assertRaisesRegex(ValueError, "200 MB"):
                narratives.download(narratives.URL)
            response.read.assert_not_called()
            response.headers = {}
            response.read.return_value = b"abcde"
            with self.assertRaisesRegex(ValueError, "200 MB"):
                narratives.download(narratives.URL)
            response.read.assert_called_once_with(5)

    def test_offline_verification_and_pinned_download(self):
        raw = example(("Part VI, Line 6", "Example response"))
        result, counts = narratives.normalize(raw)
        lock = json.loads((narratives.ROOT / narratives.LOCK).read_text(encoding="utf-8"))
        lock["counts"] = counts
        for item, data in [(lock, raw), (lock["output"], result)]:
            item.update(bytes=len(data), sha256=narratives.digest(data))
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(narratives, "ROOT", root))
        path = root / narratives.LOCK
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(lock), encoding="utf-8")
        with patch.object(narratives, "download", return_value=raw) as fetch:
            with self.assertRaises(FileNotFoundError):
                narratives.run(verify=True)
            self.assertEqual(narratives.run(fetch=True), counts)
            self.assertEqual(narratives.run(verify=True), counts)
            fetch.assert_called_once_with(narratives.URL)
            (root / narratives.OUTPUT).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                narratives.run(verify=True)
            lock["url"] += "?another=version"
            path.write_text(json.dumps(lock), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "source or edition"):
                narratives.run()

    def test_lancaster_cross_check_if_originals_are_present(self):
        source = narratives.ROOT / narratives.RAW
        xml = narratives.ROOT / "data/raw/nonprofit/lancaster.xml"
        if not source.is_file() or not xml.is_file():
            self.skipTest("Local NCCS and IRS inputs unavailable")
        lock = json.loads((narratives.ROOT / narratives.LOCK).read_text(encoding="utf-8"))
        data = source.read_bytes()
        narratives.verify_bytes(data, lock)
        result, counts = narratives.normalize(data)
        self.assertEqual(counts, lock["counts"])
        narratives.verify_bytes(result, lock["output"])
        rows = csv.DictReader(io.StringIO(result.decode("utf-8"), newline=""))
        note, = [row for row in rows if row["oid"] == "OID-202601349349309360"]
        self.assertEqual(note["source_record"], "4730")
        filed = ElementTree.parse(xml).findall(".//{*}IRS990ScheduleH//{*}ExplanationTxt")
        self.assertIn(note["description"], [e.text for e in filed])
