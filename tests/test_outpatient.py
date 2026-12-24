"""Can the national joint replacement chart be traced to the right billing grain?"""
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pipeline import outpatient as op, psps, public_warehouse as public


def assets():
    return {p: (op.ROOT / p).read_bytes() for p in (
        op.OUTPUT, "config/outpatient.lock.json", "warehouse/joint_activity.sql", "config/psps.lock.json"
    )}


def chart():
    raw = (op.ROOT / op.OUTPUT).read_bytes()
    return json.loads(raw[len(op.PREFIX):-2])


class PortableSettings(unittest.TestCase):
    """These checks also work in a checkout with no retained CMS data."""

    def test_series_has_separate_geographic_checks_and_no_archive_dependency(self):
        files = assets()
        with patch.object(op, "BRONZE", None), patch.object(psps, "HOME", None), \
                patch.dict("sys.modules", {"duckdb": None}):
            op.verify_public(files)
        series = chart()
        self.assertEqual(set(series), {"id", "rows", "psps", "aligned"})
        self.assertEqual(series["id"], op.edition())
        self.assertEqual(len(series["rows"]), 25)
        self.assertTrue(all(set(r) == {"year", "code", "units", "unit_payment", "source_row"}
                            for r in series["rows"]))
        self.assertEqual(len(series["aligned"]), 12)
        self.assertEqual(series["aligned"][-2], {"year": 2024, "expanded": False, "lower_count": 50,
                                                "aligned_pct": 72.1, "adjusted_gap": 2782.69})
        self.assertEqual(len(series["psps"]), 24)
        self.assertEqual([r for r in series["psps"] if r[3] != 2],
                         [[2017, "ASC", 76, 1], [2019, "ASC", 308, 1]])

    def test_modified_projection_or_parent_is_refused(self):
        files = assets()
        for key, value in files.items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                op.verify_public({**files, key: value + b" "})

    def test_edition_selection_and_integrity(self):
        entries = op.inputs()
        self.assertEqual(len(entries), 32)
        self.assertEqual(sum(e["bytes"] for e in entries), 406067704)
        self.assertEqual([e["year"] for e in entries if e["encoding"] == "cp1252"],
                         [2019, 2020, 2021, 2022])
        with patch.object(Path, "read_bytes", return_value=b'{"files":[]}'):
            with self.assertRaisesRegex(ValueError, "CMS file selection"):
                op.inputs()

    def test_missing_input_can_be_fetched_but_never_replaced(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(op, "BRONZE", folder))
        original = b"Code,Count\n470,99\n"
        altered = original.replace(b"99", b"98")
        source = dict(op.inputs()[0], bytes=len(original), sha256=sha256(original).hexdigest())
        with patch.object(op, "urlopen") as network:
            with self.assertRaisesRegex(ValueError, "CMS URL"):
                op.raw_file(dict(source, url="https://example.org/file.csv"), fetch=True)
            network.assert_not_called()
            response = network.return_value.__enter__.return_value
            response.read.return_value = altered
            with self.assertRaisesRegex(ValueError, "Changed CMS edition"):
                op.raw_file(source, fetch=True)
            self.assertFalse(list(folder.iterdir()))
            response.read.return_value = original
            archived = op.raw_file(source, fetch=True)
            self.assertEqual(archived.read_bytes(), original)
            archived.write_bytes(altered)
            with self.assertRaisesRegex(ValueError, "Check CMS input"):
                op.raw_file(source, fetch=True)
            self.assertEqual(archived.read_bytes(), altered)
            self.assertEqual(network.call_count, 2)


@unittest.skipUnless(op.BRONZE.is_dir() and psps.HOME.is_dir(), "Requires facility and PSPS archives")
class FreshBuild(unittest.TestCase):
    def test_rebuild_and_follow_three_record_locators_back_to_csv(self):
        """Cross-check each source schema using Python CSV parsing and the original encoding."""
        sources = {(e["table"], e["year"]): e for e in op.inputs()}
        if not all((op.BRONZE / (e["sha256"] + ".csv")).is_file() for e in sources.values()):
            self.skipTest("Requires all 32 facility files")
        if not all((psps.HOME / f"psps-{e['year']}-{e['hcpcs']}.json").is_file() for e in psps.sources()):
            self.skipTest("Requires all 16 PSPS responses")
        import duckdb

        with duckdb.connect() as db:
            db.execute("SET threads=1")
            self.assertEqual(op.attach(db), dict(inpatient_geo=331464, outpatient_geo=758776,
                                                 outpatient_provider=1008975, joint_activity=1288,
                                                 claims_psps=64))
            self.assertEqual(op.overview(db), (op.ROOT / op.OUTPUT).read_bytes())
            examples = [
                ("inpatient_geo", 2024, 389, "drg, discharges, avg_medicare", "DRG_Cd"),
                ("outpatient_geo", 2024, 4657, "hcpcs, services, service_payment", "HCPCS_Cd"),
                ("outpatient_provider", 2022, 9, "ccn, services, service_payment", "Rndrng_Prvdr_CCN"),
            ]
            for table, year, locator, fields, key in examples:
                e = sources[table, year]
                with op.raw_file(e).open(encoding=e["encoding"], newline="") as stream:
                    row = next(r for i, r in enumerate(csv.DictReader(stream), 2) if i == locator)
                count = row["Tot_Dschrgs" if table == "inpatient_geo" else "CAPC_Srvcs"]
                actual = db.execute(f"SELECT {fields} FROM {table} WHERE year=? AND source_row=?",
                                    [year, locator]).fetchall()
                self.assertEqual(actual, [(row[key], int(count), Decimal(row["Avg_Mdcr_Pymt_Amt"]))])


@unittest.skipUnless((public.HOME / "manifest.json").is_file(), "Requires the public warehouse")
class FacilityEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Use only pinned public Parquet assets for the Silver and Gold checks."""
        import duckdb

        manifest = public.read_file(public.HOME, "manifest.json")
        if sha256(manifest).hexdigest() != public.MANIFEST_SHA256:
            raise ValueError("Check public warehouse manifest")
        tables = {t["name"]: t for t in json.loads(manifest)["tables"]}
        cls.db = duckdb.connect()
        cls.addClassCleanup(cls.db.close)
        for name in (*op.YEARS, "joint_activity", "claims_psps", "inpatient_service"):
            parts = tables[name]["files"]
            for part in parts:
                raw = public.read_file(public.HOME, part["name"])
                if sha256(raw).hexdigest() != part["sha256"]:
                    raise ValueError("Check " + part["name"])
            cls.db.read_parquet([str(public.HOME / p["name"]) for p in parts]).create_view(name)

    def test_silver_rows_reproduce_the_gold_selection_at_both_geographic_levels(self):
        expected = []
        # The 2019 hip record in APC 5881 is suppressed and outside the selected APC.
        # Keep the entire unrelated APC and the APC-only totals out of this comparison.
        for table, setting, measures, predicate in [
            ("inpatient_geo", "IP", "drg, discharges, avg_medicare", "drg IN ('470','522')"),
            ("outpatient_geo", "OP", "hcpcs, services, service_payment",
             "hcpcs IN ('27130','27447') AND apc='5115' AND service_level='APC-HCPCS'"),
        ]:
            expected.extend(self.db.sql(f"""
                SELECT year, geo_level, fips, geography, '{setting}', {measures}, source_row
                FROM {table} WHERE year BETWEEN 2017 AND 2024 AND {predicate}
            """).fetchall())
        actual = self.db.sql("SELECT * FROM joint_activity").fetchall()
        keys = {(y, level, fips, code) for y, level, fips, _, _, code, *_ in actual}
        self.assertEqual(len(actual), len(keys))
        self.assertCountEqual(actual, expected)
        self.assertEqual(op.overview(self.db), (op.ROOT / op.OUTPUT).read_bytes())

    def test_provider_suppression_and_procedure_scope_prevent_a_hospital_replay(self):
        # The paper's hospital cutoff needs provider-level cases for the selected
        # procedures. The outpatient provider file only breaks out the broader APC.
        self.assertNotIn("hcpcs", self.db.table("outpatient_provider").columns)
        self.assertNotIn("ccn", self.db.table("outpatient_geo").columns)
        self.assertEqual(self.db.sql("""
            SELECT count(*), count(services), sum(services) FROM outpatient_provider
            WHERE year=2024 AND apc='5115'
        """).fetchone(), (2645, 2213, 362845))
        self.assertEqual(self.db.sql("""
            SELECT sum(services) FILTER (WHERE service_level='APC'),
                   sum(services) FILTER (WHERE hcpcs IN ('27447','27130'))
            FROM outpatient_geo WHERE year=2024 AND geo_level='National' AND apc='5115'
        """).fetchone(), (364964, 317419))
        for name, expected in [("outpatient_geo", (1, 461431)), ("outpatient_provider", (4, 461802))]:
            self.assertEqual(self.db.sql(f"""
                SELECT countif(services=0), countif(services IS NULL) FROM {name}
            """).fetchone(), expected)
        self.assertEqual(self.db.sql("""
            SELECT year, sum(discharges) FROM inpatient_service
            WHERE year IN (2017, 2024) AND drg='470' GROUP BY year ORDER BY year
        """).fetchall(), [(2017, 513699), (2024, 59121)])

    def test_national_change_and_payment_sensitivity_use_each_billing_unit_once(self):
        prices = {(y, code): (n, p) for y, code, n, p in self.db.sql("""
            SELECT year, code, units, unit_payment FROM joint_activity
            WHERE geo_level='National' AND year IN (2017, 2024)
        """).fetchall()}
        base, initial_price = prices[2017, "470"]
        decline = base - prices[2024, "470"][0]
        hospital_outpatient = sum(prices[2024, code][0] for code in ("27130", "27447"))
        self.assertEqual((base, decline, hospital_outpatient), (514855, 450436, 317419))
        self.assertEqual(round(100 * hospital_outpatient / decline, 1), 70.5)
        self.assertEqual(round(100 * (hospital_outpatient + prices[2024, "522"][0]) / decline, 1), 79.9)

        def mean(*codes):
            pairs = [prices[2024, code] for code in codes]
            return round(sum(n * price for n, price in pairs) / sum(n for n, _ in pairs), 2)

        self.assertEqual(round(initial_price, 2), Decimal("11780.05"))
        self.assertEqual(mean("470"), Decimal("14321.65"))
        self.assertEqual(mean("27130", "27447"), Decimal("10784.32"))
        self.assertEqual(mean("470", "27130", "27447"), Decimal("11381.09"))
        self.assertEqual(mean("470", "27130", "27447", "522"), Decimal("11829.67"))

    def test_only_shared_states_enter_the_geographic_comparison(self):
        # Group each FIPS before comparing years. A direct join to two procedure
        # rows would count the inpatient discharges twice in each shared state.
        states = self.db.sql("""
            SELECT fips, sum(units) FILTER (year=2017 AND code='470') AS start_ip,
                   sum(units) FILTER (year=2024 AND code='470') AS end_ip,
                   sum(units) FILTER (year=2024 AND setting='OP') AS end_op
            FROM joint_activity WHERE geo_level='State' GROUP BY fips
        """).fetchall()
        self.assertEqual([r for r in states if r[3] is None], [("24", 11224, 987, None)])
        shared = [r for r in states if r[3] is not None]
        self.assertEqual(len(shared), 50)
        self.assertEqual(sum(a - b for _, a, b, _ in shared), 440199)
        self.assertEqual(sum(n for _, _, _, n in shared), 317284)
        self.assertEqual(self.db.sql("""
            WITH rates AS (
                SELECT fips,
                    max(unit_payment) FILTER (code='470') AS ip,
                    sum(units*unit_payment) FILTER (setting='OP')
                        / sum(units) FILTER (setting='OP') AS op,
                    sum(units) AS weight
                FROM joint_activity WHERE geo_level='State' AND year=2024 AND code<>'522'
                GROUP BY fips HAVING count(*)=3
            )
            SELECT count(*), countif(op<ip), round(sum(weight*(op-ip))/sum(weight), 2)
            FROM rates
        """).fetchone(), (50, 50, -2782.69))
