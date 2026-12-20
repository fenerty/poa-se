"""Identity tests for synthetic Schedule H listings and dated provider reports."""

import unittest
from unittest.mock import patch

from pipeline import linkage


def site(**changes):
    return dict(name="St. Éloi Med Ctr, Inc.", address="One North First Street, P.O. Box 7",
                city="Mt. Meadow", state="MA", zip="01234-0001",
                begin="2024-07-01", end="2025-06-30") | changes


def report(**changes):
    return site(name="SAINT ELOI MEDICAL CENTER", address="1 N 1ST ST", city="MOUNT MEADOW",
                zip="01234", ccn="00001A", report="9", record=1, basis="cost") | changes


class LinkageTest(unittest.TestCase):
    def check_link(self, providers, listing, expected_ids, expected_status):
        ids, status, reason = linkage.Matcher(providers).link(listing)
        self.assertEqual((ids, status), (expected_ids, expected_status))
        self.assertTrue(reason.strip())

    def test_normalization_preserves_distinguishing_words_and_numbers(self):
        self.assertEqual(linkage.identity(site()), linkage.identity(report()))
        self.assertEqual(linkage.name("Mt. Hope & Children's Hosp LLC"), "MOUNT HOPE AND CHILDRENS HOSPITAL")
        self.assertNotEqual(linkage.name("Regional Hospital East"), linkage.name("Regional Hospital West"))
        self.assertNotEqual(linkage.street("1 East First St"), linkage.street("10 East First St"))
        self.assertEqual(linkage.street("North Street"), "")

    def test_box_only_cannot_establish_street_identity(self):
        for box in ("PO Box 7", "P.O. Box 7", "Post Office Box 7"):
            with self.subTest(box=box):
                self.assertEqual(linkage.street(box), "")
                self.assertEqual(linkage.street("1 N First St " + box), "1 N 1ST ST")
                self.check_link([report(address=box)], site(address=box), [0], "review")

    def test_zip_or_city_must_corroborate_within_state(self):
        self.check_link([report()], site(city="", zip="012340001"), [0], "matched")
        self.check_link([report()], site(zip=""), [0], "matched")
        self.check_link([report(zip="ABCDE")], site(city="", zip="ABCDE"), [], "unmatched")
        for changes in (dict(state=""), dict(state="NY"), dict(city="", zip="0123"),
                        dict(city="Elsewhere", zip="99999"), dict(city="", zip="")):
            with self.subTest(changes=changes):
                self.check_link([report()], site(**changes), [], "unmatched")

    def test_city_conflict_requires_review_but_mailing_zip_can_differ(self):
        self.check_link([report()], site(city="Elsewhere"), [0], "review")
        self.check_link([report()], site(zip="01235"), [0], "matched")

    def test_both_dates_must_be_present_and_equal(self):
        for field, other in (("begin", "2024-07-02"), ("end", "2025-06-29")):
            with self.subTest(field=field):
                self.check_link([report(**{field: other})], site(), [0], "review")
                self.check_link([report(**{field: ""})], site(**{field: ""}), [0], "review")

    def test_directory_only_suggests_a_candidate(self):
        self.check_link([report(basis="directory", begin="", end="")], site(), [0], "review")
        # A directory entry is insufficient even if a date was populated in error.
        self.check_link([report(basis="directory")], site(), [0], "review")

    def test_unique_dated_report_wins_over_partial_candidates(self):
        self.check_link([
            report(basis="directory", begin="", end=""),
            report(report="10", end="2025-06-29"),
            report(),
        ], site(), [2], "matched")

    def test_ambiguous_reports_never_resolve_by_input_order(self):
        for ccn in ("00001A", "00002B"):
            with self.subTest(ccn=ccn):
                self.check_link([report(), report(ccn=ccn, report="10")], site(), [0, 1], "review")

    def test_conflicting_name_and_street_do_not_combine_across_providers(self):
        self.check_link([report(address="2 N 1ST ST"), report(ccn="00002B", name="Valley Hospital")],
                        site(), [0, 1], "review")

    def test_facility_output_keeps_the_listing_key_and_withholds_uncertain_ccns(self):
        row = {
            "OBJECTID": "OID-A", "TABLE_ID": "TID-1", "ORG_EIN": "001234567", "ORG_NAME_L1": "Example Health",
            "TAX_PERIOD_BEGIN_DATE": site()["begin"], "TAX_PERIOD_END_DATE": site()["end"],
            "SH_05_HOSPITAL_FACILITY_NUM": "1", "SH_05_HOSPITAL_NAME_L1": "St. Eloi",
            "SH_05_HOSPITAL_NAME_L2": "Med Ctr", "SH_05_HOSPITAL_ADDR_CITY": "Mt Meadow",
            "SH_05_HOSPITAL_ADDR_L1": site()["address"], "SH_05_HOSPITAL_ADDR_STATE": "MA",
            "SH_05_HOSPITAL_ADDR_ZIP": "01234", "SH_05_HOSPITAL_STATE_LIC_NUM": "012",
        }
        listings = [row, {**row, "TABLE_ID": "TID-2", "SH_05_HOSPITAL_FACILITY_NUM": "2",
                          "SH_05_HOSPITAL_ADDR_L1": "P.O. Box 7"}]
        with patch.object(linkage, "csv_rows", return_value=listings):
            output = list(linkage.facilities(linkage.Matcher([report()])))
        self.assertEqual([(r["oid"], r["listing"], r["status"], r["ccn"]) for r in output], [
            ("OID-A", "TID-1", "matched", "00001A"), ("OID-A", "TID-2", "review", None),
        ])
