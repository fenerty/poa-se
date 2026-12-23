"""Check the small browser replay without requiring original claims archives."""
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

from pipeline import financial_receipt, inpatient_receipt, public_warehouse as public, study_replay as replay


def packaged():
    return {path: (replay.ROOT / path).read_bytes() for path in (replay.OUTPUT, replay.HISTORY)}


def projection(raw):
    return json.loads(raw[len(replay.PREFIX):-2])


class PortableReplay(unittest.TestCase):
    def test_packaged_selector_and_public_fields(self):
        assets = packaged()
        # Portable verification must not open a warehouse, even on a machine
        # that happens to have the selected export available.
        with patch.object(public, "HOME", None), patch.dict("sys.modules", {"duckdb": None}):
            self.assertEqual(replay.verify_public(assets), public.RELEASES["release"])
        data = projection(assets[replay.OUTPUT])
        self.assertEqual(set(data), {"release", "financial", "claims", "source_sha256",
                                    "min", "max", "columns", "bins"})
        self.assertEqual((data["min"], data["max"]), (25, 250))
        self.assertEqual(data["columns"], ["bucket", "hospitals", "cases", "sum_avg_medicare",
                                           "sum_weighted_medicare", "service_income", "revenue"])
        self.assertEqual(set(data["bins"]), {"FY", "CY"})
        for scopes in data["bins"].values():
            self.assertEqual(set(scopes), {"all", "aligned"})
            for scope, rows in scopes.items():
                buckets = [r[0] for r in rows]
                self.assertEqual(buckets, sorted(set(buckets)))
                self.assertEqual((min(buckets), max(buckets)), (25, 251))
                for row in rows:
                    self.assertEqual(len(row), 7)
                    self.assertTrue(all(type(n) in (int, float) and n > 0 for n in row[:5]))
                    if scope == "aligned":
                        self.assertTrue(all(type(n) is int for n in row[5:]))
                    else:
                        self.assertEqual(row[5:], [None, None])

    def test_reject_changed_bytes_or_wrong_parent(self):
        assets = packaged()
        with self.assertRaisesRegex(ValueError, "Changed study replay"):
            replay.verify_public({**assets, replay.OUTPUT: assets[replay.OUTPUT] + b" "})
        history = inpatient_receipt.decode(assets[replay.HISTORY])
        history["manifest"]["financial"] = "0" * 16
        history["id"] = financial_receipt.fingerprint(history["manifest"])
        assets[replay.HISTORY] = inpatient_receipt.script(inpatient_receipt.PREFIX, history)
        with self.assertRaisesRegex(ValueError, "different releases"):
            replay.verify_public(assets)

    def test_reviewed_hash_alone_cannot_replace_reconciliation(self):
        assets = packaged()
        data = projection(assets[replay.OUTPUT])
        data["bins"]["CY"]["aligned"][0][5] += 1_000_000
        assets[replay.OUTPUT] = inpatient_receipt.script(replay.PREFIX, data)
        digest = sha256(assets[replay.OUTPUT]).hexdigest()
        with patch.object(replay, "REVIEWED_SHA256", digest), self.assertRaisesRegex(ValueError, "low_margin"):
            replay.verify_public(assets)


@unittest.skipUnless((public.HOME / "manifest.json").is_file(), "Requires the selected public Parquet export")
class PublicReplay(unittest.TestCase):
    def test_reject_changed_inputs(self):
        manifest = (public.HOME / "manifest.json").read_bytes()
        with patch.object(public, "read_file", return_value=manifest + b" "):
            with self.assertRaisesRegex(ValueError, "manifest"):
                replay.build()
        with patch.object(public, "read_file", side_effect=[manifest, b"incomplete"]):
            with self.assertRaisesRegex(ValueError, "Parquet"):
                replay.build()

    def test_all_cutoffs_against_original_discharge_counts(self):
        """Split the actual rows independently at every stop, including both tails."""
        import duckdb

        raw = replay.build()
        self.assertEqual(raw, packaged()[replay.OUTPUT])
        data = projection(raw)
        part = replay.source()
        self.assertEqual(data["source_sha256"], part["sha256"])
        with duckdb.connect() as db:
            db.read_parquet(str(public.HOME / part["name"])).create_view("study")
            for scope in ("all", "aligned"):
                # No bucketing in this check. Compare each side of the actual
                # split before calculating a payment difference or rounding.
                groups = db.execute("""
                    SELECT period, cutoff, discharges <= cutoff, count(*), sum(discharges),
                           avg(avg_medicare), sum(avg_medicare * discharges) / sum(discharges),
                           sum(service_income) / nullif(sum(revenue), 0)
                    FROM study CROSS JOIN range(25, 251) thresholds(cutoff)
                    WHERE ? OR report_id IS NOT NULL
                    GROUP BY period, cutoff, discharges <= cutoff
                """, [scope == "all"]).fetchall()
                self.assertEqual(len(groups), 226 * 2 * 2)
                for period, cutoff, low, hospitals, cases, simple, weighted, margin in groups:
                    side = "low" if low else "high"
                    rows = data["bins"][period][scope]
                    for method, mean in (("hospital", simple), ("stay", weighted)):
                        result = replay.replay(rows, cutoff, method)
                        self.assertEqual(result[side + "_hospitals"], hospitals)
                        self.assertEqual(result[side + "_cases"], cases)
                        self.assertAlmostEqual(result[side + "_mean"], mean, delta=1e-8)
                        self.assertEqual(result[side + "_margin"], margin if scope == "aligned" else None)
