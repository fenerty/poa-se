"""Fast offline tests for the Loma Linda raw worksheet trace."""
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pipeline import hcris_trace as h


class Trace(unittest.TestCase):
    def test_exact_record_locator_across_chunks(self):
        lines = [b"999,abc", b"9,data", b"97,9,abc", b"98,def", b"9,end"]
        for terminal in (b"", b"\n"):
            for size in (1, 2, 5, 10, 100):
                raw = io.BytesIO(b"\r\n".join(lines) + terminal)
                self.assertEqual(list(h.selected_lines(raw, ["9", "98"], size)),
                                 [(2, "9,data"), (4, "98,def"), (5, "9,end")])

    def test_duplicates_fail_within_report(self):
        row = b"9,G200000,02700,00100,3678276556\n"
        selected = {"9": dict(report="9", ccn=h.MAIN, cells={})}
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            h.cells(io.BytesIO(row + row), "nmrc", selected)
        self.assertEqual(h.cell(selected["9"], h.G2, 27), 3678276556)

    def test_missing_other_is_distinct_from_zero_and_subscripts_count(self):
        data = []
        for line, a, b in (("01700", 10, 0), ("01801", 7, 5), ("02800", 17, 5)):
            for c, v in enumerate((a, b, a + b), 1):
                data.append(f"7,G200000,{line},{c:03}00,{v}\n")
        r = dict(report="7", ccn=h.MAIN, cells={})
        h.cells(io.BytesIO("".join(data).encode()), "nmrc", {"7": r})
        self.assertIsNone(h.revenue(r)["total"]["line27"])
        h.cells(io.BytesIO(b"7,G200000,02700,00300,0\n"), "nmrc", {"7": r})
        self.assertEqual(h.revenue(r)["total"]["line27"], 0)
        r["cells"]["G200000/01801/00100"]["value"] = 6
        with self.assertRaisesRegex(ValueError, "line 28"):
            h.revenue(r)

    def test_edition_must_match_known_origin(self):
        lock = json.loads((h.ROOT / h.LOCK).read_bytes())
        h.inputs(lock)
        lock["editions"][4]["url"] = lock["editions"][2]["url"]
        with self.assertRaisesRegex(ValueError, "source"):
            h.inputs(lock)

    def test_verification_cannot_fetch(self):
        with patch.object(h.urllib.request, "urlopen") as get:
            with self.assertRaisesRegex(ValueError, "offline"):
                h.run(verify=True, fetch=True)
            get.assert_not_called()

    def test_mismatched_download_is_not_installed(self):
        with tempfile.TemporaryDirectory() as temp:
            e = json.loads((h.ROOT / h.LOCK).read_bytes())["editions"][0]
            with patch.object(h, "ROOT", Path(temp)), patch.object(h.urllib.request, "urlopen") as get:
                response = get.return_value.__enter__.return_value
                response.status, response.geturl.return_value, response.read.return_value = 200, e["url"], b"wrong"
                with self.assertRaisesRegex(ValueError, "Publisher changed"):
                    h.archive_file(e, True)
                self.assertFalse((Path(temp) / e["path"]).exists())


@unittest.skipUnless((h.ROOT / h.OUTPUT).is_file(), "Restore the worksheet trace to test the locked evidence")
class Edition(unittest.TestCase):
    def setUp(self):
        data = (h.ROOT / h.OUTPUT).read_bytes()
        self.assertEqual(h.digest(data), json.loads((h.ROOT / h.LOCK).read_bytes())["output"]["sha256"])
        self.trace = json.loads(data)
        self.focus = self.trace["years"][2]

    def test_two_vintages_and_full_scope(self):
        p = self.trace
        self.assertEqual([r["report"] for r in p["years"]], ["748204", "799868", "742827", "755521"])
        self.assertEqual({r["ccn"] for r in p["children"]}, {"050778"})
        self.assertEqual([r["report"] for r in p["children"]], ["668774", "653660"])
        self.assertEqual((p["amended"]["status"], self.focus["status"]), ("5", "3"))
        self.assertEqual((p["amended"]["beds"], self.focus["beds"]), (746, 323))
        self.assertEqual(p["amended"]["bed_days"], self.focus["bed_days"])
        self.assertEqual(p["diagnostics"]["revision_changed_cells"],
                         ["C000001/20000/00500", "S300001/00100/00200", "S300001/01400/00200"])
        self.assertEqual([r["home_health_gap"] for r in p["years"]], [0, 0, 50_000_000, 0])

    def test_atomic_cell_path_and_sensitivity(self):
        r = self.focus
        self.assertEqual(r["cells"]["G200000/02700/00000"],
                         dict(member="alpha", record=3158025, value="OBSERVATION"))
        self.assertEqual(r["cells"]["G200000/02700/00300"],
                         dict(member="nmrc", record=16656462, value=5330496894))
        self.assertEqual(r["inpatient"], 2 * r["components"]["inpatient"]["line27"])
        self.assertEqual(r["outpatient"] - 50_000_000, 2 * r["components"]["outpatient"]["line27"])
        self.assertEqual(r["gross"] - r["allowances"] - r["expenses"], 5180524573)
        self.assertAlmostEqual(self.trace["diagnostics"]["change_pp"], 86.896822805)
        d = self.trace["diagnostics"]["line27_removed"]
        self.assertTrue(d["diagnostic_only"])
        self.assertEqual(d["net"], r["net"] - r["line27"])
        self.assertEqual(d["service"], -149972321)
        self.assertAlmostEqual(d["change_pp"], -7.706563689)

    def test_missing_or_inconsistent_worksheet_cannot_pass(self):
        r = deepcopy(self.focus)
        r["cells"]["G300000/00200/00100"]["value"] += 1
        with self.assertRaisesRegex(ValueError, "G-3"):
            h.describe(r)
        del r["cells"]["G300000/00200/00100"]
        with self.assertRaisesRegex(ValueError, "Missing"):
            h.describe(r)


if __name__ == "__main__":
    unittest.main()
