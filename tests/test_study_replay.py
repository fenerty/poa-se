"""Check the small browser replay without requiring original claims archives."""
from hashlib import sha256
import json
import shutil
import subprocess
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
                                    "min", "max", "columns", "bins", "geography"})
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
    @unittest.skipUnless(shutil.which("node"), "Browser calculation needs Node")
    def test_state_mixes_use_the_same_stays(self):
        """Rebuild the chart directly from provider rows, never from the bins."""
        import duckdb

        chart = subprocess.check_output(["node", "-e", """
            global.window=global;
            for(const name of ["inpatient-release","study-replay-data","study-replay"])
              require("node:vm").runInThisContext(require("node:fs").readFileSync("site/"+name+".js","utf8"));
            const result=[];
            for (const period of [1,0]) for(let cutoff=25;cutoff<=250;cutoff++){
              const state={period,cutoff,weighting:1,subset:1};
              result.push([studyReplay.period(state),cutoff,studyReplay.stateMix(state),studyReplay.current(state).gap]);
            }
            process.stdout.write(JSON.stringify(result));
        """], cwd=replay.ROOT)
        with duckdb.connect() as db:
            db.read_parquet(str(public.HOME / replay.source()["name"])).create_view("study")
            expected = db.execute("""
                WITH shares AS (
                    SELECT period, cutoff, state,
                           sum(discharges) FILTER (discharges <= cutoff) AS lo,
                           sum(discharges) FILTER (discharges > cutoff) AS hi,
                           sum(discharges*avg_medicare) FILTER (discharges <= cutoff) AS lp,
                           sum(discharges*avg_medicare) FILTER (discharges > cutoff) AS hp
                    FROM study CROSS JOIN range(25,251) r(cutoff)
                    WHERE report_id IS NOT NULL GROUP BY period, cutoff, state
                )
                SELECT period, cutoff, count(*), sum(lo), sum(hi), countif(lp/lo > hp/hi),
                       sum(lp)/sum(lo)-sum(hp)/sum(hi),
                       sum((lo+hi)*(lp/lo-hp/hi))/sum(lo+hi)
                FROM shares WHERE lo>0 AND hi>0 GROUP BY period, cutoff ORDER BY period, cutoff
            """).fetchall()
        points = json.loads(chart)
        self.assertEqual(len(points), 452)
        for (period, cutoff, mix, _), row in zip(points, expected, strict=True):
            self.assertEqual((period, cutoff, mix["common_states"], mix["low_cases"],
                              mix["high_cases"], mix["positive_states"]), row[:6])
            self.assertAlmostEqual(mix["common_gap"], row[6], delta=1e-7)
            self.assertAlmostEqual(mix["same_mix"], row[7], delta=1e-7)
        # These are sensitivity counts across correlated slider settings.
        self.assertEqual([t for p,t,_,g in points if p=="FY" and g<0],
                         [*range(166,173), *range(206,251)])
        self.assertEqual([t for p,t,m,_ in points if p=="FY" and m["same_mix"]<0], [249,250])
        self.assertFalse(any(g<0 or m["same_mix"]<0 for p,_,m,g in points if p=="CY"))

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
