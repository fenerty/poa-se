"""Rebuild the dated CMS hospital directory from exactly two official archive snapshots."""

import argparse
import csv
import io
import json
import re
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path

if __package__:
    from .capture import digest, save
else:
    from capture import digest, save

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/historical.lock.json")
RAW = Path("data/raw/historical")
OUTPUT = RAW / "providers.csv"
DATES = ("2024-10-30", "2025-04-30")
ARCHIVE = "https://data.cms.gov/provider-data/sites/default/files/dataset-archives/theme/hospitals/"
MEMBER = "Hospital_General_Information.csv"
INPUT_FIELDS = ("Facility ID", "Facility Name", "Address", "City/Town", "State", "ZIP Code")
FIELDS = ("ccn", "name", "address", "city", "state", "zip", "source_record", "as_of", "source")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate(lock):
    require(tuple(e["as_of"] for e in lock["editions"]) == DATES, "Unexpected historical snapshots")
    for e in lock["editions"]:
        stamp = e["as_of"]
        filename = f"hospitals_{stamp}.zip"
        m = e["member"]
        require(e["id"] == f"cms-hgi-{stamp}" and e["publisher_date"] == stamp
                and e["url"] == ARCHIVE + filename and e["path"] == (RAW / filename).as_posix()
                and 0 < e["bytes"] < 25_000_000 and datetime.fromisoformat(e["captured_at"]).tzinfo == UTC,
                f"Unexpected archive details for {stamp}")
        require(m["name"] == MEMBER and m["encoding"] == "utf-8-sig"
                and m["path"] == (RAW / f"directory_{stamp}.csv").as_posix()
                and 0 < m["bytes"] < 3_000_000, f"Unexpected CSV details for {stamp}")
    require(lock["output"]["path"] == OUTPUT.as_posix()
            and lock["output"]["columns"] == list(FIELDS), "Unexpected directory output")


def verified(data, entry):
    require(len(data) == entry["bytes"] and digest(data) == entry["sha256"],
            f"Size or SHA-256 mismatch for {entry['path']}")


def extract(data, entry):
    verified(data, entry)
    member = entry["member"]
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        require(archive.namelist().count(MEMBER) == 1, "Expected one hospital directory member")
        require(archive.getinfo(MEMBER).file_size == member["bytes"], "Wrong directory member size")
        result = archive.read(MEMBER)
    verified(result, member)
    return result


def normalize(snapshots):
    """Keep original order within each edition and one record per edition and CCN."""
    stream = io.StringIO(newline="")
    write = csv.writer(stream, lineterminator="\n").writerow
    write(FIELDS)
    all_ccns = set()
    count = 0
    for entry, data in snapshots:
        seen = set()
        rows = csv.DictReader(io.StringIO(data.decode(entry["member"]["encoding"]), newline=""), strict=True)
        require(tuple(rows.fieldnames[:6]) == INPUT_FIELDS, "Unexpected directory field names")
        for n, row in enumerate(rows, 1):
            require(None not in row and None not in row.values(), f"Malformed directory row {n}")
            fields = [row[key].strip() for key in INPUT_FIELDS]
            ccn = fields[0]
            require(all(fields) and re.fullmatch("[0-9A-Z]{6}", ccn)
                    and re.fullmatch("[A-Z]{2}", fields[4]) and re.fullmatch("[0-9]{5}", fields[5]),
                    f"Invalid identity in {entry['id']} row {n}")
            require(ccn not in seen, f"Duplicate CCN {ccn} in {entry['id']}")
            seen.add(ccn)
            write([*fields, str(n), entry["as_of"], entry["id"]])
        require(len(seen) == entry["rows"], f"Wrong row count for {entry['id']}")
        count += len(seen)
        all_ccns.update(seen)
    return stream.getvalue().encode(), {"rows": count, "unique_ccns": len(all_ccns)}


def download(entry):
    with urllib.request.urlopen(entry["url"], timeout=90) as response:
        require(response.status == 200 and response.geturl() == entry["url"], "Unexpected CMS response")
        return response.read(entry["bytes"] + 1)


def run(*, fetch=False, verify=False):
    require(not (fetch and verify), "--verify is offline")
    lock = json.loads((ROOT / LOCK).read_bytes())
    validate(lock)
    pending, snapshots = {}, []
    for entry in lock["editions"]:
        path = ROOT / entry["path"]
        if fetch and not path.exists():
            archive = pending[path] = download(entry)
        else:
            archive = path.read_bytes()
        data = extract(archive, entry)
        snapshots.append((entry, data))
        path = ROOT / entry["member"]["path"]
        if verify or path.exists():
            verified(path.read_bytes(), entry["member"])
        else:
            pending[path] = data
    normalized, counts = normalize(snapshots)
    require(counts == lock["counts"], "Historical directory counts differ")
    verified(normalized, lock["output"])
    target = ROOT / OUTPUT
    if verify or target.exists():
        verified(target.read_bytes(), lock["output"])
    else:
        pending[target] = normalized
    for path, data in pending.items():
        save(path, data)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--fetch", action="store_true", help="restore missing official ZIPs")
    group.add_argument("--verify", action="store_true", help="verify all files offline, without writing")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
