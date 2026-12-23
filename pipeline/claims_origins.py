"""Build the CY2024 Medicare inpatient origin tables from six locked files.

The source is CMS's provider-ZIP summary, not a beneficiary claim file. A
provider's observation year is independent of any cost-report fiscal period.
This module reads no site assets and neither selects nor publishes a release.
"""
from itertools import groupby
from math import isclose

from pipeline import community
from pipeline.investigations import ROOT, checked, load, need
from pipeline.medicare import scalar

FILES = ["pipeline/claims_origins.py", "warehouse/claims_origins.sql",
         "pipeline/community.py", "pipeline/origins.py",
         "config/origins.lock.json", "config/community.lock.json"]
ORDER = {
    "claims_origins_zip": "calendar_year, source_row",
    "claims_origins_tracts": "geography_year, relationship_row",
    "claims_origins_weights": "geography_year, zip, fips",
    "claims_origins_counties": "calendar_year, fips",
    "claims_origins_contributions": "calendar_year, source_row, fips",
    "claims_origins_summary": "calendar_year, ccn",
}
METRICS = ("poverty", "uninsured", "unemployment")


def sources():
    """Keep original source receipts. County inputs are parsed from the originals."""
    result = []
    for lock, ids in (("origins", ("hsa", "rel", "pop")),
                      ("community", ("saipe-2024", "sahie-2024", "laus"))):
        editions = load(f"config/{lock}.lock.json")["editions"]
        for key in ids:
            record, = [s for s in editions if s["id"] == key]
            result.append(record)
    return result


def _counties(db, items, paths):
    """Reuse the existing Census and USDA/BLS category and vintage rules.

    The original parser counts SAHIE and LAUS *data* records. Expose physical
    source rows including metadata and headers in the published table instead.
    """
    inputs = {}
    for key, parser in (("saipe-2024", community.saipe), ("sahie-2024", community.sahie),
                        ("laus", community.laus)):
        raw = paths[key].read_bytes()
        values, meta = parser(raw) if key == "laus" else parser(raw, 2024)
        need(all(items[key][k] == v for k, v in meta.items()), "County source drift " + key)
        inputs[items[key]["series"]] = values
    data = []
    for row in community.combine(**inputs):
        area = dict(zip(community.COUNTY_FIELDS, (v if v != "" else None for v in row), strict=True))
        data.append(area)
    db.execute("""
        CREATE TABLE claims_origins_counties AS
        WITH rates AS (SELECT unnest(?::STRUCT(
            year INTEGER, fips VARCHAR, state VARCHAR, county VARCHAR, uninsured_pct DOUBLE,
            poverty_pct DOUBLE, unemployment_pct DOUBLE, uninsured_moe DOUBLE,
            poverty_lower DOUBLE, poverty_upper DOUBLE, sahie_record INTEGER,
            saipe_record INTEGER, laus_record INTEGER)[], recursive:=true))
        SELECT year AS calendar_year, fips, state, county, poverty_pct, uninsured_pct,
               unemployment_pct, poverty_lower, poverty_upper, uninsured_moe,
               saipe_record AS saipe_row, sahie_record + ? AS sahie_row,
               laus_record + 1 AS laus_row
        FROM rates""", [data, items["sahie-2024"]["header_line"]])


def _load(db):
    """Preserve CSV row numbers, leading zeros, and alphanumeric provider codes."""
    items = {s["id"]: s for s in sources()}
    paths = {k: checked(s) for k, s in items.items()}
    _counties(db, items, paths)
    # CMS terminates this edition with one DOS EOF byte. null_padding permits
    # that final short row only. Verify its position before excluding it.
    with paths["hsa"].open("rb") as stream:
        stream.seek(-3, 2)
        need(stream.read() == b"\r\n\x1a", "Unexpected HSA terminator")
    for key in ("hsa", "rel", "pop"):
        db.execute(f"""CREATE TEMP TABLE origin_{key} AS
            SELECT (ordinality+1)::INTEGER AS source_row, * EXCLUDE (ordinality)
            FROM read_csv(?, delim=?, all_varchar=true, header=true, parallel=false,
                          null_padding=?) WITH ORDINALITY""",
                   [str(paths[key]), "|" if key == "rel" else ",", key == "hsa"])
        need(scalar(db, f"SELECT count(*) FROM origin_{key}") == items[key]["rows"] + (key == "hsa"),
             "Unexpected origin row count " + key)
    need(db.execute("""SELECT source_row FROM origin_hsa WHERE medicare_prov_num=chr(26)
                        OR medicare_prov_num IS NULL OR total_cases IS NULL
                        OR total_days_of_care IS NULL OR total_charges IS NULL""").fetchall()
         == [(items["hsa"]["rows"]+2,)], "Malformed HSA source")


def _ranges(db):
    """Apply the original conditional 1–10 sensitivity at the provider-ZIP grain.

    Stream one provider's hidden ZIPs at a time. A ZIP with no eligible county
    has zero mapped mass in every scenario. Suppressed activity stays unknown.
    """
    from pipeline.origins import HIDDEN_MIN, HIDDEN_MAX, scenario_range

    baseline = db.execute("""
        SELECT ccn, mapped_cases, poverty_pct, uninsured_pct, unemployment_pct
        FROM origin_baseline ORDER BY ccn""").fetchall()
    cursor = db.execute("""
        SELECT z.ccn, h.usable_share, h.poverty_pct, h.uninsured_pct, h.unemployment_pct
        FROM claims_origins_zip z JOIN origin_hidden_zip h USING(zip)
        WHERE z.suppressed ORDER BY z.ccn, z.source_row""")
    rows = (row for batch in iter(lambda: cursor.fetchmany(8192), []) for row in batch)
    groups = groupby(rows, key=lambda r: r[0])
    key, group = next(groups, (None, None))
    ranges = []
    for ccn, mass, *means in baseline:
        hidden = []
        if key == ccn:
            hidden = list(group)
            key, group = next(groups, (None, None))
        item = dict(ccn=ccn, hidden_mapped_rows=len(hidden))
        for i, (metric, mean) in enumerate(zip(METRICS, means, strict=True)):
            low = high = None
            if mass:
                # One effective rate and one usable weight per entire ZIP.
                cells = [(row[i+2], row[1]) for row in hidden]
                low, high = scenario_range(mass, mean, cells)
                need(0 <= low <= high + 1e-10 and high <= 100, "Invalid conditional range")
            item[metric+"_min_pct"], item[metric+"_max_pct"] = low, high
        ranges.append(item)
    need(key is None, "Unlinked suppressed ZIP rows")
    db.execute("""
        CREATE TABLE claims_origins_summary AS
        WITH bounds AS (SELECT unnest(?::STRUCT(
            ccn VARCHAR, hidden_mapped_rows INTEGER, poverty_min_pct DOUBLE, poverty_max_pct DOUBLE,
            uninsured_min_pct DOUBLE, uninsured_max_pct DOUBLE, unemployment_min_pct DOUBLE,
            unemployment_max_pct DOUBLE)[], recursive:=true))
        SELECT b.*, r.* EXCLUDE(ccn) FROM origin_baseline b JOIN bounds r USING(ccn)""", [ranges])
    return [HIDDEN_MIN, HIDDEN_MAX]


def _geography_checks(db):
    need(scalar(db, """SELECT count(*)=171480 AND count(DISTINCT relationship_row)=count(*)
                      AND count(DISTINCT (tract,zip))=count(*) FROM claims_origins_tracts"""),
         "Tract relationship fanout")
    need(not scalar(db, """SELECT count(*) FROM claims_origins_tracts
        WHERE part_land NOT BETWEEN 0 AND tract_land
           OR (population IS NULL AND left(tract,2) NOT IN ('60','66','69','78'))"""),
         "Tract land area or population drift")
    need(not scalar(db, """SELECT count(*) FROM (
        SELECT tract FROM claims_origins_tracts GROUP BY tract
        HAVING sum(part_land)>max(tract_land))"""), "Double-counted tract land")
    totals = db.execute("""SELECT count(*), count_if(parts>1), count_if(abs(mass-1)>1e-10)
        FROM (SELECT zip, count(*) AS parts, sum(weight) AS mass
              FROM claims_origins_weights GROUP BY zip)""").fetchone()
    need(totals == (33769, 10177, 0), "Nonconserving ZIP weights")
    need(scalar(db, """SELECT count(*)=3144 AND count(DISTINCT fips)=count(*)
                       FROM claims_origins_counties WHERE calendar_year=2024"""),
         "Missing or duplicated county indicators")
    # Reconcile every source row separately to catch offsetting drops and
    # multiplications, including a ZIP with only partial geographic coverage.
    invalid = scalar(db, """
        WITH allocations AS (
            SELECT source_row, count(*) AS n, count(DISTINCT fips) AS counties,
                   sum(weight) AS total, sum(weight) FILTER (usable) AS mapped,
                   sum(mapped_cases) AS allocated
            FROM claims_origins_contributions GROUP BY source_row)
        SELECT count(*) FROM claims_origins_zip z FULL JOIN allocations a USING(source_row)
        WHERE z.ccn IS NULL OR a.n IS NULL OR n<>greatest(1, counties)
           OR abs(total-1)>1e-10 OR (allocated IS NULL)<>(z.suppressed OR mapped IS NULL)
           OR abs(allocated-z.cases*mapped)>1e-8 OR allocated>z.cases+1e-8""")
    need(not invalid, "Unbalanced ZIP allocation")


def _checks(db):
    z = db.execute("""
        SELECT count(*), count(DISTINCT (ccn,zip)), count(DISTINCT ccn),
               countif(suppressed), count(cases), sum(cases), sum(days), sum(charges)
        FROM claims_origins_zip""").fetchone()
    need(z == (1156701, 1156701, 7535, 1009706, 146995, 13512386, 75731467, 1209817156492),
         "Disclosed volume or ZIP population changed")
    need(not scalar(db, """SELECT count(*) FROM claims_origins_zip
         WHERE NOT regexp_full_match(ccn, '[A-Z0-9]{6}') OR NOT regexp_full_match(zip,'[0-9]{5}')
            OR suppressed<>(cases IS NULL) OR suppressed<>(days IS NULL)
            OR suppressed<>(charges IS NULL) OR cases<11 OR days<0 OR charges<0"""),
         "Invalid HSA identifiers or suppression")
    _geography_checks(db)
    summary = db.execute("""
        SELECT count(*), count(DISTINCT ccn), sum(zip_rows), sum(suppressed_rows), sum(disclosed_rows),
               sum(disclosed_cases), sum(disclosed_days), sum(disclosed_charges),
               count_if(disclosed_rows=0), count_if(mapped_cases>0), count_if(mapped_cases=0),
               sum(mapped_cases), sum(unmapped_cases), sum(hidden_mapped_rows)
        FROM claims_origins_summary""").fetchone()
    need(summary[:8] == (z[2], z[2], z[0], *z[3:]), "Origin summary changed disclosed totals")
    need(summary[8:] == (1125, 6304, 106, 13159336, 353050, 950733), "Origin mapping coverage drift")
    need(not scalar(db, """SELECT count(*) FROM claims_origins_summary
        WHERE last_row-first_row+1<>zip_rows OR zip_rows<>disclosed_rows+suppressed_rows
          OR hidden_mapped_rows>suppressed_rows OR (disclosed_rows=0)<>(disclosed_cases IS NULL)
          OR mapped_share NOT BETWEEN 0 AND 1 OR unmapped_cases<0
          OR abs(mapped_cases+unmapped_cases-disclosed_cases)>1e-8
          OR (coalesce(mapped_cases,0)=0)<>(poverty_pct IS NULL)
          OR (poverty_pct IS NULL)<>(poverty_min_pct IS NULL)"""), "Invalid provider coverage")
    # Independent expectations from the reviewed 2024 origins analysis. This
    # comparison never reads serving assets as analytical inputs.
    for ccn, expected in (
        ("390006", (14036, 450, 441, 13952, 13.238961955666523, 12.77909650279188, 13.343714503862774)),
        ("390270", (10627, 313, 302, 10522, 13.230920824309196, 12.749405882391885, 13.400781043163418)),
    ):
        actual, = db.execute("""
            SELECT disclosed_cases, suppressed_rows, hidden_mapped_rows, mapped_cases,
                   poverty_pct, poverty_min_pct, poverty_max_pct
            FROM claims_origins_summary WHERE ccn=?""", [ccn]).fetchall()
        need(all(isclose(a, b, rel_tol=1e-12) for a, b in zip(actual, expected, strict=True)),
             "Origin estimate changed for " + ccn)
    return dict(calendar_year=2024, zip_rows=z[0], providers=z[2], suppressed_rows=z[3],
                disclosed_rows=z[4], disclosed_cases=z[5], disclosed_days=z[6], disclosed_charges=z[7],
                fully_suppressed=summary[8], with_estimate=summary[9], no_usable_map=summary[10],
                mapped_cases=summary[11], unmapped_cases=summary[12], hidden_mapped_rows=summary[13],
                zctas=33769, split_zctas=10177)


def build(db):
    """Materialize the six origin tables on the caller's private connection."""
    db.execute("SET threads=1")
    _load(db)
    db.execute((ROOT / "warehouse/claims_origins.sql").read_text(encoding="utf-8"))
    limits = _ranges(db)
    return dict(_checks(db), scenario_cases_per_hidden_zip=limits)
