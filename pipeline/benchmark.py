"""Did Medicare hospital rates change when the comparison labels disappeared?

Bronze is ten dated CMS ZIPs. Silver preserves one observation per edition,
measure, and reporting unit. Never coalesce two vintages or backfill a
withdrawn judgment. Only the build connection can see the facility IDs.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BRONZE = ROOT / "data/benchmark/bronze"
INPUTS = ("config/benchmark.lock.json", "config/enrollment.lock.json",
          "config/medicare-geography.lock.json", "warehouse/medicare_checks.sql",
          "config/outpatient.lock.json", "warehouse/joint_activity.sql")
LOCK_SHA = "63f820ca76f7212a7900f845ed2685926e40105d35d3ce54904d5fbf7b54dedb"
OUTPUT = "site/checks-data.js"
PREFIX = b"window.POA_CHECKS = "
REVIEWED_SHA = "31206ddb08bebe2a5f82f52a3023c80a40d7cfdd861abf38cdd1fa06718582f4"
TABLES = ("quality_intervals", "quality_national", "medicare_enrollment", "medicare_geography")
HIP = "COMP_HIP_KNEE"
APR = "2025-04-30"
MAY, AUG, SEP = "2026-05-13", "2026-08-13", "2026-09-30"
# Preselect every conventional mortality and readmission measure in these
# two files, both hybrids, and all four outpatient controls. OP units differ.
EDAC = {"EDAC_30_AMI", "EDAC_30_HF", "EDAC_30_PN"}
MEASURES = {HIP, *EDAC, "Hybrid_HWM", "Hybrid_HWR", "OP_32", "OP_35_ADM", "OP_35_ED", "OP_36",
            *("MORT_30_" + k for k in ("AMI", "CABG", "COPD", "HF", "PN", "STK")),
            *("READM_30_" + k for k in ("AMI", "CABG", "COPD", "HF", "HIP_KNEE", "PN"))}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sources():
    data = (ROOT / INPUTS[0]).read_bytes()
    require(sha256(data).hexdigest() == LOCK_SHA, "Review changed benchmark lock")
    return json.loads(data)["files"]


def archive(record, fetch=False):
    """Trust the pinned ZIP bytes and member hashes, never a mutable index size."""
    name = "hospitals_" + record["revision"] + ".zip"
    path = BRONZE / name
    if fetch and not path.exists():
        require(record["url"] == "https://data.cms.gov/provider-data/sites/default/files/"
                "dataset-archives/theme/hospitals/" + name, "Review archive URL")
        with urlopen(record["url"], timeout=120) as response:
            content = response.read(record["bytes"] + 1)
        require(sha256(content).hexdigest() == record["sha256"], "CMS has changed " + name)
        BRONZE.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(content)
    require(path.stat().st_size == record["bytes"] and
            sha256(path.read_bytes()).hexdigest() == record["sha256"], "Review " + name)
    return path


# CSV record one is the header. All selected records retain their original
# ordinal even when another measure precedes them or a value is unavailable.
PERIOD = """
    "Measure ID" AS measure,
    strptime("Start Date", '%m/%d/%Y')::DATE AS period_start,
    strptime("End Date", '%m/%d/%Y')::DATE AS period_end"""
NATIONAL = PERIOD + """,
    "National Rate"::DECIMAL(6,2) AS national_rate,
    "Number of Hospitals Better"::INTEGER AS better,
    "Number of Hospitals Same"::INTEGER AS same,
    "Number of Hospitals Worse"::INTEGER AS worse,
    "Number of Hospitals Too Few"::INTEGER AS too_few"""
# EDAC national records use different headings. Keep the rate null, and
# normalize fewer/average/more days into the three favorable-to-adverse bins.
VISIT_COUNTS = NATIONAL
for rate_label, days_label in (("Better", "Fewer"), ("Same", "Average"), ("Worse", "More"), ("Too Few", "Too Small")):
    heading = f'"Number of Hospitals {rate_label}"'
    VISIT_COUNTS = VISIT_COUNTS.replace(heading, f'coalesce({heading}, "Number of Hospitals {days_label}")')
HOSPITAL = PERIOD + """,
    "Facility ID" AS facility, "Denominator"::INTEGER AS cases,
    "Score"::DECIMAL(9,3) AS score, "Lower Estimate"::DECIMAL(9,3) AS low_estimate,
    "Higher Estimate"::DECIMAL(9,3) AS high_estimate,
    "Compared to National" AS comparison, "Footnote" AS footnote"""


def load(db, directory):
    """Read each date as printed and keep CMS facility identifiers local."""
    created = set()
    for record in sources():
        revision = record["revision"]
        with ZipFile(archive(record)) as z:
            for kind, member in record["members"].items():
                raw = z.read(member["name"])
                require(sha256(raw).hexdigest() == member["sha256"], "Review CSV member")
                # Never extract a publisher-supplied path into the filesystem.
                path = directory / "selected.csv"
                path.write_bytes(raw.decode(member["encoding"]).encode())
                national = kind.endswith("national")
                projection = VISIT_COUNTS if kind == "visits_national" else NATIONAL if national else HOSPITAL
                measures = MEASURES if revision in (APR, MAY, AUG, SEP) else {HIP}
                if national or revision == APR:
                    measures = {m for m in measures if not m.startswith("OP_")}
                table = "quality_national" if national else "facility_archive"
                statement = "INSERT INTO " + table if table in created else "CREATE TEMP TABLE " + table + " AS"
                db.execute(f"""
                    {statement}
                    SELECT ?::DATE AS revision, ? AS source_file, source_row,
                           {projection}
                    FROM (SELECT *, (row_number() OVER () + 1)::INTEGER AS source_row
                          FROM read_csv(?, header=true, all_varchar=true, parallel=false,
                                        nullstr=['', 'Not Available', 'Not Applicable']))
                    WHERE "Measure ID" IN (SELECT unnest(?))
                """, [revision, kind, str(path), sorted(measures)])
                created.add(table)


def quality(db, *, retain_ids=False):
    """Verify a full one-to-one match before projecting any cross-release link."""
    with TemporaryDirectory() as directory:
        load(db, Path(directory))
    counts = db.sql("""SELECT revision::VARCHAR, count(DISTINCT measure), count(*),
        count(DISTINCT (facility, measure, period_start, period_end)),
        count_if(facility IS NULL OR period_start IS NULL OR period_end IS NULL
                 OR (low_estimate IS NULL) <> (high_estimate IS NULL))
        FROM facility_archive GROUP BY revision ORDER BY revision""").fetchall()
    require(len(counts) == 10 and all(m == (22 if d in (MAY, AUG, SEP) else 16 if d == APR else 1)
            and n == distinct and not bad for d, m, n, distinct, bad in counts),
            "Review hospital keys and interval coverage")
    require(db.sql("""SELECT count(*), count(DISTINCT revision) FROM quality_national""")
            .fetchone() == (76, 10), "Review national revisions")
    # August and September cover the same period. Link by the full key,
    # never by CSV position. Keep a locator instead of a hospital ranking.
    db.execute("""
        CREATE TEMP TABLE quality_intervals AS
        SELECT h.* EXCLUDE (facility), a.source_row AS august_row,
          CASE WHEN h.measure LIKE 'OP!_%' ESCAPE '!' THEN 'outpatient control'
               WHEN h.measure = 'Hybrid_HWR' AND h.revision >= '2026-08-13' THEN 'unavailable'
               WHEN h.revision = '2026-08-13' THEN 'withdrawn'
               WHEN h.revision >= '2026-09-30' THEN 'withheld'
               ELSE 'prior edition' END AS interval_status
        FROM facility_archive h
        LEFT JOIN (SELECT *, DATE '2026-09-30' AS target FROM facility_archive
                   WHERE revision = '2026-08-13') a
          ON h.revision = a.target AND h.measure = a.measure AND h.facility = a.facility
          AND h.period_start = a.period_start AND h.period_end = a.period_end
        ORDER BY h.revision, h.source_file, h.source_row
    """)
    require(db.table("quality_intervals").count("*").fetchone()[0] == sum(r[2] for r in counts),
            "Hospital match multiplied rows")
    for date, expected in [(MAY, (4792, 1655, 1655)), (AUG, (4790, 1706, 1706)),
                           (SEP, (4790, 1706, 0)), ("2026-12-07", (4787, 1703, 0))]:
        require(db.execute("""SELECT count(*), count(score), count(low_estimate)
            FROM quality_intervals WHERE revision=? AND measure=?""", [date, HIP]).fetchone()
                == expected, "Review hip and knee publication in " + date)
    require(db.sql("""SELECT count_if(august_row IS NULL), count_if(low_estimate IS NOT NULL
        OR comparison IS NOT NULL) FROM quality_intervals WHERE revision='2026-09-30'
        AND measure='COMP_HIP_KNEE'""").fetchone() == (0, 0), "Review withdrawn comparisons")
    if not retain_ids:
        db.execute("DROP TABLE facility_archive")


def attach(db):
    from pipeline import enrollment, geography
    enrollment.attach(db)
    geography.attach(db)
    quality(db)
    return {name: db.table(name).count("*").fetchone()[0] for name in TABLES}


def edition(assets=None):
    """Bind the denominator, numerator, and exact Gold models to one study edition."""
    return sha256(b"".join(assets[p] if assets is not None else (ROOT / p).read_bytes()
                           for p in INPUTS)).hexdigest()[:16]


def overview(db):
    """Use the same Gold SELECTs here and in the read-only browser editor."""
    db.execute((ROOT / INPUTS[3]).read_text(encoding="utf-8"))
    def rows(name, order):
        result = db.execute(f"SELECT * FROM {name} ORDER BY {order}")
        keys = [c[0] for c in result.description]
        return [dict(zip(keys, row, strict=True)) for row in result.fetchall()]
    audit, = rows("quality_diff", "matched")
    widths = rows("quality_widths", "band")
    coverage = rows("enrollment_effect", "year, scenario")
    spending = rows("spending_ranks", "year")
    require((audit["matched"], audit["unchanged"], audit["removed"], audit["labels"],
             audit["inconsistent"]) == (4790, 1706, 1706, 3037, 0), "Review the quality bridge")
    require(len(widths) == 5 and len(coverage) == 21 and len(spending) == 11
            and all(s["jurisdictions"] == 51 for s in spending), "Review comparison coverage")
    result = dict(id=edition(), audit=audit, widths=widths, coverage=coverage, spending=spending)
    return PREFIX + json.dumps(result, separators=(",", ":"), default=float, allow_nan=False).encode() + b";\n"


def verify_public(assets):
    data = assets[OUTPUT]
    require(sha256(data).hexdigest() == REVIEWED_SHA and
            json.loads(data[len(PREFIX):-2])["id"] == edition(assets), "Review Medicare cross-checks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Retrieve only missing, pinned CMS ZIPs")
    mode.add_argument("--verify", action="store_true", help="Compare the reviewed chart with a fresh build")
    options = parser.parse_args()
    if options.fetch:
        for record in sources():
            archive(record, fetch=True)
        return
    import duckdb
    from pipeline import outpatient
    with duckdb.connect() as db:
        db.execute("SET threads=1")
        outpatient.facilities(db)
        print(attach(db))
        chart = overview(db)
    print(edition(), sha256(chart).hexdigest())
    require(sha256(chart).hexdigest() == REVIEWED_SHA, "Review chart before selecting")
    if options.verify:
        require((ROOT / OUTPUT).read_bytes() == chart, "Stale Medicare cross-checks")
    else:
        (ROOT / OUTPUT).write_bytes(chart)


if __name__ == "__main__":
    main()
