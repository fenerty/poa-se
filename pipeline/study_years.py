"""Does the MS-DRG 470 payment gap persist at 100 stays in each CMS edition?

Rebuild the chart from the approved service files. A provider must disclose
DRG 470 in the selected year. No cost-report match is required. Fiscal and
calendar editions overlap, so never sum across editions.
"""
import argparse
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path

if __package__:
    from . import inpatient_receipt, public_warehouse as public
else:  # Support direct invocation by pipeline/portable.py.
    import inpatient_receipt
    import public_warehouse as public

ROOT = Path(__file__).resolve().parents[1]
HISTORY = "site/inpatient-release.js"
OUTPUT = "site/study-years-data.js"
PREFIX = b"window.POA_STUDY_YEARS = "
REVIEWED_SHA256 = "46b2457696053b697b25be821a7a210560772318676834ac070a31974a03727c"
CUTOFF = 100
SOURCES = {"FY": "claims_legacy_service", "CY": "inpatient_service"}


def sources():
    """Validate every required year against the pinned public manifest."""
    raw = public.read_file(public.HOME, "manifest.json")
    if sha256(raw).hexdigest() != public.MANIFEST_SHA256:
        raise ValueError("Unreviewed public warehouse manifest")
    manifest = json.loads(raw)
    if any(manifest[k] != v for k, v in public.RELEASES.items()):
        raise ValueError("Unexpected study release")
    for period, name in SOURCES.items():
        column, years = public.PARTITIONS[name]
        table, = (t for t in manifest["tables"] if t["name"] == name)
        if (table["release"] != manifest["release"] or table["partition"] != column
                or [f["value"] for f in table["files"]] != years):
            raise ValueError("Unexpected study editions in " + name)
        for part in table["files"]:
            data = public.read_file(public.HOME, part["name"])
            if len(data) != part["bytes"] or sha256(data).hexdigest() != part["sha256"]:
                raise ValueError("Changed study Parquet " + part["name"])
            yield period, part["value"], column, public.HOME / part["name"]


def cents(dollars):
    """Match the editor's round-to-cents rule after subtracting full means."""
    return float(dollars.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def compare(period, year, hospitals):
    """Split hospital rows once, then compare payments using two exposure units."""
    # Each tuple contains the state, stay count, and mean Medicare payment.
    groups = [[row for row in hospitals if (row[1] <= CUTOFF) == low] for low in (True, False)]
    low, high = groups
    result = dict(period=period, year=year, hospitals=len(hospitals),
                  stays=sum(n for _, n, _ in hospitals), states=len({s for s, _, _ in hospitals}),
                  low_hospitals=len(low), high_hospitals=len(high),
                  low_cases=sum(n for _, n, _ in low), high_cases=sum(n for _, n, _ in high),
                  missing=sum(avg is None for _, _, avg in hospitals))

    # A missing payment removes that provider from both sides of the mean
    # calculation. The displayed volume above still includes its stays.
    # A reported payment of zero is a valid observation.
    priced = [[row for row in group if row[2] is not None] for group in groups]
    if result["missing"]:
        for side, group in zip(("low", "high"), priced):
            result[side + "_priced_hospitals"] = len(group)
            result[side + "_priced_cases"] = sum(n for _, n, _ in group)

    shared = {s for s, _, _ in priced[0]} & {s for s, _, _ in priced[1]}
    if not shared:
        raise ValueError(f"No shared states in {period}{year}")
    common = [[row for row in group if row[0] in shared] for group in priced]
    result.update(common_states=len(shared), common_hospitals=sum(map(len, common)),
                  common_stays=sum(n for group in common for _, n, _ in group))
    by_state = defaultdict(lambda: [[], []])
    for side, group in enumerate(common):
        for row in group:
            by_state[row[0]][side].append(row)

    for method in ("hospital", "stay"):
        def exposure(group):
            return len(group) if method == "hospital" else sum(n for _, n, _ in group)

        def mean(group):
            total = sum(avg if method == "hospital" else avg * n for _, n, avg in group)
            return total / exposure(group)

        a, b = map(mean, priced)
        result["low_" + method + "_mean"] = cents(a)
        result["high_" + method + "_mean"] = cents(b)
        result[method + "_gap"] = cents(a - b)
        result[method + "_common"] = cents(mean(common[0]) - mean(common[1]))

        # Assign both groups the same state shares. A state's weight is its
        # combined exposure on both sides, among states with both groups.
        total, weight, positive = Decimal(0), 0, 0
        for state in sorted(by_state):
            left, right = by_state[state]
            gap = mean(left) - mean(right)
            size = exposure(left) + exposure(right)
            total += gap * size
            weight += size
            positive += gap > 0
        if weight != result["common_hospitals" if method == "hospital" else "common_stays"]:
            raise ValueError("State totals disagree with shared population")
        result[method + "_mix"] = cents(total / weight)
        if method == "stay":
            result["positive_states"] = positive
    return result


def build():
    """Read provider means as decimals at the precision of their source files."""
    import duckdb

    rows = []
    with duckdb.connect() as db:
        for period, year, column, path in sources():
            # The column comes from the fixed publication schema. Read one
            # partition at a time so a calendar row cannot enter a fiscal mean.
            records = db.execute(f"""
                SELECT {column}, ccn, state, discharges, avg_medicare
                FROM read_parquet(?) WHERE drg = '470' ORDER BY ccn
            """, [str(path)]).fetchall()
            if (not records or len(records) != len({row[1] for row in records})
                    or any(y != year or not ccn or not state or n <= 10
                           for y, ccn, state, n, _ in records)):
                raise ValueError(f"Check the provider rows in {period}{year}")
            rows.append(compare(period, year, [r[2:] for r in records]))
    return inpatient_receipt.script(PREFIX, dict(**public.RELEASES, cutoff=CUTOFF, rows=rows))


def verify_public(assets):
    """Verify the offline chart and its FY and CY anchors without loading DuckDB."""
    raw = assets.get(OUTPUT, b"")
    if sha256(raw).hexdigest() != REVIEWED_SHA256:
        raise ValueError("Changed study years projection")
    data = json.loads(raw[len(PREFIX):-2])
    history = inpatient_receipt.decode(assets[HISTORY], public.RELEASES["claims"])
    if (any(data[k] != v for k, v in public.RELEASES.items()) or data["release"] != history["id"]
            or data["financial"] != history["manifest"]["financial"]):
        raise ValueError("Study years use different releases")
    expected = [(p, y) for p, name in SOURCES.items() for y in public.PARTITIONS[name][1]]
    if data["cutoff"] != CUTOFF or [(r["period"], r["year"]) for r in data["rows"]] != expected:
        raise ValueError("Check study editions and cutoff")
    rows = {(r["period"], r["year"]): r for r in data["rows"]}
    for r in rows.values():
        if (r["hospitals"] != r["low_hospitals"] + r["high_hospitals"]
                or r["stays"] != r["low_cases"] + r["high_cases"]
                or not 0 < r["common_hospitals"] <= r["hospitals"] - r["missing"]
                or not 0 < r["common_stays"] <= r["stays"]
                or not 0 <= r["positive_states"] <= r["common_states"] <= r["states"]):
            raise ValueError("Study years do not reconcile")
    # Check the four unadjusted 2014 estimates against the separate Gold model.
    anchors = {(p, m) for p in SOURCES for m in ("hospital", "stay")}
    for ref in history["view"]["study"]:
        if ref["cohort"] != "all" or ref["cutoff"] != CUTOFF:
            continue
        period, method = ref["period"], ref["weighting"]
        anchors.remove((period, method))
        row = rows[period, 2014]
        if (any(row[k] != ref[k] for k in ("low_hospitals", "high_hospitals", "low_cases", "high_cases"))
                or row[method + "_gap"] != round(ref["gap"], 2)
                or any(row[s + "_" + method + "_mean"] != round(ref[s + "_mean"], 2)
                       for s in ("low", "high"))):
            raise ValueError(f"Study years disagree with {period}2014 {method} anchor")
    if anchors:
        raise ValueError("Missing study years anchor")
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
            raise ValueError("Study years differ from the published projection")
    else:
        temporary = path.with_suffix(".js.tmp")
        temporary.write_bytes(raw)
        temporary.replace(path)


if __name__ == "__main__":
    main()
