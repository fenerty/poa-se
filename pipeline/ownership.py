"""Reproduce the CMS Hospital CHOW organization events from the locked edition."""
import argparse
import csv
import io
import json
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path

if __package__:
    from .capture import digest, get, save
else:
    from capture import digest, get, save


ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/ownership.lock.json")
RAW = Path("data/raw/ownership/Hospital_CHOW_2026.09.29.csv")
OUTPUT = RAW.with_name("events.csv")
URL = ("https://data.cms.gov/sites/default/files/2026-10/"
       "f94c78c7-c3b0-4935-bc54-a1f4126703c0/" + RAW.name)
EDITION = "2026-09-29"
TYPES = {"AM": "ACQUISITION/MERGER", "CH": "CHANGE OF OWNERSHIP", "CO": "CONSOLIDATION"}
PARTY = {"ccn": "CCN", "name": "ORGANIZATION NAME", "dba": "DOING BUSINESS AS NAME",
         "enrollment_id": "ENROLLMENT ID", "associate_id": "ASSOCIATE ID",
         "npi": "NPI", "state": "ENROLLMENT STATE"}
FIELDS = ["effective_date", "transaction_code", "transaction_type",
          *(f"{side}_{key}" for side in ("buyer", "seller") for key in PARTY), "source_record"]
SIDE_COLUMNS = ["ENROLLMENT ID", "ENROLLMENT STATE", "PROVIDER TYPE CODE", "PROVIDER TYPE TEXT",
                "NPI", "MULTIPLE NPI FLAG", "CCN", "ASSOCIATE ID", "ORGANIZATION NAME",
                "DOING BUSINESS AS NAME"]
HEADER = [*(f"{key} - BUYER" for key in SIDE_COLUMNS),
          "CHOW TYPE CODE", "CHOW TYPE TEXT", "EFFECTIVE DATE",
          *(f"{key} - SELLER" for key in SIDE_COLUMNS)]


def party(row, side, number):
    values = {key: row[f"{name} - {side}"] for key, name in PARTY.items()}
    # Specialty identifiers and enrollment suffixes can exceed six characters.
    # Keep the original identifier intact, including any leading zeroes.
    patterns = {"ccn": "[0-9A-Z]{6,9}", "enrollment_id": "[A-Z0-9]{15}",
                "associate_id": "[0-9]{10}", "npi": "(?:[0-9]{10})?", "state": "[A-Z]{2}"}
    for key, pattern in patterns.items():
        if not re.fullmatch(pattern, values[key]):
            raise ValueError(f"Invalid {side} {key} on data record {number}")
    if not values["name"].strip():
        raise ValueError(f"Missing {side} organization on data record {number}")
    return values


def normalize(data):
    """One row per original transaction record, with both organization roles intact."""
    rows = csv.DictReader(io.StringIO(data.decode("cp1252"), newline=""), strict=True)
    if rows.fieldnames != HEADER:
        raise ValueError("Unexpected CMS Hospital CHOW schema")
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    dates, ids = set(), set()
    counts = Counter({code: 0 for code in TYPES})
    same = Counter({code: 0 for code in TYPES})
    for n, row in enumerate(rows, 1):
        if None in row or None in row.values():
            raise ValueError(f"Wrong field count on data record {n}")
        code, kind = row["CHOW TYPE CODE"], row["CHOW TYPE TEXT"]
        if TYPES.get(code) != kind:
            raise ValueError(f"Unexpected transaction type on data record {n}")
        day = datetime.strptime(row["EFFECTIVE DATE"], "%m/%d/%Y").date()
        if day < date(2016, 1, 1):
            raise ValueError(f"Effective date predates CMS coverage on data record {n}")
        buyer, seller = party(row, "BUYER", n), party(row, "SELLER", n)
        writer.writerow([day.isoformat(), code, kind, *buyer.values(), *seller.values(), n])
        counts[code] += 1
        same[code] += int(buyer["ccn"] == seller["ccn"])
        dates.add(day)
        ids.update([buyer["ccn"], seller["ccn"]])
    if not dates:
        raise ValueError("No transactions in CMS Hospital CHOW file")
    return out.getvalue().encode("utf-8"), {
        "rows": counts.total(), "by_type": dict(counts), "same_ccn_by_type": dict(same),
        "unique_ccns": len(ids), "first_effective_date": min(dates).isoformat(),
        "last_effective_date": max(dates).isoformat(),
    }


def check(data, item):
    if len(data) != item["bytes"] or digest(data) != item["sha256"]:
        raise ValueError(f"Size or SHA-256 mismatch for {item['path']}")


def run(*, fetch=False, verify=False):
    """Restore only the organization transaction file. Never load owner rosters."""
    if fetch and verify:
        raise ValueError("--verify is offline")
    lock = json.loads((ROOT / LOCK).read_text(encoding="utf-8"))
    item, = lock["editions"]
    if (item["url"] != URL or item["edition"] != EDITION or item["path"] != RAW.as_posix()
            or lock["output"]["path"] != OUTPUT.as_posix() or lock["output"]["columns"] != FIELDS
            or datetime.fromisoformat(item["captured_at"]).tzinfo is None):
        raise ValueError("Unexpected Hospital CHOW source, path or edition")
    source = ROOT / RAW
    if fetch and not source.exists():
        payload = get(URL)
        check(payload, item)
        save(source, payload)
    original = source.read_bytes()
    check(original, item)
    events, counts = normalize(original)
    if (counts != lock["counts"] or counts["rows"] != item["rows"]
            or counts["rows"] != lock["output"]["rows"]):
        raise ValueError("Hospital CHOW totals differ from the lock")
    check(events, lock["output"])
    if not verify:
        save(ROOT / OUTPUT, events)
    check((ROOT / OUTPUT).read_bytes(), lock["output"])
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Restore missing pinned CMS source")
    mode.add_argument("--verify", action="store_true", help="Verify source and events offline")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
