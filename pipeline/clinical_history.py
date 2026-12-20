"""Rebuild one observation per CCN, heart failure measure and published window."""

import argparse
import csv
import io
import json
import re
import urllib.request
import zipfile
from collections import Counter
from datetime import datetime
from functools import lru_cache
from pathlib import Path

if __package__:
    from . import outcomes
    from .capture import digest, save
else:
    import outcomes
    from capture import digest, save


ROOT = Path(__file__).resolve().parents[1]
RAW = Path("data/raw/clinical_history")
LOCK = Path("config/clinical_history.lock.json")
OUTPUT = RAW / "measures.csv"
MIRROR = "https://sacarny.com/public-files/hospital-compare/latest/hospital-compare-source.zip"
ARCHIVE = "https://data.cms.gov/provider-data/sites/default/files/dataset-archives/theme/hospitals/"
MORT, READM = "MORT_30_HF", "READM_30_HF"
LEGACY = {"Heart Failure Death (Mortality) Rates": MORT, "Heart Failure Readmission Rates": READM}
FIELDS = [*outcomes.FIELDS, "released", "pandemic", "population", "flags", "member"]


def require(ok, error):
    if not ok:
        raise ValueError(error)


@lru_cache(maxsize=256)
def iso(text):
    return datetime.strptime(text, "%m/%d/%Y").date().isoformat()


def period(year, measure):
    # The 2021 archive reports an explicitly shortened window ending 1 December 2019.
    start = year - (2 if year == 2025 and measure == READM else 3)
    return f"{start}-07-01", "2019-12-01" if year == 2020 else f"{year}-06-30"


def flags(year, measure):
    tags = []
    if year <= 2016:
        tags.append("mirror")
    if year <= 2012:
        tags.append("legacy")
    if year == 2011 and measure == READM:
        tags.append("readm_before_planned_exclusion")
    if year == 2020:
        tags.append("shortened")
    if year in (2021, 2022):
        tags.append("claims_gap")
    if year >= 2021:
        tags.append("phe_overlap")
    if year == 2025:
        tags.append("no_intervals")
    if year == 2025 and measure == READM:
        tags.append("ma_two_year")
    return "|".join(tags)


def number(raw, *, count=False):
    text = raw.strip()
    if text in ("", "N/A", "Not Available", "Not Applicable"):
        return ""
    require(re.fullmatch(r"\d+(?:\.0+)?" if count else r"\d+(?:\.\d+)?", text)
            and (count or float(text) <= 100), f"Unexpected clinical value {text!r}")
    return text.split(".")[0] if count else text


def member_bytes(z, item):
    filename = item["name"]
    require(z.namelist().count(filename) == 1 and z.getinfo(filename).file_size == item["bytes"]
            and item["bytes"] < 40_000_000, f"Unexpected archive member {filename}")
    raw = z.read(filename)
    require(digest(raw) == item["sha256"], f"Member digest mismatch for {filename}")
    return raw


def period_table(raw, year):
    rows = csv.DictReader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline=""), strict=True)
    found = {}
    for index, r in enumerate(rows, 1):
        code = r["msr_cd"].replace("-", "_")
        if code in (MORT, READM):
            dates = iso(r["msr_strt_dt"]), iso(r["msr_end_dt"])
            require(code not in found and dates == period(year, code), f"Unexpected {year} dates for {code}")
            found[code] = index
    require(set(found) == {MORT, READM}, f"Missing historical dates for {year}")
    return found


def observations(raw, edition, item):
    """Source rows retain the original ordinal before any measure selection."""
    year = item["period_key"]
    rows = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline=""), strict=True)
    header = next(rows)
    require(len(set(header)) == len(header), "Repeated hospital outcome field")

    def col(*choices):
        selected, = [header.index(k) for k in choices if k in header]
        return selected

    ccn = col("Facility ID", "Provider ID", "Provider Number")
    name = col("Facility Name", "Hospital Name")
    state = header.index("State") if "State" in header else None
    score = col("Score", "Mortality_Readm Rate", "Mortality_Readm_Compl_Rate")
    denom = col("Denominator") if "Denominator" in header else col("Number of Patients")
    lo = col("Lower Estimate", "Lower Mortality_Readm Estimate")
    hi = col("Higher Estimate", "Upper Mortality_Readm Estimate")
    note = col("Footnote")
    comparison = col("Compared to National", "Comparison to National Rate")
    if year <= 2012:
        measure = col("Measure Name")
    else:
        measure = col("Measure ID")
        start = col("Start Date", "Measure Start Date")
        stop = col("End Date", "Measure End Date")
    seen = set()
    selected = set()
    for n, row in enumerate(rows, 1):
        require(len(row) == len(header), f"Bad CSV field count in {item['name']} row {n}")
        code = LEGACY.get(row[measure]) if year <= 2012 else row[measure]
        if code not in (MORT, READM):
            continue
        begin, end = period(year, code)
        if year > 2012:
            require((iso(row[start]), iso(row[stop])) == (begin, end), f"Unexpected {code} collection dates")
        provider = row[ccn].strip().strip("'")
        require(re.fullmatch("[0-9A-Z]{6}", provider) and (provider, code) not in seen,
                f"Bad or duplicate CCN {provider} for {code}")
        seen.add((provider, code))
        selected.add(code)
        rate, total = number(row[score]), number(row[denom], count=True)
        low, high = number(row[lo]), number(row[hi])
        require(not rate or (total and int(total) > 0), f"Missing {provider} case count")
        require(bool(low) == bool(high), f"Partial interval for {provider}")
        if low:
            require(rate and float(low) <= float(rate) <= float(high), f"Invalid interval for {provider}")
        # Keep original text and identifier lists, trimming explanatory text after a single footnote code.
        footnote = row[note].strip().split(" - ", 1)[0]
        yield [provider, code, begin, end, rate, total, low, high, footnote,
               "reported" if rate else "unavailable", n, edition["id"], row[name],
               row[state] if state is not None else "", row[comparison], edition["publisher_date"] or "",
               int(year >= 2020), "FFS_MA" if code == READM and year == 2025 else "FFS",
               flags(year, code), item["name"]]
    require(selected == set(item["measures"]), f"Unexpected heart failure measures in {item['name']}")


def rows_for(edition, raw):
    if edition["kind"] == "current":
        item = {"name": "", "period_key": 2025, "measures": [edition["measure"]]}
        yield from observations(raw, edition, item)
        return
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for m in edition["members"]:
            if "date_table" in m:
                extra = m["date_table"]
                locators = period_table(member_bytes(z, extra), m["period_key"])
                require(locators == extra["records"], "Date record locators changed")
            elif m["period_key"] <= 2012:
                raise ValueError("Missing historical date table")
            yield from observations(member_bytes(z, m), edition, m)


def check_entry(entry, latest):
    path = Path(entry["path"])
    if entry["kind"] == "current":
        require(entry in [{**e, "kind": "current"} for e in latest], "Clinical endpoints changed")
    else:
        url = entry["url"]
        require(path == RAW / url.split("/")[-1] and 0 < entry["bytes"] < 50_000_000, "Unexpected ZIP")
        if entry["kind"] == "mirror":
            require(url == MIRROR and entry["publisher_date"] is None, "Unexpected research archive")
        else:
            require(entry["kind"] == "cms" and url == ARCHIVE + f"hospitals_{entry['publisher_date']}.zip"
                    and re.fullmatch(r"\d{4}-\d{2}-\d{2}", entry["publisher_date"]), "Unexpected CMS archive")
    return ROOT / path


def download(entry):
    with urllib.request.urlopen(entry["url"], timeout=120) as response:
        require(response.status == 200 and response.geturl() == entry["url"], "Unexpected source response")
        return response.read(entry["bytes"] + 1)


def compile_history(editions, *, fetch=False):
    latest = json.loads((ROOT / outcomes.LOCK).read_bytes())["editions"]
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(FIELDS)
    periods = {}
    observations_count = Counter()
    distinct = set()
    for entry in editions:
        path = check_entry(entry, latest)
        restore = fetch and not path.exists()
        data = download(entry) if restore else path.read_bytes()
        require(len(data) == entry["bytes"] and digest(data) == entry["sha256"], f"Bad input at {entry['id']}")
        for row in rows_for(entry, data):
            provider, measure, start, end, rate = row[:5]
            key = (measure, start, end)
            if key not in periods:
                periods[key] = dict(measure=measure, begin=start, end=end, source=entry["id"],
                                    rows=0, reported=0, unflagged=0, intervals=0)
            p = periods[key]
            require(p["source"] == entry["id"] and (*key, provider) not in distinct, "Repeated outcome window")
            distinct.add((*key, provider))
            p["rows"] += 1
            p["reported"] += bool(rate)
            p["unflagged"] += bool(rate) and not row[8]
            p["intervals"] += bool(row[6])
            observations_count[entry["id"]] += 1
            writer.writerow(row)
        if restore:
            save(path, data)
    expected = {(m, *period(y, m)) for y in range(2011, 2026) for m in (MORT, READM)}
    require(set(periods) == expected, "Unexpected clinical period coverage")
    return buffer.getvalue().encode(), dict(rows=len(distinct), periods=sorted(periods.values(),
        key=lambda r: (r["end"], r["measure"])), by_source=dict(observations_count))


def run(*, fetch=False, verify=False):
    require(not (fetch and verify), "--verify is offline")
    lock = json.loads((ROOT / LOCK).read_bytes())
    output = lock["output"]
    require(output["path"] == OUTPUT.as_posix() and output["columns"] == FIELDS, "Unexpected panel schema")
    data, stats = compile_history(lock["editions"], fetch=fetch)
    require(stats == lock["counts"] and stats["rows"] == output["rows"], "Clinical coverage changed")
    require(len(data) == output["bytes"] and digest(data) == output["sha256"], "Clinical extract changed")
    if not verify:
        save(ROOT / OUTPUT, data)
    require((ROOT / OUTPUT).read_bytes() == data, "Local clinical history differs from lock")
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="check the retained panel offline without writing")
    mode.add_argument("--fetch", action="store_true", help="restore missing pinned source bytes")
    counts = run(**vars(parser.parse_args()))
    print(f"Verified {counts['rows']:,} clinical rows across {len(counts['periods'])} measure windows.")
