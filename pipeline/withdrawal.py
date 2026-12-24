"""What if the earlier intervals still fit the withdrawn hospital measures?

Reconcile the archived labels, run the exact site SQL, and count reporting
IDs locally. Never publish a facility key or an inferred individual rating.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "warehouse/withdrawal_replay.sql"
INPUTS = ("config/benchmark.lock.json", MODEL, "pipeline/withdrawal_order.py", "pipeline/interval_order.py")
OUTPUT = "site/withdrawal-data.js"
PREFIX = b"window.POA_WITHDRAWAL = "
REVIEWED_SHA = "600ff532522365aa18e694ebb6dd2244bebe02776f613180471030af55a926ad"


def edition(assets):
    return sha256(b"".join(assets[k] for k in INPUTS)).hexdigest()[:16]


def rows(db, sql):
    result = db.execute(sql)
    keys = [col[0] for col in result.description]
    return [dict(zip(keys, record, strict=True)) for record in result.fetchall()]


def project(db, assets, audit):
    """Reconcile every published measure before estimating changes."""
    from pipeline import withdrawal_order
    withdrawal_order.verify(audit)
    # The September file still has a row for an unavailable score. Require
    # every August row to pair once, including the unscored hybrid measure.
    coverage = rows(db, """
        SELECT a.measure, count(*) AS pairs, count(a.score) AS scored,
               count(a.low_estimate) AS intervals, count(b.comparison) AS labels_left,
               count(b.low_estimate) AS intervals_left,
               count_if(a.cases IS DISTINCT FROM b.cases OR a.score IS DISTINCT FROM b.score) AS changed
        FROM quality_intervals a JOIN quality_intervals b
          ON a.source_file = b.source_file AND a.source_row = b.august_row
          AND a.measure = b.measure AND a.period_start = b.period_start AND a.period_end = b.period_end
        WHERE a.revision = '2026-08-13' AND b.revision = '2026-09-30'
          AND NOT starts_with(a.measure, 'OP_')
        GROUP BY a.measure ORDER BY a.measure""")
    if len(coverage) != 18 or any(
            c["pairs"] != 4790 or c["changed"] or c["labels_left"] or c["intervals_left"]
            or c["scored"] != c["intervals"] or (c["scored"] == 0) != (c["measure"] == "Hybrid_HWR")
            for c in coverage):
        raise ValueError("Review withdrawal coverage and matched reporting periods")

    db.execute(assets[MODEL].decode())
    measures = rows(db, "SELECT * FROM withdrawal_replay ORDER BY trial, rounded DESC, measure")
    counts = {(r["target"], r["measure"]): r["n"] for r in audit}
    for r in measures:
        target = "2026-05-13" if r["trial"] == 2 else "2026-08-13"
        if (r["labels"] != counts[target, r["measure"]]
                or r["changed"] != r["better"] + r["worse"] + r["lost"] + r["reversed"]):
            raise ValueError("Inconsistent resampling and label populations")

    # A reporting ID can contribute to several measures. Join each model
    # row to its own archive locator, never a later edition or a name.
    totals = rows(db, """
        WITH matched AS (
          SELECT r.*, f.facility FROM withdrawal_rows r JOIN facility_archive f
            USING (revision, source_file, source_row, measure)
        )
        SELECT trial, rounded, coalesce(kind, 'all') AS scope, count(*) AS labels,
               count(DISTINCT measure) AS measures, count(DISTINCT facility) AS facilities,
               count_if(reported <> modeled) AS changed,
               count(DISTINCT facility) FILTER (reported <> modeled) AS affected,
               count_if(reported IS NULL OR modeled IS NULL OR facility IS NULL) AS missing
        FROM (SELECT *, IF(family = 'days', 'days', 'rates') AS kind FROM matched)
        GROUP BY GROUPING SETS ((trial, rounded), (trial, rounded, kind))
        ORDER BY trial, rounded DESC, scope""")
    if len(totals) != 18 or len(measures) != 98:
        raise ValueError("Incomplete scenarios")
    for r in totals:
        subset = [m for m in measures if (m["trial"], m["rounded"]) == (r["trial"], r["rounded"])
                  and (r["scope"] == "all" or (m["family"] == "days") == (r["scope"] == "days"))]
        expected = (43489, 39228, 38243)[r["trial"]]
        if (r["missing"] or len(subset) != r["measures"]
                or (r["scope"] == "all" and r["labels"] != expected)
                or any(sum(m[k] for m in subset) != r[k] for k in ("labels", "changed"))):
            raise ValueError("Archive linkage changed the label totals")
    data = dict(id=edition(assets), measures=measures, totals=totals, order=audit)
    return PREFIX + json.dumps(data, separators=(",", ":"), allow_nan=False).encode() + b";\n"


def verify_public(assets):
    chart = assets[OUTPUT]
    if sha256(chart).hexdigest() != REVIEWED_SHA or json.loads(chart[len(PREFIX):-2])["id"] != edition(assets):
        raise ValueError("Review cross-measure projection or inputs")


def main():
    import duckdb
    from pipeline import benchmark, withdrawal_order
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    assets = {p: (ROOT / p).read_bytes() for p in INPUTS}
    with duckdb.connect() as db:
        db.execute("SET threads=1")
        benchmark.quality(db, retain_ids=True)
        chart = project(db, assets, withdrawal_order.audit())
    print(edition(assets), sha256(chart).hexdigest())
    verify_public({**assets, OUTPUT: chart})
    if args.verify:
        if (ROOT / OUTPUT).read_bytes() != chart:
            raise ValueError("Stale cross-measure replay")
    else:
        (ROOT / OUTPUT).write_bytes(chart)


if __name__ == "__main__":
    main()
