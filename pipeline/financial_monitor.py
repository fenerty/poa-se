"""Observe pinned HCRIS ZIPs or compare two local financial projections. Never promote either."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
from time import perf_counter
from urllib.request import Request, urlopen

if __package__:
    from .capture import now, save
else:
    from capture import now, save

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/worksheet.lock.json")
PIN = Path("config/revisions.lock.json")
CURRENT = Path("data/raw/national/reports.parquet")
LATEST = Path("data/monitor/financial.json")
YEARS = tuple(range(2011, 2025))
EXIT = {"unchanged": 0, "review": 2, "failed": 1}
ORIGIN = "https://downloads.cms.gov/FILES/HCRIS/"
LIMIT = 512 * 1024 * 1024


def check_edition(pinned, full):
    url = pinned["url"]
    result = dict(year=pinned["year"], url=url, status="failed", changes=[],
                  bytes=None, last_modified=None, sha256=None, downloaded_bytes=0)
    try:
        req = Request(url, headers={"Accept-Encoding": "identity"}, method="GET" if full else "HEAD")
        with urlopen(req, timeout=180 if full else 30) as response:
            if response.status != 200 or response.geturl() != url or response.headers.get("Content-Range"):
                raise ValueError("Unexpected CMS response")
            declared = response.headers.get("Content-Length")
            length = int(declared) if declared is not None else None
            result.update(bytes=length, last_modified=response.headers.get("Last-Modified"))
            if full:
                digest = sha256()
                while block := response.read(1024 * 1024):
                    result["downloaded_bytes"] += len(block)
                    if result["downloaded_bytes"] > LIMIT:
                        raise ValueError("File exceeds the full-check limit")
                    digest.update(block)
                size = result["downloaded_bytes"]
                if not size or (length is not None and length != size):
                    raise ValueError("Incomplete response")
                result.update(bytes=size, sha256=digest.hexdigest())
        fields = ("bytes", "last_modified", "sha256") if full else ("bytes", "last_modified")
        result["changes"] = [k for k in fields if result[k] != pinned[k]]
        result["status"] = "review" if result["changes"] else "unchanged"
    except Exception as exc:
        result["error"] = f"FY {pinned['year']} request failed ({type(exc).__name__})"
    return result


def observe(full=False):
    start = perf_counter()
    result = dict(mode="full" if full else "head", started_at=now(), lock_sha256=None,
                  errors=[], editions=[], expected=len(YEARS))
    try:
        raw = (ROOT / LOCK).read_bytes()
        result["lock_sha256"] = sha256(raw).hexdigest()
        pins = json.loads(raw)["editions"]
        if [e["year"] for e in pins] != list(YEARS):
            raise ValueError("Check the pinned years")
        for e in pins:
            if (e["url"] != ORIGIN + f"HOSP10FY{e['year']}.ZIP" or not 0 < e["bytes"] <= LIMIT
                    or not e["last_modified"] or not re.fullmatch("[a-f0-9]{64}", e["sha256"])):
                raise ValueError("Invalid worksheet pin")
        with ThreadPoolExecutor(max_workers=3) as pool:
            result["editions"] = list(pool.map(lambda e: check_edition(e, full), pins))
        if (ROOT / LOCK).read_bytes() != raw:
            result["errors"].append("Worksheet lock changed during the check.")
    except Exception as exc:
        result["errors"].append(f"Check failed ({type(exc).__name__})")
    rows = result["editions"]
    result["errors"].extend(r["error"] for r in rows if "error" in r)
    result["changed_years"] = [r["year"] for r in rows if r["changes"]]
    result["status"] = "failed" if result["errors"] else "review" if result["changed_years"] else "unchanged"
    result.update(checked=sum(r["status"] != "failed" for r in rows),
                  hashes_verified=sum(r["sha256"] is not None and "sha256" not in r["changes"] for r in rows),
                  downloaded_bytes=sum(r["downloaded_bytes"] for r in rows),
                  checked_at=now(), seconds=round(perf_counter() - start, 3))
    return result


def _digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def _summary(db):
    # Positive dollar deltas mean the candidate is higher. Null-to-value changes have no dollar delta.
    columns = """
        count(old_report) AS current_rows, count(report) AS candidate_rows,
        countif(match='paired') AS paired, countif(match='added') AS added,
        countif(match='withdrawn') AS withdrawn, countif(match='ambiguous') AS ambiguous_rows,
        countif(id_changed) AS id_changed, countif(status_changed) AS status_changed,
        countif(financial_changed) AS financial_changed, countif(dollar_changed) AS dollar_changed,
        countif(completeness_changed) AS completeness_changed, countif(beds_changed) AS beds_changed,
        countif(comparable) AS comparable, countif(loss_flip) AS loss_flip, countif(sign_flip) AS sign_flip,
        countif(income_flip) AS income_flip,
        countif((income<0 AND old_income>0) OR (income>0 AND old_income<0)) AS income_sign_flip,
        countif(abs(margin_delta)>=5) AS margin_5pp,
        countif(old_year<>year) AS year_changed
    """
    for key in ("net", "service", "income"):
        columns += f""", count({key}_delta) AS {key}_pairs,
            sum({key}_delta) AS {key}_delta, sum(abs({key}_delta)) AS {key}_absolute_delta"""
    cursor = db.execute(f"""SELECT year, {columns} FROM comparisons
                          GROUP BY GROUPING SETS ((year), ()) ORDER BY year NULLS LAST""")
    rows = [dict(zip([k[0] for k in cursor.description], row, strict=True)) for row in cursor.fetchall()]
    total = rows.pop()
    del total["year"]
    cursor = db.execute("""SELECT year, ccn, "begin"::VARCHAR AS starts, "end"::VARCHAR AS ends,
        old_report AS current_report, report AS candidate_report, net_delta, service_delta, income_delta,
        margin_delta, loss_flip, sign_flip, income_flip FROM comparisons
        WHERE match='paired' AND financial_changed
        ORDER BY abs(service_delta) DESC NULLS LAST, year, ccn, report LIMIT 25""")
    examples = [dict(zip([k[0] for k in cursor.description], row, strict=True)) for row in cursor.fetchall()]
    return dict(total=total, annual=rows, examples=examples)


def candidate(path):
    """Offline, all fourteen years. Keep the current projection on the old side of revisions.compare."""
    import duckdb
    if __package__:
        from . import revisions
    else:
        import revisions
    path = Path(path).resolve(strict=True)
    current = ROOT / CURRENT
    pin = json.loads((ROOT / PIN).read_bytes())["current"]
    if (pin["path"] != CURRENT.as_posix() or current.stat().st_size != pin["bytes"]
            or _digest(current) != pin["sha256"]):
        raise ValueError("Active projection does not match the revisions lock")
    new_sha = _digest(path)
    with duckdb.connect(config={"threads": 1}) as db:
        for key, file in (("archive", current), ("latest", path)):
            db.read_parquet(str(file)).create_view(key)
            years = tuple(y for y, in db.execute(f"SELECT DISTINCT year FROM {key} ORDER BY year").fetchall())
            if years != YEARS:
                raise ValueError(f"Incomplete or unexpected years in {key}")
        revisions.compare(db)
        result = _summary(db)
    if _digest(path) != new_sha or _digest(current) != pin["sha256"]:
        raise ValueError("Input changed during comparison")
    return dict(mode="compare", status="unchanged" if new_sha == pin["sha256"] else "review",
                checked_at=now(), current_sha256=pin["sha256"], candidate_sha256=new_sha, **result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--full", action="store_true", help="Stream all 14 ZIP bodies to verify SHA-256")
    mode.add_argument("--against", "--compare", type=Path, help="Compare a local full candidate Parquet offline")
    args = parser.parse_args(argv)
    if args.against is not None:
        try:
            report = candidate(args.against)
        except Exception as exc:
            report = dict(mode="compare", status="failed", error=f"Comparison failed ({type(exc).__name__})")
            if isinstance(exc, (FileNotFoundError, ValueError)):
                report["detail"] = str(exc)
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        report = observe(args.full)
        save(ROOT / LATEST, (json.dumps(report, indent=2, allow_nan=False) + "\n").encode(), replace=True)
        print(f"{report['mode']} {report['status']}: {report['checked']}/{report['expected']} editions, "
              f"{report['hashes_verified']} hashes verified, {report['downloaded_bytes']:,} body bytes.")
        for key in ("changed_years", "errors"):
            if report[key]:
                print(key, report[key])
    return EXIT[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
