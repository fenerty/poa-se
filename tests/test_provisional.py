"""Offline FY2025 HCRIS identity checks with synthetic, headerless inputs."""

import csv
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from pipeline import provisional as p

RPT = "801,2,010001,,2,10/01/2024,09/30/2025,04/18/2026,N,N,U,13001,4,04/15/2026,F,,,03/31/2026\n"
ALPHA = """801,S200001,00100,00100,1 FIRST ST
801,S200001,00200,00100,TEST CITY
801,S200001,00200,00200,MA
801,S200001,00200,00300,01234-
801,S200001,00300,00100,"SAMPLE HOSPITAL, WEST"
801,S200001,00300,00200,010001
801,S200001,00700,00100,OTHER COMPONENT
801,S200001,02000,00100,10/01/2024
801,S200001,02000,00200,09/30/2025
"""


def fixture(rpt=RPT, alpha=ALPHA):
    def spec(name, text):
        return dict(name=name, bytes=len(text), rows=len(text.splitlines()), sha256=p.digest(text.encode()))

    data = io.BytesIO()
    with zipfile.ZipFile(data, mode="w") as z:
        z.writestr(p.RPT, rpt)
        z.writestr(p.ALPHA, alpha)
    raw = data.getvalue()
    return raw, dict(id="cms-hcris-fy2025", path=p.ZIP.as_posix(), url=p.URL, rows=len(rpt.splitlines()),
                     as_of="2026-09-30", publisher_date="2026-10-06", year=2025,
                     captured_at="2026-12-20T01:30:27+00:00", sha256=p.digest(raw), bytes=len(raw),
                     rpt=spec(p.RPT, rpt), alpha=spec(p.ALPHA, alpha))


def extract(raw, entry):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return p.normalize(z, entry)


class ProvisionalTest(unittest.TestCase):
    def test_header_and_s2_locators(self):
        output, counts = extract(*fixture())
        row, = csv.DictReader(io.StringIO(output.decode()))
        self.assertEqual(row["ccn"], "010001")
        self.assertEqual(row["zip"], "01234-")
        self.assertEqual((row["report"], row["record"]), ("801", "1"))
        self.assertEqual((row["name"], row["name_record"]), ("SAMPLE HOSPITAL, WEST", "5"))
        self.assertEqual((row["begin"], row["end"]), ("2024-10-01", "2025-09-30"))
        self.assertEqual((row["begin_record"], row["end_record"]), ("8", "9"))
        self.assertNotIn(b"OTHER COMPONENT", output)
        self.assertEqual(counts["full_year"], 1)
        self.assertEqual(counts["status"], {"2": 1})

    def test_absent_date_pair_uses_rpt_without_fabricating_cell_locators(self):
        result, counts = extract(*fixture(alpha=ALPHA.split("801,S200001,02000")[0]))
        row, = csv.DictReader(io.StringIO(result.decode()))
        self.assertEqual(counts["rpt_dates_only"], 1)
        self.assertEqual(row["begin"], "2024-10-01")
        self.assertEqual([row["begin_record"], row["end_record"]], ["", ""])

    def test_conflicts_rejected(self):
        for broken in (ALPHA.replace("010001", "020003"), ALPHA.replace("09/30/2025", "10/01/2025"),
                       ALPHA.rsplit("\n", 2)[0], ALPHA + ALPHA, ALPHA.replace("801,", "900,", 1),
                       ALPHA.replace("SAMPLE HOSPITAL, WEST", "")):
            with self.subTest(alpha=broken), self.assertRaises(ValueError):
                extract(*fixture(alpha=broken))
        for broken in (RPT + RPT, RPT + RPT.replace("801", "802"),
                       RPT.replace("10/01/2024", "09/30/2024"), RPT.replace(",2,10/", ",7,10/")):
            with self.subTest(rpt=broken), self.assertRaises(ValueError):
                extract(*fixture(rpt=broken))

    def test_tampered_member(self):
        raw, entry = fixture()
        entry["alpha"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            extract(raw, entry)

    def test_failed_fetch_then_verified_recovery(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(p, "ROOT", root))
        raw, entry = fixture()
        out, counts = extract(raw, entry)
        lock = dict(editions=[entry], counts=counts,
                    output=dict(path=p.OUTPUT.as_posix(), sha256=p.digest(out),
                                bytes=len(out), rows=1, columns=p.FIELDS))
        p.save(root / p.LOCK, json.dumps(lock).encode())
        with patch.object(p, "download", side_effect=[raw + b"!", raw]) as get:
            with self.assertRaises(FileNotFoundError):
                p.run(verify=True)
            get.assert_not_called()
            with self.assertRaisesRegex(ValueError, "ZIP size mismatch"):
                p.run(fetch=True)
            self.assertFalse((root / p.ZIP).exists())
            self.assertEqual(p.run(fetch=True), counts)
            self.assertEqual(p.run(verify=True), counts)
            target = root / p.OUTPUT
            target.unlink()
            p.run()
            self.assertEqual(target.read_bytes(), out)
            target.write_bytes(b"local change")
            with self.assertRaisesRegex(ValueError, "extract mismatch"):
                p.run()
            self.assertEqual(target.read_bytes(), b"local change")
            self.assertEqual(get.call_count, 2)


if __name__ == "__main__":
    unittest.main()
