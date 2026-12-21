"""Build and verify immutable Medicare filing, wage cell and provider evidence tables."""
import argparse
import csv
from datetime import datetime
from email.utils import parsedate_to_datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import duckdb

from pipeline import capture
from pipeline.investigations import ROOT, checked, digest, load, need

HOME = ROOT / "data/medicare"
FILES = ["config/worksheet.lock.json", "config/connecticut.lock.json", "config/retirement.lock.json",
         "pipeline/medicare.py", "pipeline/retirement_extract.py", "pipeline/statements.py",
         "pipeline/medicare_identity.py", "warehouse/medicare.sql", "warehouse/wage_comparison.sql"]
ORDER = {"editions": "year, edition", "filings": "edition, rpt_row",
         "worksheet_cells": "edition, nmrc", "wage_reports": "edition, rpt_row",
         "wage_comparisons": "ccn, first_day, last_day, early_report, latest_report",
         "identity_checks": "edition, report"}


def packed(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def fingerprint(obj):
    return sha256(packed(obj)).hexdigest()[:16]


def code_hashes():
    from pipeline import medicare_identity
    return {f: digest(f) for f in sorted(set(FILES + list(medicare_identity.FILES)))}


def records(db, sql, params=()):
    result = db.execute(sql, params)
    fields = [c[0] for c in result.description]
    return [dict(zip(fields, row)) for row in result.fetchall()]


def scalar(db, sql, params=()):
    return db.execute(sql, params).fetchone()[0]


def inventory():
    latest = load("config/worksheet.lock.json")["editions"]
    early, = [r for r in load("config/connecticut.lock.json")["editions"] if r["id"] == "ctearly"]
    need(sorted(s["year"] for s in latest) == list(range(2011, 2025)), "Current edition coverage")
    lock = load("config/retirement.lock.json")
    editions = [dict(early, year=2023), *latest]
    need(len({s["id"] for s in editions}) == len(editions) == len(lock["projections"]),
         "Duplicate or missing Medicare editions")
    return editions, lock


def read_index(db, folder):
    """Retain each source row before looking for numeric fields or matching a name."""
    sources, lock = inventory()
    metadata = []
    scratch = folder / "report_records.csv"
    with scratch.open("w", newline="", encoding="ascii") as output:
        writer = csv.writer(output)
        for source in sources:
            edition, year = source["id"], source["year"]
            early = edition == "ctearly"
            vintage = "early" if early else "current"
            projection = lock["projections"]["earlier" if early else str(year)]
            cells = checked(projection)
            with ZipFile(checked(source)) as z:
                rpt, = [n for n in z.namelist() if n.lower().endswith("_rpt.csv")]
                nmrc, = [n for n in z.namelist() if n.lower().endswith("_nmrc.csv")]
                need(z.getinfo(rpt).file_size < 2_000_000, "Report member too large")
                with z.open(rpt) as f:
                    raw = csv.reader(io.TextIOWrapper(f, encoding="ascii", newline=""), strict=True)
                    n = 0
                    for n, r in enumerate(raw, 1):
                        need(len(r) == 18 and r[0].isdigit() and re.fullmatch("[A-Z0-9]{6}", r[2])
                             and r[4] and r[5] and r[6], f"Invalid filing {edition} record {n}")
                        writer.writerow([edition, vintage, year, r[0], r[2], r[4], r[5], r[6],
                                         r[7], r[13], r[17], n])
            need(n == (6083 if early else source["rows"]), "RPT row count drift")
            modified = parsedate_to_datetime(source["modified" if early else "last_modified"])
            captured = datetime.fromisoformat(source["captured_at"])
            need(modified <= captured, "Invalid source timestamp")
            metadata.append(dict(id=edition, year=year, vintage=vintage, url=source["url"],
                                 sha256=source["sha256"], bytes=source["bytes"], path=source["path"],
                                 modified=modified.isoformat(), captured_at=captured.isoformat(),
                                 rpt=rpt, member=nmrc, reports=n, cells=projection["rows"],
                                 extract=projection["path"], extract_sha256=projection["sha256"]))
            db.execute("""INSERT INTO worksheet_cells
                SELECT ?, report, part, line,
                       CASE part WHEN 2 THEN 4 WHEN 3 THEN 4 WHEN 4 THEN 1 WHEN 5 THEN 2 END,
                       amount, nmrc
                FROM read_csv(?, header=true, auto_detect=false,
                     columns={'report':'VARCHAR','part':'INTEGER','line':'INTEGER',
                              'amount':'BIGINT','nmrc':'INTEGER'})""", [edition, str(cells)])
    db.execute("""CREATE TABLE editions (
        edition VARCHAR PRIMARY KEY, year INTEGER, vintage VARCHAR, url VARCHAR, sha256 VARCHAR,
        bytes BIGINT, path VARCHAR, modified TIMESTAMPTZ, captured_at TIMESTAMPTZ,
        rpt VARCHAR, member VARCHAR, reports INTEGER, cells INTEGER, extract_path VARCHAR, extract_sha256 VARCHAR)""")
    db.executemany("INSERT INTO editions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   [list(m.values()) for m in metadata])
    db.execute("""CREATE TEMP TABLE raw_filings AS SELECT * FROM read_csv(?, header=false,
        auto_detect=false, dateformat='%m/%d/%Y', columns={
          'edition':'VARCHAR','vintage':'VARCHAR','year':'INTEGER','report':'VARCHAR',
          'ccn':'VARCHAR','status':'VARCHAR','first_day':'DATE','last_day':'DATE',
          'processed':'DATE','created':'DATE','receipt':'DATE','rpt_row':'INTEGER'})""", [str(scratch)])
    scratch.unlink()
    # The National projection supplies a display name and state, never a match by name.
    db.execute("""CREATE TEMP TABLE labels AS SELECT year, report, ccn, begin AS first_day,
        "end" AS last_day, status, processed, rpt_row, name, state FROM read_parquet(?)""",
               [str(checked(lock["reports"]))])
    db.execute("""CREATE TABLE filings AS SELECT r.*, l.name, l.state
        FROM raw_filings r LEFT JOIN labels l ON r.vintage='current' AND r.year=l.year
        AND r.report=l.report AND r.ccn=l.ccn AND r.first_day=l.first_day AND r.last_day=l.last_day
        AND r.rpt_row=l.rpt_row AND r.processed=l.processed AND r.status=l.status""")
    n, labeled, current, missing = db.execute("""SELECT count(*), count(name),
        countif(vintage='current'), countif(first_day>last_day OR first_day IS NULL OR last_day IS NULL)
        FROM filings""").fetchone()
    need(n == sum(m["reports"] for m in metadata) and not missing and
         current == labeled == scalar(db, "SELECT count(*) FROM labels"), "National report join drift")
    return metadata


def validate_grain(db):
    for table, key in (("filings", "edition,report"), ("filings", "edition,rpt_row"),
                       ("worksheet_cells", "edition,report,part,line,col"),
                       ("worksheet_cells", "edition,nmrc")):
        need(scalar(db, f"SELECT count(*)=count(distinct ({key})) FROM {table}"),
             f"Duplicate {table} key {key}")
    need(not scalar(db, """SELECT count(*) FROM worksheet_cells
        ANTI JOIN filings USING (edition, report)"""), "Unlinked numeric cell")


def reconcile(db, metadata):
    """Conserve the complete filing population and line 5 dollars in each edition."""
    totals = records(db, """WITH source AS (
        SELECT edition, count(*) AS cells, countif(part=3 AND line=500) AS present,
               sum(amount) FILTER(part=3 AND line=500) AS total FROM worksheet_cells GROUP BY edition)
        SELECT edition, cells, present, total, count(*) AS reports, count(benefits) AS matched,
               sum(benefits) AS dollars FROM wage_reports JOIN source USING(edition)
        GROUP BY ALL ORDER BY edition""")
    by_key = {m["id"]: m for m in metadata}
    need(len(totals) == len(metadata), "Missing edition")
    for r in totals:
        m = by_key[r["edition"]]
        need((r["cells"], r["reports"], r["present"], r["total"]) ==
             (m["cells"], m["reports"], r["matched"], r["dollars"]), "Edition totals drift")
        m.update(line5_present=r["present"], line5_total=r["total"])


def comparison_counts(db):
    counts, = records(db, """SELECT count(early_report) AS early, count(latest_report) AS latest,
        countif(match='paired') AS paired, countif(match='early_only') AS early_only,
        countif(match='latest_only') AS latest_only, countif(match='ambiguous') AS ambiguous,
        countif(reissued) AS reissued, countif(reissued AND delta IS NOT NULL) AS comparable,
        countif(reissued AND delta<>0) AS changed, countif(reissued AND abs(delta)>=1000000) AS large,
        sum(early_amount) AS early_total, sum(latest_amount) AS latest_total
        FROM wage_comparisons""")
    for vintage, side in (("early", "early"), ("current", "latest")):
        actual = db.execute("""SELECT count(*), sum(benefits) FROM wage_reports
            WHERE year=2023 AND vintage=?""", [vintage]).fetchone()
        need(actual == (counts[side], counts[side+"_total"]), "Comparison changed count or dollars")
    return counts


def populate(db, folder):
    from pipeline import medicare_identity
    db.execute("SET threads=1")
    db.execute("SET TimeZone='UTC'")
    db.execute("""CREATE TABLE worksheet_cells (
        edition VARCHAR NOT NULL, report VARCHAR NOT NULL, part INTEGER NOT NULL, line INTEGER NOT NULL,
        col INTEGER NOT NULL, amount BIGINT NOT NULL, nmrc INTEGER NOT NULL)""")
    metadata = read_index(db, folder)
    validate_grain(db)
    db.execute((ROOT/"warehouse/medicare.sql").read_text("utf8"))
    reconcile(db, metadata)
    db.execute((ROOT/"warehouse/wage_comparison.sql").read_text("utf8"))
    counts = comparison_counts(db)
    counts.update(reports=sum(m["reports"] for m in metadata),
                  cells=sum(m["cells"] for m in metadata), editions=len(metadata))
    need(counts == dict(early=6083, latest=6109, paired=6079, early_only=4, latest_only=30, ambiguous=0,
                        reissued=941, comparable=939, changed=459, large=220, reports=92299, cells=967098,
                        editions=15, early_total=128235772860, latest_total=113427666637),
         "Review changed Medicare control totals")
    identity = medicare_identity.build(db)
    n, keys, hits, total = db.execute("""SELECT count(*), count(distinct w.report),
        count(i.report), sum(w.benefits) FROM wage_reports w LEFT JOIN identity_checks i
        USING(edition,report,ccn,first_day,last_day) WHERE w.edition='hcris-2023'""").fetchone()
    need(n == keys == hits == counts["latest"] == scalar(db, "SELECT count(*) FROM identity_checks")
         and total == counts["latest_total"], "Provider evidence multiplied or lost a filing")
    return dict(schema=1, engine="DuckDB "+duckdb.__version__, files=code_hashes(),
                sources=metadata, counts=counts, identity=identity)


def export(db, folder, table, order):
    path = folder/(table+".parquet")
    db.execute(f"COPY (SELECT * FROM {table} ORDER BY {order}) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",
               [str(path)])
    db.read_parquet(str(path)).create_view("roundtrip", replace=True)
    for left, right in ((table, "roundtrip"), ("roundtrip", table)):
        need(not scalar(db, f"SELECT count(*) FROM (SELECT * FROM {left} EXCEPT ALL SELECT * FROM {right})"),
             f"Parquet round trip {table}")
    db.execute("DROP VIEW roundtrip")
    return dict(rows=scalar(db, f"SELECT count(*) FROM {table}"), bytes=path.stat().st_size, sha256=digest(path))


def release(key=None, home=HOME):
    if key is None:
        key = json.loads((home/"selected.json").read_bytes())["id"]
    need(re.fullmatch("[0-9a-f]{16}", key), "Invalid Medicare release key")
    folder = home/key
    info = json.loads((folder/"manifest.json").read_bytes())
    need(fingerprint(info) == key and set(info["tables"]) == set(ORDER), "Invalid Medicare manifest")
    for table, meta in info["tables"].items():
        path = folder/(table+".parquet")
        need(path.stat().st_size == meta["bytes"] and digest(path) == meta["sha256"],
             f"Changed Medicare table {table}")
    return key, info


def selected_id():
    key, info = release()
    need(info["files"] == code_hashes(), "Rebuild Medicare for these source locks and transformations")
    return key


def attach(db, key=None):
    """Attach all six snapshots read-only. Explicit historical ids never follow the selector."""
    key, info = release(key)
    for table in ORDER:
        db.read_parquet(str(HOME/key/(table+".parquet"))).create_view(table)
    return key, info


def edition_as_of(db, year, instant, clock="modified"):
    """Return the last observed edition by a chosen clock, never interpolate a missing year."""
    need(clock in ("modified", "captured_at") and instant.utcoffset() is not None,
         "Choose a source or retrieval clock and a timezone-aware cutoff")
    candidates = db.execute(f"""SELECT edition FROM editions WHERE year=? AND {clock}<=?
        QUALIFY dense_rank() OVER (ORDER BY {clock} DESC)=1""", [year, instant]).fetchall()
    need(len(candidates) <= 1, "Indistinguishable editions at this cutoff")
    return candidates[0][0] if candidates else None


def filing(edition, report):
    with duckdb.connect() as db:
        attach(db)
        row, = records(db, """SELECT * FROM wage_reports WHERE edition=? AND report=?""", [edition, report])
        return {k: v.isoformat() if hasattr(v, "isoformat") else v for k, v in row.items()}


def select(folder, info, home=HOME):
    key = fingerprint(info)
    dest = home/key
    if not dest.exists():
        capture.save(folder/"manifest.json", packed(info))
        folder.rename(dest)
    release(key, home)
    pointer = home/"selected.json"
    data = packed({"id": key})
    if not pointer.exists() or pointer.read_bytes() != data:
        capture.save(pointer, data, replace=True)
    return key


def run(build):
    HOME.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=HOME, prefix=".stage-") as tmp:
        folder = Path(tmp)/"candidate"
        folder.mkdir()
        with duckdb.connect() as db:
            info = populate(db, folder)
            info["tables"] = {t: export(db, folder, t, order) for t, order in ORDER.items()}
        if build:
            key = select(folder, info)
        else:
            key, previous = release()
            need(previous == info, "Medicare replay differs from the selected release")
        print(key, info["counts"], sum(t["bytes"] for t in info["tables"].values()), "bytes")
        print({k: v for k, v in info["identity"].items() if k != "sources"})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--verify", action="store_true")
    run(cli.parse_args().build)
