"""Hospital-only QIES identity cross-check. This module does not select matches."""
import argparse
import csv
import io
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

if __package__:
    from .capture import digest, get, save
else:
    from capture import digest, get, save


ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/qies.lock.json")
RAW = Path("data/raw/qies")
BUNDLE = RAW / "qies-20241202.jsonl"
OUTPUT = RAW / "providers.csv"
AS_OF = "2024-12-02"
REPORT_DATE = date.fromisoformat(AS_OF)
SIZE = 5000
COLUMNS = ("PRVDR_NUM PRVDR_CTGRY_CD PRVDR_CTGRY_SBTYP_CD FAC_NAME ST_ADR CITY_NAME "
           "STATE_CD ZIP_CD ORGNL_PRTCPTN_DT PGM_TRMNTN_CD TRMNTN_EXPRTN_DT CHOW_DT").split()
FIELDS = "ccn name address city state zip as_of source_record source".split()
API = "https://data.cms.gov/data-api/v1/dataset/8143cbc7-484f-438b-9dfa-2e81d5d6a1ed/data"


def url(offset):
    return (f"{API}?filter%5BPRVDR_CTGRY_CD%5D=01&column={','.join(COLUMNS)}"
            f"&sort%5BPRVDR_NUM%5D=asc&size={SIZE}&offset={offset}")


def status(row):
    """Follow dated participation changes even if reported before they take effect."""
    if date.fromisoformat(row["ORGNL_PRTCPTN_DT"]) > REPORT_DATE:
        return "future_start"
    end = row["TRMNTN_EXPRTN_DT"]
    if end:
        return "ended" if date.fromisoformat(end) <= REPORT_DATE else "ends_later"
    return "active" if row["PGM_TRMNTN_CD"] == "00" else "termination_date_missing"


def normalize(pages):
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    previous = ""
    counts = Counter()
    record = 0
    for page in pages:
        for row in page:
            record += 1
            if set(row) != set(COLUMNS) or row["PRVDR_CTGRY_CD"] != "01":
                raise ValueError(f"Unexpected QIES fields or category at record {record}")
            ccn = row["PRVDR_NUM"]
            if not re.fullmatch("[A-Z0-9]{6}", ccn) or ccn <= previous:
                raise ValueError(f"Unsorted, repeated or invalid QIES provider at record {record}")
            previous = ccn
            state = status(row)
            counts[state] += 1
            if state in ("active", "ends_later"):
                writer.writerow([ccn, row["FAC_NAME"], row["ST_ADR"], row["CITY_NAME"],
                                 row["STATE_CD"], row["ZIP_CD"], AS_OF, record, "QIES"])
    if not record:
        raise ValueError("Empty QIES response")
    return out.getvalue().encode("utf-8"), {
        "rows": record, "included_rows": counts["active"] + counts["ends_later"],
        "by_status": dict(counts),
    }


def check(data, item):
    if len(data) != item["bytes"] or digest(data) != item["sha256"]:
        raise ValueError(f"Size or SHA-256 mismatch for {item['path']}")


def load_pages(item, fetch):
    """Keep each exact CMS response and a portable JSONL copy, one array per line."""
    pages = item["pages"]
    if not pages or pages[-1]["rows"] >= SIZE:
        raise ValueError("QIES needs a final short page")
    content = []
    for i, meta in enumerate(pages):
        offset = i * SIZE
        path = RAW / f"qies-20241202-{offset}.json"
        if (meta["offset"] != offset or meta["url"] != url(offset)
                or meta["path"] != path.as_posix()):
            raise ValueError("Unexpected QIES page or URL")
        source = ROOT / path
        if fetch and not source.exists():
            retrieved = get(meta["url"])
            check(retrieved, meta)
            save(source, retrieved)
        data = source.read_bytes()
        check(data, meta)
        rows = json.loads(data)
        if (not isinstance(rows, list) or b"\n" in data or len(rows) != meta["rows"]
                or (i < len(pages) - 1 and len(rows) != SIZE)):
            raise ValueError("Incomplete QIES page or changed response layout")
        content.append(data)
    bundle = b"\n".join(content) + b"\n"
    check(bundle, item)
    return bundle


def run(*, fetch=False, verify=False):
    if fetch and verify:
        raise ValueError("--verify is offline")
    lock = json.loads((ROOT / LOCK).read_text(encoding="utf-8"))
    item, = lock["editions"]
    if (item["edition"] != AS_OF or item["url"] != url(0)
            or item["path"] != BUNDLE.as_posix() or lock["output"]["path"] != OUTPUT.as_posix()
            or lock["output"]["columns"] != FIELDS):
        raise ValueError("Unexpected QIES edition, URL or path")
    bundle = load_pages(item, fetch)
    data, counts = normalize(json.loads(line) for line in bundle.splitlines())
    if (counts != lock["counts"] or counts["rows"] != item["rows"]
            or counts["included_rows"] != lock["output"]["rows"]):
        raise ValueError("QIES coverage differs from the pinned edition")
    check(data, lock["output"])
    if not verify:
        save(ROOT / BUNDLE, bundle)
        save(ROOT / OUTPUT, data)
    check((ROOT / BUNDLE).read_bytes(), item)
    check((ROOT / OUTPUT).read_bytes(), lock["output"])
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Restore missing CMS pages")
    mode.add_argument("--verify", action="store_true", help="Check all local files offline")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
