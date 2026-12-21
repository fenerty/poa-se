"""Related cost evidence retains both positive and negative controls."""
from decimal import Decimal
from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile

from pipeline import wage_related as related


def fixture(values, offset=0):
    cells = {("alpha", 300, 300): (related.LABEL, 3 + offset)}
    for line in (300, 500):
        for col, amount in zip((400, 500, 600), values):
            cells["nmrc", line, col] = Decimal(amount), line + col + offset
    return cells


def pair(ccn, values, wage, later=None):
    first, last = fixture(values), fixture(values, 8)
    members = dict(alpha="alpha.csv", nmrc="nmrc.csv")
    early = related._detail(first, members, "ctearly", "22", (wage, 70))
    current = related._detail(last, members, "hcris-2023", "66", later)
    return related._compare(ccn, early, current, first, last)


class WageRelatedTests(TestCase):
    def test_harborview_same_numbers_relocated(self):
        detail = pair("500064", [28504577, 7664149, 20840428], 20840428)
        self.assertEqual(detail["matches"], [300])
        self.assertTrue(detail["exact"] and detail["unchanged"])
        self.assertEqual(detail["current"]["cents"], [2850457700, 766414900, 2084042800])
        self.assertIsNone(detail["current"]["s3_cents"])
        self.assertNotEqual(detail["early"]["nmrc"], detail["current"]["nmrc"])

    def test_uw_same_label_different_dollars(self):
        detail = pair("500008", [50452798, 8149075, 42303723], 34505484)
        self.assertFalse(detail["exact"])
        self.assertEqual(detail["gap_cents"], 779823900)
        self.assertEqual(detail["matches"], [])
        with self.assertRaisesRegex(ValueError, "hospital-specific"):
            pair("500008", [50452798, 8149075, 42303723], 42303723)

    def test_real_zero_does_not_count_as_absent(self):
        with self.assertRaisesRegex(ValueError, "presence"):
            pair("500064", [28504577, 7664149, 20840428], 20840428, (0, 18))

    def test_arithmetic_and_label_controls(self):
        with self.assertRaisesRegex(ValueError, "arithmetic"):
            pair("500064", [28504576, 7664149, 20840428], 20840428)
        cells = fixture([28504577, 7664149, 20840428])
        cells["nmrc", 500, 400] = (Decimal(1), 9)
        with self.assertRaisesRegex(ValueError, "subtotal"):
            related._detail(cells, {}, "ctearly", "1", None)
        cells["alpha", 300, 300] = ("DIFFERENT", 3)
        with self.assertRaisesRegex(ValueError, "category"):
            related._detail(cells, {}, "ctearly", "1", None)

    def test_other_adjustments_are_checked_before_accepting_unique_match(self):
        first = fixture([28504577, 7664149, 20840428])
        early = dict(s3_cents=2084042800, cents=[2850457700, 766414900, 2084042800])
        current = dict(s3_cents=None)
        last = dict(first)
        last["nmrc", 301, 600] = (Decimal(20840428), 13)
        with self.assertRaisesRegex(ValueError, "changes"):
            related._compare("500064", early, current, first, last)
        with self.assertRaisesRegex(ValueError, "hospital-specific"):
            related._compare("500064", early, current, last, last)

    def test_raw_members_have_independent_one_based_locators(self):
        f = BytesIO()
        with ZipFile(f, "w") as z:
            z.writestr("FY_ALPHA.csv", "1,A810000,00300,00300,SCHOOL OF MEDICINE ADMIN\n")
            z.writestr("FY_NMRC.csv", "2,A810000,00300,00400,10\n1,A810000,00300,00400,15\n")
        _, records = related._read(f, ["1"])
        self.assertEqual(records, {"1": {("alpha", 300, 300): (related.LABEL, 1),
                                         ("nmrc", 300, 400): (Decimal(15), 2)}})
