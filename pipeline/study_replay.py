"""Build the DRG 470 threshold control from the approved public Parquet file.

Only the build needs DuckDB. The portable and Pages selectors check the exact
script and replay the 16 published comparisons using the Python standard library.
"""
import argparse
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path

if __package__:
    from . import inpatient_receipt, public_warehouse as public
else:  # pipeline/portable.py can also be invoked directly.
    import inpatient_receipt
    import public_warehouse as public

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = "site/study-replay-data.js"
HISTORY = "site/inpatient-release.js"
PREFIX = b"window.POA_STUDY_REPLAY = "
REVIEWED_SHA256 = "515ef486412b42ff8785fd88553cd24de714a83fe87ff145a1f832e20e093f57"
LOW, HIGH = 25, 250
PERIODS = ("FY", "CY")
COHORTS = ("all", "aligned")
COLUMNS = ["bucket", "hospitals", "cases", "sum_avg_medicare",
           "sum_weighted_medicare", "service_income", "revenue"]


def source():
    """Check the same release, manifest, and shard pins as the hosted editor."""
    raw = public.read_file(public.HOME, "manifest.json")
    if sha256(raw).hexdigest() != public.MANIFEST_SHA256:
        raise ValueError("Unreviewed public warehouse manifest")
    manifest = json.loads(raw)
    table, = (t for t in manifest["tables"] if t["name"] == "inpatient_study")
    if (any(manifest[key] != value for key, value in public.RELEASES.items())
            or table["release"] != manifest["release"]):
        raise ValueError("Unexpected study release")
    part, = table["files"]
    data = public.read_file(public.HOME, part["name"])
    if len(data) != part["bytes"] or sha256(data).hexdigest() != part["sha256"]:
        raise ValueError("Changed inpatient_study Parquet")
    return part


def build():
    """Keep sufficient statistics in USD, with no hospital IDs or row locators."""
    import duckdb

    part = source()
    bins = {period: {scope: [] for scope in COHORTS} for period in PERIODS}
    # Keep just the two additive quantities needed to compare state mixes.
    # Provider numbers, row locators, and financial fields stay out of this slice.
    geography = {period: [] for period in PERIODS}
    with duckdb.connect() as db:
        db.read_parquet(str(public.HOME / part["name"])).create_view("study")
        # The slider classifies <= cutoff as lower volume. Only the grouping
        # key is clamped. True discharge counts still weight the payment sums.
        # The aligned subset inherits the warehouse's unique fiscal-date match.
        grouped = db.execute("""
            SELECT period, cohort, least(?, greatest(?, discharges)) AS bucket,
                   count(*), sum(discharges), sum(avg_medicare),
                   sum(discharges * avg_medicare),
                   CASE WHEN cohort = 'aligned' THEN sum(service_income) END,
                   CASE WHEN cohort = 'aligned' THEN sum(revenue) END
            FROM study CROSS JOIN (VALUES ('all'), ('aligned')) AS scope(cohort)
            WHERE cohort = 'all' OR report_id IS NOT NULL
            GROUP BY period, cohort, bucket ORDER BY period, cohort, bucket
        """, [HIGH + 1, LOW]).fetchall()
        states = db.execute("""
            SELECT period, state, least(?, greatest(?, discharges)) AS bucket,
                   sum(discharges), sum(discharges * avg_medicare)
            FROM study WHERE report_id IS NOT NULL
            GROUP BY period, state, bucket ORDER BY period, state, bucket
        """, [HIGH + 1, LOW]).fetchall()
    for period, state, bucket, stays, payments in states:
        geography[period].append([state, bucket, stays, float(payments)])
    for period, scope, bucket, hospitals, cases, payment, weighted, income, revenue in grouped:
        # Sum decimals at source precision before encoding JavaScript numbers.
        bins[period][scope].append([bucket, hospitals, cases, float(payment), float(weighted),
                                    income, revenue])
    payload = dict(**public.RELEASES, source_sha256=part["sha256"], min=LOW, max=HIGH,
                   columns=COLUMNS, bins=bins, geography=geography)
    return inpatient_receipt.script(PREFIX, payload)


def replay(rows, cutoff, weighting):
    """Recover the published comparison, keeping its round-before-multiply rule."""
    result = {}
    for group, low in (("low", True), ("high", False)):
        selected = [row for row in rows if (row[0] <= cutoff) == low]
        _, hospitals, cases, payment, weighted, income, revenue = zip(*selected)
        n, stays = sum(hospitals), sum(cases)
        result[group + "_hospitals"] = n
        result[group + "_cases"] = stays
        result[group + "_mean"] = (math.fsum(payment) / n if weighting == "hospital"
                                    else math.fsum(weighted) / stays)
        total = sum(revenue) if revenue[0] is not None else None
        result[group + "_margin"] = sum(income) / total if total else None
    gap = result["low_mean"] - result["high_mean"]
    # DuckDB rounds a half dollar away from zero. Python round() uses ties to even.
    rounded = int(math.copysign(math.floor(abs(gap) + 0.5), gap))
    result.update(gap=gap, round_first=rounded * result["low_cases"],
                  unrounded=gap * result["low_cases"])
    return result


def verify_public(assets):
    """Check the packaged data against the selected financial and claims lineage."""
    raw = assets.get(OUTPUT, b"")
    if sha256(raw).hexdigest() != REVIEWED_SHA256:
        raise ValueError("Changed study replay projection")
    data = json.loads(raw[len(PREFIX):-2])
    history = inpatient_receipt.decode(assets[HISTORY], public.RELEASES["claims"])
    if (any(data[k] != v for k, v in public.RELEASES.items()) or data["release"] != history["id"]
            or data["financial"] != history["manifest"]["financial"]):
        raise ValueError("Study replay uses different releases")
    expected = set(product(PERIODS, COHORTS, (99, 100), ("hospital", "stay")))
    for row in history["view"]["study"]:
        key = tuple(row[k] for k in ("period", "cohort", "cutoff", "weighting"))
        if key not in expected:
            raise ValueError("Unexpected study scenario")
        expected.remove(key)
        period, scope, cutoff, weighting = key
        for field, value in replay(data["bins"][period][scope], cutoff, weighting).items():
            # Integer counts and rounded dollars are exact. Different orders of
            # floating-point addition can affect the final digits of a mean.
            if value != row[field] and not (isinstance(value, float) and row[field] is not None
                                            and math.isclose(value, row[field], rel_tol=1e-12)):
                raise ValueError(f"Study replay mismatch for {key} in {field}")
    if expected:
        raise ValueError("Missing study scenario")
    # Reconcile every matched bucket to the financial cohort. A dropped
    # state or an overlapping date join would change an exposure or a total.
    for period in PERIODS:
        by_volume = {}
        for _, bucket, stays, payments in data["geography"][period]:
            totals = by_volume.setdefault(bucket, [0, 0])
            totals[0] += stays
            totals[1] += payments
        for bucket, _, cases, _, amount, *_ in data["bins"][period]["aligned"]:
            stays, paid = by_volume.pop(bucket, (None, None))
            if stays != cases or not math.isclose(paid, amount, rel_tol=1e-12):
                raise ValueError("State totals disagree with matched study rows")
        if by_volume:
            raise ValueError("Unexpected volume in state totals")
    return history["id"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Rebuild and compare without writing.")
    args = parser.parse_args()
    raw = build()
    print(f"{OUTPUT} · {len(raw):,} bytes · SHA-256 {sha256(raw).hexdigest()}")
    verify_public({OUTPUT: raw, HISTORY: (ROOT / HISTORY).read_bytes()})
    path = ROOT / OUTPUT
    if args.verify:
        if raw != path.read_bytes():
            raise ValueError("Study replay differs from the published projection")
    else:
        temporary = path.with_suffix(".js.tmp")
        temporary.write_bytes(raw)
        temporary.replace(path)


if __name__ == "__main__":
    main()
