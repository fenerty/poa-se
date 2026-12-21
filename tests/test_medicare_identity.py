"""Small, offline counterexamples for provider and time joins."""
from decimal import Decimal
from unittest import TestCase

import duckdb

from pipeline.medicare_identity import _compare


START, END = "2023-01-01", "2023-12-31"


def wage(ccn, row=2, start=START, end=END, amount="100.00"):
    return dict(ccn=ccn, first_day=start, last_day=end, puf_row=row,
                puf_benefits=30, puf_wages=amount, multicampus=False)


def edge(ccn, row, npi, extra=None, state="CT"):
    return dict(ccn=ccn, eid="E"+str(row), location=state, npi=npi,
                enrollment_row=row, additional_row=extra)


class MedicareIdentityTests(TestCase):
    def setUp(self):
        self.db = duckdb.connect()
        self.addCleanup(self.db.close)
        self.db.execute("""CREATE TABLE wage_reports(edition VARCHAR, report VARCHAR, ccn VARCHAR,
            first_day DATE, last_day DATE, state VARCHAR, benefits BIGINT, wages BIGINT)""")

    def report(self, rid, ccn, start=START, end=END, amount=100, edition="hcris-2023"):
        self.db.execute("INSERT INTO wage_reports VALUES (?,?,?,?,?,'CT',30,?)",
                        [edition, rid, ccn, start, end, amount])

    def query(self, columns):
        return self.db.execute(f"SELECT {columns} FROM identity_checks ORDER BY report").fetchall()

    def test_leading_zero_and_shared_npi_do_not_imply_same_entity(self):
        self.report("a", "070036")
        self.report("b", "070037")
        self.report("a", "070036", edition="ctearly")
        edges = [edge("070036", 1, "1111111111"), edge("070036", 1, "2222222222", 3),
                 edge("070037", 2, "2222222222"), edge("07S036A", 3, "2222222222")]
        _compare(self.db, [wage("070036")], edges, [])
        self.assertEqual(self.query("ccn, enrollments, npi_count, shared_npis, sample_npi, puf_status"),
                         [("070036", 1, 2, 1, "1111111111", "aligned"),
                          ("070037", 1, 1, 1, "2222222222", "absent")])
        shared, = self.query("shared_links")[0]
        self.assertEqual([(r["ccn"], r["enrollment_row"]) for r in shared], [("070037", 2), ("07S036A", 3)])
        self.assertEqual(self.query("enrollment_row, additional_rows"), [(1, [3]), (2, None)])

    def test_same_ccn_different_period_and_precision(self):
        self.report("a", "070036", start="2023-01-02")
        self.report("b", "070036", end="2023-12-30")
        self.report("c", "070036")
        self.report("d", "070037", amount=None)
        _compare(self.db, [wage("070036", amount="100.01"), wage("070037", 3)], [], [])
        self.assertEqual(self.query("puf_status, puf_row, puf_wages"),
                         [("other_period", None, None), ("other_period", None, None),
                          ("different", 2, Decimal("100.01")), ("incomplete", 3, Decimal("100"))])

    def test_ambiguous_periods_or_enrollments_withhold_unsupported_choices(self):
        self.report("a", "070036")
        self.report("b", "070036")
        self.report("c", "070037")
        edges = [edge("070036", 1, "1111111111"), edge("070036", 2, "2222222222"),
                 edge("070037", 3, "2222222222", state="NY")]
        _compare(self.db, [wage("070036"), wage("070037", 3), wage("070037", 4)], edges, [])
        self.assertEqual(self.query("puf_status, puf_row, puf_benefits"), [("ambiguous", None, None)] * 3)
        self.assertEqual(self.query("state_status, sample_npi, enrollment_row"),
                         [("ambiguous", None, None)] * 2 + [("different", "2222222222", 3)])

    def test_event_time_and_dual_party_deduplication(self):
        self.report("a", "070036")
        events = [dict(ccn="070036", event_row=i, effective=day) for i, day in enumerate(
            ["2022-12-31", START, END, "2024-01-01", "2024-12-05", "2024-12-06"], 1)]
        _compare(self.db, [], [], events + [events[1]])
        self.assertEqual(self.query("events_in_period, events_to_snapshot, event_rows"),
                         [(2, 2, [2, 3, 4, 5])])

    def test_invalid_provider_is_never_guessed(self):
        self.report("a", "70036")
        with self.assertRaisesRegex(ValueError, "six characters"):
            _compare(self.db, [wage("070036")], [], [])

    def test_duplicate_report_key_blocks_the_join(self):
        self.report("a", "070036")
        self.report("a", "070037")
        with self.assertRaisesRegex(ValueError, "multiplied"):
            _compare(self.db, [], [], [])
