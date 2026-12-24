"""Did Medicare pay more at hospitals with high charge-to-cost ratios?

Compare the hospitals in Bai and Anderson's Appendix A with an independent
Worksheet C ranking. The browser replays both payment models on the same
FY2012 claims partition. The SQL contains no person-level information.
"""
import argparse
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
MODEL = "warehouse/markup_study.sql"
REPORT_LOCK = "config/worksheet.lock.json"
CLAIMS_LOCK = "config/claims-legacy.lock.json"
CROSSWALK = "config/markup-crosswalk.json"
INPUTS = ("pipeline/markup_study.py", MODEL, REPORT_LOCK, CLAIMS_LOCK, CROSSWALK)
OUTPUT = "site/markup-data.js"
PREFIX = b"window.POA_MARKUP = "
RECEIPT = "config/markup-study.sha256"
MEMBER = "HOSP10_2012_nmrc.csv"
# Pin both of the screened public inputs. Consulting the broad warehouse
# manifest alone would not flag a change to the selected provider population.
PARQUET = {
    "financial_reports": "1474e62a2ef78274f6ba38c54ad4a388cef6a81e46ad8c756d686f7c007a46f0",
    "claims_legacy_service": "2e066b9fe6185ebad4c82b0802b3ae1ba7821bd42b967497c23fb992e7f1baef",
}
# Five hospitals appear under different names in FY2012. Only the identity
# check reads FY2013, and the browser never needs that second partition.
NAMES_2013 = "b0e145d2c185cbbc0760bfce2d924e074b01723f113d68bf61d1a246d0ac416e"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def edition(assets):
    return sha256(b"".join(assets[k] for k in INPUTS)).hexdigest()[:16]


def verify_public(assets):
    """Check the exact SQL, display results, and source receipts without DuckDB."""
    raw = assets[OUTPUT]
    require(sha256(raw).hexdigest() == assets[RECEIPT].decode().strip(),
            "Review the markup comparison before selecting it")
    data = json.loads(raw[len(PREFIX):-2])
    require(data["id"] == edition(assets) and data["sql"] == assets[MODEL].decode().rstrip(),
            "Rebuild the markup comparison from its selected inputs")


def name_key(name):
    """Ignore punctuation, capitalization, and the CMS abbreviation for Center."""
    return re.sub("[^A-Z0-9]", "", name.upper().replace(" CTR", " CENTER"))


def verify_appendix(raw, crosswalk):
    """Recheck the manual rank, name, state, and ratio transcription from a local PDF."""
    require(len(raw) == crosswalk["bytes"] and sha256(raw).hexdigest() == crosswalk["sha256"],
            "Unexpected Appendix A PDF")
    from pypdf import PdfReader
    observed = []
    for page in PdfReader(BytesIO(raw)).pages:
        for line in page.extract_text().splitlines():
            match = re.fullmatch(r"(\d+) (.+?) ([A-Z]{2}) (?:For-profit|Nonprofit) .+ (\d+\.\d)", line.strip())
            if match:
                rank, label, state, ratio = match.groups()
                # Strip the parent system, including an unmatched parenthesis
                # at rank 47. CMS appends Center to Bayonne's name.
                name = label.split("(")[0].removesuffix(" CHS)").strip()
                if rank == "2":
                    name += " Center"
                observed.append((int(rank), name_key(name), state, float(ratio)))
    expected = [(r["rank"], name_key(r["name"]), r["state"], r["ratio"]) for r in crosswalk["roster"]]
    require(len(observed) == 50 and observed == expected, "Review the Appendix A transcription")


def numeric_rows(stream):
    """Worksheet C, Part I, line 202. Preserve the original one-based record number."""
    for row, raw in enumerate(stream, 1):
        if b",C000001,20200," in raw:
            report, _, _, col, value = raw.strip().decode("ascii").split(",")
            if col in ("00500", "00800"):
                yield report, col, int(value), row


def bind_sources(db, assets):
    """Verify every file before reading it. No network or outside SQL is involved."""
    root = ROOT / "data/public-warehouse"
    db.execute("CREATE SCHEMA warehouse")
    for table, digest in {**PARQUET, "names_2013": NAMES_2013}.items():
        stem = {"claims_legacy_service": "claims_legacy_service-2012",
                "names_2013": "claims_legacy_service-2013"}.get(table, table)
        path = root / f"{stem}-{digest[:16]}.parquet"
        require(sha256(path.read_bytes()).hexdigest() == digest, "Unexpected input " + table)
        db.read_parquet(str(path)).create_view("input_" + table)
        db.execute(f"CREATE VIEW warehouse.{table} AS SELECT * FROM main.input_{table}")

    lock = json.loads(assets[REPORT_LOCK])
    report = next(e for e in lock["editions"] if e["year"] == 2012)
    archive = ROOT / report["path"]
    require(sha256(archive.read_bytes()).hexdigest() == report["sha256"], "Review the CMS archive")
    db.execute("""CREATE TEMP TABLE cells (
        report_id VARCHAR, col VARCHAR, amount BIGINT, source_row BIGINT,
        PRIMARY KEY (report_id, col))""")
    with ZipFile(archive) as z, z.open(MEMBER) as source:
        # Insert the two line-202 columns in one batch with a unique key.
        columns = [list(values) for values in zip(*numeric_rows(source))]
        db.execute("INSERT INTO cells SELECT unnest(?), unnest(?), unnest(?), unnest(?)", columns)


def screen(db):
    """A cost report is the unit of selection. Apply exclusions before ranking."""
    db.execute("""
        CREATE TEMP TABLE reports AS
        SELECT f.ccn, f.state, f.report_id, f.starts, f.ends, f.csv_record,
               f.hospital, f.kind, f.disposition,
               a.amount AS costs, a.source_row AS cost_row,
               b.amount AS charges, b.source_row AS charge_row,
               b.amount / nullif(a.amount, 0) AS markup,
               CASE WHEN a.amount IS NULL OR a.amount <= 0 THEN 'missing or nonpositive cost'
                    WHEN b.amount IS NULL OR b.amount <= 0 THEN 'missing or nonpositive charge'
                    WHEN b.amount * 5 <= a.amount THEN 'ratio at or below 0.2'
                    ELSE 'eligible' END AS status
        FROM warehouse.financial_reports f
        LEFT JOIN cells a ON a.report_id = f.report_id AND a.col = '00500'
        LEFT JOIN cells b ON b.report_id = f.report_id AND b.col = '00800'
        WHERE f.file_year = 2012
    """)
    db.execute("""
        CREATE TEMP VIEW screen AS
        SELECT * FROM reports WHERE kind IN ('STH', 'CAH') AND disposition = 'Included'
    """)
    counts = dict(db.sql("SELECT status, count(*) FROM screen GROUP BY status").fetchall())
    require(counts == {"eligible": 3538, "missing or nonpositive cost": 998,
                       "missing or nonpositive charge": 1, "ratio at or below 0.2": 3},
            "Review worksheet coverage or financial eligibility")
    db.execute("""
        CREATE TEMP TABLE ranked AS
        SELECT *, rank() OVER (ORDER BY markup DESC) AS position
        FROM screen WHERE status = 'eligible'
    """)
    # No arbitrary tie breaker. A tied boundary must be reviewed.
    check = db.sql("""SELECT count(DISTINCT ccn), count_if(position <= 50),
                      round(avg(markup) FILTER (WHERE position <= 50), 3)
                      FROM ranked""").fetchone()
    require(check == (3538, 50, 10.219), "Check duplicate providers, rank ties, or revised cells")


def rosters(db, crosswalk):
    """Validate each identity at its source row before counting any overlap.

    Read the ratio even for Texas General's five-month filing. The ranking
    excludes that report. A missing claims match must stay missing, not zero.
    """
    db.execute("""CREATE TEMP TABLE appendix (
        paper_rank INTEGER PRIMARY KEY, ccn VARCHAR UNIQUE, report_id VARCHAR UNIQUE,
        state VARCHAR, name VARCHAR, paper_ratio DOUBLE, anchor_year INTEGER, anchor_row INTEGER)""")
    keys = ("rank", "ccn", "report", "state", "name", "ratio", "year", "row")
    rows = crosswalk["roster"]
    require([r["rank"] for r in rows] == list(range(1, 51)), "Check Appendix A rank order")
    db.executemany("INSERT INTO appendix VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   [[r[k] for k in keys] for r in rows])
    identities = db.sql("""
        WITH names AS (
            SELECT fiscal_year, source_row, ccn, state, name FROM warehouse.claims_legacy_service
            UNION ALL
            SELECT fiscal_year, source_row, ccn, state, name FROM warehouse.names_2013
        )
        SELECT a.name, CASE WHEN a.anchor_year IS NULL AND a.anchor_row = f.csv_record
                            THEN f.hospital ELSE n.name END AS source_name
        FROM appendix a
        JOIN reports f USING (ccn, report_id, state)
        LEFT JOIN names n ON a.ccn = n.ccn AND a.state = n.state
                         AND a.anchor_year = n.fiscal_year AND a.anchor_row = n.source_row
    """).fetchall()
    require(len(identities) == 50 and all(source and name_key(source) == name_key(name)
                                           for name, source in identities),
            "Check CMS identity, source row, report, or state")
    # Collapse claims to one row per provider before bringing in report data.
    result = db.sql("""
        WITH claims AS (
            SELECT ccn, sum(discharges) AS stays FROM warehouse.claims_legacy_service GROUP BY ccn
        )
        SELECT a.paper_rank, f.ccn, coalesce(a.name, f.hospital), f.state,
               r.position, c.stays, a.paper_ratio, round(f.markup, 3),
               round(f.markup, 1) = a.paper_ratio AS agrees
        FROM reports f
        LEFT JOIN appendix a USING (ccn, report_id)
        LEFT JOIN ranked r USING (ccn, report_id)
        LEFT JOIN claims c USING (ccn)
        WHERE a.paper_rank IS NOT NULL OR r.position <= 50
        ORDER BY a.paper_rank NULLS LAST, r.position
    """).fetchall()
    fields = ("rank", "ccn", "name", "state", "independentRank", "stays", "publishedRatio", "independentRatio")
    roster = [dict(zip(fields, row)) for row in result if row[0] is not None]
    extras = [dict(zip(fields, row)) for row in result if row[0] is None]
    for row in extras:
        row["name"] = row["name"].title().replace("St Anthonys", "St. Anthony’s")
    overlap = sum(r["independentRank"] is not None and r["independentRank"] <= 50 for r in roster)
    require(len(roster) == 50 and overlap == 48 and len(extras) == 2,
            "Review independent and published roster differences")
    require([r["ccn"] for r in roster if r["stays"] is None] == ["670083"],
            "Review the missing claims match")
    require([row[0] for row in result if row[-1] is False] == [2, 4, 10, 34, 38],
            "Review the ratios against the published one-decimal figures")
    return overlap, dict(hospitals=len(roster), claims=sum(r["stays"] is not None for r in roster),
                         ratioMatches=sum(row[-1] is True for row in result), roster=roster, extras=extras)


def totals(db, table):
    """Reconstruct the precise control totals from the rounded CMS averages."""
    return db.sql(f"""
        SELECT count(*), count(DISTINCT (ccn, drg)), count(DISTINCT ccn),
               count(DISTINCT drg), min(discharges), sum(discharges),
               sum(avg_charge * discharges), sum(avg_medicare * discharges),
               sum(avg_total * discharges)
        FROM {table}
    """).fetchone()


def reconcile(db, assets, sql):
    """Check the browser's compact roster against the original financial join."""
    service = next(e for e in json.loads(assets[CLAIMS_LOCK])["editions"]
                   if e["id"] == "legacy-service-2012")
    c = service["controls"]
    expected = (service["rows"], service["rows"], c["providers"], c["drgs"],
                c["min_discharges"], c["discharges"], Decimal(c["charge_weighted"]),
                Decimal(c["medicare_weighted"]), Decimal(c["total_weighted"]))
    db.execute("""
        CREATE TEMP VIEW linked AS
        SELECT s.*, r.state AS report_state, r.position <= 50 AS leader,
               a.paper_rank IS NOT NULL AS published,
               r.starts = s.starts AND r.ends = s.ends AS aligned
        FROM warehouse.claims_legacy_service s LEFT JOIN ranked r USING (ccn)
        LEFT JOIN appendix a USING (ccn)
    """)
    require(totals(db, "warehouse.claims_legacy_service") == totals(db, "linked") == expected,
            "A cost report join changed the disclosed stay or dollar totals")
    require(db.sql("SELECT count(*) FROM linked WHERE report_state <> state").fetchone()[0] == 0,
            "A provider changed state")
    # Use the very same CTEs as the editor. Check exact membership, not just
    # counts. A missing financial match may never become a comparison hospital.
    before, marker, after = sql.rpartition("SELECT * FROM comparisons")
    require(marker and not after and len(sql) < 15000, "Check the public editor projection")
    db.execute("CREATE TEMP TABLE visible AS " + before + "SELECT * FROM panel")
    require(not db.sql("SELECT count(*) FROM linked WHERE published AND leader IS NULL").fetchone()[0],
            "A published hospital with claims falls outside the financial screen")
    reference = totals(db, "(SELECT * FROM linked WHERE leader IS NOT NULL)")
    for roster, flag in (("independent", "leader"), ("published", "published")):
        subset = f"(SELECT * FROM visible WHERE roster = '{roster}')"
        errors = db.sql(f"""
            SELECT count(*) FROM {subset} v
            FULL JOIN (SELECT * FROM linked WHERE leader IS NOT NULL) l USING (ccn, drg)
            WHERE v.ccn IS NULL OR l.ccn IS NULL OR v.leader IS DISTINCT FROM l.{flag}
               OR v.aligned_leader IS DISTINCT FROM (l.{flag} AND l.aligned)
        """).fetchone()[0]
        require(not errors and totals(db, subset) == reference,
                "Revisit the " + roster + " provider list in the browser SQL")


def control(db, aligned=False, published=False):
    """Compute peer means within each group first, independently of the browser weights.

    Restricting both sides to identical claims and filing dates also changes
    the hospitals. Keep this small sensitivity in the audit notes.
    """
    row = db.sql(f"""
        WITH grouped AS (
            SELECT state, drg, {"published" if published else "leader"} AS selected,
                   sum(discharges) AS n, count(*) AS providers,
                   sum(avg_charge * discharges) / sum(discharges) AS charge,
                   sum(avg_medicare * discharges) / sum(discharges) AS medicare,
                   sum(avg_total * discharges) / sum(discharges) AS total
            FROM linked WHERE leader IS NOT NULL {"AND aligned" if aligned else ""}
            GROUP BY state, drg, selected
        )
        SELECT count(*), sum(a.n), count(b.providers), min(b.providers),
               round(weighted_avg(a.charge, a.n), 2), round(weighted_avg(b.charge, a.n), 2),
               round(weighted_avg(a.medicare, a.n), 2), round(weighted_avg(b.medicare, a.n), 2),
               round(weighted_avg(a.total, a.n), 2), round(weighted_avg(b.total, a.n), 2)
        FROM grouped a LEFT JOIN (SELECT * FROM grouped WHERE NOT selected) b USING (state, drg)
        WHERE a.selected
    """).fetchone()
    require(row[0] == row[2], "One or more target groups have no comparison hospital")
    return row


def build(db, assets):
    # A fixed aggregation order makes the floating-point checks repeatable.
    db.execute("SET threads = 1")
    bind_sources(db, assets)
    screen(db)
    overlap, published = rosters(db, json.loads(assets[CROSSWALK]))
    sql = assets[MODEL].decode().rstrip()
    reconcile(db, assets, sql)
    result = db.sql(sql)
    rows = sorted([dict(zip(result.columns, r)) for r in result.fetchall()], key=lambda r: r["mode"])
    require([r["mode"] for r in rows] == ["matched", "pooled", "published_matched", "published_pooled"],
            "Check comparison modes")
    fields = ("charge", "peer_charge", "medicare", "peer_medicare", "total", "peer_total")
    for row, cells, stays in ((rows[0], 982, 127080), (rows[2], 961, 125558)):
        require(control(db, published=row["mode"] == "published_matched") ==
                (cells, stays, cells, 7, *(row[k] for k in fields)),
                "Payment means disagree with the independent group comparison")
    aligned = control(db, aligned=True)
    require(aligned[:4] == (349, 19217, 349, 1) and aligned == control(db, aligned=True, published=True),
            "Review identical-date sensitivity")
    payload = dict(id=edition(assets), sql=sql, rows=rows, exact=dict(zip(fields, aligned[4:])),
                   overlap=overlap, published=published)
    return PREFIX + json.dumps(payload, sort_keys=True, separators=(",", ":"),
                               allow_nan=False).encode() + b";\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--verify", action="store_true", help="Check the selected portable bytes.")
    action.add_argument("--appendix", type=Path, metavar="PDF", help="Check a local copy of Appendix A.")
    action.add_argument("--replay", action="store_true", help="Compare the full local build with the selection.")
    action.add_argument("--build", action="store_true", help="Rebuild from pinned local sources.")
    action.add_argument("--trace", metavar="CCN", help="Locate the original Worksheet C cells.")
    args = parser.parse_args()
    assets = {k: (ROOT / k).read_bytes() for k in (*INPUTS, RECEIPT)}
    if args.verify or args.appendix:
        if args.appendix:
            verify_appendix(args.appendix.read_bytes(), json.loads(assets[CROSSWALK]))
        raw = (ROOT / OUTPUT).read_bytes()
    else:
        import duckdb
        with duckdb.connect() as db:
            raw = build(db, assets)
            if args.trace is not None:
                result = db.execute("""
                    SELECT s.*, r.position, a.paper_rank, a.paper_ratio
                    FROM reports s LEFT JOIN ranked r USING (report_id)
                    LEFT JOIN appendix a USING (report_id)
                    WHERE s.ccn = ?
                """, [args.trace])
                columns = [item[0] for item in result.description]
                print(MEMBER, [dict(zip(columns, row)) for row in result.fetchall()])
    print(edition(assets), sha256(raw).hexdigest())
    verify_public({**assets, OUTPUT: raw})
    if args.replay:
        require(raw == (ROOT / OUTPUT).read_bytes(), "Markup replay differs from selected bytes")
    if args.build:
        (ROOT / OUTPUT).write_bytes(raw)


if __name__ == "__main__":
    main()
