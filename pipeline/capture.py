"""Capture, restore or verify the CMS Hospital Provider Cost Report CSVs.

The default restores missing files using the active lock. --verify never connects
to CMS. --refresh checks all editions and stages any change. --pin SHA activates
an inspected candidate without re-fetching it. Pinning preserves the old lock.
"""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/cms.lock.json")
RAW = Path("data/raw/cms")
CATALOG = "https://data.cms.gov/data.json"
SERIES = "44060663-47d8-4ced-a115-b53b4c270acb"
SERIES_URL = f"https://data.cms.gov/data-api/v1/dataset/{SERIES}/data"
YEARS = tuple(range(2011, 2025))
# SHA-256 of the ordered 117 column names, joined with LF, from the 2026 release.
HEADER = "6ee87efce9c597c70e4ee26e3009fce7505ff5d172a13f8c560650b25dce1322"


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def get(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                if response.status != 200:
                    raise ValueError(f"Unexpected HTTP {response.status} from {url}")
                return response.read()
        except (TimeoutError, urllib.error.URLError) as exc:
            if attempt == 2 or (isinstance(exc, urllib.error.HTTPError)
                                and exc.code < 500 and exc.code != 429):
                raise
            time.sleep(2**attempt)


def check_url(url):
    if not url.startswith("https://data.cms.gov/sites/default/files/") or not url.endswith(".csv"):
        raise ValueError(f"Unexpected CMS download URL {url}")


def discover(data):
    """Match the series, period and CSV distribution. The latest @id is a moving alias."""
    found = {}
    for item in json.loads(data)["dataset"]:
        if not any(s.get("@id") == SERIES_URL for s in item.get("inSeries", [])):
            continue
        period, = item["temporal"]
        year = date.fromisoformat(period["startDate"]).year
        if year not in YEARS:
            print(f"CMS also lists {year}, outside the configured series window.")
            continue
        if year in found or period["endDate"] != f"{year}-12-31":
            raise ValueError(f"Ambiguous CMS edition for {year}")
        resource, = (r for r in item["distribution"] if r.get("mediaType") == "text/csv")
        check_url(resource["downloadURL"])
        found[year] = {
            "year": year,
            "id": str(UUID(resource["resourcesAPI"].rsplit("/", 1)[-1])),
            "url": resource["downloadURL"],
            "modified": resource["modified"],
        }
    if set(found) != set(YEARS):
        raise ValueError(f"CMS catalog missing {sorted(set(YEARS) - set(found))}")
    return [found[year] for year in YEARS]


def inspect_csv(data):
    try:
        text = data.decode("utf-8-sig")
        encoding = "utf-8-sig"
    except UnicodeDecodeError:
        text = data.decode("cp1252")
        encoding = "cp1252"
    rows = csv.reader(io.StringIO(text, newline=""), strict=True)
    header = next(rows, [])
    if digest("\n".join(header).encode()) != HEADER:
        raise ValueError("CMS column layout changed. Review the schema before pinning.")
    count = 0
    for count, row in enumerate(rows, start=1):
        if len(row) != len(header):
            raise ValueError(f"Unexpected field count on CSV record {count}")
    if not count:
        raise ValueError("Empty cost report")
    return {"rows": count, "encoding": encoding}


def save(path, data, *, replace=False):
    """Write complete files atomically. Only the active lock can be replaced."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not replace and path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Refusing to replace different bytes at {path}")
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
        handle.write(data)
    try:
        if replace:
            tmp.replace(path)
        elif os.name == "nt":
            tmp.rename(path)  # Windows rejects an existing destination.
        else:
            os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def capture(edition):
    data = get(edition["url"])
    sha = digest(data)
    path = RAW / f"{sha}.csv"
    meta = inspect_csv(data)
    save(ROOT / path, data)
    return {**edition, **meta, "sha256": sha, "bytes": len(data),
            "path": path.as_posix(), "captured_at": now()}


def validate(manifest):
    catalog = manifest["catalog"]
    editions = manifest["editions"]
    if catalog["url"] != CATALOG or catalog["series_id"] != SERIES:
        raise ValueError("Wrong CMS catalog or series")
    if tuple(row["year"] for row in editions) != YEARS:
        raise ValueError("Lock must list one edition per configured year, in order")
    for key in ("id", "sha256"):
        if len({row[key] for row in editions}) != len(YEARS):
            raise ValueError(f"Duplicate edition {key}")
    for row in editions:
        check_url(row["url"])
        UUID(row["id"])
        date.fromisoformat(row["modified"])
        if datetime.fromisoformat(row["captured_at"]).tzinfo != UTC:
            raise ValueError("Capture time must be UTC")
        sha = row["sha256"]
        if not re.fullmatch("[0-9a-f]{64}", sha) or row["path"] != (RAW / f"{sha}.csv").as_posix():
            raise ValueError(f"Invalid content address for {row['year']}")


def verify(manifest, *, restore=False):
    validate(manifest)
    for row in manifest["editions"]:
        path = ROOT / row["path"]
        missing = not path.exists()
        data = get(row["url"]) if missing and restore else path.read_bytes()
        if len(data) != row["bytes"] or digest(data) != row["sha256"]:
            raise ValueError(f"{row['year']} differs from lock. Use --refresh to investigate.")
        if any(row[k] != v for k, v in inspect_csv(data).items()):
            raise ValueError(f"CSV metadata mismatch for {row['year']}")
        if missing:
            save(path, data)
        print(f"{row['year']}  {row['rows']:5} reports  {row['sha256']}")


def archive(data):
    sha = digest(data)
    save(ROOT / RAW / "locks" / f"{sha}.json", data)
    return sha


def pin(sha):
    if not re.fullmatch("[0-9a-f]{64}", sha):
        raise ValueError("Supply the full SHA-256 of a staged lock")
    candidate = (ROOT / RAW / "locks" / f"{sha}.json").read_bytes()
    if digest(candidate) != sha:
        raise ValueError("Candidate lock checksum mismatch")
    verify(json.loads(candidate))
    active = ROOT / LOCK
    if active.exists():
        print("Previous lock preserved as", archive(active.read_bytes()))
    save(active, candidate, replace=True)
    print("Pinned", sha)


def refresh():
    catalog = get(CATALOG)
    seen = now()
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(capture, discover(catalog)))
    manifest = {
        "catalog": {"url": CATALOG, "series_id": SERIES, "series_url": SERIES_URL,
                    "sha256": digest(catalog), "captured_at": seen},
        "editions": rows,
    }
    validate(manifest)
    active = ROOT / LOCK
    if active.exists():
        old = json.loads(active.read_bytes())
        validate(old)
        changed = [row["year"] for prev, row in zip(old["editions"], rows)
                   if any(prev[k] != v for k, v in row.items() if k != "captured_at")]
        if not changed:
            print("All editions unchanged. Retaining the original lock.")
            return
        print("Changed editions:", *changed)
    data = (json.dumps(manifest, indent=2) + "\n").encode()
    sha = archive(data)
    if active.exists():
        print(f"Staged {RAW.as_posix()}/locks/{sha}.json")
        print(f"After review, run python pipeline/capture.py --pin {sha}")
    else:
        save(active, data)
        print("Initialized lock", sha)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="check locked files offline")
    mode.add_argument("--refresh", action="store_true", help="check CMS for changes")
    mode.add_argument("--pin", metavar="SHA", help="activate an archived lock offline")
    args = parser.parse_args()
    try:
        if args.refresh:
            refresh()
        elif args.pin is not None:
            pin(args.pin)
        else:
            verify(json.loads((ROOT / LOCK).read_bytes()), restore=not args.verify)
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        parser.exit(1, f"Capture failed: {exc}\n")


if __name__ == "__main__":
    main()
