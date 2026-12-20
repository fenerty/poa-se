"""Synthetic hospital records cover changes in CMS reporting conventions."""

import csv
import io
import unittest

from pipeline import clinical_history as h


def csvdata(header, *rows):
    stream = io.StringIO(newline="")
    csv.writer(stream).writerows([header, *rows])
    return stream.getvalue().encode()


HEADER = ["Facility ID", "Facility Name", "State", "Measure ID", "Score", "Lower Estimate",
          "Higher Estimate", "Footnote", "Denominator", "Compared to National", "Start Date", "End Date"]
ROW = ["010001", "Example, Hospital", "AL", h.MORT, "12.3", "10.0", "13.7", "23 - See CMS",
       "42", "No Different", "07/01/2016", "06/30/2019"]


def read_rows(data, year, code=h.MORT):
    edition = dict(id="fake", publisher_date=None)
    item = dict(period_key=year, measures=[code], name="outcomes.csv")
    return [dict(zip(h.FIELDS, row, strict=True)) for row in h.observations(data, edition, item)]


class ClinicalHistoryTest(unittest.TestCase):
    def test_quoted_identifier_and_legacy_count_without_score(self):
        header = ["Provider Number", "Hospital Name", "State", "Measure Name", "Mortality_Readm Rate",
                  "Comparison to National Rate", "Lower Mortality_Readm Estimate",
                  "Upper Mortality_Readm Estimate", "Number of Patients", "Footnote"]
        row = ["'010002'", "Example", "AL", "Heart Failure Readmission Rates", "Not Available",
               "Not Available", "Not Available", "Not Available", "17", "i"]
        out, = read_rows(csvdata(header, row), 2011, h.READM)
        self.assertEqual((out["ccn"], out["denominator"], out["score"]), ("010002", "17", ""))
        self.assertEqual((out["status"], out["footnote"]), ("unavailable", "i"))
        self.assertIn("readm_before_planned_exclusion", out["flags"])
        self.assertEqual(out["released"], "")

    def test_external_period_table_is_checked_for_both_codes(self):
        header = ["msr_cd", "msr_strt_dt", "msr_end_dt"]
        a = ["MORT-30-HF", "07/01/2008", "06/30/2011"]
        b = ["READM-30-HF", "07/01/2008", "06/30/2011"]
        self.assertEqual(h.period_table(csvdata(header, a, b), 2011), {h.MORT: 1, h.READM: 2})
        for bad in ([a], [a, b, a], [a, ["READM-30-HF", "07/02/2008", "06/30/2011"]]):
            with self.assertRaises(ValueError):
                h.period_table(csvdata(header, *bad), 2011)

    def test_original_record_number_and_numeric_caution(self):
        unrelated = ROW.copy()
        unrelated[3] = "MORT_30_AMI"
        row, = read_rows(csvdata(HEADER, unrelated, ROW), 2019)
        self.assertEqual((row["source_record"], row["member"]), (2, "outcomes.csv"))
        self.assertEqual((row["score"], row["lower"], row["higher"]), ("12.3", "10.0", "13.7"))
        self.assertEqual((row["footnote"], row["status"]), ("23", "reported"))

    def test_period_population_and_pandemic_breaks(self):
        self.assertEqual(h.period(2020, h.MORT), ("2017-07-01", "2019-12-01"))
        self.assertEqual(h.flags(2020, h.MORT), "shortened")
        self.assertIn("claims_gap", h.flags(2022, h.READM))
        self.assertEqual(h.period(2025, h.READM), ("2023-07-01", "2025-06-30"))
        self.assertEqual(h.period(2025, h.MORT), ("2022-07-01", "2025-06-30"))
        future = ROW.copy()
        future[3:8] = [h.READM, "0", "Not Available", "Not Available", "29"]
        future[10:] = ["07/01/2023", "06/30/2025"]
        row, = read_rows(csvdata(HEADER, future), 2025, h.READM)
        self.assertEqual((row["population"], row["score"], row["pandemic"]), ("FFS_MA", "0", 1))
        self.assertIn("ma_two_year", row["flags"])
        self.assertIn("no_intervals", row["flags"])

    def test_reject_repeated_hospitals_bad_dates_and_intervals(self):
        with self.assertRaisesRegex(ValueError, "duplicate CCN"):
            read_rows(csvdata(HEADER, ROW, ROW), 2019)
        for field, value in ((4, "NaN"), (5, "12.4"), (6, "N/A"), (8, ""), (10, "07/01/2017")):
            row = ROW.copy()
            row[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                read_rows(csvdata(HEADER, row), 2019)

    def test_reject_drift_and_untrusted_download(self):
        with self.assertRaisesRegex(ValueError, "archive"):
            h.check_entry(dict(kind="mirror", path="data/raw/clinical_history/x.zip", bytes=1,
                               url="https://example.org/x.zip", publisher_date=None), [])
        with self.assertRaisesRegex(ValueError, "endpoints changed"):
            h.check_entry(dict(kind="current", path="data/raw/outcomes/y.csv"), [])
