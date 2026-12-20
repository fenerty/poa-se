"""Compare live CMS hospital editions with the pinned inputs. Never select a release."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from time import perf_counter

if __package__:
    from . import capture
else:
    import capture


ROOT = Path(__file__).resolve().parents[1]
LATEST = Path("data/monitor/latest.json")
SIDECAR = Path("site/monitor.js")
PREFIX = "window.MOC_MONITOR = "
EXIT = {"unchanged": 0, "review": 2, "failed": 1}


def storage():
    def size(folder, pattern="*"):
        return sum(p.stat().st_size for p in (ROOT / folder).rglob(pattern) if p.is_file())

    return {
        "raw_bytes": size(capture.RAW, "*.csv"),
        "warehouse_bytes": size("data/releases"),
        "site_bytes": size("site/data"),
    }


def compare(item):
    live, pinned = item
    changes = [key for key in ("id", "url", "modified") if live[key] != pinned[key]]
    result = {**live, "changes": changes, "status": "failed", "bytes": 0, "sha256": None}
    try:
        data = capture.get(live["url"])
        result.update(bytes=len(data), sha256=capture.digest(data))
        changes.extend(k for k in ("sha256", "bytes") if result[k] != pinned[k])
        result.update(capture.inspect_csv(data))
        changes.extend(k for k in ("encoding", "rows") if result[k] != pinned[k])
        result["status"] = "review" if changes else "unchanged"
    except Exception as exc:
        # Keep local paths, host details and remote response text out of the public report.
        stage = "download" if result["sha256"] is None else "CSV validation"
        result["error"] = f"FY {live['year']} {stage} failed ({type(exc).__name__})"
    return result


def observe():
    start = perf_counter()
    report = {
        "started_at": capture.now(),
        "environment": "GitHub Actions" if os.getenv("GITHUB_ACTIONS") == "true" else "local",
        "lock_sha256": None, "catalog_url": capture.CATALOG, "catalog_sha256": None,
        "catalog_bytes": 0, "new_years": [], "missing_years": [], "errors": [], "editions": [],
        "storage": {"raw_bytes": None, "warehouse_bytes": None, "site_bytes": None},
        "cost": {"hosted_usd": None, "maintenance_minutes": None,
                 "note": "Hosting charges and hands-on maintenance time were not measured."},
    }
    stage = "Local storage inventory"
    try:
        report["storage"] = storage()
        stage = "Pinned lock validation"
        original = (ROOT / capture.LOCK).read_bytes()
        report["lock_sha256"] = capture.digest(original)
        lock = json.loads(original)
        capture.validate(lock)
        stage = "CMS catalog download"
        catalog = capture.get(capture.CATALOG)
        report.update(catalog_bytes=len(catalog), catalog_sha256=capture.digest(catalog))
        stage = "CMS catalog validation"
        listed = {
            date.fromisoformat(item["temporal"][0]["startDate"]).year
            for item in json.loads(catalog)["dataset"]
            if any(s.get("@id") == capture.SERIES_URL for s in item.get("inSeries", []))
        }
        years = {row["year"] for row in lock["editions"]}
        report["new_years"] = sorted(listed - years)
        report["missing_years"] = sorted(years - listed)
        live = capture.discover(catalog)
        stage = "Edition comparison"
        with ThreadPoolExecutor(max_workers=3) as pool:
            report["editions"] = list(pool.map(compare, zip(live, lock["editions"], strict=True)))
        report["errors"] = [row["error"] for row in report["editions"] if "error" in row]
        if (ROOT / capture.LOCK).read_bytes() != original:
            report["errors"].append("Lock changed during the check. Run again.")
    except Exception as exc:
        report["errors"].append(f"{stage} failed ({type(exc).__name__})")

    editions = report["editions"]
    report["checked"] = sum(row["status"] != "failed" for row in editions)
    report["csv_bytes"] = sum(row["bytes"] for row in editions)
    report["downloaded_bytes"] = report["catalog_bytes"] + report["csv_bytes"]
    report["changed_years"] = [row["year"] for row in editions if row["changes"]]
    if report["errors"] or report["missing_years"]:
        report["status"] = "failed"
    elif report["new_years"] or report["changed_years"]:
        report["status"] = "review"
    else:
        report["status"] = "unchanged"
    report.update(checked_at=capture.now(), seconds=round(perf_counter() - start, 3))
    return report


def main():
    report = observe()
    payload = json.dumps(report, indent=2, allow_nan=False).replace("<", r"\u003c")
    capture.save(ROOT / LATEST, (payload + "\n").encode(), replace=True)
    capture.save(ROOT / SIDECAR, (PREFIX + payload + ";\n").encode(), replace=True)
    print(f"CMS {report['status']} at {report['checked_at']}. Checked {report['checked']} CSVs, "
          f"{report['downloaded_bytes']:,} response bytes in {report['seconds']:.3f} s.")
    for key in ("new_years", "changed_years", "missing_years", "errors"):
        if report[key]:
            print(key, report[key])
    return EXIT[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
