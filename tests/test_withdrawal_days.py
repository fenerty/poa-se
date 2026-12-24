"""Can the same days model reproduce known hospital comparisons?

Read the original hospital files directly. All provider numbers stay in
memory. Rebuild both sides of each signed interval by residual regression
instead of using the SQL normal equations. Exercise the actual release SQL.
"""
from contextlib import closing
import csv
from hashlib import sha256
from io import StringIO
from math import exp, fsum, log
from statistics import fmean
from typing import NamedTuple
import unittest
from zipfile import ZipFile

import duckdb

from pipeline import benchmark


APR, MAY, AUG = "2025-04-30", "2026-05-13", "2026-08-13"
TRIALS = ((MAY, AUG), (APR, AUG), (APR, MAY))
MEASURES = ("EDAC_30_AMI", "EDAC_30_HF", "EDAC_30_PN")
LABELS = {"Fewer Days Than Average per 100 Discharges": -1,
          "Average Days per 100 Discharges": 0,
          "More Days Than Average per 100 Discharges": 1}


class Observation(NamedTuple):
    facility: str
    state: str
    row: int
    log_cases: float
    score: float
    lower: float
    upper: float
    label: int


def records(source):
    """Keep published intervals at the original hospital CSV row number."""
    member = source["members"]["visits"]
    with ZipFile(benchmark.archive(source)) as archive:
        raw = archive.read(member["name"])
    if sha256(raw).hexdigest() != member["sha256"]:
        raise AssertionError("Check the CMS visit file")
    result = {measure: [] for measure in MEASURES}
    rows = csv.DictReader(StringIO(raw.decode(member["encoding"])))
    for i, row in enumerate(rows, start=2):
        measure = row["Measure ID"]
        if measure not in result or row["Score"] in ("", "Not Available"):
            continue
        cases = int(row["Denominator"])
        score, low, high = (float(row[k]) for k in ("Score", "Lower Estimate", "Higher Estimate"))
        if cases < (50 if measure == "EDAC_30_AMI" else 25) or not low < score < high:
            raise AssertionError("Check thresholds and signed EDAC endpoints")
        result[measure].append(Observation(row["Facility ID"], row["State"], i, log(cases),
                                           score, low, high, LABELS[row["Compared to National"]]))
    return result


def fit(rows):
    """Orthogonalize score against log volume, then project each log gap."""
    def dot(a, b):
        return fsum(i * j for i, j in zip(a, b, strict=True))

    mx, my = fmean(r.log_cases for r in rows), fmean(r.score for r in rows)
    x = [r.log_cases - mx for r in rows]
    xx = dot(x, x)
    slope = dot(x, (r.score - my for r in rows)) / xx
    residual = [r.score - my - slope * v for r, v in zip(rows, x, strict=True)]
    rr = dot(residual, residual)

    def project(z):
        mean = fmean(z)
        centered = [v - mean for v in z]
        b, d = dot(centered, x) / xx, dot(centered, residual) / rr

        def distance(r):
            dx = r.log_cases - mx
            return exp(mean + b * dx + d * (r.score - my - slope * dx))
        return distance

    lower = project([log(r.score - r.lower) for r in rows])
    upper = project([log(r.upper - r.score) for r in rows])

    def predict(r, rounded):
        lo, hi = r.score - lower(r), r.score + upper(r)
        if rounded:
            lo, hi = round(lo, 1), round(hi, 1)
        return -1 if hi < 0 else 1 if lo > 0 else 0

    return predict


@unittest.skipUnless(all((benchmark.BRONZE / f"hospitals_{s['revision']}.zip").is_file()
                         for s in benchmark.sources()), "Requires the locked CMS archives")
class TestWithdrawalDays(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {s["revision"]: records(s) for s in benchmark.sources()
                    if s["revision"] in (APR, MAY, AUG)}

    def test_signed_intervals_and_facility_counts(self):
        # Each trial uses its own population. A facility may contribute to
        # multiple conditions. Deduplicate only after comparing the labels.
        targets = {(0, 1): (3143, 2050), (0, 0): (3151, 2053),
                   (1, 1): (1903, 1446), (1, 0): (1911, 1450),
                   (2, 1): (1365, 1158), (2, 0): (1359, 1155)}
        with closing(duckdb.connect()) as db:
            benchmark.quality(db, retain_ids=True)
            db.execute((benchmark.ROOT / "warehouse/withdrawal_replay.sql").read_text(encoding="utf-8"))
            # Link the private ID on all source locators. Compare every public
            # outcome, preserving the reported label even at a rounded zero.
            sql = db.sql("""
                SELECT trial, rounded, measure, source_row, facility, reported, implied, modeled
                FROM withdrawal_rows JOIN facility_archive USING
                     (revision, source_file, source_row, measure)
                WHERE family = 'days'
            """).fetchall()
            totals = db.sql("""
                SELECT trial, rounded, sum(changed), sum(mismatches), sum(outside_count)
                FROM withdrawal_replay WHERE family = 'days' GROUP BY trial, rounded
            """).fetchall()
            # The national download has more classifications than the public
            # hospital CSV. Never inflate the replay to match the larger count.
            self.assertEqual(db.sql("""
                SELECT measure, n.better + n.same + n.worse, labels, n.national_rate
                FROM quality_national n JOIN withdrawal_replay USING (measure)
                WHERE revision = DATE '2026-08-13' AND family = 'days'
                  AND trial = 0 AND rounded = 1 ORDER BY measure
            """).fetchall(), [("EDAC_30_AMI", 1541, 1532, None),
                              ("EDAC_30_HF", 3174, 3108, None),
                              ("EDAC_30_PN", 3758, 3652, None)])
        lookup = {tuple(row[:4]): tuple(row[4:]) for row in sql}
        self.assertEqual(len(lookup), len(sql))
        self.assertEqual(len(totals), 6)
        for trial, rounding, changed, misses, outside in totals:
            self.assertEqual((changed, misses, outside), (targets[trial, rounding][0],
                                                         11 if trial == 2 else 6, 0))
        for (trial, rounded), expected in targets.items():
            train, target = TRIALS[trial]
            ids, moves = set(), []
            for measure in MEASURES:
                predict = fit(self.data[train][measure])
                for r in self.data[target][measure]:
                    modeled = predict(r, rounded)
                    implied = -1 if r.upper < 0 else 1 if r.lower > 0 else 0
                    if implied != r.label:
                        self.assertIn(0, (r.lower, r.upper))
                    self.assertEqual(lookup.pop((trial, rounded, measure, r.row)),
                                     (r.facility, r.label, implied, modeled))
                    ids.add(r.facility)
                    if modeled != r.label:
                        moves.append(r.facility)
            self.assertEqual(len(ids), 3671 if target == MAY else 3677)
            self.assertEqual((len(moves), len(set(moves))), expected)
        self.assertFalse(lookup)

    def test_may_leave_one_state_out(self):
        """Check geography within the binomial era, separately from time transfer."""
        for measure, expected in zip(MEASURES, [(1553, 23, 16), (3151, 23, 27), (3631, 49, 28)]):
            rows = self.data[MAY][measure]
            tested = added = missed = 0
            for state in sorted({r.state for r in rows}):
                predict = fit([r for r in rows if r.state != state])
                for row in rows:
                    if row.state != state:
                        continue
                    tested += 1
                    prediction = predict(row, True)
                    self.assertNotEqual(prediction * row.label, -1)
                    added += row.label == 0 and prediction != 0
                    missed += row.label != 0 and prediction == 0
            self.assertEqual((tested, added, missed), expected)
