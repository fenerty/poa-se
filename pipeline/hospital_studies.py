"""Rebuild two hospital investigations from the same Parquet files as datavibes.

The short SQL blocks are the browser queries. Run this module with --verify
for the portable receipt, or --replay to re-read the pinned public warehouse.
A changed result requires a separate review of the printed digest before
--build can replace the projection. No live or patient-level data is needed.
"""
import argparse
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "data/public-warehouse"
MANIFEST = "fb3460f5a06732e1470736b20c3c9f8fe5466a3b668f0545db2d2aa4388c1c42"
SOURCES = {
    "warehouse/bayonne.sql": ("groups", "timeline", "filings", "forefront"),
    "warehouse/hospital_income.sql": ("income", "funding"),
}
INPUTS = ("pipeline/hospital_studies.py", *SOURCES)
OUTPUT = "site/hospital-studies-data.js"
RECEIPT = "config/hospital-studies.sha256"
PREFIX = b"window.POA_HOSPITAL_STUDIES = "
# Validate the source of every amount, including the provider totals behind
# the prejoined financial view. These are the only needed annual partitions.
TABLES = {
    "claims_legacy_service": {2011}, "financial_cells": {2011, 2020, 2024},
    "inpatient_provider": None, "inpatient_finance": None, "financial_reports": None,
}


def require(ok, detail):
    if not ok:
        raise ValueError("Review hospital studies: " + detail)


def edition(assets):
    """Bind the published results to the build and both displayed SQL files."""
    return sha256(b"".join(assets[k] for k in INPUTS)).hexdigest()[:16]


def verify_public(assets):
    """Portable checks use only reviewed assets, with no data directory or SQL engine."""
    raw = assets[OUTPUT]
    require(assets[RECEIPT] == sha256(raw).hexdigest().encode() + b"\n", "projection receipt")
    require(raw.startswith(PREFIX) and raw.endswith(b";\n"), "script wrapper")
    data = json.loads(raw[len(PREFIX):-2])
    require(data["id"] == edition(assets), "SQL or builder changed")
    check_projection(data)


def mount(db, folder):
    """Check the public release before interpreting any publisher-provided fields."""
    raw = (folder / "manifest.json").read_bytes()
    require(sha256(raw).hexdigest() == MANIFEST, "public warehouse edition")
    tables = {t["name"]: t for t in json.loads(raw)["tables"]}
    db.execute("CREATE SCHEMA warehouse")
    db.execute("SET schema = 'warehouse'")
    for name, years in TABLES.items():
        files = [part for part in tables[name]["files"] if not years or part["year"] in years]
        paths = [str(folder / f["name"]) for f in files]
        for part, path in zip(files, paths, strict=True):
            require(sha256(Path(path).read_bytes()).hexdigest() == part["sha256"], part["name"])
        db.read_parquet(paths).create_view(name)
    db.execute("SET schema = 'main'")


def queries(assets):
    """Read the same named sections the browser extracts from Project files."""
    for path, keys in SOURCES.items():
        parts = re.split(r"^-- study: (\w+)$", assets[path].decode().replace("\r\n", "\n"), flags=re.M)
        require(not parts[0] and tuple(parts[1::2]) == keys, path + " sections")
        yield from zip(keys, parts[2::2], strict=True)


def check_sources(db):
    """Check uniqueness and dollar preservation before selecting a single provider."""
    def one(sql):
        return db.execute(sql).fetchone()

    require(one("""
        SELECT count(*), count(DISTINCT (ccn, drg)), count(DISTINCT ccn),
               count(DISTINCT drg), sum(discharges), min(discharges),
               count_if(avg_charge > 0 AND avg_total > 0 AND avg_medicare > 0)
        FROM warehouse.claims_legacy_service WHERE fiscal_year = 2011
    """) == (163065, 163065, 3337, 100, 6975318, 11, 163065), "FY2011 coverage")

    # Full multiset equality preserves NULLs and any duplicates. A matching
    # sum alone could hide missing providers or a many-to-many join.
    fields = "year, ccn, state, source_row, discharges, charges, total_payment, medicare"
    require(one(f"""
        WITH p AS (SELECT {fields} FROM warehouse.inpatient_provider),
             f AS (SELECT {fields} FROM warehouse.inpatient_finance),
             diff AS ((SELECT * FROM p EXCEPT ALL SELECT * FROM f)
                       UNION ALL (SELECT * FROM f EXCEPT ALL SELECT * FROM p))
        SELECT count(*), count(DISTINCT (year, ccn)), (SELECT count(*) FROM diff) FROM p
    """) == (38594, 38594, 0), "annual claims or totals changed")

    # Check all five eligible populations before selecting continuous providers.
    aligned = db.execute("""
        SELECT i.year, count(*), count(DISTINCT i.ccn), sum(i.discharges),
               count_if(i.service_income = f.service_income AND f.expense = i.expense
                 AND f.revenue = i.net_patient_revenue AND f.revenue > 0
                 AND f.revenue - f.expense = f.service_income
                 AND f.service_income + coalesce(f.other_income, 0)
                       - coalesce(f.other_expense, 0) = f.net_income)
        FROM warehouse.inpatient_finance i
        LEFT JOIN warehouse.financial_reports f
          ON i.year = f.file_year AND i.ccn = f.ccn AND i.state = f.state
         AND i.starts = f.starts AND i.ends = f.ends AND i.report_id = f.report_id
         AND f.kind = 'STH' AND f.disposition = 'Included'
        WHERE i.fiscal_status = 'aligned' AND i.year BETWEEN 2016 AND 2020
        GROUP BY i.year ORDER BY i.year
    """).fetchall()
    totals = [(1235, 3626282), (1230, 3618272), (1219, 3547802), (1193, 3451517), (1217, 2923189)]
    require(aligned == [(y, n, n, stays, n) for y, (n, stays) in enumerate(totals, 2016)],
            "financial bridge or income identities")

    # There must be just one source for each pivoted G-3 coordinate, and
    # each line 24.50 must be the numeric cell in the 2020 worksheet file.
    require(one("""
        SELECT count(*) = count(DISTINCT (edition, report, line)),
               count_if(edition = 'hcris-2020' AND line = '02450' AND amount IS NOT NULL
                        AND member = 'HOSP10_2020_nmrc.csv')
        FROM warehouse.financial_cells WHERE worksheet = 'G3' AND col = '001'
    """) == (True, 4029), "worksheet duplicates or funding coordinates")


def reconcile(db):
    """Trace Bayonne's financial summaries and all matched 2020 income statements."""
    reports = db.execute("""
        SELECT count(*), count_if(b.revenue = f.revenue AND b.expense = f.expense
               AND b.patient_service_income = f.service_income AND b.net_income = f.net_income)
        FROM filings b JOIN warehouse.financial_reports f
          USING (file_year, ccn, report_id, starts, ends, csv_record)
    """).fetchone()
    require(reports == (2, 2), "Bayonne summary and worksheet disagree")

    # Include the negative entry, all positive entries, and missing line
    # items. Sum the individual lines only once. Subtotals are checks.
    checks = db.execute("""
        WITH g AS (
            SELECT report, sum(amount) FILTER (WHERE line BETWEEN '00600' AND '02499') AS parts,
                   max(amount) FILTER (WHERE line = '02450') AS funding,
                   max(amount) FILTER (WHERE line = '02500') AS other_income,
                   max(amount) FILTER (WHERE line = '02600') AS subtotal,
                   max(amount) FILTER (WHERE line = '02800') AS other_expense,
                   max(amount) FILTER (WHERE line = '02900') AS net_income
            FROM warehouse.financial_cells
            WHERE edition = 'hcris-2020' AND worksheet = 'G3' AND col = '001'
            GROUP BY report
        )
        SELECT count(*), count_if(
            g.parts = g.other_income AND g.other_income = f.other_income
            AND g.funding IS NOT DISTINCT FROM p.funding
            AND g.other_expense IS NOT DISTINCT FROM f.other_expense
            AND g.subtotal = p.service_income + g.other_income
            AND g.net_income = g.subtotal - coalesce(g.other_expense, 0)
            AND g.net_income = p.net_income)
        FROM funding p JOIN g ON p.report_id = g.report
        JOIN warehouse.financial_reports f ON f.file_year = 2020 AND p.report_id = f.report_id
        WHERE p.worksheet_status = 'exact'
    """).fetchone()
    require(checks == (316, 316), "2020 G-3 reconciliation")


def check_projection(data):
    """Recompute cross-view counts so a chart and its linked detail cannot drift."""
    groups = data["groups"]
    require(len(groups) == len({r["drg"] for r in groups}) == 60, "disclosed diagnoses")
    for key, rank in (("first_charges", "charge_rank"), ("first_total", "total_rank"),
                      ("first_medicare", "medicare_rank")):
        leaders = sum(r[rank] == 1 for r in groups)
        require(all(r[key] == leaders and 1 <= r[rank] <= r["reporting_providers"] for r in groups), key)
    # Compare ranks within the same DRGs, each with its own reporting count.
    for key, rank in (("high_total", "total_rank"), ("high_medicare", "medicare_rank")):
        count = sum(r["charge_rank"] == 1 and r[rank] <= r["reporting_providers"] // 2 for r in groups)
        require(all(r[key] == count for r in groups), key)
    require([r["year"] for r in data["timeline"]] == list(range(2013, 2025)), "calendar years")
    for r in data["filings"]:
        require(r["revenue"] == r["calculated_revenue"]
                and r["patient_service_income"] == r["calculated_service_income"], "G-3 arithmetic")

    drill = data["funding"]
    require(len(drill) == len({r["ccn"] for r in drill}) == 375, "unique providers")
    for r in drill:
        require(r["prior_stays"] > r["stays"] and r["prior_service_income"] > r["service_income"]
                and r["net_income"] - r["prior_net_income"] == r["change_net_income"] > 0,
                "drill-through population")
        require((r["funding"] is None) == (r["source_row"] is None)
                and (r["funding"] is None or r["worksheet_status"] == "exact"), "funding evidence")
    keys = ("same_report", "line_recorded", "positive_funding", "funding_at_least_increase")
    for row in data["income"]:
        if row["year"] != 2020:
            require(all(row[k] is None for k in keys), "funding outside 2020")
            continue
        rows = [r for r in drill if not row["exact_only"]
                or r["prior_worksheet_status"] == r["worksheet_status"] == "exact"]
        same = [r for r in rows if r["worksheet_status"] == "exact"]
        present = [r for r in same if r["funding"] is not None]
        positive = [r for r in present if r["funding"] > 0]
        large = [r for r in positive if r["funding"] >= r["change_net_income"]]
        require([row[k] for k in ("higher_net_income", *keys)] ==
                [len(part) for part in (rows, same, present, positive, large)], "2020 funding counts")


def encode(value):
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)  # Dollar averages have already been rounded to cents in SQL.
    raise TypeError(type(value))


def build(assets, folder=PUBLIC):
    import duckdb
    data = {"id": edition(assets)}
    # Keep the compact export repeatable across hosts and thread counts.
    with duckdb.connect() as db:
        db.execute("SET threads = 1")
        mount(db, folder)
        check_sources(db)
        for key, sql in queries(assets):
            require(len(db.extract_statements(sql)) == 1, key + " must be one query")
            db.execute(f'CREATE TEMP TABLE "{key}" AS ' + sql)
            result = db.execute(f'SELECT * FROM "{key}"')
            fields = [c[0] for c in result.description]
            data[key] = [dict(zip(fields, r, strict=True)) for r in result.fetchall()]
        reconcile(db)
    check_projection(data)
    body = json.dumps(data, default=encode, separators=(",", ":"), sort_keys=True, allow_nan=False)
    return PREFIX + body.replace("<", r"\u003c").encode() + b";\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--verify", action="store_true")
    action.add_argument("--replay", action="store_true")
    action.add_argument("--build", action="store_true")
    args = parser.parse_args()
    files = {k: (ROOT / k).read_bytes() for k in INPUTS}
    projection = (ROOT / OUTPUT).read_bytes() if args.verify else build(files)
    print(edition(files), sha256(projection).hexdigest())
    verify_public({**files, OUTPUT: projection, RECEIPT: (ROOT / RECEIPT).read_bytes()})
    if args.build:
        (ROOT / OUTPUT).write_bytes(projection)
    if args.replay:
        require(projection == (ROOT / OUTPUT).read_bytes(), "replay differs from published bytes")
