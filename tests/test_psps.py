"""Check the procedure summaries with synthetic cells and independent SQL."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pipeline import psps


def cell(pos, submitted="*", denied="*", flag="0", modifier=""):
    """A single synthetic billing cell, using the CY2024 schema."""
    return dict(HCPCS_CD="27130", PROVIDER_SPEC_CD="20", TYPE_OF_SERVICE_CD="2",
                PLACE_OF_SERVICE_CD=pos, HCPCS_INITIAL_MODIFIER_CD="LT",
                HCPCS_SECOND_MODIFIER_CD=modifier, CARRIER_NUM="01234",
                PRICING_LOCALITY_CD="01", PSPS_ERROR_IND_CD=flag,
                PSPS_SUBMITTED_SERVICE_CNT=submitted, PSPS_DENIED_SERVICES_CNT=denied)


def aggregate(*cells):
    e = dict(year=2024, hcpcs="27130", rows=len(cells), sha256="example")
    return {r[2]: r[3:-1] for r in psps._aggregate(e, cells)}


class ProcedureControls(unittest.TestCase):
    def test_lock_has_distinct_filters_and_untruncated_pages(self):
        files = psps.sources()
        self.assertEqual(len({r["url"] for r in files}), 16)
        self.assertEqual(max(r["rows"] for r in files), 4883)
        self.assertEqual(sum(r["rows"] for r in files), 62917)
        self.assertEqual(sum(r["bytes"] for r in files), 30934712)
        with patch.object(Path, "read_bytes", return_value=b'{"files":[]}'):
            with self.assertRaisesRegex(ValueError, "Changed PSPS lock"):
                psps.sources()

    def test_suppression_and_two_outpatient_place_codes(self):
        groups = aggregate(cell("19", "12"), cell("22", "26", "11"), cell("24"), cell("11", "20"))
        self.assertEqual(groups["OP"], (38, 2, 0, 11, 1, 38))
        self.assertEqual(groups["ASC"], (None, 1, 1, None, 1, None))
        self.assertEqual(groups["OTHER"], (20, 1, 0, None, 1, 20))
        self.assertIsNone(psps._count("", 2020))
        for unexpected in ("10", "12.5", "", "-1"):
            with self.assertRaises(ValueError):
                psps._count(unexpected, 2021)

    def test_error_indicators_and_modifiers_affect_only_sensitivity(self):
        groups = aggregate(cell("21", "80"), cell("21", "13", flag="4"),
                           cell("21", "15", modifier="62"))
        self.assertEqual(groups["IP"], (108, 3, 0, None, 3, 80))
        for bad in (cell("21", "11", "12"), cell("19", flag="9"),
                    dict(cell("21"), TYPE_OF_SERVICE_CD="8"),
                    dict(cell("21"), PROVIDER_SPEC_CD="50")):
            with self.assertRaises(ValueError):
                aggregate(bad)
        with self.assertRaisesRegex(ValueError, "cell 2"):
            aggregate(cell("21"), cell("21"))

    def test_changed_bytes_never_replace_a_snapshot_or_enter_a_build(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(psps, "HOME", folder))
        e = dict(psps.sources()[0], bytes=2, sha256=sha256(b"[]").hexdigest())
        with patch.object(psps, "urlopen") as network:
            response = network.return_value.__enter__.return_value
            response.read.return_value = b"{}"
            with self.assertRaisesRegex(ValueError, "Changed PSPS response"):
                psps._read(e, fetch=True)
            self.assertFalse(list(folder.iterdir()))
            response.read.return_value = b"[]"
            self.assertEqual(psps._read(e, fetch=True), [])
            path, = folder.iterdir()
            path.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Changed PSPS response"):
                psps._read(e, fetch=True)
            self.assertEqual(path.read_bytes(), b"{}")
            self.assertEqual(network.call_count, 2)


@unittest.skipUnless(psps.HOME.is_dir(), "Requires the pinned public CMS PSPS extracts")
class RetainedProcedures(unittest.TestCase):
    def test_every_national_result_against_the_original_json_in_duckdb(self):
        """Use a second parser and independent grouping logic, including NULLs."""
        import duckdb

        with duckdb.connect() as db:
            self.assertIsNone(psps.attach(db))
            self.assertEqual(db.sql("SELECT count(*) FROM claims_psps").fetchone(), (64,))
            for e in psps.sources():
                year, code = e["year"], e["hcpcs"]
                path = psps.HOME / f"psps-{year}-{code}.json"
                prefix = "PSPS_" if year >= 2020 else ""
                expected = db.execute(f"""
                    WITH cells AS (
                        SELECT CASE PLACE_OF_SERVICE_CD
                                   WHEN '21' THEN 'IP' WHEN '19' THEN 'OP'
                                   WHEN '22' THEN 'OP' WHEN '24' THEN 'ASC'
                                   ELSE 'OTHER' END AS setting,
                               try_cast({prefix}SUBMITTED_SERVICE_CNT AS BIGINT) AS n,
                               try_cast({prefix}DENIED_SERVICES_CNT AS BIGINT) AS d,
                               {prefix}ERROR_IND_CD = '0'
                                 AND HCPCS_INITIAL_MODIFIER_CD NOT IN ('62','66','80','81','82','AS')
                                 AND HCPCS_SECOND_MODIFIER_CD NOT IN ('62','66','80','81','82','AS') AS keep
                        FROM read_json(?, format='array')
                        WHERE PROVIDER_SPEC_CD = '20' AND TYPE_OF_SERVICE_CD = '2' AND HCPCS_CD = ?
                    )
                    SELECT setting, sum(n), count(*), count(*)-count(n), sum(d),
                           count(*)-count(d), sum(n) FILTER (WHERE keep)
                    FROM cells GROUP BY setting ORDER BY setting
                """, [str(path), code]).fetchall()
                actual = db.execute("""
                    SELECT setting, submitted, cells, suppressed, denied, denied_suppressed, sensitivity
                    FROM claims_psps WHERE year=? AND hcpcs=? AND source_sha=? ORDER BY setting
                """, [year, code, sha256(path.read_bytes()).hexdigest()]).fetchall()
                self.assertEqual(expected, actual, (year, code))

            endpoints = db.sql("""
                SELECT year, setting, sum(submitted), sum(sensitivity)
                FROM claims_psps WHERE year IN (2017, 2024) AND setting <> 'OTHER'
                GROUP BY year, setting ORDER BY year, setting
            """).fetchall()
            self.assertEqual(endpoints, [
                (2017, "ASC", 76, 76), (2017, "IP", 442383, 442117), (2017, "OP", 5937, 5937),
                (2024, "ASC", 70455, 70455), (2024, "IP", 69097, 69026), (2024, "OP", 336726, 336609),
            ])
