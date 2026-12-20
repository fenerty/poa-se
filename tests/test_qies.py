"""Offline checks of the hospital-only QIES evidence."""
import csv
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline import qies


def row(ccn, **changes):
    data = dict.fromkeys(qies.COLUMNS, "")
    data.update(PRVDR_NUM=ccn, PRVDR_CTGRY_CD="01", FAC_NAME="North, Inc",
                ORGNL_PRTCPTN_DT="20100101", PGM_TRMNTN_CD="00")
    data.update(changes)
    return data


class QiesTest(unittest.TestCase):
    def test_inclusive_start_exclusive_end_and_cross_page_numbers(self):
        groups = [
            [row("010001", ORGNL_PRTCPTN_DT="20241202"),
             row("010002", ORGNL_PRTCPTN_DT="20241203"),
             row("010003", TRMNTN_EXPRTN_DT="20241202", PGM_TRMNTN_CD="07")],
            [row("010004", PGM_TRMNTN_CD="05"),
             row("010005", TRMNTN_EXPRTN_DT="20241203", PGM_TRMNTN_CD="07"),
             row("01006F", PRVDR_CTGRY_SBTYP_CD="28")],
        ]
        data, counts = qies.normalize(groups)
        output = list(csv.DictReader(io.StringIO(data.decode())))
        self.assertEqual([r["ccn"] for r in output], ["010001", "010005", "01006F"])
        self.assertEqual([r["source_record"] for r in output], ["1", "5", "6"])
        self.assertEqual(output[0]["name"], "North, Inc")
        self.assertEqual(counts["rows"], 6)
        self.assertEqual(counts["included_rows"], 3)
        self.assertEqual(counts["by_status"]["termination_date_missing"], 1)

    def test_fail_closed_on_page_boundaries_and_unexpected_categories(self):
        for groups in [[], [[row("010001")], [row("010001")]],
                       [[row("010003")], [row("010002")]],
                       [[row("010001", PRVDR_CTGRY_CD="02")]], [[row("01000")]],
                       [[row("010001", ORGNL_PRTCPTN_DT="20241390")]]]:
            with self.subTest(groups=groups), self.assertRaises(ValueError):
                qies.normalize(groups)

    def test_restore_verify_and_detect_corruption(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(qies, "ROOT", root))
        data = json.dumps([row("010001")]).encode()
        bundled = data + b"\n"
        result, counts = qies.normalize([json.loads(data)])

        def artifact(path, contents):
            return dict(path=path.as_posix(), bytes=len(contents), sha256=qies.digest(contents), rows=1)

        page = dict(artifact(qies.RAW / "qies-20241202-0.json", data), offset=0, url=qies.url(0))
        source = dict(artifact(qies.BUNDLE, bundled), edition=qies.AS_OF, url=qies.url(0), pages=[page])
        output = dict(artifact(qies.OUTPUT, result), columns=qies.FIELDS)
        path = root / qies.LOCK
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(dict(editions=[source], counts=counts, output=output)), encoding="utf-8")
        with patch.object(qies, "get", return_value=data) as fetch:
            with self.assertRaises(FileNotFoundError):
                qies.run(verify=True)
            self.assertEqual(qies.run(fetch=True), counts)
            self.assertEqual(qies.run(verify=True), counts)
            fetch.assert_called_once_with(qies.url(0))
            (root / page["path"]).write_bytes(data.replace(b"010001", b"010002"))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                qies.run(verify=True)
            self.assertEqual((root / qies.OUTPUT).read_bytes(), result)

    def test_incomplete_or_substituted_page_never_fetches(self):
        page = dict(rows=qies.SIZE)
        with self.assertRaisesRegex(ValueError, "final short page"):
            qies.load_pages(dict(pages=[page]), True)
        with self.assertRaisesRegex(ValueError, "page or URL"):
            qies.load_pages(dict(pages=[dict(offset=0, rows=1, url="https://example.org/")]), True)

    def test_lancaster_if_available(self):
        if not (qies.ROOT / qies.BUNDLE).exists():
            self.skipTest("Run pipeline/qies.py --fetch to check local data")
        self.assertEqual(qies.run(verify=True)["included_rows"], 7039)
        with (qies.ROOT / qies.OUTPUT).open(encoding="utf-8", newline="") as stream:
            found, = [r for r in csv.DictReader(stream) if r["ccn"] == "390100"]
        self.assertEqual(found["source_record"], "9393")
        self.assertEqual(found["name"], "LANCASTER GENERAL HOSPITAL")
