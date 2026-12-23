"""Verify the publication boundary and independently query all reviewed Parquet files."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import duckdb

from pipeline import public_warehouse as public


class PublicationBoundary(unittest.TestCase):
    """These checks also run in a checkout without any retained data."""

    def test_projection_requires_explicit_fields(self):
        self.assertEqual(len(public.FIELDS), 44)
        self.assertEqual(sum(len(v.split()) for v in public.FIELDS.values()), 695)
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
        self.assertEqual(sum(len(t["files"]) for t in self.tables), 74)
        self.assertEqual(sum(t["count"] for t in self.tables), 9_909_766)
        self.assertEqual(sum(t["bytes"] for t in self.tables), 151_048_229)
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
