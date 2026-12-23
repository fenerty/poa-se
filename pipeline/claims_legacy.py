"""Read original fiscal-year Medicare IPPS ZIPs into two independent tables.

The provider file omits small provider/DRG cells. CMS also publishes a
national denominator for each diagnosis group. Never add these grains or
interleave either with the newer calendar-year population.
"""
import csv
from hashlib import file_digest, sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
LOCK = "config/claims-legacy.lock.json"
SQL = "warehouse/claims_legacy.sql"
FILES = ["pipeline/claims_legacy.py", SQL, LOCK]
ORDER = {"claims_legacy_service": "fiscal_year, ccn, drg",
         "claims_legacy_national": "fiscal_year, drg"}
YEARS = range(2011, 2018)
BASE = ("https://www.cms.gov/research-statistics-data-and-systems/"
        "statistics-trends-and-reports/medicare-provider-charge-data/downloads/")
PROVIDER = ("Provider Id", "Provider Name", "Provider Street Address", "Provider City",
            "Provider State", "Provider Zip Code", "Hospital Referral Region (HRR) Description")
MEASURES = ("Total Discharges", "Average Covered Charges", "Average Total Payments",
            "Average Medicare Payments")


def sources():
    return json.loads((ROOT / LOCK).read_bytes())["editions"]


def _need(ok, message):
    if not ok:
        raise ValueError("Legacy inpatient: " + message)


def _verified_path(e):
    path = ROOT / e["path"]
    _need(path.resolve() == path and path.parent == ROOT / "data/raw/claims-legacy",
          "unexpected path")
    with path.open("rb") as source:
        _need(path.stat().st_size == e["bytes"] and
              file_digest(source, "sha256").hexdigest() == e["sha256"], "changed " + e["id"])
    return path


def _stage(db, e, path, target):
    """Read one approved CSV member. No publisher filename becomes a disk path."""
    year, service = e["fiscal_year"], e["kind"] == "service"
    role = "data" if service else "summary"
    member = e["member"]
    _need(e["url"] == BASE + f"inpatient_{role}_{year}_csv.zip"
          and member.upper().endswith(f"_FY{year}.CSV")
          and ("DRG100" if year <= 2013 else "DRGALL") in member.upper()
          and "STATE" not in member.upper(), "wrong edition or grain")
    with ZipFile(path) as z:
        _need(z.namelist() == e["members"] and z.namelist().count(member) == 1,
              "unexpected ZIP directory")
        payload = z.read(member)
    _need(sha256(payload).hexdigest() == e["member_sha256"], "changed CSV")
    target.write_bytes(payload)
    header = ("DRG Definition", *(PROVIDER if service else ()), *MEASURES)
    with target.open(encoding="utf-8", newline="") as f:
        # The 2015 and 2016 summaries put spaces around Total Discharges.
        _need(tuple(s.strip() for s in next(csv.reader(f))) == header, "unexpected header")

    # Assign a source ordinal before dropping the FY2013 empty CSV trailer.
    # Reject any partial, misplaced, or unaccounted-for records.
    attributes = "raw_ccn, name, street, city, state, raw_zip, hrr"
    columns = "definition, " + (attributes + ", " if service else "") + (
        "volume, charge, total_payment, medicare")
    db.execute(f"""CREATE TEMP TABLE legacy_csv AS SELECT * FROM
        read_csv(?, header=true, all_varchar=true, strict_mode=true, parallel=false)
        WITH ORDINALITY AS t({columns}, row_no)""", [str(target)])
    empty = " AND ".join(f"{k} IS NULL" for k in columns.split(", "))
    missing = " OR ".join(f"nullif(trim({k}), '') IS NULL" for k in columns.split(", "))
    n = e["rows"]
    check = db.execute(f"""SELECT count(*),
        count(*) FILTER (WHERE row_no <= ? AND ({missing})),
        count(*) FILTER (WHERE row_no > ? AND NOT ({empty}))
        FROM legacy_csv""", [n, n]).fetchone()
    _need(check == (n + e["trailing_empty"], 0, 0), "missing value or invalid trailer")
    fields = attributes if service else ", ".join(["NULL"] * len(PROVIDER))
    db.execute(f"""INSERT INTO legacy_input
        SELECT ?, ?, ?, row_no+1, ?, definition, {fields},
            volume, charge, total_payment, medicare
        FROM legacy_csv WHERE row_no <= ?""", [year, e["id"], member, service, n])
    db.execute("DROP TABLE legacy_csv")


def _reconcile(db, editions):
    """Compare DuckDB results to an independent Python CSV/Decimal recount."""
    for table, key in ORDER.items():
        detail = table == "claims_legacy_service"
        group = "count(DISTINCT ccn)" if detail else "NULL"
        rows = db.sql(f"""SELECT edition, fiscal_year, count(*), {group},
            count(DISTINCT drg), sum(discharges), min(discharges),
            sum(avg_charge * discharges), sum(avg_total * discharges),
            sum(avg_medicare * discharges), count(DISTINCT ({key})),
            count(DISTINCT source_row), min(source_row), max(source_row),
            count(*) FILTER (WHERE avg_medicare > avg_total)
            FROM {table} GROUP BY edition, fiscal_year""").fetchall()
        _need(len(rows) == len(YEARS), "missing fiscal year")
        for eid, year, n, providers, groups, volume, low, charge, total, medicare, *checks in rows:
            e = editions[eid]
            _need(year == e["fiscal_year"] and n == e["rows"]
                  and checks == [n, n, 2, n + 1, 0], "duplicate key, locator, or payment")
            _need(low > 10 and (groups == 100 if year <= 2013 else groups > 100),
                  "suppression threshold or diagnosis coverage")
            control = dict(drgs=groups, discharges=volume, min_discharges=low,
                           charge_weighted=str(charge), total_weighted=str(total),
                           medicare_weighted=str(medicare))
            if detail:
                control["providers"] = providers
            _need(control == e["controls"], "recount mismatch " + eid)

    # Compare after aggregating the provider rows so each independently
    # released national count appears at most once. National-only groups
    # are expected after CMS expanded the release beyond the top 100.
    _need(not db.sql("""WITH disclosed AS (
            SELECT fiscal_year, drg, sum(discharges) AS observed
            FROM claims_legacy_service GROUP BY fiscal_year, drg)
        SELECT count(*) FROM disclosed LEFT JOIN claims_legacy_national USING (fiscal_year, drg)
        WHERE discharges IS NULL OR observed > discharges""").fetchone()[0],
          "provider detail exceeds national group")


def build(db):
    """Build both fiscal tables on a fresh connection, with no network access."""
    entries = sources()
    editions = {e["id"]: e for e in entries}
    expected = {f"legacy-{kind}-{y}" for y in YEARS for kind in ("service", "summary")}
    _need(set(editions) == expected | {"legacy-methodology"} and len(entries) == len(editions),
          "source inventory")
    db.execute("""CREATE TEMP TABLE legacy_input(
        fiscal_year INTEGER, edition VARCHAR, member VARCHAR, source_row INTEGER,
        service BOOLEAN, definition VARCHAR, raw_ccn VARCHAR, name VARCHAR, street VARCHAR,
        city VARCHAR, state VARCHAR, raw_zip VARCHAR, hrr VARCHAR,
        volume VARCHAR, charge VARCHAR, total_payment VARCHAR, medicare VARCHAR)""")
    with TemporaryDirectory() as work:
        for eid, e in editions.items():
            path = _verified_path(e)
            if eid == "legacy-methodology":
                _need(e["url"] == BASE + "inpatient_methodology.pdf", "methodology URL")
                continue
            _need(eid == f"legacy-{e['kind']}-{e['fiscal_year']}", "wrong year")
            _stage(db, e, path, Path(work) / "input.csv")
    _need(not db.sql("""SELECT count(*) FROM legacy_input
        WHERE NOT regexp_full_match(definition, '[0-9]{3} - .+')
           OR NOT regexp_full_match(volume, '[0-9]+|[0-9]{1,3}(,[0-9]{3})+')
           OR (service AND (NOT regexp_full_match(raw_ccn, '[0-9]{5,6}')
               OR NOT regexp_full_match(raw_zip, '[0-9]{4,5}')
               OR NOT regexp_full_match(state, '[A-Z]{2}')))""").fetchone()[0],
          "invalid identifier or count")
    db.execute((ROOT / SQL).read_text("utf-8"))
    _reconcile(db, editions)
    years = []
    for y in YEARS:
        source = editions[f"legacy-service-{y}"]
        detail = source["controls"]
        national = editions[f"legacy-summary-{y}"]["controls"]
        years.append(dict(fiscal_year=y, rows=source["rows"], trailing_empty=source["trailing_empty"],
                          providers=detail["providers"], drgs=detail["drgs"],
                          discharges=detail["discharges"], national_drgs=national["drgs"],
                          national_discharges=national["discharges"]))
    return {"years": years}
