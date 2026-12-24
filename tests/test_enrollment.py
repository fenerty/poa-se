"""Check CMS coverage fields, source locators, and exposure calculations."""
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pipeline import enrollment


class EnrollmentControls(unittest.TestCase):
    def test_one_cumulative_edition_and_trusted_lock(self):
        source, = enrollment.sources()
        self.assertEqual((source["edition"], source["rows"]), ("2026-08", 590454))
        with patch.object(Path, "read_bytes", return_value=b'{"files":[]}'):
            with self.assertRaisesRegex(ValueError, "Changed enrollment lock"):
                enrollment.sources()

    def test_only_verified_bytes_can_be_retained_and_existing_files_are_immutable(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(enrollment, "HOME", folder))
        source = dict(enrollment.sources()[0], bytes=2, sha256=sha256(b"ok").hexdigest())
        with patch.object(enrollment, "urlopen") as network:
            with self.assertRaises(FileNotFoundError):
                enrollment._retained(source, fetch=False)
            network.assert_not_called()
            for data in (b"x", b"xx", b"xxx"):
                network.return_value = BytesIO(data)
                with self.assertRaises(ValueError):
                    enrollment._retained(source, fetch=True)
                self.assertEqual(list(folder.iterdir()), [])
            network.return_value = BytesIO(b"ok")
            path = enrollment._retained(source, fetch=True)
            self.assertEqual(path.read_bytes(), b"ok")
            path.write_bytes(b"xx")
            with self.assertRaisesRegex(ValueError, "Changed CMS"):
                enrollment._retained(source, fetch=True)
            self.assertEqual(path.read_bytes(), b"xx")
            self.assertEqual(network.call_count, 4)

    def test_suppressed_cells_stay_unknown_and_disclosed_counts_reconcile(self):
        self.assertIsNone(enrollment._count("*"))
        self.assertEqual(enrollment._count("11.0"), 11)
        self.assertEqual(enrollment._count("0"), 0)
        for value in ("10", "12.5", "-1", "", "NA"):
            with self.assertRaises(ValueError):
                enrollment._count(value)
        valid = (100, 60, 40, 90, 55, 35, 80, 50, 30, 70, 45, 25)
        enrollment._check_counts(valid, 2)
        enrollment._check_counts((100, None, None, *valid[3:]), 2)
        with self.assertRaisesRegex(ValueError, "plans disagree"):
            enrollment._check_counts((101, *valid[1:]), 2)
        with self.assertRaisesRegex(ValueError, "parts disagree"):
            enrollment._check_counts((101, 61, *valid[2:]), 2)

    def test_duplicate_month_fails_before_attaching_any_data(self):
        header = "YEAR,MONTH,BENE_GEO_LVL,BENE_STATE_ABRVTN,BENE_STATE_DESC,BENE_COUNTY_DESC,BENE_FIPS_CD,"
        record = "2024,January,National,US,National,Total,     ," + ",".join(["*"] * 12)
        sample = "\n".join((header + ",".join(enrollment.FIELDS), record, record))
        with self.assertRaisesRegex(ValueError, "Duplicate enrollment month at source row 3"):
            enrollment._extract(StringIO(sample), 2)


RAW = enrollment.HOME / "medicare-2026-08.csv"


@unittest.skipUnless(RAW.is_file(), "Requires the pinned CMS Medicare Monthly Enrollment CSV")
class RetainedEnrollment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import duckdb

        cls.db = duckdb.connect()
        cls.addClassCleanup(cls.db.close)
        enrollment.attach(cls.db)

    def test_independent_csv_parser_matches_every_month_and_source_locator(self):
        """Read in file order and compare both ways, including suppressed cells."""
        differences = self.db.execute("""
            WITH expected AS (
                SELECT year::INTEGER, month(strptime(month, '%B')), bene_geo_lvl,
                       bene_state_abrvtn, nullif(trim(bene_fips_cd), ''), bene_state_desc,
                       tot_benes::BIGINT, orgnl_mdcr_benes::BIGINT, ma_and_oth_benes::BIGINT,
                       a_tot_benes::BIGINT, a_orgnl_mdcr_benes::BIGINT, a_ma_and_oth_benes::BIGINT,
                       b_tot_benes::BIGINT, b_orgnl_mdcr_benes::BIGINT, b_ma_and_oth_benes::BIGINT,
                       a_b_tot_benes::BIGINT, a_b_orgnl_mdcr_benes::BIGINT,
                       a_b_ma_and_oth_benes::BIGINT, ordinality + 1
                FROM read_csv(?, header=true, all_varchar=true, nullstr='*', parallel=false)
                     WITH ORDINALITY
                WHERE bene_geo_lvl IN ('National', 'State') AND month <> 'Year'
            )
            (SELECT * FROM expected EXCEPT ALL SELECT * FROM medicare_enrollment)
            UNION ALL
            (SELECT * FROM medicare_enrollment EXCEPT ALL SELECT * FROM expected)
        """, [str(RAW)]).fetchall()
        self.assertEqual(differences, [])

    def test_original_medicare_exposures_do_not_mix_parts_or_patient_geographies(self):
        data = self.db.sql("""
            SELECT year, sum(original_a), sum(original_b), sum(total_a), sum(ma_other_a)
            FROM medicare_enrollment
            WHERE geo_level = 'National' AND year IN (2017, 2024, 2026)
            GROUP BY year
            HAVING count(DISTINCT month) = 12
               AND count(original_a) = 12 AND count(original_b) = 12
            ORDER BY year
        """).fetchall()
        self.assertEqual(data, [(2017, 460163803, 402742138, 697377707, 237213904),
                                (2024, 403262596, 335785706, 811884977, 408622381)])
        self.assertEqual(self.db.sql("""
            SELECT count(*), count(DISTINCT state), count(*) FILTER (WHERE original_a IS NULL),
                   count(*) FILTER (WHERE geo_level = 'National' AND year = 2026)
            FROM medicare_enrollment
        """).fetchone(), (9676, 59, 225, 8))

    def test_annual_national_control_catches_wrong_monthly_denominators(self):
        data = self.db.sql("SELECT * FROM medicare_enrollment").fetchall()
        monthly = {(r[0], r[1], r[3]): r for r in data}
        yearly = {year: tuple((sum(month) + 6) // 12 for month in zip(*(
            monthly[year, m, "US"][6:-1] for m in range(1, 13)
        ))) for year in range(2013, 2026)}
        yearly[2017] = yearly[2024]
        with self.assertRaisesRegex(ValueError, "controls disagree in 2017"):
            enrollment._reconcile(monthly, yearly)
        del monthly[2026, 8, "US"]
        with self.assertRaisesRegex(ValueError, "calendar"):
            enrollment._reconcile(monthly, yearly)
