"""Check the CMS denominator, retained source records, and published rank comparison."""
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pipeline import geography


class GeographyControls(unittest.TestCase):
    def test_pinned_edition(self):
        edition = geography.source()
        self.assertEqual(edition["years"], list(range(2014, 2025)))
        self.assertEqual((edition["modified"], edition["rows"], edition["bytes"]),
                         ("2026-05-15", 36994, 57865948))
        with patch.object(Path, "read_bytes", return_value=b"{}"):
            with self.assertRaisesRegex(ValueError, "Changed Medicare geography lock"):
                geography.source()

    def test_verify_before_saving_and_never_replace_a_changed_snapshot(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(geography, "HOME", folder))
        edition = dict(geography.source(), bytes=2, sha256=sha256(b"ok").hexdigest())
        with patch.object(geography, "urlopen") as network:
            response = network.return_value.__enter__.return_value
            response.read.return_value = b"no"
            with self.assertRaisesRegex(ValueError, "Changed Medicare geography CSV"):
                geography._read(edition, fetch=True)
            self.assertFalse(list(folder.iterdir()))
            response.read.return_value = b"ok"
            self.assertEqual(geography._read(edition, fetch=True), b"ok")
            path, = folder.iterdir()
            path.write_bytes(b"no")
            with self.assertRaisesRegex(ValueError, "Changed Medicare geography CSV"):
                geography._read(edition, fetch=True)
            self.assertEqual(path.read_bytes(), b"no")
            self.assertEqual(network.call_count, 2)

    def test_payment_rounding_and_denominator(self):
        # Both fields are rounded independently by CMS. A $1 difference on
        # 100 beneficiaries is at the tolerance boundary, while $2 fails.
        fields = {"P_AMT": "101", "P_PC": "1.00"}
        self.assertEqual(geography._payment(fields, "P", 100, 77), (101, Decimal("1")))
        with self.assertRaisesRegex(ValueError, "CSV row 77"):
            geography._payment(fields, "P", 99, 77)

    def test_withheld_counts_are_nulls_and_scope_changes_require_review(self):
        from collections import defaultdict
        row = defaultdict(lambda: "*", YEAR="2024", BENE_GEO_LVL="State",
                          BENE_GEO_DESC="ZZ", BENE_GEO_CD="")
        self.assertEqual(geography._record(row, 99), (2024, "State", "ZZ", *([None] * 15), 99))
        row["ASC_MDCR_PYMT_PC"] = "0"
        with self.assertRaisesRegex(ValueError, "suppression"):
            geography._record(row, 99)


@unittest.skipUnless(geography.HOME.is_dir(), "Requires the pinned CMS geography file")
class RetainedGeography(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import duckdb
        cls.db = duckdb.connect()
        cls.addClassCleanup(cls.db.close)
        geography.attach(cls.db)

    def test_each_typed_field_and_source_row_using_second_parser(self):
        """Independent CSV reader, selection, numeric conversions, and ordinals."""
        path = geography.HOME / (geography.source()["sha256"] + ".csv")
        expected = self.db.execute("""
            SELECT YEAR::INT, BENE_GEO_LVL, BENE_GEO_DESC, BENE_GEO_CD,
                   BENES_OM_CNT::BIGINT, TOT_MDCR_PYMT_AMT::BIGINT, TOT_MDCR_STDZD_PYMT_AMT::BIGINT,
                   TOT_MDCR_PYMT_PC::DECIMAL(14,2), TOT_MDCR_STDZD_PYMT_PC::DECIMAL(14,2),
                   IP_MDCR_PYMT_PC::DECIMAL(14,2), IP_MDCR_STDZD_PYMT_PC::DECIMAL(14,2),
                   IP_CVRD_STAYS_PER_1000_BENES::DECIMAL(14,4),
                   OP_MDCR_PYMT_PC::DECIMAL(14,2), OP_MDCR_STDZD_PYMT_PC::DECIMAL(14,2),
                   OP_VISITS_PER_1000_BENES::DECIMAL(14,4),
                   ASC_MDCR_PYMT_PC::DECIMAL(14,2), ASC_MDCR_STDZD_PYMT_PC::DECIMAL(14,2),
                   ASC_EVNTS_PER_1000_BENES::DECIMAL(14,4), ordinality+1
            FROM read_csv(?, header=true, all_varchar=true, nullstr=['', '*'], parallel=false)
                 WITH ORDINALITY
            WHERE BENE_GEO_LVL <> 'County' AND BENE_AGE_LVL = 'All'
            ORDER BY ordinality
        """, [str(path)]).fetchall()
        self.assertEqual(len(expected), 616)
        actual = self.db.sql("SELECT * FROM medicare_geography ORDER BY source_row").fetchall()
        self.assertEqual(actual, expected)

    def test_national_denominator_and_scope(self):
        counts = self.db.sql("""
            SELECT year, count(*), count(beneficiaries),
                   max(beneficiaries) FILTER (WHERE geo_level='National') >
                    sum(beneficiaries) FILTER (WHERE geo_level='State') AS incomplete
            FROM medicare_geography GROUP BY year ORDER BY year
        """).fetchall()
        self.assertEqual(counts, [(year, 56, 54, True) for year in geography.YEARS])
        national = self.db.sql("""
            SELECT beneficiaries, actual_total, standardized_total, actual_pc, standardized_pc
            FROM medicare_geography WHERE year=2024 AND geo_level='National'
        """).fetchone()
        self.assertEqual(national, (27732177, 377310463017, 348129360307,
                                    Decimal("13605.51"), Decimal("12553.26")))

    def test_rank_and_spread_are_distinct_questions(self):
        # Rank the full panel before looking at any two places. Use FIPS to
        # select the 50 states and D.C. independently of the UI code list.
        comparison = self.db.sql("""
            WITH ranked AS (
                SELECT *, rank() OVER (PARTITION BY year ORDER BY actual_pc DESC) AS ar,
                       rank() OVER (PARTITION BY year ORDER BY standardized_pc DESC) AS sr
                FROM medicare_geography WHERE fips BETWEEN '01' AND '56'
            )
            SELECT year, count(*), count_if(ar <> sr),
                   max(ar) FILTER (geography='CA'), max(sr) FILTER (geography='CA'),
                   max(ar) FILTER (geography='FL'), max(sr) FILTER (geography='FL'),
                   round(100*stddev_pop(actual_pc)/avg(actual_pc),2),
                   round(100*stddev_pop(standardized_pc)/avg(standardized_pc),2)
            FROM ranked GROUP BY year ORDER BY year
        """).fetchall()
        self.assertEqual(comparison[0], (2014, 51, 47, 9, 29, 6, 2, 12.79, 12.70))
        self.assertEqual(comparison[-1], (2024, 51, 50, 1, 8, 5, 1, 11.94, 11.37))
        self.assertEqual([row[2] for row in comparison], [47, 50, 49, 49, 49, 48, 48, 50, 46, 51, 50])
        self.assertEqual([r[0] for r in comparison if r[3] < r[5] and r[4] > r[6]],
                         list(range(2015, 2025)))
        self.assertEqual([r[0] for r in comparison if r[7] < r[8]], [2015, 2019, 2020])
