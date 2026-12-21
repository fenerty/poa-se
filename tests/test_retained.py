"""Check the scope of the evidence, including failures of the proposed tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from pipeline.hendrick import _check, reconcile
from pipeline.portable import assignment
from pipeline.retained import reuse


class RetainedTests(TestCase):
    def setUp(self):
        self.data = assignment("retained-data.js")
        self.rows = {r["sheet_row"]:r for r in self.data["rows"]}

    def test_grain_and_holds(self):
        rows = list(self.rows.values())
        self.assertEqual(len(rows), 16)
        self.assertEqual(len({r["ccn"] for r in rows}), 15)
        self.assertEqual(sum(bool(r["reuse"]) for r in rows), 10)
        supported = [r for r in rows if r["supported"]]
        self.assertEqual(len(supported), 7)
        self.assertEqual(sum(bool(r["reuse"]) for r in supported), 5)
        self.assertEqual([r["ccn"] for r in rows if r["income"] != r["cms_income"]], ["670321"])
        dallas = self.rows[64362]
        self.assertFalse(dallas["supported"])
        self.assertEqual(dallas["cms_income"] - dallas["income"],
                         dallas["expenses"] - dallas["cms_expenses"])

    def test_hendrick(self):
        a,b = self.rows[54301], self.rows[54302]
        self.assertEqual(a["income"] + b["income"], -504338158)
        self.assertEqual(a["tax"]["income"] + b["tax"]["income"], 120380275)
        for row in (a,b):
            s = row["sensitivity"]
            args = (s["rpt_row"], s["labels"], s["cells"], s["last_line"])
            self.assertEqual(_check(row, *args), s)
            with self.assertRaises(ValueError):
                _check(dict(row,income=row["income"]+1), *args)
        self.assertLess(abs(a["sensitivity"]["test_net"]/a["state_net"]-1), .005)
        self.assertEqual(a["sensitivity"]["remaining"], 0)
        self.assertEqual(b["sensitivity"]["remaining"], 6593163)
        self.assertEqual(b["sensitivity"]["ancillary"]["total"]["residual"], 1)
        self.assertNotEqual(b["sensitivity"]["ancillary"]["inpatient"]["residual"], 0)
        with self.assertRaises(ValueError):
            reconcile([b,a])

    def test_rank_and_period(self):
        rank = self.data["ranking"]
        self.assertEqual((rank["rank"],rank["periods"],rank["peers"]), (74,251,249))
        self.assertLess(max(rank["patient"],rank["wha"]["net"]), rank["smallest"])
        self.assertEqual(rank["after"], -1058834554)
        wi = self.data["wisconsin"]
        self.assertEqual(wi["test"], -1107686)
        self.assertEqual(wi["residual"], 1169)
        self.assertTrue(wi["reported_pct"] < 0 < wi["test_pct"])
        self.assertEqual(self.rows[48149]["charge_test"], -16274728)
        self.assertGreater(self.rows[11328]["income"]/self.rows[11328]["florida"]["income"], 121)

    def test_reuse_requires_a_signed_value_in_the_right_cell(self):
        with TemporaryDirectory() as td:
            path = Path(td)/"sample.html"
            raw = ('NASHP Hospital Cost Tool dataset released December 30, 2025 '
                   '<td data-label="Fiscal year">2018</td><td data-label="Net patient revenue"></td>'
                   '<td data-label="Net income (loss)">-$219,482,353</td><td data-label="Net margin"></td>')
            path.write_text(raw,encoding="utf8")
            self.assertEqual(reuse({"txyield":path}, self.rows[54301]), "txyield")
            for changed in (raw*2,raw.replace("-$","$"),raw.replace("2018","2019"),
                            raw.replace("Net patient revenue\">","Net patient revenue\">0")):
                path.write_text(changed,encoding="utf8")
                with self.assertRaises(ValueError):
                    reuse({"txyield":path}, self.rows[54301])
