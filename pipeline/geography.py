"""Which state spends the most per Original Medicare beneficiary?

Keep both CMS payment series and their common, all-age population.
State describes where beneficiaries live. A hospital's own address
cannot turn this file into a hospital-level price adjustment.
"""
import argparse
import csv
from decimal import Decimal
from hashlib import sha256
from io import BytesIO, TextIOWrapper
import json
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "data/geography"
LOCK = ROOT / "config/medicare-geography.lock.json"
LOCK_SHA256 = "b258f0ff15801cd5d3d22053279f5033bc4b6127f70e551b89a9595658cddaaa"
YEARS = range(2014, 2025)
# Each CMS service has its own unit of use. Per-capita spending always
# uses the full eligible population, including people with no such use.
RATES = {
    "IP": "IP_CVRD_STAYS_PER_1000_BENES",
    "OP": "OP_VISITS_PER_1000_BENES",
    "ASC": "ASC_EVNTS_PER_1000_BENES",
}
WITHHELD = {"Territory", "ZZ"}


def source():
    """Pin one cross-year edition and its documentation before accessing CMS."""
    raw = LOCK.read_bytes()
    if sha256(raw).hexdigest() != LOCK_SHA256:
        raise ValueError("Changed Medicare geography lock. Review the new edition separately.")
    edition = json.loads(raw)
    if edition["years"] != list(YEARS) or not edition["url"].startswith("https://data.cms.gov/"):
        raise ValueError("Unexpected CMS geography source")
    return edition


def _read(edition, fetch):
    """Retrieve missing files on request. Reject a change before saving or parsing."""
    path = HOME / (edition["sha256"] + ".csv")
    if path.resolve() != path:
        raise ValueError("Unexpected geography source path")
    missing = not path.exists()
    if fetch and missing:
        with urlopen(edition["url"], timeout=180) as response:
            raw = response.read(edition["bytes"] + 1)
    else:
        raw = path.read_bytes()
    if len(raw) != edition["bytes"] or sha256(raw).hexdigest() != edition["sha256"]:
        raise ValueError("Changed Medicare geography CSV")
    if missing:
        HOME.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as output:
            output.write(raw)
    return raw


def _payment(row, prefix, beneficiaries, ordinal):
    """Reconcile a CMS whole-dollar total and amount per beneficiary to rounding."""
    total = int(row[prefix + "_AMT"])
    pc = Decimal(row[prefix + "_PC"])
    # Each total is rounded to dollars and each per-capita amount to cents.
    # Preserve the published figure even if redivision would round differently.
    tolerance = Decimal("0.50") + beneficiaries * Decimal("0.005")
    if total < 0 or pc < 0 or abs(total - pc * beneficiaries) > tolerance:
        raise ValueError(f"Check {prefix} and beneficiary count at CSV row {ordinal}")
    return total, pc


def _record(row, ordinal):
    """Read one national or state record. Keep CMS suppression visible as NULL."""
    place = row["BENE_GEO_DESC"]
    key = (int(row["YEAR"]), row["BENE_GEO_LVL"], place, row["BENE_GEO_CD"] or None)
    if place in WITHHELD:
        measures = ["BENES_OM_CNT", *RATES.values()]
        for service in ("TOT", *RATES):
            for basis in ("MDCR", "MDCR_STDZD"):
                measures.extend([f"{service}_{basis}_PYMT_AMT", f"{service}_{basis}_PYMT_PC"])
        if any(row[name] != "*" for name in measures):
            raise ValueError(f"Review geography suppression at CSV row {ordinal}")
        return (*key, *([None] * 14), ordinal)

    beneficiaries = int(row["BENES_OM_CNT"])
    if beneficiaries <= 0:
        raise ValueError(f"Missing Original Medicare population at CSV row {ordinal}")
    actual, actual_pc = _payment(row, "TOT_MDCR_PYMT", beneficiaries, ordinal)
    standard, standard_pc = _payment(row, "TOT_MDCR_STDZD_PYMT", beneficiaries, ordinal)
    metrics = []
    for service, rate in RATES.items():
        _, price = _payment(row, f"{service}_MDCR_PYMT", beneficiaries, ordinal)
        _, adjusted = _payment(row, f"{service}_MDCR_STDZD_PYMT", beneficiaries, ordinal)
        metrics.extend((price, adjusted, Decimal(row[rate])))
    return (*key, beneficiaries, actual, standard, actual_pc, standard_pc, *metrics, ordinal)


def rows(fetch=False):
    """Retain source locators, reject duplicate keys, and check every year's scope."""
    edition = source()
    data = []
    by_year = {year: {} for year in YEARS}
    with TextIOWrapper(BytesIO(_read(edition, fetch)), encoding="utf-8-sig", newline="") as stream:
        records = csv.DictReader(stream, strict=True)
        count = 0
        for count, row in enumerate(records, 1):
            # Age strata overlap "All". Counties roll up to states. Neither
            # can be added to the aggregate rows without counting people twice.
            if row["BENE_AGE_LVL"] != "All" or row["BENE_GEO_LVL"] not in {"National", "State"}:
                continue
            record = _record(row, count + 1)  # The CSV header is record 1.
            year, level, place, fips = record[:4]
            if (year not in YEARS or place in by_year[year]
                    or (level == "National") != (place == "National")):
                raise ValueError(f"Unexpected geography key at CSV row {count + 1}")
            by_year[year][place] = fips
            data.append(record)

    # PR and VI have disclosed measures. Keep them available outside the
    # 50-state plus D.C. comparison, alongside the two suppressed rows.
    codes = by_year[YEARS[0]]
    if (count != edition["rows"] or len(codes) != 56 or len(set(codes.values())) != 54
            or {place for place, code in codes.items() if code is None} != {"National", *WITHHELD}
            or not {"DC", "PR", "VI"} <= codes.keys()
            or any(mapping != codes for mapping in by_year.values())):
        raise ValueError("Incomplete Medicare geography coverage")
    return data


def attach(db):
    """Expose the 616 all-age rows on this DuckDB connection without network I/O."""
    data = rows()
    db.execute("""CREATE TEMP TABLE medicare_geography (
        year INTEGER, geo_level VARCHAR, geography VARCHAR, fips VARCHAR,
        beneficiaries BIGINT, actual_total BIGINT, standardized_total BIGINT,
        actual_pc DECIMAL(14,2), standardized_pc DECIMAL(14,2),
        ip_actual_pc DECIMAL(14,2), ip_standardized_pc DECIMAL(14,2),
        ip_stays_per_1000 DECIMAL(14,4),
        op_actual_pc DECIMAL(14,2), op_standardized_pc DECIMAL(14,2),
        op_visits_per_1000 DECIMAL(14,4),
        asc_actual_pc DECIMAL(14,2), asc_standardized_pc DECIMAL(14,2),
        asc_events_per_1000 DECIMAL(14,4),
        source_row INTEGER, PRIMARY KEY (year, geo_level, geography)
    )""")
    db.executemany("INSERT INTO medicare_geography VALUES (" + ", ".join(["?"] * 19) + ")", data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true", help="Reconcile the retained CMS file offline")
    mode.add_argument("--fetch", action="store_true", help="Fetch the pinned CMS file if missing")
    args = parser.parse_args()
    data = rows(fetch=args.fetch)
    print(f"Verified {len(data)} national and state rows across {len(YEARS)} calendar years.")


if __name__ == "__main__":
    main()
