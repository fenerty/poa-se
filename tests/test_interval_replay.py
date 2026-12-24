"""Would the earlier relationship between case volume and interval width still hold?

Read the original CMS ZIPs with Python, independently of the warehouse SQL.
These are sensitivity checks against public labels. The August labels were
withdrawn, so agreement with them cannot measure clinical accuracy.
"""
import csv
from decimal import Decimal, ROUND_HALF_EVEN
from hashlib import sha256
from io import StringIO
import json
from math import exp, log, sqrt
from statistics import correlation, linear_regression
from typing import NamedTuple
import unittest
from zipfile import ZipFile

from pipeline import benchmark


APR, MAY, AUG = "2025-04-30", "2026-05-13", "2026-08-13"
TRIALS = ((MAY, AUG), (APR, AUG), (APR, MAY))
NATIONAL = {APR: 3.5, MAY: 3.6, AUG: 4.1}
LABELS = ("Better Than the National Rate", "No Different Than the National Rate",
          "Worse Than the National Rate")
# Rows are CMS labels, columns are simulated labels. Both use LABELS order.
# The first two trials change the training archive. The third checks how
# often the same method reproduces the earlier, published May classifications.
MATRICES = {
    (0, 0): ((6, 0, 0), (30, 1660, 2), (0, 0, 8)),
    (0, 1): ((6, 0, 0), (29, 1661, 2), (0, 0, 8)),
    (1, 0): ((6, 0, 0), (33, 1656, 3), (0, 0, 8)),
    (1, 1): ((6, 0, 0), (29, 1661, 2), (0, 0, 8)),
    (2, 0): ((27, 1, 0), (6, 1609, 0), (0, 1, 11)),
    (2, 1): ((26, 2, 0), (5, 1610, 0), (0, 1, 11)),
}


def projection():
    """Parse the reviewed public aggregate without running its JavaScript."""
    script = (benchmark.ROOT / "site/interval-data.js").read_text(encoding="utf-8").strip()
    return json.loads(script.removeprefix("window.POA_INTERVALS = ").removesuffix(";"))


def totals(matrix):
    better, same, worse = matrix
    lost = better[1] + worse[1]
    reversals = better[2] + worse[0]
    return dict(
        hospitals=sum(map(sum, matrix)), different=sum((same[0], same[2], lost, reversals)),
        prior_better=sum(better), prior_worse=sum(worse),
        new_better=sum(row[0] for row in matrix), new_worse=sum(row[2] for row in matrix),
        gained_better=same[0], gained_worse=same[2], lost=lost,
        retained=better[0] + worse[2], reversals=reversals,
    )


def classify(low, high, national):
    """Touching a displayed benchmark stays in the middle category."""
    return 0 if high < national else 2 if low > national else 1


class Hospital(NamedTuple):
    predictor: float
    precision: float
    score: float
    label: int
    cases: int
    log_span: float


def published(source):
    """Use the locked ZIP and member digests, then parse the two CSVs independently."""
    revision = source["revision"]

    def records(kind):
        member = source["members"][kind]
        data = archive.read(member["name"])
        if sha256(data).hexdigest() != member["sha256"]:
            raise AssertionError(f"Changed CMS member in {revision}")
        reader = csv.DictReader(StringIO(data.decode(member["encoding"])))
        return [r for r in reader if r["Measure ID"] == "COMP_HIP_KNEE"]

    with ZipFile(benchmark.archive(source)) as archive:
        national, = records("national")
        hospitals = records("hospital")
    rate = float(national["National Rate"])
    if rate != NATIONAL[revision]:
        raise AssertionError(f"Unexpected benchmark for {revision}")
    result = {}
    for row in hospitals:
        if row["Score"] in ("", "Not Available"):
            continue
        if any(row[field] != national[field] for field in ("Start Date", "End Date")):
            raise AssertionError(f"Mismatched observation periods in {revision}")
        facility = row["Facility ID"]
        cases = int(row["Denominator"])
        score, low, high = (float(row[k]) for k in ("Score", "Lower Estimate", "Higher Estimate"))
        label = LABELS.index(row["Compared to National"])
        if facility in result or cases < 25 or not 0 < low < score < high:
            raise AssertionError(f"Check the published hospital observations in {revision}")
        if label != classify(low, high, rate):
            raise AssertionError(f"Check the published labels in {revision}")
        # The score is risk-standardized. Its product with volume is a
        # predictor, not a count of actual complications.
        span = log(high / low)
        result[facility] = Hospital(cases * score / 100, (3.92 / span) ** 2, score, label, cases, span)
    return result


def fit(rows):
    """Unweighted OLS, one observation per published hospital."""
    x = [row.predictor for row in rows.values()]
    y = [row.precision for row in rows.values()]
    slope, intercept = linear_regression(x, y)
    return intercept, slope, correlation(x, y) ** 2


def adjacent(rows):
    """Preserve the CSV order among eligible hospitals, excluding the first lag."""
    spans = [row.log_span for row in rows.values()]
    return round(correlation(spans[:-1], spans[1:]), 3)


def predictions(rows, national, intercept, slope, rounded):
    """Keep facility identifiers only in memory for comparing the two fits."""
    labels = {}
    for facility, row in rows.items():
        radius = 1.96 / sqrt(intercept + slope * row.predictor)
        low, high = row.score * exp(-radius), row.score * exp(radius)
        if rounded:
            # One decimal percentage point corresponds to three decimal
            # places in fractional units. Round before the strict comparisons.
            low, high = (float(Decimal(str(v)).quantize(Decimal("0.1"), rounding=ROUND_HALF_EVEN))
                         for v in (low, high))
        labels[facility] = classify(low, high, national)
    return labels


def replay(rows, national, intercept, slope, rounded):
    counts = [[0] * 3 for _ in LABELS]
    for facility, predicted in predictions(rows, national, intercept, slope, rounded).items():
        published_label = rows[facility].label
        counts[published_label][predicted] += 1
    return tuple(map(tuple, counts))


class PortableReplay(unittest.TestCase):
    def test_projected_transitions_cover_each_trial_and_rounding_choice_once(self):
        chart = projection()
        self.assertEqual(set(chart), {"id", "rows"})
        lock = (benchmark.ROOT / "config/benchmark.lock.json").read_bytes()
        model = (benchmark.ROOT / "warehouse/interval_replay.sql").read_bytes()
        self.assertEqual(chart["id"], sha256(lock + model).hexdigest()[:16])
        rows = chart["rows"]
        self.assertCountEqual([(r["trial"], r["rounded"]) for r in rows], MATRICES.keys())
        for row in rows:
            key = row["trial"], row["rounded"]
            with self.subTest(choice=key):
                expected = totals(MATRICES[key])
                self.assertEqual({k: row[k] for k in expected}, expected)
        self.assertEqual(classify(2.0, 4.1, 4.1), 1)
        self.assertEqual(classify(4.1, 6.0, 4.1), 1)


@unittest.skipUnless(all((benchmark.BRONZE / f"hospitals_{date}.zip").is_file() for date in NATIONAL),
                     "Requires the three retained CMS hospital archives")
class OriginalReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {s["revision"]: published(s) for s in benchmark.sources() if s["revision"] in NATIONAL}

    def test_six_scenarios_against_original_cms_files(self):
        chart = {(r["trial"], r["rounded"]): r for r in projection()["rows"]}
        for (trial, rounded), expected in MATRICES.items():
            with self.subTest(trial=trial, rounded=rounded):
                train, target = TRIALS[trial]
                intercept, slope, train_r2 = fit(self.data[train])
                # This R² measures the association within the target archive.
                # It is not a predictive score for transferring the earlier fit.
                _, _, target_r2 = fit(self.data[target])
                matrix = replay(self.data[target], NATIONAL[target], intercept, slope, rounded)
                self.assertEqual(matrix, expected)
                large = {key: row for key, row in self.data[target].items() if row.cases >= 200}
                large_matrix = replay(large, NATIONAL[target], intercept, slope, rounded)
                self.assertEqual(chart[trial, rounded], {
                    "trial": trial, "rounded": rounded, **totals(matrix),
                    "national": NATIONAL[target], "rule_misses": 0,
                    "large_changes": totals(large_matrix)["different"], "large_hospitals": len(large),
                    "train_n": len(self.data[train]), "train_r2": round(train_r2, 5),
                    "target_r2": round(target_r2, 5),
                    "intercept": round(intercept, 6), "slope": round(slope, 6),
                    "train_adjacent": adjacent(self.data[train]),
                    "target_adjacent": adjacent(self.data[target]),
                })

    def test_temporal_check_has_both_missed_and_extra_flags(self):
        # April and May share hospitals and months. This tests transfer across
        # editions, not performance on a fully independent patient population.
        self.assertEqual(len(self.data[APR].keys() & self.data[MAY].keys()), 1570)
        intercept, slope, _ = fit(self.data[APR])
        for rounded, expected in [(0, (38, 6, 2)), (1, (37, 5, 3))]:
            result = totals(replay(self.data[MAY], 3.6, intercept, slope, rounded))
            self.assertEqual((result["retained"], result["gained_better"] + result["gained_worse"],
                              result["lost"]), expected)

    def test_rounded_estimates_agree_hospital_by_hospital_in_august(self):
        # Equal totals alone could conceal different groups of hospitals.
        first, second = (predictions(self.data[AUG], 4.1, *fit(self.data[train])[:2], rounded=True)
                         for train in (APR, MAY))
        self.assertEqual(sum(first[key] != second[key] for key in first), 0)
