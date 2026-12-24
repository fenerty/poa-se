"""Verify the publication boundary and independently query all reviewed Parquet files."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import duckdb

from pipeline import benchmark, outpatient, public_warehouse as public


class PublicationBoundary(unittest.TestCase):
    """These checks also run in a checkout without any retained data."""

    def test_projection_requires_explicit_fields(self):
        self.assertEqual(len(public.FIELDS), 53)
        self.assertEqual(sum(len(v.split()) for v in public.FIELDS.values()), 810)
        self.assertEqual(sum(map(len, public.OMITTED.values())), 5)
        for name, value in public.FIELDS.items():
            fields = value.split()
            full = fields + list(public.OMITTED.get(name, set()))
            with self.subTest(table=name):
                self.assertTrue(set(fields).isdisjoint({"text_value", "street", "raw_zip"}))
                self.assertEqual(public.projection(name, full), ", ".join(f'"{x}"' for x in fields))
                for changed in (full[1:], full + ["unreviewed"]):
                    with self.assertRaisesRegex(ValueError, "Review changed fields"):
                        public.projection(name, changed)

    def test_only_selected_bytes_can_leave_the_directory(self):
        # Bind a single fake shard to an independent manifest hash. The
        # production pins and generated assets remain untouched.
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (folder / "private.parquet").write_bytes(b"unlisted")
        self.enterContext(patch.object(public, "HOME", folder))
        self.enterContext(patch.object(public, "FIELDS", {"sample": "x"}))
        body = b"sample"
        digest = sha256(body).hexdigest()
        name = f"sample-{digest[:16]}.parquet"
        part = dict(name=name, sha256=digest, bytes=len(body))
        table = dict(name="sample", columns=[["x", "INTEGER", "Example"]], files=[part])
        receipt = folder / "manifest.json"

        def pin():
            raw = json.dumps(dict(**public.RELEASES, tables=[table])).encode()
            receipt.write_bytes(raw)
            return patch.object(public, "MANIFEST_SHA256", sha256(raw).hexdigest())

        with pin():
            (folder / name).write_bytes(body)
            self.assertEqual(public.assets(), {name: body, "manifest.json": receipt.read_bytes()})
            (folder / name).write_bytes(b"change")
            with self.assertRaisesRegex(ValueError, "Changed Parquet"):
                public.assets()
            receipt.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Unreviewed"):
                public.assets()
        part["name"] = "../" + name
        with pin(), self.assertRaisesRegex(ValueError, "Unexpected Parquet name"):
            public.assets()


@unittest.skipUnless((public.HOME / "manifest.json").is_file(), "Requires the selected public Parquet export")
class PublicEvidence(unittest.TestCase):
    """Read only the published projections, independently of the private models."""

    @classmethod
    def setUpClass(cls):
        cls.metadata = json.loads(public.assets()["manifest.json"])
        cls.tables = cls.metadata["tables"]
        cls.db = cls.enterClassContext(duckdb.connect())
        for table in cls.tables:
            parts = [str(public.HOME / entry["name"]) for entry in table["files"]]
            cls.db.read_parquet(parts).create_view(table["name"])

    def row(self, query):
        return self.db.sql(query).fetchone()

    def test_all_types_counts_and_partitions(self):
        self.assertEqual(sum(len(t["files"]) for t in self.tables), 112)
        self.assertEqual(sum(t["count"] for t in self.tables), 12_327_138)
        self.assertEqual(sum(t["bytes"] for t in self.tables), 190_803_588)
        for table in self.tables:
            name = table["name"]
            field, values = public.PARTITIONS.get(name, (None, [None]))
            with self.subTest(table=name):
                self.assertEqual(table.get("partition"), field)
                self.assertEqual([part.get("value") for part in table["files"]], values)
                self.assertEqual(sum(p["rows"] for p in table["files"]), table["count"])
                self.assertEqual(sum(p["bytes"] for p in table["files"]), table["bytes"])
                self.assertEqual([c[0] for c in table["columns"]], public.FIELDS[name].split())
                self.assertEqual(len(table["rows"]), min(table["count"], 5))
                self.assertTrue(all(len(row) == len(table["columns"]) for row in table["rows"]))
                for part in table["files"]:
                    self.assertLess(part["bytes"], 20_000_000)
                    self.assertTrue(part["name"].endswith(part["sha256"][:16] + ".parquet"))
                    source = self.db.read_parquet(str(public.HOME / part["name"]))
                    self.assertEqual(source.columns, public.FIELDS[name].split())
                    self.assertEqual(list(map(str, source.types)), [c[1] for c in table["columns"]])
                    self.assertEqual(source.shape[0], part["rows"])
                    if field:
                        self.assertEqual(source.project(field).distinct().fetchall(), [(part["value"],)])

    def test_preserve_missing_values_and_origin_denominators(self):
        public.check_suppression(self.db)
        expected = (13_512_386, 1_209_817_156_492, 75_731_467, 1_009_706)
        self.assertEqual(self.row("""SELECT sum(cases), sum(charges), sum(days),
            count_if(suppressed) FROM claims_origins_zip"""), expected)
        self.assertEqual(self.row("""SELECT sum(disclosed_cases), sum(disclosed_charges),
            sum(disclosed_days), sum(suppressed_rows) FROM claims_origins_summary"""), expected)
        self.assertEqual(self.row("""SELECT count_if(zip IS NULL), min(cases), count_if(
            suppressed AND (cases IS NOT NULL OR charges IS NOT NULL OR days IS NOT NULL))
            FROM claims_origins_zip"""), (924, 11, 0))
        self.assertEqual(self.row("""SELECT count_if(beneficiaries IS NULL), count_if(medicare IS NULL)
            FROM inpatient_provider"""), (20, 20))

    def test_calendar_and_federal_fiscal_totals_stay_separate(self):
        self.assertEqual(self.row("""SELECT sum(discharges), sum(medicare)
            FROM inpatient_provider"""), (102_841_783, 1_298_381_530_579))
        self.assertEqual(self.row("""SELECT sum(discharges) FROM inpatient_service"""), (76_776_238,))
        self.assertEqual(self.row("""SELECT sum(discharges), sum(medicare), sum(disclosed),
            sum(aligned) FROM inpatient_year"""), (102_841_783, 1_298_381_530_579, 76_776_238, 14_825))
        self.assertEqual(self.row("SELECT sum(discharges) FROM claims_legacy_service"), (49_553_297,))
        self.assertEqual(self.row("SELECT sum(discharges) FROM claims_legacy_national"), (60_591_058,))

    def test_medicare_evidence_scope_and_withdrawn_intervals(self):
        # A monthly beneficiary count, an annual all-age population, and
        # successive publication dates each need a different grouping key.
        expected = {
            "medicare_enrollment": (9_676, "year, month, state"),
            "medicare_geography": (616, "year, geo_level, geography"),
            "quality_intervals": (306_503, "revision, source_file, source_row"),
            "quality_national": (10, "revision, measure"),
        }
        self.assertEqual(self.metadata["evidence"], benchmark.edition())
        self.assertEqual({t["name"] for t in self.tables if t["release"] == self.metadata["evidence"]},
                         set(expected))
        for table, (count, grain) in expected.items():
            with self.subTest(table=table):
                self.assertEqual(self.row(f"SELECT count(*), count(DISTINCT ({grain})) FROM {table}"),
                                 (count, count))
        self.assertNotIn("facility", self.db.table("quality_intervals").columns)
        self.assertEqual(self.row("""SELECT sum(original_a), sum(original_b)
            FROM medicare_enrollment WHERE year=2024 AND geo_level='National'"""),
                         (403_262_596, 335_785_706))
        self.assertEqual(self.row("""SELECT count(*), count(actual_pc), count(standardized_pc)
            FROM medicare_geography WHERE geography IN ('Territory','ZZ')"""), (22, 0, 0))
        self.assertEqual(self.row("""SELECT beneficiaries FROM medicare_geography
            WHERE year=2024 AND geo_level='National'"""), (27_732_177,))
        # Retrieve August by its own CSV locator. September has a distinct
        # record number. The rate stays available when the interval vanishes.
        self.assertEqual(self.row("""SELECT count(*), count(a.low_estimate), count(s.low_estimate),
            count(s.score), count_if(s.score IS DISTINCT FROM a.score)
            FROM quality_intervals s JOIN quality_intervals a
              ON a.revision='2026-08-13' AND a.source_file=s.source_file AND a.source_row=s.august_row
             AND a.measure=s.measure AND a.period_start=s.period_start AND a.period_end=s.period_end
            WHERE s.revision='2026-09-30' AND s.measure='COMP_HIP_KNEE'"""), (4790, 1706, 0, 1706, 0))

    def test_care_setting_grains_and_disclosure(self):
        # Aggregate levels overlap. Include geography and service levels in
        # the key so a national total cannot silently replace a state row.
        expected = {
            "inpatient_geo": (331_464, "year, geo_level, fips, drg"),
            "outpatient_geo": (758_776, "year, geo_level, fips, service_level, apc, hcpcs"),
            "outpatient_provider": (1_008_975, "year, ccn, apc"),
            "claims_psps": (64, "year, hcpcs, setting"),
            "joint_activity": (1_288, "year, geo_level, fips, setting, code"),
        }
        self.assertEqual(self.metadata["settings"], outpatient.edition())
        self.assertEqual({t["name"] for t in self.tables if t["release"] == self.metadata["settings"]},
                         set(expected))
        for table, (count, grain) in expected.items():
            with self.subTest(table=table):
                self.assertEqual(self.row(f"SELECT count(*), count(DISTINCT ({grain})) FROM {table}"),
                                 (count, count))
        # A reported zero survives even when the average payment is missing.
        for table, missing, zero in (("outpatient_geo", 461_431, 1), ("outpatient_provider", 461_802, 4)):
            with self.subTest(table=table):
                self.assertEqual(self.row(f"""SELECT count_if(services IS NULL), count_if(services=0),
                    count_if((services IS NULL OR services=0) <> (service_payment IS NULL))
                    FROM {table}"""), (missing, zero, 0))
        self.assertEqual(self.row("""SELECT sum(cells), sum(suppressed), sum(submitted),
            count_if((submitted IS NULL) <> (cells=suppressed)),
            count_if((denied IS NULL) <> (cells=denied_suppressed))
            FROM claims_psps"""), (62_917, 45_639, 3_584_443, 0, 0))

    def test_joint_activity_excludes_other_surgeries_and_professional_bills(self):
        # National 5115 counts many procedures. Only two primary HCPCS codes
        # enter this study. The separate physician submissions must stay out.
        self.assertEqual(self.row("""SELECT services FROM outpatient_geo WHERE year=2024
            AND geo_level='National' AND service_level='APC' AND apc='5115'"""), (364_964,))
        self.assertEqual(self.row("""SELECT sum(units) FILTER (geo_level='National'),
            sum(units) FILTER (geo_level='State') FROM joint_activity
            WHERE year=2024 AND setting='OP'"""), (317_419, 317_284))
        self.assertEqual(self.row("""SELECT count(*), count(services) FROM outpatient_geo
            WHERE year=2019 AND geo_level='National' AND apc='5881' AND hcpcs='27130'"""), (1, 0))
        # Check every national and state row against its source, including
        # the source locator and payment precision. EXCEPT ALL catches repeats.
        self.assertEqual(self.row("""WITH selected AS (
                SELECT year, geo_level, fips, geography, 'IP', drg, discharges, avg_medicare, source_row
                FROM inpatient_geo WHERE year>=2017 AND drg IN ('470','522')
                UNION ALL
                SELECT year, geo_level, fips, geography, 'OP', hcpcs, services, service_payment, source_row
                FROM outpatient_geo WHERE year>=2017 AND apc='5115' AND service_level='APC-HCPCS'
                    AND hcpcs IN ('27130','27447')
            ) SELECT count(*) FROM (
                (SELECT * FROM selected EXCEPT ALL SELECT * FROM joint_activity)
                UNION ALL
                (SELECT * FROM joint_activity EXCEPT ALL SELECT * FROM selected)
            )"""), (0,))

    def test_financial_scope_and_published_identifiers(self):
        expected = (61_603, 13_486_736_186_033)
        self.assertEqual(self.row("""SELECT count(*), sum(revenue) FROM financial_reports
            WHERE disposition='Included'"""), expected)
        self.assertEqual(self.row("""SELECT count(*), sum(r.revenue) FROM financial_reports r
            JOIN financial_pairs p ON r.file_year=p.file_year AND r.report_id=p.atlas_id
            AND r.ccn=p.ccn AND r.starts=p.starts AND r.ends=p.ends
            WHERE r.disposition='Included'"""), expected)
        self.assertEqual(self.row("""SELECT count(*), sum(f.revenue) FROM financial_ranking r
            JOIN financial_reports f ON r.atlas_id=f.report_id AND r.ccn=f.ccn
            AND f.file_year=2022 AND f.revenue=r.published_revenue AND f.beds=r.beds
            JOIN claims_utilization u USING(file_year, report_id)
            WHERE u.ccn=r.ccn AND u.all_discharges=r.discharges"""), (10, 6_025_809_731))
        self.assertEqual(self.row("SELECT publisher_id, ccn FROM financial_ranking WHERE rank=1"),
                         ("1862", "200033"))
        self.assertEqual(self.row("SELECT count(*) FROM financial_cells WHERE amount IS NULL"), (445_985,))
        self.assertEqual(self.db.sql("""SELECT source_row, amount FROM financial_cells
            WHERE edition='hcris-2022' AND report='800403' AND worksheet='G2' AND col='001'
            AND line IN ('01800','02702') ORDER BY source_row""").fetchall(),
                         [(7_399_690, 1_179_340_387), (7_399_694, 1_179_340_387)])
