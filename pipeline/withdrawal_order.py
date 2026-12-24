"""Did other withdrawn intervals also track the order of the hospital IDs?

Reuse the hip and knee resampling diagnostic, with different units for
signed excess days. The public outputs are correlations within a measure.
They neither identify individual hospitals nor change their classifications.
"""
import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from zipfile import ZipFile

from pipeline import benchmark
from pipeline.interval_order import APR, AUG, MAY, METHODS, _assign

# Three editions are needed to test August and check the same method on May.
# No prior hybrid rates appear in April, and August has no Hybrid_HWR intervals.
EXCLUDED = {APR: {"Hybrid_HWM", "Hybrid_HWR"}, MAY: set(), AUG: {"Hybrid_HWR"}}
REVIEWED = "148cc23426ce1bce555f02eafdeea1b90aa50448774182a5a7d09980bff9cc1e"


def _panels():
    """Read the pinned CSVs for the state control. Never export local IDs."""
    panels = {}
    missing = {"", "Not Available", "Not Applicable"}
    for record in benchmark.sources():
        date = record["revision"]
        if date not in EXCLUDED:
            continue
        with ZipFile(benchmark.archive(record)) as archive:
            for member in ("hospital", "visits"):
                spec = record["members"][member]
                raw = archive.read(spec["name"])
                if sha256(raw).hexdigest() != spec["sha256"]:
                    raise ValueError("Review order diagnostic member " + spec["name"])
                csv_rows = csv.DictReader(StringIO(raw.decode(spec["encoding"])))
                for line, row in enumerate(csv_rows, 2):
                    measure = row["Measure ID"]
                    if measure not in benchmark.MEASURES:
                        continue
                    low, high = row["Lower Estimate"], row["Higher Estimate"]
                    if low in missing and high in missing:
                        continue
                    # Never silently discard a one-sided interval or impute a score.
                    key = (date, measure)
                    rows = panels.setdefault(key, [])
                    where = f"{date} {member} row {line}"
                    if low in missing or high in missing or not row["State"]:
                        raise ValueError("Incomplete interval or state at " + where)
                    facility = row["Facility ID"]
                    if not facility or (rows and facility <= rows[-1][0]):
                        raise ValueError("Repeated or unordered facility at " + where)
                    rows.append((facility, row["State"], int(row["Denominator"]),
                                 float(row["Score"]), float(low), float(high)))
    expected = {(d, k) for d, skip in EXCLUDED.items() for k in benchmark.MEASURES - skip}
    if panels.keys() != expected:
        raise ValueError("Review available intervals by edition and measure")
    return panels


def _arrays(rows, days):
    """Return exposure, score, full interval width, and state for one panel."""
    import numpy as np

    _, state, cases, score, lower, upper = zip(*rows, strict=True)
    cases, score, lower, upper = (np.asarray(x, dtype=float) for x in (cases, score, lower, upper))
    if np.any(cases < 25) or np.any(upper <= lower):
        raise ValueError("Review small denominators or invalid widths")
    if days:
        # Excess days can straddle zero. Model absolute widths against volume
        # alone, without implying a rate or the same CMS production algorithm.
        return cases, score, upper - lower, state
    if np.any(lower <= 0) or np.any(score <= 0):
        raise ValueError("Review nonpositive endpoints or scores in a rate")
    return cases * score / 100, score, np.log(upper / lower), state


def _center(x, groups):
    """Remove each state's mean separately from each series."""
    import numpy as np

    _, state = np.unique(groups, return_inverse=True)
    means = np.bincount(state, x) / np.bincount(state)
    return x - means[state]


def _detrend(x):
    """Remove a smooth linear and quadratic pattern in disclosed row position."""
    import numpy as np

    t = np.linspace(-1, 1, len(x))
    return x - np.polyval(np.polyfit(t, x, 2), t)


def _correlation(x, y):
    import numpy as np

    value = float(np.corrcoef(x, y)[0, 1])
    if not np.isfinite(value):
        raise ValueError("Undefined order diagnostic")
    return round(value, 3)


def _compare(panels, measure, training, target):
    """Fit precision only on the earlier file. Check rank against alternatives."""
    import numpy as np

    days = measure in benchmark.EDAC
    exposure, _, width, _ = _arrays(panels[training, measure], days)
    slope, intercept = np.polyfit(exposure, (3.92 / width) ** 2, 1)
    x, score, actual, state = _arrays(panels[target, measure], days)
    precision = intercept + slope * x
    if (precision <= 0).any():
        raise ValueError("Nonpositive modeled precision")
    # A 95% span is about 3.92 standard errors. The factor cancels from the
    # fitted widths, so this comparison of patterns is independent of scale.
    assignments = _assign(3.92 / np.sqrt(precision), score)
    row = dict(measure=measure, target=target, n=len(x),
               adjacent=_correlation(actual[:-1], actual[1:]))
    for method, assigned in zip(METHODS, assignments.T, strict=True):
        row[method] = _correlation(actual, assigned)
        if method in ("own", "ascending", "descending"):
            # These are separate stress tests. Both also remove some of the
            # pattern an actual order error would produce.
            row["within_" + method] = _correlation(_center(actual, state), _center(assigned, state))
            row["trend_" + method] = _correlation(_detrend(actual), _detrend(assigned))
    return row


def audit():
    """Return one aggregate per testable measure and target edition."""
    panels = _panels()
    return [_compare(panels, measure, train, target)
            for measure in sorted(benchmark.MEASURES)
            for train, target in ((APR, MAY), (MAY, AUG))
            if (train, measure) in panels and (target, measure) in panels]


def verify(results):
    """Pin all assignment and control correlations, counts, and edition keys."""
    raw = json.dumps(results, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    if sha256(raw).hexdigest() != REVIEWED:
        raise ValueError("Review changed withdrawal order diagnostics")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rows = audit()
    if args.verify:
        verify(rows)
    print(json.dumps(rows, indent=2, allow_nan=False))
