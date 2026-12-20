"""Build an immutable local release and atomically select it for the offline site."""
import argparse
from collections import Counter
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import perf_counter

import duckdb

import capture
import reconcile

ROOT = Path(__file__).resolve().parents[1]
ACTIVE = ROOT / "site/release.js"
PREFIX = "window.MOC_RELEASE = "
MODEL = ["warehouse/reports.sql", "warehouse/checks.sql", "pipeline/build.py",
         "pipeline/reconcile.py", "pipeline/capture.py"]
DETAIL = ["ccn", "hospital", "city", "state", "kind", "starts", "ends", "revenue",
          "expense", "service_income", "net_income", "report_id", "csv_record", "disposition"]


def packed(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, default=str)


def info(path):
    with path.open("rb") as stream:
        from hashlib import file_digest
        return {"bytes": path.stat().st_size, "sha256": file_digest(stream, "sha256").hexdigest()}


def required(test, message):
    if not test:
        raise ValueError(message)


def definition():
    lock = json.loads((ROOT / capture.LOCK).read_bytes())
    capture.validate(lock)
    geo = json.loads((ROOT / "config/geography.lock.json").read_bytes())
    output = geo["output"]
    required(info(ROOT / "site/states.js") == {k: output[k] for k in ("bytes", "sha256")},
             "State geometry differs from geographic lock")
    required(set(output["postal_codes"]) == set(reconcile.STATES), "Unexpected state coverage")
    # Normalize source text for cross-platform LF vs CRLF checkouts.
    model = {s: sha256((ROOT/s).read_text("utf-8").encode()).hexdigest() for s in MODEL}
    evidence = dict(cms=lock, geography=geo, model=model, duckdb=duckdb.__version__)
    version = sha256(packed(evidence).encode()).hexdigest()[:16]
    return version, evidence


def load(db, lock):
    db.execute("SET threads=2; SET memory_limit='512MB'; SET preserve_insertion_order=true")
    db.execute("CREATE TABLE jurisdictions(code VARCHAR PRIMARY KEY)")
    db.executemany("INSERT INTO jurisdictions VALUES (?)", [(s,) for s in reconcile.STATES])
    db.execute("""CREATE TABLE editions(file_year INTEGER PRIMARY KEY, source_sha VARCHAR UNIQUE,
                  source_rows INTEGER, source_url VARCHAR, publisher_modified DATE, captured_at TIMESTAMPTZ)""")
    for i, edition in enumerate(lock["editions"]):
        db.execute("INSERT INTO editions VALUES (?,?,?,?,?,?)",
                   [edition[k] for k in ("year", "sha256", "rows", "url", "modified", "captured_at")])
        db.execute(("INSERT INTO landing " if i else "CREATE TEMP TABLE landing AS ") + """
            SELECT ?::INTEGER AS file_year, ? AS source_sha, ordinality AS csv_record,
                   * EXCLUDE(ordinality)
            FROM read_csv(?, header=true, all_varchar=true, parallel=false, strict_mode=true)
            WITH ORDINALITY""", [edition["year"], edition["sha256"], str(ROOT / edition["path"])])
    db.execute((ROOT / "warehouse/reports.sql").read_text("utf-8"))
    db.execute("DROP TABLE landing")
    checks = dict(db.execute((ROOT / "warehouse/checks.sql").read_text("utf-8")).fetchall())
    required(checks and not any(checks.values()), f"SQL checks failed {checks}")
    return checks


def export(db, path, lock, version):
    series = {kind: {} for kind in reconcile.KINDS}
    notes = {}
    for e in lock["editions"]:
        y = e["year"]
        # Independently parse the original bytes and check every denominator and numerator.
        expected = reconcile.recompute(e)
        for kind in series:
            current = {s: [0, 0, 0, 0] for s in ["US", *reconcile.STATES]}
            for region, *vec in db.execute(
                    "SELECT region,n,service_loss,net_loss,recovery FROM indicators WHERE file_year=? AND kind=?",
                    [y,kind]).fetchall():
                current[region] = vec
            required(current == expected[kind] and current["US"][0], f"CSV disagreement in {y} {kind}")
            series[kind][str(y)] = current
        records = db.execute("SELECT " + ",".join(DETAIL) +
            " FROM reports WHERE file_year=? ORDER BY state,hospital,ccn,csv_record", [y]).fetchall()
        reasons = Counter(row[-1] for row in records)
        required(len(records) == e["rows"], "Lost records during export")
        required(reasons["Included"] == sum(expected[k]["US"][0] for k in series), "Eligible count mismatch")
        notes[str(y)] = dict(sorted(reasons.items()))
        # Keep report dates and source keys beside the financial facts in each annual shard.
        shard = f"window.MOC_ROWS['{version}-{y}'] = " + packed(records) + ";\n"
        (path / f"{y}.js").write_bytes(shard.encode())
    return {"series": series, "reasons": notes}


def verify_release(site, warehouse, version, evidence):
    manifest = json.loads((site / "manifest.json").read_bytes())
    required(manifest["id"] == version and manifest["inputs"] == evidence, "Unexpected release identity")
    expected_files = {f"{e['year']}.js" for e in evidence["cms"]["editions"]} | {"release.js"}
    for group, base, names in [
        ("site", site, expected_files),
        ("warehouse", warehouse, {"finance.duckdb","reports.parquet","indicators.parquet"})]:
        required(set(manifest[group]) == names, "Incomplete artifact list")
        for filename, stats in manifest[group].items():
            required(info(base / filename) == stats, f"Artifact mismatch {filename}")
    js = (site / "release.js").read_bytes()
    required(js.startswith(PREFIX.encode()) and js.endswith(b";\n"), "Invalid browser release")
    meta = json.loads(js[len(PREFIX):-2])
    required(meta["id"] == version and meta["editions"] == evidence["cms"]["editions"], "Wrong input lock")
    return js


def produce(version, evidence, site, warehouse):
    start = perf_counter()
    site.mkdir()
    warehouse.mkdir()
    lock = evidence["cms"]
    with duckdb.connect(str(warehouse / "finance.duckdb")) as db:
        checks = load(db, lock)
        for table, order in [("reports","file_year,csv_record"),("indicators","file_year,kind,region")]:
            target = str(warehouse / f"{table}.parquet")
            db.execute(f"COPY (SELECT * FROM {table} ORDER BY {order}) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",
                       [target])
            diff = db.execute(f"""SELECT count(*) FROM (
                (SELECT * FROM {table} EXCEPT ALL SELECT * FROM read_parquet(?)) UNION ALL
                (SELECT * FROM read_parquet(?) EXCEPT ALL SELECT * FROM {table}))""",[target,target]).fetchone()[0]
            required(not diff, f"Parquet round-trip mismatch in {table}")
        results = export(db, site, lock, version)
    products = {p.name:info(p) for p in warehouse.iterdir()}
    record = dict(id=version, built=datetime.now(UTC).isoformat(timespec="seconds"),
                  seconds=round(perf_counter()-start,2), years=[e["year"] for e in lock["editions"]],
                  editions=lock["editions"], geo=evidence["geography"], checks=checks, columns=DETAIL,
                  warehouse=products, engine=evidence["duckdb"], **results)
    (site / "release.js").write_bytes((PREFIX+packed(record)+";\n").encode())
    manifest = dict(id=version,inputs=evidence,warehouse=products,site={p.name:info(p) for p in site.iterdir()})
    (site / "manifest.json").write_bytes((json.dumps(manifest,indent=2)+"\n").encode())
    verify_release(site, warehouse, version, evidence)


def build(check=False):
    version, evidence = definition()
    capture.verify(evidence["cms"])
    site = ROOT / "site/data" / version
    warehouse = ROOT / "data/releases" / version
    if not check and not site.exists():
        site.parent.mkdir(parents=True,exist_ok=True)
        warehouse.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=ROOT, prefix=".stage-") as name:
            stage = Path(name)
            produce(version, evidence, stage / "site", stage / "warehouse")
            required(definition() == (version,evidence), "Inputs changed during build")
            if warehouse.exists():
                raise ValueError("Orphan warehouse exists. Follow recovery in docs/runbook.md.")
            (stage / "warehouse").rename(warehouse)
            (stage / "site").rename(site)
    js = verify_release(site, warehouse, version, evidence)
    if ACTIVE.exists() and ACTIVE.read_bytes() == js:
        print(f"Verified {version}. No files published on replay.")
    elif check:
        raise ValueError("Selected release differs from the current verified inputs")
    else:
        capture.save(ACTIVE, js, replace=True)
        print(f"Activated {version} locally.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="Verify the selected bundle, inputs and SQL without writing")
    build(parser.parse_args().check)
