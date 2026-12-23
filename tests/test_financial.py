"""Exercise release integrity and the public, read-only analyst interfaces."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import duckdb

from pipeline import financial, financial_receipt as receipt, financial_view, medicare


PARENTS = dict(atlas="a" * 16, national="b" * 16, medicare="c" * 16)
VIEWS = "warehouse/financial_views.sql"


def fingerprint_bytes(blob):
    return sha256(blob).hexdigest()


class FinancialReceiptTest(unittest.TestCase):
    def test_selector_is_data_and_portable_code_is_checked(self):
        view = {"label": "</script>", "income": -1}
        manifest = dict(schema=1, parents=PARENTS, view_sha256=fingerprint_bytes(receipt.pack(view)),
                        files={VIEWS: fingerprint_bytes(b"reviewed")})
        blob = receipt.encode(manifest, view)
        self.assertNotIn(b"<", blob)
        self.assertEqual(receipt.decode(blob, PARENTS)["view"], view)
        assets = {"site/financial-release.js": blob, VIEWS: b"reviewed"}
        self.assertEqual(receipt.verify_portable(assets, PARENTS), receipt.fingerprint(manifest))
        assets[VIEWS] = b"changed"
        with self.assertRaisesRegex(ValueError, "transformation"):
            receipt.verify_portable(assets, PARENTS)
        with self.assertRaisesRegex(ValueError, "projection"):
            receipt.decode(receipt.encode(manifest, dict(view, income=0)))
        with self.assertRaisesRegex(ValueError, "manifest"):
            receipt.decode(blob.replace(b'"schema":1', b'"schema":2'))
        with self.assertRaisesRegex(ValueError, "parent"):
            receipt.decode(blob, dict(PARENTS, medicare="d" * 16))
        for bad in (blob[:-2], b"alert(1);" + blob, blob + b"alert(1);"):
            with self.subTest(blob=bad[:10]), self.assertRaises(ValueError):
                receipt.decode(bad)

    def test_no_fallback_for_invalid_id_or_unreviewed_sql(self):
        db = Mock()
        for key in ("", "a" * 15, "x" * 16, "../abcdef0123456789", 123):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "release ID"):
                financial.attach(db, key)
        with self.assertRaisesRegex(ValueError, "view definitions"):
            financial._views(db, dict(files={VIEWS: "0" * 64}))
        db.execute.assert_not_called()

    def test_mixed_parent_stops_before_reading_originals(self):
        # Refuse a national extract from a different Atlas even when each
        # manifest was independently valid.
        manifests = [{}, {"inputs": {"atlas": "0" * 16}}]
        with (patch.object(financial, "parents", return_value=PARENTS),
              patch.object(financial, "_parent_manifest", side_effect=manifests),
              patch.object(financial, "_verify_files") as verify):
            with self.assertRaisesRegex(ValueError, "another Atlas"):
                financial.inputs()
            verify.assert_not_called()


class LocalCommitTest(unittest.TestCase):
    """Use tiny opaque bytes for the file checks. Never write to the site."""
    def setUp(self):
        home = Path(self.enterContext(TemporaryDirectory()))
        self.selector = home / "financial-release.js"
        self.enterContext(patch.multiple(financial, HOME=home, SELECTOR=self.selector))
        self.enterContext(patch.object(financial, "parents", return_value=PARENTS))
        self.folder = home / "candidate"
        self.folder.mkdir()
        self.view = {"reports": 1}
        data = receipt.pack(self.view)
        (self.folder / "briefing.json").write_bytes(data)
        tables = {}
        for name in financial.ORDER:
            content = name.encode()
            (self.folder / (name + ".parquet")).write_bytes(content)
            tables[name] = dict(rows=1, bytes=len(content), sha256=fingerprint_bytes(content))
        self.manifest = dict(schema=1, parents=PARENTS, tables=tables, files={},
                             view_sha256=fingerprint_bytes(data))
        self.key = receipt.fingerprint(self.manifest)
        (self.folder / "manifest.json").write_bytes(receipt.pack(self.manifest))

    def test_partial_release_and_same_length_corruption(self):
        # A valid ID alone cannot mask a missing product or a changed digest.
        financial.validate(self.folder, self.key)
        path = self.folder / "financial_dashboard.parquet"
        original = path.read_bytes()
        path.write_bytes(b"x" * len(original))
        with self.assertRaisesRegex(ValueError, "financial_dashboard"):
            financial.validate(self.folder, self.key)
        path.write_bytes(original)
        (self.folder / "briefing.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "briefing"):
            financial.validate(self.folder, self.key)
        path.unlink()
        with self.assertRaises((FileNotFoundError, ValueError)):
            financial.validate(self.folder, self.key)
        del self.manifest["tables"]["financial_dashboard"]
        (self.folder / "manifest.json").write_bytes(receipt.pack(self.manifest))
        with self.assertRaisesRegex(ValueError, "manifest"):
            financial.validate(self.folder, receipt.fingerprint(self.manifest))

    def test_failed_selector_swap_keeps_previous_release(self):
        old_view = {"reports": 0}
        old = dict(self.manifest, view_sha256=fingerprint_bytes(receipt.pack(old_view)))
        previous = receipt.encode(old, old_view)
        previous_id = receipt.fingerprint(old)
        old_folder = financial.HOME / previous_id
        old_folder.mkdir()
        for name in financial.ORDER:
            (old_folder / (name + ".parquet")).write_bytes(name.encode())
        (old_folder / "briefing.json").write_bytes(receipt.pack(old_view))
        (old_folder / "manifest.json").write_bytes(receipt.pack(old))
        self.selector.write_bytes(previous)
        with patch.object(financial.capture, "save", side_effect=OSError("interrupted")) as save:
            with self.assertRaisesRegex(OSError, "interrupted"):
                financial._commit(self.folder, self.manifest, self.view, select=True)
            save.assert_called_once_with(self.selector, receipt.encode(self.manifest, self.view), replace=True)
        self.assertEqual(self.selector.read_bytes(), previous)
        self.assertEqual(receipt.decode(previous, PARENTS)["id"], previous_id)
        self.assertEqual(financial.validate(old_folder, previous_id), old)
        self.assertEqual(financial.validate(financial.HOME / self.key, self.key), self.manifest)

    def test_reuse_validates_before_skipping_the_build(self):
        self.folder.rename(financial.HOME / self.key)
        self.selector.write_bytes(receipt.encode(self.manifest, self.view))
        with (patch.object(financial, "inputs", return_value=dict(schema=1, parents=PARENTS)),
              patch("builtins.print"),
              patch.object(financial, "build") as build, patch.object(financial.capture, "save") as save):
            self.assertEqual(financial.run(select=True), self.key)
            (financial.HOME / self.key / "financial_pairs.parquet").write_bytes(b"broken")
            with self.assertRaisesRegex(ValueError, "financial_pairs"):
                financial.run(select=True)
            build.assert_not_called()
            save.assert_not_called()


class AttachedFinancialTest(unittest.TestCase):
    """Run the briefing's reviewed SQL on the retained exports without rebuilding."""
    @classmethod
    def setUpClass(cls):
        if not financial.SELECTOR.is_file() or not (medicare.HOME / "selected.json").is_file():
            raise unittest.SkipTest("Requires selected local financial and Medicare releases")
        bundle = receipt.decode(financial.SELECTOR.read_bytes())
        if not (financial.HOME / bundle["id"]).is_dir():
            raise unittest.SkipTest("Requires ignored local financial Parquet exports")
        cls.db = cls.enterClassContext(duckdb.connect(":memory:"))
        cls.key, cls.info = financial.attach(cls.db)
        cls.bundle = bundle

    def test_projection_and_displayed_queries(self):
        self.assertEqual((self.key, self.info), (self.bundle["id"], self.bundle["manifest"]))
        view = financial_view.build(self.db)
        self.assertEqual(receipt.pack(view), receipt.pack(self.bundle["view"]))
        self.assertEqual(self.db.execute(financial_view.MARGIN).fetchone(),
                         (17, 67672867, 67672867 / 6783996949))
        self.assertEqual(self.db.execute(financial_view.CELLS).fetchall(), [
            ("01800", 1179340387, "HOSP10_2022_nmrc.csv", 7399690),
            ("02702", 1179340387, "HOSP10_2022_nmrc.csv", 7399694)])
        self.assertEqual(self.db.execute(financial_view.EXHIBIT).fetchall(), [
            ("nber-2015-7", "553909", 302474941), ("nber-2015-11", "553909", 302474941),
            ("nber-2013", "706023", 470573289), ("cms-2013", "816487", 470573289)])

    def test_candidates_never_supply_exact_locators(self):
        self.assertEqual(self.db.sql("""SELECT decision, count(*), count(candidate_id),
                 count(exact_edition), count(rpt_member), count(rpt_row)
            FROM financial_lineage GROUP BY decision ORDER BY decision""").fetchall(), [
                ("compare_only", 4183, 4183, 0, 0, 0), ("exact", 82027, 82027, 82027, 82027, 82027),
                ("unmatched", 2, 0, 0, 0, 0)])
        self.assertEqual(self.db.sql("SELECT count(*) FROM financial_observations").fetchone(), (2941781,))
        view = self.bundle["view"]
        exact = {m["report_id"]: m["revenue"] for m in view["maine"] if m["decision"] == "exact"}
        self.assertEqual(len(exact), 15)
        self.assertEqual(exact, {r["report_id"]: r["amount"] for r in view["net_rows"]})

    def test_outputs_have_distinct_source_uses(self):
        self.assertEqual(self.db.sql("""SELECT family, product, count(*),
                count(DISTINCT (edition, report, output_key)) FROM financial_uses
            GROUP BY family, product ORDER BY family, product""").fetchall(), [
                ("atlas", "comparison", 61603, 61603), ("atlas", "dashboard", 123206, 123206),
                ("atlas", "maine", 50, 50), ("atlas", "ranking", 10, 10),
                ("statement", "comparison", 61603, 61603), ("statement", "maine", 1, 1),
                ("statement", "ranking", 10, 10), ("statement", "replication", 40, 40)])
        # The omitted hospital contributes neither dollars nor a worksheet
        # input to its exclusion test. The repeated cell enters only count_once.
        self.assertEqual(self.db.sql("""SELECT family, output_key FROM financial_uses
            WHERE report='800403' AND product='maine' ORDER BY family, output_key""").fetchall(),
            [("atlas", "as_filed"), ("atlas", "count_once"), ("statement", "count_once")])
