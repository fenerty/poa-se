"""Build Medicare inpatient history against the selected financial and claims releases.

Calendar totals, fiscal-year detail, and the independent national summaries
remain separate. Only --build selects a new release. Both modes are offline.
"""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import duckdb

from pipeline import capture, claims, claims_legacy, inpatient_capture, medicare
from pipeline import inpatient_receipt as receipt
from pipeline.investigations import ROOT, checked, digest, need
from pipeline.medicare import records, scalar

HOME = ROOT / "data/inpatient"
SELECTOR = ROOT / "site/inpatient-release.js"
FILES = ("pipeline/inpatient.py", "pipeline/inpatient_capture.py", "pipeline/inpatient_receipt.py",
         "warehouse/inpatient_history.sql", "warehouse/inpatient_research.sql",
         inpatient_capture.LOCK, *claims_legacy.FILES)
ORDER = {
    **claims_legacy.ORDER,
    "inpatient_provider": "year, ccn", "inpatient_service": "year, ccn, drg",
    "inpatient_finance": "year, ccn", "inpatient_year": "year",
    "inpatient_common": "year, pair, drg", "inpatient_mix": "year, pair, stage",
    "inpatient_study": "period, ccn", "inpatient_results": "period, cohort, cutoff, low_volume",
    "inpatient_sensitivity": "period, cohort, cutoff, weighting",
}
# Chronic-condition fields changed in 2017. Keep the common payment measures.
FIELDS = {
    "provider": """Rndrng_Prvdr_Org_Name AS name, Rndrng_Prvdr_City AS city,
          Tot_Benes AS beneficiaries, Tot_Mdcr_Pymt_Amt AS medicare,
          Tot_Pymt_Amt AS total_payment, Tot_Submtd_Cvrd_Chrg AS charges""",
    "service": """DRG_Cd AS drg, DRG_Desc AS drg_desc, Avg_Mdcr_Pymt_Amt AS avg_medicare,
          Avg_Tot_Pymt_Amt AS avg_total, Avg_Submtd_Cvrd_Chrg AS avg_charge""",
}


def inputs():
    """Check pinned bytes, catalog dates, and both 2024 receipts."""
    parent = claims.receipt.decode(claims.SELECTOR.read_bytes(), claims._parent())
    lock = json.loads((ROOT / inpatient_capture.LOCK).read_bytes())
    sources = lock["editions"] + [s for s in parent["manifest"]["sources"]
                                 if s["id"] in ("provider-2024", "service-2024")]
    lookup = {e["id"]: e for e in sources}
    need(len(lookup) == len(sources) == 24 and set(lookup) == set(lock["controls"]),
         "Unexpected calendar-year inventory")
    for spec in inpatient_capture.discover():
        row = lookup[spec["id"]]
        keys = ("url", "path") if spec["year"] == 2024 else spec.keys()
        need(all(row[k] == spec[k] for k in keys), "Review CMS edition " + spec["id"])
        checked(row)
    for legacy in claims_legacy.sources():
        checked(legacy)
    return dict(schema=1, claims=parent["id"], financial=parent["manifest"]["financial"],
                software=dict(duckdb=duckdb.__version__),
                sources=sources + claims_legacy.sources(), files={path: digest(path) for path in FILES})


def load_calendar(db, temp):
    """Decode each edition independently. Ten CSVs contain Windows dashes.
    Keep original bytes and the CSV record number, including the header.
    """
    controls = json.loads((ROOT / inpatient_capture.LOCK).read_bytes())["controls"]
    for e in inpatient_capture.discover():
        family, year = e["family"], e["year"]
        path = ROOT / e["path"]
        checks = controls[e["id"]]
        if checks["encoding"] != "utf-8":
            converted = temp / "converted.csv"
            converted.write_bytes(path.read_bytes().decode(checks["encoding"]).encode())
            path = converted
        with path.open(encoding="utf-8", newline="") as src:
            header = next(csv.reader(src))
        need(sha256("\n".join(header).encode()).hexdigest() == checks["header_sha"], "CSV schema drift")
        verb = "CREATE TEMP TABLE history_" + family + " AS " if year == 2013 else (
            "INSERT INTO history_" + family + " BY NAME ")
        db.execute(verb + f"""
            SELECT ?::INTEGER AS year, Rndrng_Prvdr_CCN AS ccn, Rndrng_Prvdr_State_Abrvtn AS state,
                   Tot_Dschrgs AS discharges, (ordinality+1)::INTEGER AS source_row, {FIELDS[family]}
            FROM read_csv(?, all_varchar=true, header=true, parallel=false, strict_mode=true)
            WITH ORDINALITY""", [year, str(path)])
    db.execute((ROOT / "warehouse/inpatient_history.sql").read_text("utf-8"))
    db.execute("DROP TABLE history_provider; DROP TABLE history_service")
    return controls


def reconcile(db, controls):
    """Check each CSV against independent counts and dollar sums from Python.
    Equality across stages prevents a duplicate link from adding revenue.
    """
    for table in ("inpatient_provider", "inpatient_finance"):
        report = db.execute(f"""
            SELECT year, count(*), count(DISTINCT ccn), sum(discharges),
                   sum(medicare), sum(total_payment), sum(charges), count(*)-count(medicare)
            FROM {table} GROUP BY year ORDER BY year""").fetchall()
        expected = []
        for year in inpatient_capture.YEARS:
            c = controls[f"provider-{year}"]
            expected.append((year, c["rows"], c["rows"], c["Tot_Dschrgs"], c["Tot_Mdcr_Pymt_Amt"],
                             c["Tot_Pymt_Amt"], c["Tot_Submtd_Cvrd_Chrg"], c.get("missing_Tot_Mdcr_Pymt_Amt", 0)))
        need(report == expected, "Provider control mismatch in " + table)
    report = db.execute("""
        SELECT year, count(*), count(DISTINCT (ccn,drg)), count(DISTINCT ccn),
               sum(discharges), min(discharges), count(avg_medicare)
        FROM inpatient_service GROUP BY year ORDER BY year""").fetchall()
    expected = []
    for year in inpatient_capture.YEARS:
        c = controls[f"service-{year}"]
        expected.append((year, c["rows"], c["rows"], c["providers"], c["Tot_Dschrgs"], 11, c["rows"]))
    need(report == expected, "Disclosed group control mismatch")
    need(not scalar(db, """SELECT count(*) FROM inpatient_service s
         LEFT JOIN inpatient_provider p USING (year,ccn)
         WHERE p.ccn IS NULL OR s.state IS DISTINCT FROM p.state OR length(s.ccn)<>6 OR length(drg)<>3
            OR s.avg_medicare>s.avg_total OR s.avg_medicare<0"""), "Unmatched or malformed DRG")
    need(not scalar(db, """SELECT count(*) FROM inpatient_year
         WHERE aligned+offsets+unavailable<>providers OR disclosed<>(
           SELECT sum(discharges) FROM inpatient_service s WHERE s.year=inpatient_year.year)"""),
         "Discharge reconciliation")
    need(not scalar(db, """SELECT count(*) FROM inpatient_finance WHERE
         fiscal_status='aligned' AND (starts<>make_date(year,1,1) OR ends<>make_date(year,12,31))
         OR detail_status='review' AND coverage IS NOT NULL"""), "Date or suppression rule")
    need(scalar(db, "SELECT count(*) FROM inpatient_mix") == 96 and
         not scalar(db, """SELECT count(*) FROM inpatient_mix m JOIN claims_mix p USING(year,pair,stage)
            WHERE m.groups_shared<>p.groups_shared OR abs(m.gap-p.gap)>0.0001"""),
         "Comparison changed in the overlapping claims year")

    need(db.execute("""SELECT year,ccn,discharges,visible_cases FROM inpatient_finance
         WHERE detail_status='review' ORDER BY year""").fetchall() == [
             (2015, "340168", 181, 182), (2017, "340168", 334, 336),
             (2021, "340168", 460, 462), (2024, "110209", 539, 540)],
         "Revisit service-detail discrepancies")
    # Preserve the paper's rounding convention. Do not test the paper's
    # quality outcomes against a payment-only warehouse.
    need(db.execute("""SELECT low_hospitals,high_hospitals,low_cases,high_cases,
        round(low_mean),round(high_mean),round_first FROM inpatient_sensitivity
        WHERE period='FY' AND cohort='all' AND cutoff=100 ORDER BY weighting""").fetchall() ==
         [(1263, 1439, 60895, 397364, 13289, 12131, 70516410),
          (1263, 1439, 60895, 397364, 13026, 12087, 57180405)], "Review Table 2 replication")
    need(scalar(db, "SELECT count(*) FROM inpatient_study") == 5405 and
         scalar(db, "SELECT count(DISTINCT (period,ccn)) FROM inpatient_study") == 5405,
         "Study financial join changed denominator")


def json_values(value):
    """Preserve dates as ISO strings. Convert decimals only for display."""
    return json.loads(json.dumps(value, allow_nan=False, default=claims.claims_view._encode))


def project(db):
    """Project one small overview and lazily loaded provider files.
    CY2024 already ships with the parent. Never duplicate its provider payload.
    """
    view = dict(
        years=records(db, "SELECT * FROM inpatient_year ORDER BY year"),
        mixes=records(db, "SELECT * FROM inpatient_mix ORDER BY year,pair,stage"),
        study=records(db, "SELECT * FROM inpatient_sensitivity ORDER BY period,cohort,cutoff,weighting"),
        exceptions=records(db, """SELECT f.year, f.ccn, f.name, f.discharges, f.source_row,
            f.visible_cases, f.drgs, min(s.source_row) AS first_row, max(s.source_row) AS last_row
            FROM inpatient_finance f JOIN inpatient_service s USING(year,ccn)
            WHERE f.detail_status='review' GROUP BY ALL ORDER BY f.year"""),
        crosswalk=records(db, """SELECT count(*) AS shared,
            count_if((f.discharges<=100)<>(c.discharges<=100)) AS switched
            FROM inpatient_study f JOIN inpatient_study c USING(ccn)
            WHERE f.period='FY' AND c.period='CY'""")[0])
    shards = {}
    for year in inpatient_capture.YEARS[:-1]:
        rows = db.execute("""SELECT * EXCLUDE(year) FROM inpatient_finance
            WHERE year=? ORDER BY state,name,ccn""", [year])
        data = dict(year=year, fields=[field[0] for field in rows.description], providers=rows.fetchall())
        data["groups"] = records(db, """SELECT * EXCLUDE(pooled_cases)
            FROM inpatient_common WHERE year=? ORDER BY pair,pooled_cases DESC,drg""", [year])
        shards[str(year)] = receipt.script(f"window.POA_YEAR_{year} = ".encode(), json_values(data))
    return json_values(view), shards


def validate(folder, key):
    """Validate analytical bytes before attaching even a historical release."""
    meta = json.loads((folder / "manifest.json").read_bytes())
    need(receipt.fingerprint(meta) == key and set(meta["tables"]) == set(ORDER),
         "Inconsistent inpatient manifest")
    for table, row in meta["tables"].items():
        path = folder / (table + ".parquet")
        need(path.stat().st_size == row["bytes"] and digest(path) == row["sha256"],
             "Changed inpatient product " + table)
    need(digest(folder / "overview.json") == meta["view_sha256"], "Changed inpatient overview")
    return meta


def attach(db, key=None):
    """Open the selected warehouse or a retained release and its own parents."""
    if key is None:
        parent = claims.receipt.decode(claims.SELECTOR.read_bytes(), claims._parent())
        key = receipt.decode(SELECTOR.read_bytes(), parent["id"])["id"]
    need(isinstance(key, str) and re.fullmatch("[a-f0-9]{16}", key), "Invalid inpatient ID")
    folder = HOME / key
    meta = validate(folder, key)
    _, parent = claims.attach(db, meta["claims"])
    need(parent["financial"] == meta["financial"], "Different financial parent")
    for table in ORDER:
        db.read_parquet(str(folder / (table + ".parquet"))).create_view(table)
    return key, meta


def run(select):
    config = inputs()
    HOME.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=HOME, prefix=".stage-") as stage:
        temp = Path(stage)
        folder = temp / "candidate"
        folder.mkdir()
        with duckdb.connect() as db:
            db.execute("SET threads=1; SET TimeZone='UTC'")
            claims.attach(db, config["claims"])
            controls = load_calendar(db, temp)
            legacy = claims_legacy.build(db)
            db.execute((ROOT / "warehouse/inpatient_research.sql").read_text("utf-8"))
            reconcile(db, controls)
            view, shards = project(db)
            # Each Parquet product is read back and checked in both directions.
            tables = {name: medicare.export(db, folder, name, order) for name, order in ORDER.items()}
        data = receipt.pack(view)
        meta = dict(config, legacy=legacy, tables=tables, view_sha256=capture.digest(data),
                    shards={year: capture.digest(blob) for year, blob in shards.items()})
        key = receipt.fingerprint(meta)
        capture.save(folder / "overview.json", data)
        capture.save(folder / "manifest.json", receipt.pack(meta))
        validate(folder, key)
        need(inputs() == config, "Source drift during build")
        target = HOME / key
        if select and not target.exists():
            folder.rename(target)
        need(validate(target, key) == meta, "Different retained products")
        # Content-addressed shards are harmless until selection. On a failure,
        # the previous selector still references all of its original files.
        for name, expected in receipt.shards(meta):
            if select:
                capture.save(ROOT / name, shards[Path(name).name[:4]])
            need(digest(name) == expected, "Changed year file " + name)
        payload = receipt.script(receipt.PREFIX, dict(id=key, manifest=meta, view=view))
        receipt.decode(payload, config["claims"])
        if select:
            capture.save(SELECTOR, payload, replace=True)
        need(SELECTOR.read_bytes() == payload, "Inpatient replay differs")
        print("Selected" if select else "Verified", key, sum(r["bytes"] for r in tables.values()),
              "Parquet bytes,", sum(map(len, shards.values())), "year file bytes")
        return key


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--build", action="store_true", help="Select an offline build")
    modes.add_argument("--verify", action="store_true", help="Rebuild without changing selection")
    run(parser.parse_args().build)
