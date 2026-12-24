"""Could changing the order of an uncertainty calculation explain August?

This offline diagnostic compares aggregate patterns in the hip and knee
measure. It never generates new hospital ratings or fills suppressed rows.
Install requirements-study.txt for the pinned NumPy and DuckDB versions.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from pipeline import benchmark


ROOT = Path(__file__).resolve().parents[1]
# The Silver projection can be checked independently of other warehouse files.
PARQUET_SHA = "b0107b8d7deead97c422aeec627a00ffaee3586022429652a04e094727e826fb"
PARQUET = ROOT / "data/public-warehouse" / f"quality_intervals-{PARQUET_SHA[:16]}.parquet"
APR, MAY, AUG = "2025-04-30", "2026-05-13", "2026-08-13"
EXPECTED = {APR: 1725, MAY: 1655, AUG: 1706}
DRAWS, SEED = 1000, 9427
METHODS = ("own", "ascending", "descending", "random", "text", "inverse_text")


def load(db, archives=False):
    """Use the pinned public file, or rebuild Silver from verified local ZIPs."""
    db.execute("SET threads=1")
    if archives or not PARQUET.exists():
        benchmark.quality(db)
    else:
        if PARQUET.resolve() != PARQUET or sha256(PARQUET.read_bytes()).hexdigest() != PARQUET_SHA:
            raise ValueError("Review the changed quality interval Parquet file")
        db.read_parquet(str(PARQUET)).create_view("quality_intervals")


def _panel(db, date):
    """Keep only disclosed intervals in the original order, with no identifiers."""
    import numpy as np

    records = db.execute("""
        SELECT source_row, cases * score / 100.0, score, ln(high_estimate / low_estimate)
        FROM quality_intervals
        WHERE measure = 'COMP_HIP_KNEE' AND revision = ?
          AND cases >= 25 AND score > 0 AND high_estimate > low_estimate AND low_estimate > 0
        ORDER BY source_row
    """, [date]).fetchall()
    if len(records) != EXPECTED[date] or len({r[0] for r in records}) != len(records):
        raise ValueError("Review disclosed hip and knee interval coverage in " + date)
    _, exposure, score, span = np.asarray(records, dtype=float).T
    return exposure, score, span


def _assign(width, score, draws=DRAWS, seed=SEED):
    """Average the widths received by each position across its appearances.

    Each draw samples source positions with replacement. Sorting the sampled
    positions represents the ordering step in the public R template. Repeated
    positions get one randomly selected appearance, shared across scenarios.
    """
    import numpy as np

    size = len(score)
    rng = np.random.default_rng(seed)
    # Positions are one-based in R. Text order would put 10 before 2.
    by_text = np.argsort(np.arange(1, size + 1).astype(str))
    inverse = np.argsort(by_text)
    totals = np.zeros((size, len(METHODS)))
    hits = np.zeros(size, dtype=np.int64)
    for _ in range(draws):
        order = np.sort(rng.integers(size, size=size))
        present, start, count = np.unique(order, return_index=True, return_counts=True)
        chosen = start + rng.integers(count)

        # The unrounded hospital effect is unavailable. Use the published
        # score to approximate its rank. Stable ties stay in source order.
        sampled = width[order]
        observed = score[order]
        low_first = np.argsort(observed, kind="stable")
        high_first = np.argsort(-observed, kind="stable")
        assigned = np.column_stack((
            sampled, sampled[low_first], sampled[high_first], rng.permutation(sampled),
            sampled[by_text], sampled[inverse],
        ))
        totals[present] += assigned[chosen]
        hits[present] += 1
    if not hits.all():
        raise ValueError("A recipient was never sampled")
    return totals / hits[:, None]


def _summary(span):
    """Check scale and a conspicuous local change separately from correlation."""
    import numpy as np

    return {
        "mean": float(span.mean()),
        "sd": float(span.std()),
        # Fixed blocks of 100 scored records. Ordinals exclude suppressed
        # records, unlike the CSV source_row used for the original sort.
        "median_901_1000": float(np.median(span[900:1000])),
        "median_1001_1100": float(np.median(span[1000:1100])),
    }


def compare(panels, training, target):
    """Estimate only from the earlier release and hold the target inputs fixed."""
    import numpy as np

    exposure, _, span = panels[training]
    # This reproduces the regression in warehouse/interval_replay.sql.
    # Exposure is a proxy. The published score is already risk standardized.
    slope, intercept = np.polyfit(exposure, (3.92 / span) ** 2, 1)
    cases_proxy, score, actual = panels[target]
    # 1.96 / sqrt(precision) is a log radius. We compare full spans, hence
    # twice that value. We never construct or classify alternative endpoints.
    modeled = 3.92 / np.sqrt(intercept + slope * cases_proxy)
    means = _assign(modeled, score)
    correlations = {method: float(np.corrcoef(actual, values)[0, 1])
                    for method, values in zip(METHODS, means.T, strict=True)}
    return {
        "training": training, "target": target, "rows": len(actual),
        "intercept": float(intercept), "slope": float(slope),
        "correlations": correlations, "published": _summary(actual),
        "ascending": _summary(means[:, METHODS.index("ascending")]),
    }


def audit(db):
    """Return aggregate diagnostics for the main test and two historical checks."""
    panels = {date: _panel(db, date) for date in EXPECTED}
    return [compare(panels, train, target)
            for train, target in ((MAY, AUG), (APR, AUG), (APR, MAY))]


def verify(results):
    """Pin the diagnostic's rounded comparisons, including the May placebo."""
    expected = {
        (MAY, AUG): (-.003, .773, .416, .027, .348, .078),
        (APR, AUG): (-.003, .773, .414, .027, .349, .080),
        (APR, MAY): (.948, -.028, -.058, .006, -.023, -.043),
    }
    actual = {(r["training"], r["target"]): tuple(round(r["correlations"][k], 3) for k in METHODS)
              for r in results}
    if len(results) != len(expected) or actual != expected:
        raise ValueError("Review the interval order diagnostics")


def main():
    import duckdb

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", action="store_true", help="Rebuild from retained CMS ZIPs")
    parser.add_argument("--verify", action="store_true", help="Compare against the reviewed results")
    args = parser.parse_args()
    with duckdb.connect() as db:
        load(db, args.archives)
        results = audit(db)
    print(json.dumps(results, indent=2, allow_nan=False))
    if args.verify:
        verify(results)


if __name__ == "__main__":
    main()
