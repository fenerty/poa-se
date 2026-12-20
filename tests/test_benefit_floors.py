"""Exercise exact category reconciliation independently of the strict panel."""
import unittest

from pipeline import benefit_floors as floors


def inputs():
    row = {}
    def write(prefix, gross, offsets, net):
        for k, value in zip(floors.MEASURES, [gross, offsets, net], strict=True):
            row[f"SH_01_{prefix}_{k}"] = value
    for prefix in floors.CATEGORIES:
        write(prefix, "", "", "")
    write("FA", "100", "0", "100")
    write("MEDICAID", "30", "40", "0")
    write("TOT", "130", "40", "100")
    filing = dict(reason=floors.MISMATCH, eligible="0", net="100", gross="130", offsets="40",
                  year="2015")
    return row, filing


class FloorTest(unittest.TestCase):
    def test_start_year_and_unmodified_source(self):
        row, filing = inputs()
        self.assertEqual(floors.classify(row, filing), (1, 10, 1))
        filing["year"] = "2014"
        self.assertEqual(floors.classify(row, filing), (1, 10, 0))
        self.assertEqual(filing["gross"], "130")

    def test_explicit_zero_and_all_three_column_sums_required(self):
        for field, value in [("MEDICAID_EXP_NET_COM_BEN", ""),
                             ("MEDICAID_EXP_NET_COM_BEN", "-10"),
                             ("FA_EXP_TOT_COM_BEN", "99"),
                             ("FA_REV_DIRECT_OFFSET", "1"),
                             ("FA_EXP_NET_COM_BEN", "101")]:
            row, filing = inputs()
            row["SH_01_" + field] = value
            tie, _, added = floors.classify(row, filing)
            self.assertEqual((tie, added), (0, 0))

    def test_other_exclusions_survive(self):
        row, filing = inputs()
        self.assertEqual(floors.classify(row, dict(filing, reason="Group return")), (0, 10, 0))
        # A blank required component cannot be excused by a floor on another line.
        for suffix in floors.MEASURES:
            row["SH_01_MEAN_" + suffix] = row["SH_01_MEDICAID_" + suffix]
            row["SH_01_MEDICAID_" + suffix] = ""
        self.assertEqual(floors.classify(row, filing), (1, 10, 0))

    def test_baseline_preserved(self):
        row, filing = inputs()
        row["SH_01_MEDICAID_REV_DIRECT_OFFSET"] = "30"
        row["SH_01_TOT_REV_DIRECT_OFFSET"] = "30"
        filing.update(reason="Comparable", eligible="1", offsets="30")
        self.assertEqual(floors.classify(row, filing), (0, 0, 1))
