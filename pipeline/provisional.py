"""Verify a pinned FY2025 HCRIS snapshot and extract only report identity and period evidence."""

import argparse
import csv
import hashlib
import io
import json
import re
import urllib.request
import zipfile
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

if __package__:
    from .capture import digest, save
else:
    from capture import digest, save

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/provisional.lock.json")
RAW = Path("data/raw/provisional")
ZIP = RAW / "HOSP10FY2025.ZIP"
OUTPUT = RAW / "reports.csv"
URL = "https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2025.ZIP"
RPT = "HOSP10_2025_rpt.csv"
ALPHA = "HOSP10_2025_alpha.csv"
# Form CMS-2552-10, S-2 Part I. Row and column codes include two subscript digits.
CELLS = {
    ("00300", "00100"): "name",
    ("00100", "00100"): "address",
    ("00200", "00100"): "city",
    ("00200", "00200"): "state",
    ("00200", "00300"): "zip",
    ("00300", "00200"): "ccn",
    ("02000", "00100"): "begin",
    ("02000", "00200"): "end",
}
FIELDS = ["ccn", "begin", "end", "report", "record", "name", "address", "city", "state", "zip",
          "status", *(f"{k}_record" for k in CELLS.values())]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate(lock):
    edition, = lock["editions"]
    require(edition["url"] == URL and edition["path"] == ZIP.as_posix()
            and edition["id"] == "cms-hcris-fy2025" and edition["year"] == 2025
            and edition["as_of"] == "2026-09-30" and edition["publisher_date"] == "2026-10-06"
            and datetime.fromisoformat(edition["captured_at"]).tzinfo == UTC
            and 0 < edition["bytes"] < 100_000_000, "Unexpected HCRIS archive")
    for field, filename, limit in [("rpt", RPT, 1_000_000), ("alpha", ALPHA, 120_000_000)]:
        item = edition[field]
        require(item["name"] == filename and 0 < item["bytes"] < limit, f"Unexpected {field} member")
    require(lock["output"]["path"] == OUTPUT.as_posix() and lock["output"]["columns"] == FIELDS,
            "Unexpected HCRIS output")
    return edition


def read_member(archive, item):
    name = item["name"]
    require(archive.namelist().count(name) == 1, f"Missing or repeated {name}")
    require(archive.getinfo(name).file_size == item["bytes"], f"Size mismatch in {name}")
    data = archive.read(name)
    require(digest(data) == item["sha256"], f"SHA-256 mismatch in {name}")
    rows = csv.reader(io.TextIOWrapper(io.BytesIO(data), encoding="ascii", newline=""), strict=True)
    count = 0
    for count, row in enumerate(rows, 1):
        yield count, row
    require(count == item["rows"], f"Row count mismatch in {name}")


def normalize(archive, edition):
    reports = {}
    periods, statuses = set(), Counter()
    full_year = 0
    for n, row in read_member(archive, edition["rpt"]):
        require(len(row) == 18, f"Expected 18 fields in RPT row {n}")
        report, ccn, status = row[0], row[2], row[4]
        begin, end = [datetime.strptime(s, "%m/%d/%Y").date() for s in row[5:7]]
        require(report.isdigit() and report not in reports and re.fullmatch("[A-Z0-9]{6}", ccn)
                and status in {"1", "2", "3", "4", "5"}, f"Invalid RPT key or status at row {n}")
        require(date(2024, 10, 1) <= begin <= date(2025, 9, 30) and begin <= end,
                f"Unexpected FY2025 fiscal period at RPT row {n}")
        require((ccn, begin, end) not in periods, f"Repeated provider-period at RPT row {n}")
        periods.add((ccn, begin, end))
        statuses[status] += 1
        full_year += (end - begin).days + 1 in (365, 366)
        reports[report] = dict(report=report, ccn=ccn, status=status, begin=begin.isoformat(),
                               end=end.isoformat(), record=n)

    for n, row in read_member(archive, edition["alpha"]):
        require(len(row) == 5, f"Expected 5 fields in ALPHA row {n}")
        report, worksheet, line, column, value = row
        if worksheet != "S200001" or (line, column) not in CELLS:
            continue
        key = CELLS[line, column]
        require(report in reports, f"Missing RPT parent at ALPHA row {n}")
        provider = reports[report]
        locator = key + "_record"
        value = value.strip()
        require(value and locator not in provider, f"Blank or repeated {key} at ALPHA row {n}")
        if key in ("begin", "end"):
            value = datetime.strptime(value, "%m/%d/%Y").date().isoformat()
        if key in ("ccn", "begin", "end"):
            require(value == provider[key], f"RPT and S-2 disagree on {key} for {report}")
        else:
            provider[key] = value
        provider[locator] = n

    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    rpt_only = 0
    for provider in reports.values():
        require(all(f"{key}_record" in provider for key in ("ccn", "name", "address", "city", "state", "zip"))
                and re.fullmatch("[A-Z]{2}", provider["state"])
                and re.fullmatch(r"[0-9]{5}(?:-(?:[0-9]{4})?)?", provider["zip"]),
                f"Incomplete S-2 identity in {provider['report']}")
        require(("begin_record" in provider) == ("end_record" in provider),
                f"Partial S-2 dates in {provider['report']}")
        rpt_only += "begin_record" not in provider
        writer.writerow(provider)
    counts = dict(rows=len(reports), unique_ccns=len({r["ccn"] for r in reports.values()}),
                  full_year=full_year, rpt_dates_only=rpt_only, status=dict(sorted(statuses.items())))
    return out.getvalue().encode(), counts


def download(edition):
    with urllib.request.urlopen(URL, timeout=120) as response:
        require(response.status == 200 and response.geturl() == URL, "Unexpected HCRIS response")
        return response.read(edition["bytes"] + 1)


def run(*, fetch=False, verify=False):
    require(not (fetch and verify), "--verify is offline")
    lock = json.loads((ROOT / LOCK).read_bytes())
    edition = validate(lock)
    source, output = ROOT / ZIP, ROOT / OUTPUT
    pending = download(edition) if fetch and not source.exists() else None
    with (io.BytesIO(pending) if pending is not None else source.open("rb")) as stream:
        require(stream.seek(0, 2) == edition["bytes"], "HCRIS ZIP size mismatch")
        stream.seek(0)
        require(hashlib.file_digest(stream, "sha256").hexdigest() == edition["sha256"],
                "HCRIS ZIP digest mismatch")
        with zipfile.ZipFile(stream) as archive:
            data, stats = normalize(archive, edition)
    require(stats == lock["counts"] and stats["rows"] == edition["rows"] == lock["output"]["rows"],
            "Unexpected HCRIS counts")
    require(len(data) == lock["output"]["bytes"] and digest(data) == lock["output"]["sha256"],
            "HCRIS output fingerprint changed")
    if verify or output.exists():
        require(output.read_bytes() == data, "HCRIS report extract mismatch")
    if pending is not None:
        save(source, pending)
    if not verify and not output.exists():
        save(output, data)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="verify all local files without writing")
    mode.add_argument("--fetch", action="store_true", help="restore a missing ZIP before extracting")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
