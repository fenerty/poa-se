"""Materialize the 2023 AHRQ affiliation bridge from a pinned public extract.

Run this file offline to build systems.csv. --fetch restores a missing source.
--verify compares both local artifacts to the lock without network or writes.
"""
import argparse
import csv
import io
import json
import re
from datetime import datetime
from pathlib import Path

if __package__:
    from .capture import digest, get, save
else:
    from capture import digest, get, save

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/systems.lock.json")
RAW = Path("data/raw/systems/ahrq-hospital-linkage-2023.csv")
BRIDGE = Path("data/raw/systems/systems.csv")
PUBLISHER = ("https://www.ahrq.gov/sites/default/files/wysiwyg/chsp/compendium/"
             "chsp-hospital-linkage-2023.csv")
MIRROR = ("https://raw.githubusercontent.com/ChristopherCaldas/HospitalRanker/"
          r"[0-9a-f]{40}/backend/data/ahrq-hospital-linkage-2023\.csv")
FIELDS = ["ccn", "system_id", "system_name", "hospital_name", "year", "source_record"]


def normalize(data):
    """Keep the source order, including repeat CCNs and unaffiliated records."""
    rows = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    if next(rows, None) != ["ccn", "health_sys_id", "health_sys_name"]:
        raise ValueError("Unexpected hospital linkage schema")
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    ccns, systems = set(), set()
    linked = count = 0
    for count, row in enumerate(rows, 1):
        if len(row) != 3:
            raise ValueError(f"Wrong field count in linkage record {count}")
        ccn, sid, name = row
        if not re.fullmatch("[0-9A-Z]{6}", ccn):
            raise ValueError(f"Invalid CCN in linkage record {count}")
        if bool(sid) != bool(name.strip()) or (sid and not re.fullmatch("HSI[0-9]{8}", sid)):
            raise ValueError(f"Invalid system in linkage record {count}")
        ccns.add(ccn)
        if sid:
            systems.add(sid)
            linked += 1
        # This mirror drops missing CCNs and omits hospital names. A locator
        # identifies the mirror row, never a row in the original AHRQ file.
        writer.writerow([ccn, sid, name, "", 2023, f"HospitalRanker CSV row {count + 1}"])
    if not count:
        raise ValueError("Empty linkage extract")
    return out.getvalue().encode("utf-8"), {
        "rows": count, "unique_ccns": len(ccns), "linked_rows": linked,
        "unlinked_rows": count - linked, "unique_system_ids": len(systems),
    }


def validate_lock(lock):
    if (lock["year"] != 2023 or lock["publisher_url"] != PUBLISHER
            or not re.fullmatch(MIRROR, lock["url"])):
        raise ValueError("Unexpected linkage edition or download URL")
    if datetime.fromisoformat(lock["captured_at"]).tzinfo is None:
        raise ValueError("Linkage timestamp must include an offset")
    for artifact, path in [(lock, RAW), (lock["output"], BRIDGE)]:
        if artifact["path"] != path.as_posix():
            raise ValueError("Unexpected linkage artifact path")


def verify_bytes(data, artifact):
    if len(data) != artifact["bytes"] or digest(data) != artifact["sha256"]:
        raise ValueError(f"Size or SHA-256 mismatch for {artifact['path']}")


def run(*, fetch=False, verify=False):
    if fetch and verify:
        raise ValueError("--verify is offline")
    lock = json.loads((ROOT / LOCK).read_text(encoding="utf-8"))
    validate_lock(lock)
    source = ROOT / RAW
    if not source.exists() and fetch:
        data = get(lock["url"])
        verify_bytes(data, lock)
        save(source, data)
    data = source.read_bytes()
    verify_bytes(data, lock)
    bridge, stats = normalize(data)
    if stats != lock["counts"]:
        raise ValueError("Linkage totals differ from the pinned edition")
    verify_bytes(bridge, lock["output"])
    destination = ROOT / BRIDGE
    if not verify:
        save(destination, bridge)
    verify_bytes(destination.read_bytes(), lock["output"])
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Restore a missing source")
    mode.add_argument("--verify", action="store_true", help="Check both files offline")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
