"""Compare two national HCRIS extracts by provider number and exact fiscal period."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import UTC, datetime
from hashlib import file_digest
import io
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import urllib.request
from zipfile import ZipFile

import duckdb

if __package__:
    from .capture import digest, save
else:
    from capture import digest, save

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/revisions.lock.json")
RAW = Path("data/raw/revisions")
HISTORY = RAW / "archive.parquet"
OUTPUT = RAW / "comparisons.parquet"
CURRENT = Path("data/raw/national/reports.parquet")
YEARS = tuple(range(2011, 2023))
REUSE = {2014: "data/raw/hcris_trace/NBER-HOSP10FY2014.zip",
         2015: "data/raw/cases/archive-2015.zip", 2016: "data/raw/cases/archive-2016.zip"}
ORIGIN = "https://data.nber.org/hcris/2552-10/web_update/"
G3 = {1: "gross", 2: "allowances", 3: "net", 4: "expenses", 5: "service",
      25: "other_income", 28: "other_expense", 29: "income"}
MONEY = list(G3.values())
MEASURES = [*MONEY, "beds"]
TYPES = dict(year="INTEGER", report="VARCHAR", ccn="VARCHAR", begin="DATE", end="DATE",
             status="VARCHAR", processed="DATE", rpt_row="INTEGER",
             **{k: "BIGINT" for k in MEASURES}, **{k + "_row": "INTEGER" for k in MEASURES})
CELL = re.compile(rb",(?:G300000,0(?:0[1-5]|2[589])00,00100|S300001,01400,00200),[^\r\n]*")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def validate(editions):
    require([e["year"] for e in editions] == list(YEARS), "Expected one mirror per FY2011–22")
    for e in editions:
        y = e["year"]
        require(e["url"] == ORIGIN + f"HOSP10FY{y}.zip" and
                e["path"] == REUSE.get(y, (RAW / f"nber-{y}.zip").as_posix()) and
                0 < e["bytes"] <= 170_000_000 and re.fullmatch("[0-9a-f]{64}", e["sha256"])
                and datetime.fromisoformat(e["captured_at"]).tzinfo == UTC, f"Invalid archive {y}")


def checked(e, fetch):
    path = ROOT / e["path"]
    if fetch and not path.exists():
        with urllib.request.urlopen(e["url"], timeout=240) as response:
            require(response.status == 200 and response.geturl() == e["url"], "Unexpected mirror response")
            data = response.read(e["bytes"] + 1)
        require(len(data) == e["bytes"] and digest(data) == e["sha256"], f"Mirror changed {e['year']}")
        save(path, data)
    require(path.stat().st_size == e["bytes"] and sha(path) == e["sha256"], f"Wrong archive {e['year']}")
    return path


def amounts(stream, block_size=4 * 1024 * 1024):
    """One-based NMRC source lines, preserving signed dollars and explicit zero."""
    offset, carry = 0, b""
    while True:
        block = stream.read(block_size)
        body = carry + block
        if block:
            split = body.rfind(b"\n") + 1
            body, carry = body[:split], body[split:]
            require(len(carry) < 1024, "Unexpected numeric record length")
        start = 0
        for m in CELL.finditer(body):
            offset += body.count(b"\n", start, m.start())
            start = m.start()
            rid = body[body.rfind(b"\n", 0, start) + 1:start]
            _, sheet, line, col, value = m[0].split(b",")
            require(rid.isdigit() and re.fullmatch(rb"-?\d+", value), f"Bad NMRC row {offset + 1}")
            field = G3[int(line) // 100] if sheet == b"G300000" else "beds"
            yield rid.decode("ascii"), field, int(value), offset + 1
        offset += body.count(b"\n", start)
        if not block:
            return


def date_field(s):
    return datetime.strptime(s, "%m/%d/%Y").date().isoformat() if s else None


def extract(e, fetch):
    y = e["year"]
    rows = {}
    members = {}
    with ZipFile(checked(e, fetch)) as z:
        for part, limit in (("rpt", 2_000_000), ("nmrc", 850_000_000)):
            name, = [n for n in z.namelist() if n.lower() == f"hosp10_{y}_{part}.csv"]
            entry = z.getinfo(name)
            require(0 < entry.file_size < limit, f"Unexpected size {name}")
            members[part] = dict(name=name, bytes=entry.file_size, crc32=f"{entry.CRC:08x}")
        with z.open(members["rpt"]["name"]) as member:
            source = csv.reader(io.TextIOWrapper(member, encoding="ascii", newline=""), strict=True)
            for n, r in enumerate(source, 1):
                require(len(r) == 18 and r[0].isdigit() and r[0] not in rows and
                        re.fullmatch("[A-Z0-9]{6}", r[2]) and r[4] in {"1", "2", "3", "4", "5"},
                        f"Invalid report key or status {y}/{n}")
                rows[r[0]] = dict(year=y, report=r[0], ccn=r[2], begin=date_field(r[5]), end=date_field(r[6]),
                                  status=r[4], processed=date_field(r[7]), rpt_row=n)
        with z.open(members["nmrc"]["name"]) as member:
            for report, field, value, loc in amounts(member):
                require(report in rows and field not in rows[report], f"Non-unique or orphan {y}/{report}/{field}")
                rows[report][field] = value
                rows[report][field + "_row"] = loc
    data = io.StringIO(newline="")
    writer = csv.DictWriter(data, fieldnames=list(TYPES), lineterminator="\n")
    writer.writerows(rows.values())
    body = data.getvalue().encode("ascii")
    info = dict(rows=len(rows), projection_sha256=digest(body), members=members,
                last_processed=max(r["processed"] for r in rows.values() if r["processed"]))
    return body, info


def export(db, table, folder, filename, order):
    path = folder / filename
    db.execute(f"COPY (FROM {table} ORDER BY {order}) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)", [str(path)])
    require(db.execute(f"""SELECT count(*) FROM (
        (FROM {table} EXCEPT ALL FROM read_parquet(?)) UNION ALL
        (FROM read_parquet(?) EXCEPT ALL FROM {table}))""", [str(path), str(path)]).fetchone()[0] == 0,
        f"Parquet round-trip failed for {table}")
    return dict(path=(RAW / filename).as_posix(), bytes=path.stat().st_size, sha256=sha(path),
                rows=db.execute(f"SELECT count(*) FROM {table}").fetchone()[0],
                columns=[r[0] for r in db.execute(f"DESCRIBE {table}").fetchall()])


def project(db, editions, fetch, folder):
    validate(editions)
    with ThreadPoolExecutor(max_workers=2) as pool:
        parts = list(pool.map(lambda e: extract(e, fetch), editions))
    data = b"".join(b for b, info in parts)
    scratch = folder / "selected.csv"
    scratch.write_bytes(data)
    db.read_csv(str(scratch), header=False, columns=TYPES).create("archive")
    result = export(db, "archive", folder, HISTORY.name, "year,rpt_row")
    require(result["rows"] == sum(info["rows"] for b, info in parts), "Incorrect projected cardinality")
    return result, [info for b, info in parts]


def compare(db):
    """Full inventory. Keep each ambiguous source row separately instead of fanning out."""
    for table in ("archive", "latest"):
        n, ids, invalid = db.execute(f"""
            SELECT count(*), count(DISTINCT (year, report)), count(*) FILTER (
                WHERE ccn IS NULL OR length(ccn) != 6 OR "begin" IS NULL OR "end" IS NULL
                    OR "end" < "begin" OR year IS NULL OR report IS NULL OR status IS NULL)
            FROM {table}""").fetchone()
        require(n == ids and invalid == 0, f"Invalid or duplicate source ID in {table}")
    key = 'ccn, "begin", "end"'
    names = ["report", "status", "processed", "rpt_row"] + MEASURES
    columns = ", ".join([f"b.{k}" for k in names] + [f"a.{k} AS old_{k}" for k in names])
    finance = " OR ".join(f"{f} IS DISTINCT FROM old_{f}" for f in MONEY)
    dollars = " OR ".join(f"coalesce({f} != old_{f}, false)" for f in MONEY)
    coverage = " OR ".join(f"({f} IS NULL) != (old_{f} IS NULL)" for f in MONEY)
    deltas = ", ".join(f"{f} - old_{f} AS {f}_delta" for f in MEASURES)
    db.execute(f"""
        CREATE TEMP TABLE comparisons AS
        WITH counts AS (
            SELECT {key}, count(*) FILTER (WHERE prior) AS old_n,
                   count(*) FILTER (WHERE NOT prior) AS current_n
            FROM (SELECT {key}, true AS prior FROM archive UNION ALL
                  SELECT {key}, false FROM latest)
            GROUP BY ALL
        ), aligned AS (
            SELECT coalesce(b.year,a.year) AS year, coalesce(b.ccn,a.ccn) AS ccn,
                   coalesce(b.begin,a.begin) AS "begin", coalesce(b.end,a.end) AS "end",
                   a.year AS old_year, {columns}
            FROM (SELECT *, count(*) OVER (PARTITION BY {key}) AS n FROM archive) a
            FULL OUTER JOIN (SELECT *, count(*) OVER (PARTITION BY {key}) AS n FROM latest) b
            ON a.ccn=b.ccn AND a.begin=b.begin AND a.end=b.end
               AND (CASE WHEN a.n=1 THEN 0 ELSE -1 END)=(CASE WHEN b.n=1 THEN 0 ELSE 1 END)
        ), metrics AS (
            SELECT *, CASE WHEN old_n>1 OR current_n>1 THEN 'ambiguous'
                         WHEN old_n=0 THEN 'added' WHEN current_n=0 THEN 'withdrawn' ELSE 'paired' END AS match,
                   "end" - "begin" IN (364,365) AS full_year,
                   CASE WHEN net>0 AND net-expenses=service THEN 100.0 * service/net END AS margin,
                   CASE WHEN old_net>0 AND old_net-old_expenses=old_service
                        THEN 100.0 * old_service/old_net END AS old_margin
            FROM aligned JOIN counts USING ({key})
        )
        SELECT *, {deltas},
            CASE WHEN match='paired' THEN report != old_report END AS id_changed,
            CASE WHEN match='paired' THEN status != old_status END AS status_changed,
            CASE WHEN match='paired' THEN {finance} END AS financial_changed,
            CASE WHEN match='paired' THEN {dollars} END AS dollar_changed,
            CASE WHEN match='paired' THEN {coverage} END AS completeness_changed,
            CASE WHEN match='paired' THEN beds IS DISTINCT FROM old_beds END AS beds_changed,
            margin IS NOT NULL AND old_margin IS NOT NULL AS comparable,
            margin - old_margin AS margin_delta,
            CASE WHEN comparable THEN (service<0) != (old_service<0) END AS loss_flip,
            CASE WHEN comparable THEN (service>0 AND old_service<0) OR
                                      (service<0 AND old_service>0) END AS sign_flip,
            (income<0) != (old_income<0) AS income_flip
        FROM metrics""")
    actual = db.execute("""SELECT count(old_report), count(report),
        count(DISTINCT (old_year,old_report)) FILTER (WHERE old_report IS NOT NULL),
        count(DISTINCT (year,report)) FILTER (WHERE report IS NOT NULL) FROM comparisons""").fetchone()
    pair = db.execute("SELECT (SELECT count(*) FROM archive), (SELECT count(*) FROM latest)").fetchone()
    require(actual == pair * 2, "A source record was lost or reused")


def counts(db):
    terms = {
        "paired": "match='paired'", "added": "match='added'", "withdrawn": "match='withdrawn'",
        "ambiguous": "match='ambiguous'", "id_changed": "id_changed", "same_id": "NOT id_changed",
        "status_changed": "status_changed", "financial_changed": "financial_changed",
        "dollar_changed": "dollar_changed", "completeness_changed": "completeness_changed",
        "same_id_financial_changed": "NOT id_changed AND financial_changed",
        "new_id_financial_unchanged": "id_changed AND NOT financial_changed",
        "beds_changed": "beds_changed", "comparable": "comparable", "comparable_annual": "comparable AND full_year",
        "loss_flip": "loss_flip", "sign_flip": "sign_flip",
        "to_loss": "loss_flip AND service<0", "from_loss": "loss_flip AND service>=0",
        "income_pairs": "income_delta IS NOT NULL", "income_flip": "income_flip",
        "margin_5pp": "abs(margin_delta)>=5", "service_1m": "abs(service_delta)>=1000000",
        "net_1m": "abs(net_delta)>=1000000", "income_1m": "abs(income_delta)>=1000000",
        "service_pairs": "service_delta IS NOT NULL", "net_pairs": "net_delta IS NOT NULL",
        "annual_loss_flip": "loss_flip AND full_year", "annual_margin_5pp": "full_year AND abs(margin_delta)>=5",
    }
    fields = ", ".join(f"count(*) FILTER (WHERE {expr}) AS {name}" for name, expr in terms.items())

    def group(lo, hi):
        q = db.execute(f"""SELECT count(*) AS rows, count(old_report) AS archived, count(report) AS current,
            {fields} FROM comparisons WHERE year BETWEEN ? AND ?""", [lo, hi])
        return dict(zip([d[0] for d in q.description], q.fetchone(), strict=True))

    def transitions(stop):
        return [dict(old_status=a, status=b, pairs=n) for a, b, n in db.execute("""
            SELECT old_status, status, count(*) FROM comparisons
            WHERE match='paired' AND year<=? GROUP BY ALL ORDER BY 1,2""", [stop]).fetchall()]

    return dict(main=group(2011, 2021), partial=group(2022, 2022), total=group(2011, 2022),
                through_2020=group(2011, 2020), annual=[dict(year=y, **group(y, y)) for y in YEARS],
                status_transitions_through_2021=transitions(2021))


def comparison(db, folder):
    db.execute("CREATE TEMP VIEW latest AS SELECT * FROM read_parquet('" +
               str(ROOT / CURRENT).replace("'", "''") + "') WHERE year BETWEEN 2011 AND 2022")
    compare(db)
    metadata = export(db, "comparisons", folder, OUTPUT.name, 'year,ccn,"begin","end",report,old_report')
    return metadata, counts(db)


def verify_file(path, meta):
    require(meta["path"] == path.as_posix() and (ROOT / path).stat().st_size == meta["bytes"]
            and sha(ROOT / path) == meta["sha256"], f"Unexpected artifact {path}")


def candidate(path):
    """Compare a future file to the fixed archive without updating any locked products."""
    lock = json.loads((ROOT / LOCK).read_bytes())
    verify_file(HISTORY, lock["history"])
    with duckdb.connect(config={"threads": "1"}) as db:
        db.read_parquet(str(ROOT / HISTORY)).create("archive")
        db.read_parquet(str(path)).filter("year BETWEEN 2011 AND 2022").create("latest")
        years = [v for v, in db.execute("SELECT DISTINCT year FROM latest ORDER BY year").fetchall()]
        require(years == list(YEARS), "Candidate lacks expected fiscal years")
        compare(db)
        return dict(sha256=sha(path), counts=counts(db))


def run(*, verify=False, fetch=False, deep=False):
    """Always check source hashes. Re-project the original cells with --deep or to build missing files."""
    require(not (verify and fetch), "--verify is offline")
    lock = json.loads((ROOT / LOCK).read_bytes())
    validate(lock["editions"])
    verify_file(CURRENT, lock["current"])
    require(duckdb.__version__ == lock["duckdb"], "Use the pinned DuckDB version")
    if verify:
        verify_file(HISTORY, lock["history"])
        verify_file(OUTPUT, lock["output"])
    if not verify:
        (ROOT / RAW).mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=ROOT / RAW) as tmp, duckdb.connect(config={"threads": "1"}) as db:
        folder = Path(tmp)
        if deep or fetch or not (ROOT / HISTORY).is_file():
            history, details = project(db, lock["editions"], fetch, folder)
            for e, detail in zip(lock["editions"], details, strict=True):
                require(all(e[k] == v for k, v in detail.items()), f"Changed projection {e['year']}")
            require(history == lock["history"], "Archived values changed")
        else:
            for e in lock["editions"]:
                checked(e, False)
            verify_file(HISTORY, lock["history"])
            db.read_parquet(str(ROOT / HISTORY)).create("archive")
        comparison_meta, summary = comparison(db, folder)
        require(comparison_meta == lock["output"] and summary == lock["counts"], "Revision result changed")
        if not verify:
            for product in (HISTORY, OUTPUT):
                if (folder / product.name).exists():
                    save(ROOT / product, (folder / product.name).read_bytes())
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="check local hashes and recompute the comparison")
    mode.add_argument("--fetch", action="store_true", help="restore missing NBER ZIPs and regenerate outputs")
    mode.add_argument("--against", type=Path, help="inspect another current Parquet without changing the lock")
    parser.add_argument("--deep", action="store_true", help="rebuild every archived worksheet projection")
    args = parser.parse_args()
    if args.against:
        print(json.dumps(candidate(args.against), indent=2))
    else:
        summary = run(verify=args.verify, fetch=args.fetch, deep=args.deep)
        print(json.dumps({k: summary[k] for k in ("main", "partial")}, indent=2))
