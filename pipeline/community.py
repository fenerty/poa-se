"""Pin county estimates and map cost reports by reported state, county and file year."""
import argparse
import csv
import io
import json
import re
import urllib.request
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from .capture import digest, save
else:
    from capture import digest, save


ROOT = Path(__file__).resolve().parents[1]
RAW = Path("data/raw/community")
LOCK = Path("config/community.lock.json")
OUTPUT = RAW / "counties.csv"
PROVIDERS = RAW / "providers.csv"
YEARS = range(2011, 2025)
COUNTY_FIELDS = ("year fips state county uninsured_pct poverty_pct unemployment_pct "
                 "uninsured_moe poverty_lower poverty_upper sahie_record saipe_record laus_record").split()
REPORT_FIELDS = "file_year report_id ccn state county".split()
PROVIDER_FIELDS = REPORT_FIELDS + "year fips status reason".split()
CENSUS = "https://www2.census.gov/programs-surveys"
LAUS = ("https://ers.usda.gov/media/30485/employment-unemployment-and-labor-force-estimates-"
        "for-the-united-states-states-and-counties-2000-25.csv?v=12854")


def resources():
    for y in YEARS:
        f = f"est{y % 100:02}all.txt"
        yield "saipe", y, RAW / f, f"{CENSUS}/saipe/datasets/{y}/{y}-state-and-county/{f}"
        f = f"sahie-{y}-csv.zip"
        yield "sahie", y, RAW / f, f"{CENSUS}/sahie/datasets/time-series/estimates-acs/{f}"
    yield "laus", None, RAW / "laus-2000-25.csv", LAUS


def check(data, item):
    if len(data) != item["bytes"] or digest(data) != item["sha256"]:
        raise ValueError(f"Size or SHA-256 mismatch for {item['path']}")


def load(item, path, url, fetch):
    if item["path"] != path.as_posix() or item["url"] != url:
        raise ValueError(f"Unexpected location for {path}")
    if fetch and not (ROOT / path).exists():
        request = urllib.request.Request(url, headers={
            "User-Agent": "MarginOfCare/1.0 (US public hospital county data research)"})
        with urllib.request.urlopen(request, timeout=90) as response:
            data = response.read(item["bytes"] + 1)
        check(data, item)
        save(ROOT / path, data)
    data = (ROOT / path).read_bytes()
    check(data, item)
    return data


def pct(raw):
    value = raw.strip()
    if value in (".", ""):
        return ""
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value) or not 0 <= float(value) <= 100:
        raise ValueError(f"Invalid county percent {raw!r}")
    return value


def put(table, year, fips, row):
    if (not re.fullmatch(r"\d{5}", fips) or fips.endswith("000")
            or (year, fips) in table):
        raise ValueError(f"Invalid or duplicate county key {year}/{fips}")
    table[year, fips] = row


def saipe(data, year):
    """State and county fixed-width files. National and state totals have county 000."""
    table = {}
    lines = data.decode("ascii").splitlines()
    for record, row in enumerate(lines, 1):
        if len(row) != 264 or row[242:254].lower() != f"est{year % 100:02}all.txt":
            raise ValueError(f"Unexpected SAIPE layout or vintage at {year}/{record}")
        fips = row[:2] + row[3:6].strip().zfill(3)
        if fips.endswith("000"):
            continue
        state, county = row[239:241], row[193:238].strip()
        value, low, high = pct(row[34:38]), pct(row[39:43]), pct(row[44:48])
        if (not re.fullmatch("[A-Z]{2}", state) or not county
                or (any((low, value, high)) and not (low and value and high
                    and float(low) <= float(value) <= float(high)))):
            raise ValueError(f"Unexpected SAIPE county or interval at {year}/{record}")
        put(table, year, fips, (state, county, value, low, high, record))
    return table, {"rows": len(lines), "county_rows": len(table), "encoding": "ascii"}


def sahie(data, year):
    """Use the overall under-65 row, with the 2013 updated vintage only."""
    table, records = {}, 0
    member = f"sahie_{year}.csv"
    with zipfile.ZipFile(io.BytesIO(data)) as archive, archive.open(member) as src:
        for header, line in enumerate(src, 1):
            if line.startswith(b"year,version,"):
                break
        else:
            raise ValueError(f"Missing SAHIE header for {year}")
        if (not line.startswith(b"year,version,statefips,countyfips,geocat,agecat,racecat,sexcat,iprcat,")
                or line.split(b",")[15:17] != [b"PCTUI", b"pctui_moe"]):
            raise ValueError(f"Unexpected SAHIE layout for {year}")
        for records, line in enumerate(src, 1):
            # Fixed category codes and unquoted fields in the Census data section.
            if b",50,0,0,0,0," not in line:
                continue
            row = line.decode("ascii").split(",")
            if row[4:9] != ["50", "0", "0", "0", "0"]:
                continue
            if len(row) < 25:
                raise ValueError(f"Truncated SAHIE record at {year}/{records}")
            if row[0] != str(year) or row[1].strip() != ("Updated" if year == 2013 else ""):
                raise ValueError(f"Unexpected SAHIE year or version at {year}/{records}")
            fips = row[2] + row[3]
            value, moe = pct(row[15]), pct(row[16])
            if fips == "15005":  # Kalawao, explicitly missing per the SAHIE file notes.
                value = moe = ""
            put(table, year, fips, (value, moe, records, row[24].strip()))
    return table, {"rows": records, "county_rows": len(table), "member": member,
                   "header_line": header, "encoding": "ascii (selected rows)"}


def laus(data):
    """Annual unemployment rates in the ERS redistribution of BLS LAUS."""
    table, records = {}, 0
    for records, row in enumerate(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))), 1):
        if row["Area_Type"] != "050" or row["Variable_Name"] != "UnemploymentRate":
            continue
        year = int(row["Year"])
        if year not in YEARS:
            continue
        if row["Unit"] != "Percent":
            raise ValueError(f"Unexpected LAUS unit at {records}")
        put(table, year, row["FIPStxt"], (pct(row["Value"]), records, row["State"]))
    return table, {"rows": records, "county_rows": len(table), "encoding": "utf-8-sig"}


def read_counties(editions, fetch):
    items = {(item["series"], item["year"]): item for item in editions}
    expected = {(series, year) for series, year, *_ in resources()}
    if len(items) != len(editions) or items.keys() != expected:
        raise ValueError("Unexpected set of community editions")
    tables = {"saipe": {}, "sahie": {}, "laus": {}}
    metadata = []
    for series, year, path, url in resources():
        item = items[series, year]
        data = load(item, path, url, fetch)
        if series == "laus":
            rows, details = laus(data)
        else:
            rows, details = (saipe if series == "saipe" else sahie)(data, year)
        if not rows:
            raise ValueError(f"Empty community edition at {path}")
        tables[series].update(rows)
        metadata.append({**item, **details})
    return combine(**tables), metadata


def combine(saipe, sahie, laus):
    if saipe.keys() != sahie.keys():
        raise ValueError(f"Census county keys disagree: {sorted(saipe.keys() ^ sahie.keys())[:20]}")
    rows = []
    for year, fips in sorted(saipe):
        state, county, poverty, low, high, p_record = saipe[year, fips]
        uninsured, moe, h_record, full_name = sahie[year, fips]
        labor, l_record, labor_state = laus.get((year, fips), ("", "", state))
        if state != labor_state:
            raise ValueError(f"LAUS state mismatch at {year}/{fips}")
        if len(county) == 45 and full_name.startswith(county):
            county = full_name
        rows.append((year, fips, state, county, uninsured, poverty, labor, moe,
                     low, high, h_record, p_record, l_record))
    return rows

def canonical(name):
    """Ignore only punctuation, spacing, case and the Saint abbreviation."""
    value = re.sub(r"\bSAINT\b", "ST", (name or "").upper())
    return re.sub(r"[\s.'\-]", "", value)


SUFFIX = re.compile(r" (?:CITY AND BOROUGH|BOROUGH|MUNICIPALITY|CENSUS AREA|"
                    r"PLANNING REGION|PARISH|COUNTY|CITY)$", re.I)
CT_OLD = {"FAIRFIELD", "HARTFORD", "LITCHFIELD", "MIDDLESEX", "NEWHAVEN",
          "NEWLONDON", "TOLLAND", "WINDHAM"}


def county_index(rows):
    index = defaultdict(set)
    for year, fips, state, name, *_ in rows:
        names = {name, SUFFIX.sub("", name)}
        if fips == "11001":
            names.add("DC")
        for alias in names:
            index[year, state, canonical(alias)].add(fips)
    return index


def crosswalk(counties, reports):
    index = county_index(counties)
    states = {(year, state) for year, _, state, *_ in counties}
    links, seen = [], set()
    for report in reports:
        year, report_id, ccn, state, county = report
        if not report_id or (year, report_id) in seen:
            raise ValueError(f"Missing or duplicate report key {year}/{report_id}")
        seen.add((year, report_id))
        label = canonical(county)
        candidates = index.get((year, state, label), ())
        fips = ""
        if (year, state) not in states:
            reason = "outside_county_universe"
        elif not label:
            reason = "missing_county"
        elif len(candidates) > 1:
            reason = "ambiguous_county"
        elif len(candidates) == 1:
            fips, = candidates
            reason = "unique_state_county_year"
        elif state == "CT" and year >= 2022 and label.removesuffix("COUNTY") in CT_OLD:
            reason = "legacy_ct_county"
        else:
            reason = "no_exact_county"
        links.append((*report, year, fips, "matched" if fips else "unmatched", reason))
    return links


def as_csv(columns, rows):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def report_input():
    import duckdb

    active = (ROOT / "site/release.js").read_text(encoding="utf-8")
    release = json.loads(active.split("=", 1)[1].strip().removesuffix(";"))["id"]
    if not re.fullmatch("[a-f0-9]{16}", release):
        raise ValueError("Invalid CMS release identifier")
    path = Path("data/releases") / release / "reports.parquet"
    with duckdb.connect() as db:
        reports = db.execute("SELECT file_year, report_id, ccn, state, county "
                             "FROM read_parquet(?) ORDER BY file_year, report_id",
                             [str(ROOT / path)]).fetchall()
    # Pin sorted input values, independent of Parquet writer or compression version.
    return reports, {"path": path.as_posix(), "release": release, "columns": REPORT_FIELDS,
                     "rows": len(reports), "projection_sha256": digest(as_csv(REPORT_FIELDS, reports))}


def diagnostics(counties, links):
    annual = {}
    for year in YEARS:
        areas = [r for r in counties if r[0] == year]
        reports = [r for r in links if r[0] == year]
        annual[str(year)] = {
            "counties": len(areas), "uninsured": sum(bool(r[4]) for r in areas),
            "poverty": sum(bool(r[5]) for r in areas),
            "unemployment": sum(bool(r[6]) for r in areas),
            "reports": len(reports), "matched": sum(bool(r[6]) for r in reports),
            "reasons": dict(sorted(Counter(r[-1] for r in reports).items())),
        }
    return {"county_years": len(counties), "reports": len(links),
            "matched": sum(bool(r[6]) for r in links), "annual": annual}


def build(cfg, *, fetch=False):
    reports, report_meta = report_input()
    counties, editions = read_counties(cfg["editions"], fetch)
    links = crosswalk(counties, reports)
    outputs = {}
    result = {"editions": editions, "cms": report_meta, "counts": diagnostics(counties, links)}
    for key, path, columns, rows in (("output", OUTPUT, COUNTY_FIELDS, counties),
                                     ("providers", PROVIDERS, PROVIDER_FIELDS, links)):
        data = as_csv(columns, rows)
        result[key] = {"path": path.as_posix(), "columns": columns, "rows": len(rows),
                       "bytes": len(data), "sha256": digest(data)}
        outputs[path] = data
    return result, outputs


def run(*, fetch=False, verify=False):
    if fetch and verify:
        raise ValueError("--verify is offline")
    cfg = json.loads((ROOT / LOCK).read_bytes())
    calculated, outputs = build(cfg, fetch=fetch)
    if cfg != calculated:
        raise ValueError("County estimates or report links differ from the reviewed lock")
    for path, data in outputs.items():
        if not verify:
            save(ROOT / path, data)
        if (ROOT / path).read_bytes() != data:
            raise ValueError(f"Unexpected contents in {path}")
    return calculated["counts"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Restore missing locked sources")
    mode.add_argument("--verify", action="store_true", help="Recompute and check local files offline")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))


