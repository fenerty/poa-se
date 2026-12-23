"""Offline CY2024 Medicare inpatient claims aggregates by provider and service.

The public detail covers Original Medicare Part A fee-for-service short-term
IPPS discharges. CMS excludes groups of ten or fewer discharges. Never infer
individual claims, unique people or zero volume from undisclosed groups.
"""
import csv
from hashlib import file_digest
import json
from pathlib import Path

from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[1]
LOCK = "config/claims-service.lock.json"
SQL = "warehouse/claims_service.sql"
YEAR = 2024
FILES = ["pipeline/claims_service.py", SQL, LOCK]
ORDER = {"claims_service": "year, ccn, drg", "claims_service_summary": "year, ccn"}
HEADER = (
    "Rndrng_Prvdr_CCN", "Rndrng_Prvdr_Org_Name", "Rndrng_Prvdr_City", "Rndrng_Prvdr_St",
    "Rndrng_Prvdr_State_FIPS", "Rndrng_Prvdr_Zip5", "Rndrng_Prvdr_State_Abrvtn",
    "Rndrng_Prvdr_RUCA", "Rndrng_Prvdr_RUCA_Desc", "DRG_Cd", "DRG_Desc", "Tot_Dschrgs",
    "Avg_Submtd_Cvrd_Chrg", "Avg_Tot_Pymt_Amt", "Avg_Mdcr_Pymt_Amt",
)


def _need(condition, reason):
    if not condition:
        raise ValueError("Claims service: " + reason)


def sources():
    """The six files are original CMS bytes. The build never accesses a URL."""
    return json.loads((ROOT / LOCK).read_bytes())["editions"]


def _verified_input(lock):
    """Tie the downloaded CSV, dictionary and methodology to one catalog entry."""
    files = {r["id"]: r for r in lock["editions"]}
    _need(lock["year"] == YEAR and len(files) == len(lock["editions"]) == 6, "source inventory")
    paths = {}
    for key, meta in files.items():
        path = ROOT / meta["path"]
        _need(path.resolve() == path and path.is_relative_to(ROOT / "data/raw/claims-service")
              and meta["url"].startswith("https://data.cms.gov/"), "unexpected source " + key)
        with path.open("rb") as stream:
            _need(path.stat().st_size == meta["bytes"] and
                  file_digest(stream, "sha256").hexdigest() == meta["sha256"], "changed input " + key)
        paths[key] = path
    catalog = json.loads(paths["service-catalog"].read_bytes())
    item, = [r for r in catalog["dataset"] if r["identifier"] == lock["catalog_id"]]
    distribution, = [d for d in item["distribution"] if d["format"] == "CSV"]
    _need(item["modified"] == distribution["modified"] == lock["catalog_modified"]
          and item["temporal"] == distribution["temporal"] == [
              {"@type": "PeriodOfTime", "startDate": "2024-01-01", "endDate": "2024-12-31"}]
          and item["accessLevel"] == "public"
          and distribution["downloadURL"] == files["service-2024"]["url"]
          and distribution["describedBy"]["downloadURL"] == files["service-dictionary"]["url"]
          and distribution["resourcesAPI"] == files["service-resources"]["url"], "catalog edition")
    resources = json.loads(paths["service-resources"].read_bytes())["data"]
    for key in ("service-2024", "service-methodology", "service-specifications"):
        _need(any(r["downloadURL"] == files[key]["url"] and r["fileSize"] == files[key]["bytes"]
                  for r in resources), "resource mismatch " + key)

    # The CMS dictionary uses a shorter name for the CCN and a different
    # column order. Reconcile this one alias explicitly, never by position.
    fields = json.loads(paths["service-dictionary"].read_bytes())["data"]["fields"]
    labels = {r["name"]: r["label"] for r in fields}
    _need(len(fields) == len(labels) == len(HEADER)
          and set(labels) == {"Rndrng_CCN", *HEADER[1:]}
          and labels["Rndrng_CCN"] == "Rendering Provider CCN"
          and labels["Avg_Mdcr_Pymt_Amt"] == "Average Medicare Payments"
          and labels["Avg_Tot_Pymt_Amt"] == "Average Total Payments"
          and labels["Avg_Submtd_Cvrd_Chrg"] == "Average Covered Charges", "field definitions")
    pages = PdfReader(paths["service-methodology"]).pages
    scope, summary = (" ".join(pages[i].extract_text().split()) for i in (2, 3))
    _need("IPPS short term hospitalizations for the FFS population" in scope
          and "10 or fewer discharges are excluded" in scope
          and "aggregated based on all Medicare IPPS discharges" in summary, "population or suppression")
    return paths["service-2024"]


def _load(db, path):
    """Retain source ordinals and validate the CSV before any numeric casts."""
    with path.open("r", encoding="utf-8", newline="") as stream:
        _need(tuple(next(csv.reader(stream))) == HEADER, "unexpected header")
    db.execute("""CREATE TEMP TABLE service_input AS SELECT * FROM
        read_csv(?, header=true, all_varchar=true, parallel=false, strict_mode=true)
        WITH ORDINALITY""", [str(path)])
    # Column names come from the reviewed schema, never from publisher input.
    blanks = " OR ".join(f"nullif(trim({key}), '') IS NULL" for key in HEADER)
    invalid_amount = " OR ".join(
        f"NOT regexp_full_match({key}, '[0-9]+([.][0-9]{{1,7}})?')" for key in HEADER[-3:])
    _need(not db.execute(f"""SELECT count(*) FROM service_input WHERE {blanks} OR {invalid_amount}
        OR NOT regexp_full_match(Rndrng_Prvdr_CCN, '[0-9]{{6}}')
        OR NOT regexp_full_match(Rndrng_Prvdr_State_FIPS, '[0-9]{{2}}')
        OR NOT regexp_full_match(Rndrng_Prvdr_Zip5, '[0-9]{{5}}')
        OR NOT regexp_full_match(Rndrng_Prvdr_State_Abrvtn, '[A-Z]{{2}}')
        OR NOT regexp_full_match(DRG_Cd, '[0-9]{{3}}')
        OR NOT regexp_full_match(Tot_Dschrgs, '[0-9]+')""").fetchone()[0],
          "missing field, invalid code or precision loss")
    db.execute((ROOT / SQL).read_text("utf-8"))
    db.execute("DROP TABLE service_input")
    _need(db.sql("""SELECT count(*) = count(DISTINCT (year, ccn, drg))
            AND count(*) = count(DISTINCT source_row) AND min(source_row) = 2
            AND max(source_row) = count(*) + 1
            AND count(DISTINCT ccn) = count(DISTINCT (ccn, name, state, city, street, zip))
            AND count(DISTINCT drg) = count(DISTINCT (drg, drg_desc))
        FROM claims_service""").fetchone()[0], "duplicate key, inconsistent label or source row")
    _need(not db.sql("""SELECT count(*) FROM claims_service
        WHERE discharges <= 10 OR avg_medicare > avg_total""").fetchone()[0],
          "suppression threshold or payment definition")

    # Preserve the exact decimal products before deriving weighted means.
    # Report strings in the receipt to avoid a float conversion in JSON.
    detail = db.sql("""SELECT count(*), count(DISTINCT ccn), sum(discharges),
            sum(avg_medicare * discharges), sum(avg_total * discharges), sum(avg_charge * discharges)
        FROM claims_service""").fetchone()
    summary = db.sql("""SELECT sum(drgs), count(*), sum(discharges), sum(medicare_weighted),
            sum(total_weighted), sum(charge_weighted) FROM claims_service_summary""").fetchone()
    _need(detail == summary, "provider rollup changed discharges or weighted amounts")
    drgs, minimum = db.sql("SELECT count(DISTINCT drg), min(discharges) FROM claims_service").fetchone()
    return dict(rows=detail[0], providers=detail[1], drgs=drgs, discharges=detail[2],
                min_discharges=minimum, medicare_weighted=str(detail[3]),
                total_weighted=str(detail[4]), charge_weighted=str(detail[5]))


def build(db):
    """Create both release tables on a fresh connection with no external I/O."""
    lock = json.loads((ROOT / LOCK).read_bytes())
    totals = _load(db, _verified_input(lock))
    _need(totals == lock["controls"], "release controls changed")
    return dict(year=YEAR, **totals)
