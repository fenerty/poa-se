"""Restore pinned CMS inpatient CSVs or stage receipts for a new history release.

Run as a module. No network access is used by the analytical build. Discovery
uses the retained CMS catalog, never a filename guess or an unversioned API.
A candidate requires separate review before it becomes the selected lock.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import re

from pipeline import capture
from pipeline.investigations import ROOT, checked

LOCK = "config/inpatient-history.lock.json"
SERIES = {"provider": "ee6fb1a5-39b9-46b3-a980-a7284551a732",
          "service": "690ddc6c-2767-4618-b277-420ffb2bf27c"}
YEARS = tuple(range(2013, 2025))


def discover():
    """Require a single public CSV for each family and calendar year."""
    catalog, = [r for r in json.loads((ROOT / "config/claims-service.lock.json").read_bytes())["editions"]
                if r["id"] == "service-catalog"]
    index = json.loads(checked(catalog).read_bytes())["dataset"]
    editions = {}
    for family, series in SERIES.items():
        series_id = "https://data.cms.gov/data-api/v1/dataset/" + series + "/data"
        for item in index:
            if not any(s["@id"] == series_id for s in item.get("inSeries", [])):
                continue
            period, = item["temporal"]
            year = int(period["startDate"][:4])
            key = f"{family}-{year}"
            csv, = [entry for entry in item["distribution"] if entry["format"] == "CSV"]
            url = csv["downloadURL"]
            if (year not in YEARS or key in editions or item["accessLevel"] != "public"
                    or period["startDate"] != f"{year}-01-01" or period["endDate"] != f"{year}-12-31"
                    or csv["temporal"] != item["temporal"] or item["modified"] != csv["modified"]
                    or not re.fullmatch(r"https://data\.cms\.gov/sites/default/files/[\d-]+/[a-f0-9-]+/\w+\.[cC][sS][vV]", url)):
                raise ValueError("Unexpected CMS edition " + key)
            editions[key] = dict(id=key, family=family, year=year, url=url, catalog_id=item["identifier"],
                                 catalog_modified=item["modified"], title=item["title"],
                                 path="data/raw/inpatient-history/" + url.split("/")[-1],
                                 locator="CSV record including the header as row 1")
    if len(editions) != len(YEARS) * len(SERIES):
        raise ValueError("Incomplete CMS inpatient series")
    # The existing 2024 release owns these two original downloads.
    for family in SERIES:
        key = f"{family}-2024"
        lock = json.loads((ROOT / f"config/claims-{family}.lock.json").read_bytes())
        source, = [r for r in lock["editions"] if r["id"] == key]
        if source["url"] != editions[key]["url"]:
            raise ValueError("Latest inpatient release changed")
        editions[key]["path"] = source["path"]
    return [editions[k] for k in sorted(editions)]


def fetch(entry):
    """Keep immutable local bytes. A restore must match the selected hash."""
    target = ROOT / entry["path"]
    if target.exists() and "sha256" in entry:
        checked(entry)
        return entry
    payload = capture.get(entry["url"])
    if not payload.startswith(b"Rndrng_Prvdr_CCN,"):
        raise ValueError("Review CMS header " + entry["id"] + " " + repr(payload[:60]))
    digest = capture.digest(payload)
    if "sha256" in entry and (entry["sha256"] != digest or entry["bytes"] != len(payload)):
        raise ValueError("CMS revised a locked source " + entry["id"])
    capture.save(target, payload)
    print(entry["id"], len(payload), flush=True)
    return dict(entry, sha256=digest, bytes=len(payload), captured_at=capture.now())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", action="store_true", help="Stage new historical receipts for review")
    args = parser.parse_args()
    entries = [e for e in discover() if e["year"] < 2024]
    if not args.candidate:
        selected = json.loads((ROOT / LOCK).read_bytes())["editions"]
        if [{k: e[k] for k in entries[0]} for e in selected] != entries:
            raise ValueError("Catalog and lock disagree")
        entries = selected
    with ThreadPoolExecutor(max_workers=3) as pool:
        captured = list(pool.map(fetch, entries))
    if args.candidate:
        data = json.dumps(dict(editions=captured), indent=2).encode() + b"\n"
        capture.save(ROOT / ".work" / ("inpatient-" + capture.digest(data)[:12] + ".json"), data)


if __name__ == "__main__":
    main()
