"""Exercise claims selection offline and replay the briefing on retained products."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import duckdb

from pipeline import claims, claims_receipt as receipt, claims_view, financial, medicare


FINANCIAL = "a" * 16
SQL = "warehouse/claims_payment.sql"


def checksum(blob):
    return sha256(blob).hexdigest()


class ClaimsReceiptTest(unittest.TestCase):
    def test_portable_selector_binds_view_code_and_financial_release(self):
        view = {"label": "</script>", "cases": 11}
        manifest = dict(schema=1, financial=FINANCIAL, files={SQL: checksum(b"reviewed")},
                        view_sha256=checksum(receipt.pack(view)))
        blob = receipt.encode(manifest, view)
        self.assertNotIn(b"<", blob)
        self.assertEqual(receipt.decode(blob, FINANCIAL)["view"], view)
        assets = {"site/claims-release.js": blob, SQL: b"reviewed"}
        self.assertEqual(receipt.verify_portable(assets, FINANCIAL), receipt.fingerprint(manifest))
        with self.assertRaisesRegex(ValueError, "financial"):
            receipt.verify_portable(assets, "b" * 16)
        assets[SQL] = b"changed"
        with self.assertRaisesRegex(ValueError, "implementation.*claims_payment"):
            receipt.verify_portable(assets, FINANCIAL)
        with self.assertRaisesRegex(ValueError, "briefing"):
            receipt.decode(receipt.encode(manifest, dict(view, cases=12)))
        with self.assertRaisesRegex(ValueError, "manifest"):
            receipt.decode(blob.replace(FINANCIAL.encode(), b"b" * 16))
        for malformed in (blob[:-2], b"alert(1);" + blob, blob + b"alert(1);"):
            with self.subTest(blob=malformed[:10]), self.assertRaisesRegex(ValueError, "selector"):
                receipt.decode(malformed)

    def test_invalid_key_cannot_fall_back_to_the_selected_release(self):
        with patch.object(claims, "validate") as validate, patch.object(claims, "_parent") as parent:
            for key in ("", "a" * 15, "a" * 17, "g" * 16, "A" * 16, "../abcdef0123456789", 123):
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, "release ID"):
                    claims.attach(Mock(), key)
            validate.assert_not_called()
            parent.assert_not_called()

    def test_parent_transformation_changed_since_financial_release(self):
        home = Path(self.enterContext(TemporaryDirectory()))
        sql = home / "financial.sql"
        sql.write_bytes(b"reviewed")
        selector = home / "financial-release.js"
        manifest = dict(schema=1, parents={"medicare": "b" * 16}, files={str(sql): checksum(b"reviewed")},
                        view_sha256=checksum(b"{}"))
        selector.write_bytes(financial.receipt.encode(manifest, {}))
        with (patch.object(financial, "SELECTOR", selector),
              patch.object(financial, "parents", return_value=manifest["parents"])):
            self.assertEqual(claims._parent(), financial.receipt.fingerprint(manifest))
            sql.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "financial parent"):
                claims._parent()


class ClaimsSelectionTest(unittest.TestCase):
    """Use opaque table bytes for integrity checks. All selectors are temporary."""
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.selector = self.home / "claims-release.js"
        self.enterContext(patch.multiple(claims, HOME=self.home, SELECTOR=self.selector))
        self.parent = self.enterContext(patch.object(claims, "_parent", return_value=FINANCIAL))
        self.config = dict(schema=1, financial=FINANCIAL, files={})
        old, previous = self.candidate(1)
        self.previous_key = receipt.fingerprint(previous)
        old.rename(self.home / self.previous_key)
        self.previous = receipt.encode(previous, {"cases": 1})
        self.selector.write_bytes(self.previous)
        self.folder, self.manifest = self.candidate(2)
        self.view = {"cases": 2}
        self.key = receipt.fingerprint(self.manifest)

    def candidate(self, cases):
        folder = self.home / "candidate"
        folder.mkdir()
        tables = {}
        for name in claims.ORDER:
            data = name.encode()
            (folder / (name + ".parquet")).write_bytes(data)
            tables[name] = dict(rows=1, bytes=len(data), sha256=checksum(data))
        view = receipt.pack({"cases": cases})
        (folder / "briefing.json").write_bytes(view)
        manifest = dict(self.config, tables=tables, view_sha256=checksum(view))
        (folder / "manifest.json").write_bytes(receipt.pack(manifest))
        return folder, manifest

    def test_failed_swap_preserves_the_previous_edition_and_allows_retry(self):
        # Fail the final filesystem replacement after candidate promotion.
        with patch.object(Path, "replace", autospec=True, side_effect=OSError("interrupted")) as swap:
            with self.assertRaisesRegex(OSError, "interrupted"):
                claims.publish_local(self.folder, self.manifest, self.view, select=True)
            temporary, target = swap.call_args.args
            self.assertEqual(target, self.selector)
            self.assertFalse(temporary.exists())
        self.assertEqual(self.selector.read_bytes(), self.previous)
        claims.validate(self.home / self.previous_key, self.previous_key)
        promoted = self.home / self.key
        self.assertEqual(claims.validate(promoted, self.key), self.manifest)
        self.assertEqual(claims.publish_local(promoted, self.manifest, self.view, select=True), self.key)
        self.assertEqual(self.selector.read_bytes(), receipt.encode(self.manifest, self.view))

    def test_stale_parent_blocks_attach_and_selection(self):
        self.parent.return_value = "c" * 16
        with patch.object(financial, "attach") as attach:
            with self.assertRaisesRegex(ValueError, "financial"):
                claims.attach(Mock())
            attach.assert_not_called()
        with self.assertRaisesRegex(ValueError, "financial"):
            claims.publish_local(self.folder, self.manifest, self.view, select=True)
        self.assertFalse((self.home / self.key).exists())
        self.assertEqual(self.selector.read_bytes(), self.previous)

    def test_drift_during_build_prevents_promotion(self):
        new = dict(self.config, files={SQL: checksum(b"new")})
        with (patch.object(claims, "inputs", side_effect=[new, self.config]),
              patch.object(claims, "_candidate", return_value=(self.manifest, self.view)),
              patch.object(claims, "publish_local") as publish):
            with self.assertRaisesRegex(ValueError, "Source change"):
                claims.run(select=True)
            publish.assert_not_called()
        self.assertEqual(self.selector.read_bytes(), self.previous)

    def test_incomplete_release_and_corrupt_briefing(self):
        (self.folder / "briefing.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "view"):
            claims.publish_local(self.folder, self.manifest, self.view, select=True)
        (self.folder / "briefing.json").write_bytes(receipt.pack(self.view))
        (self.folder / "claims_mix.parquet").unlink()
        with self.assertRaises((FileNotFoundError, ValueError)):
            claims.validate(self.folder, self.key)
        del self.manifest["tables"]["claims_mix"]
        (self.folder / "manifest.json").write_bytes(receipt.pack(self.manifest))
        with self.assertRaisesRegex(ValueError, "manifest"):
            claims.validate(self.folder, receipt.fingerprint(self.manifest))
        self.assertEqual(self.selector.read_bytes(), self.previous)

    def test_reuse_rechecks_both_products_and_detects_same_size_corruption(self):
        with (patch.object(claims, "inputs", return_value=self.config),
              patch.object(financial, "validate") as validate, patch("builtins.print"),
              patch.object(claims, "_candidate") as build):
            self.assertEqual(claims.run(select=True), self.previous_key)
            validate.assert_called_once_with(financial.HOME / FINANCIAL, FINANCIAL)
            path = self.home / self.previous_key / "claims_finance.parquet"
            path.write_bytes(b"x" * path.stat().st_size)
            with self.assertRaisesRegex(ValueError, "claims_finance"):
                claims.run(select=True)
            build.assert_not_called()
        self.assertEqual(self.selector.read_bytes(), self.previous)


class AttachedClaimsTest(unittest.TestCase):
    """The ignored archives need not be present for portable unit tests."""
    @classmethod
    def setUpClass(cls):
        if not all(p.is_file() for p in (claims.SELECTOR, financial.SELECTOR, medicare.HOME / "selected.json")):
            raise unittest.SkipTest("Requires locally selected claims, financial and Medicare editions")
        cls.bundle = receipt.decode(claims.SELECTOR.read_bytes())
        if not all(p.is_dir() for p in (claims.HOME / cls.bundle["id"],
                                        financial.HOME / cls.bundle["manifest"]["financial"])):
            raise unittest.SkipTest("Requires retained local claims and financial products")
        cls.db = cls.enterClassContext(duckdb.connect(":memory:"))
        cls.key, cls.info = claims.attach(cls.db)

    def test_replay_projection_and_displayed_sql(self):
        self.assertEqual((self.key, self.info), (self.bundle["id"], self.bundle["manifest"]))
        view = claims_view.project(self.db)
        self.assertEqual(receipt.pack(view), receipt.pack(self.bundle["view"]))
        sql = view["sql"]
        self.assertEqual(self.db.execute(sql["volume"]).fetchone(),
                         (53, 146362, 150945, 11506216, 11862325, 356109))
        self.assertEqual(self.db.execute(sql["coverage"]).fetchone(), (6904504, 4952481, 1952023))
        self.assertEqual(self.db.execute(sql["dates"]).fetchone(), (1207, 29))
        self.assertEqual(self.db.execute(sql["model"]).fetchone(), (146607, 11519986))
        self.assertEqual(tuple(map(round, self.db.execute(sql["mix"]).fetchone())), (14831, 15975))
        self.assertEqual(Counter(r["decision"] for r in view["arizona"]), self.info["checks"]["payment"]["coverage"])
        self.assertEqual(Counter(r["pair"] for r in view["groups"]), {"maine": 84, "pennsylvania": 103})

    def test_join_preserves_totals_and_the_single_detail_exception(self):
        checks = self.info["checks"]["bridge"]
        totals = tuple(checks[k] for k in ("providers", "discharges", "medicare", "total_payment", "charges"))
        for table in ("claims_provider", "claims_finance"):
            self.assertEqual(self.db.execute(f"""
                SELECT count(DISTINCT ccn), sum(discharges), sum(medicare), sum(total_payment), sum(charges)
                FROM {table}""").fetchone(), totals)
        view = self.bundle["view"]
        self.assertEqual(len(view["providers"]), checks["providers"])
        providers = [dict(zip(view["fields"], row, strict=True)) for row in view["providers"]]
        review, = [p for p in providers if p["detail_status"] == "review"]
        self.assertEqual((review["ccn"], review["discharges"], review["visible_cases"]), ("110209", 539, 540))
        self.assertEqual({r["ccn"] for r in view["exceptions"]}, {review["ccn"]})
        self.assertEqual(sum(r["discharges"] for r in view["exceptions"]), review["visible_cases"])
