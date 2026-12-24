"""Which Medicare joint replacements are visible outside the inpatient file?

Bronze holds the exact CMS CSVs by SHA-256. Silver keeps the source grains
separate. Only the Gold view selects procedures, years, and care settings.
Use one build connection for the local snapshot and the public projection.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
BRONZE = ROOT / "data/outpatient/bronze"
LOCK = ROOT / "config/outpatient.lock.json"
LOCK_SHA = "f6d1beff3a0336e7aa68df5ec9d7f3fbd169d81d8f2a871a05f5c9bf933dd590"
GOLD = ROOT / "warehouse/joint_activity.sql"
OUTPUT = "site/outpatient-data.js"
PREFIX = b"window.POA_SETTINGS = "
REVIEWED_SHA = "d370db2e5acb844348680ecf9ccd78c08368a067f796695601b570dc792c8e8a"
YEARS = {"inpatient_geo": list(range(2013, 2025)), "outpatient_geo": list(range(2015, 2025)),
         "outpatient_provider": list(range(2015, 2025))}

# Keep the identifiers as text, even when they look numeric. CMS publishes
# national rows alongside state rows, and APC totals alongside procedure detail.
# Assign a record locator before filtering. The header occupies CSV row one.
GEO = """Rndrng_Prvdr_Geo_Lvl AS geo_level, Rndrng_Prvdr_Geo_Cd AS fips,
         Rndrng_Prvdr_Geo_Desc AS geography"""
OP = """APC_Cd AS apc, Bene_Cnt::INTEGER AS beneficiaries,
        CAPC_Srvcs::INTEGER AS services,
        Avg_Tot_Sbmtd_Chrgs::DECIMAL(24,12) AS service_charge,
        Avg_Mdcr_Alowd_Amt::DECIMAL(24,12) AS service_allowed,
        Avg_Mdcr_Pymt_Amt::DECIMAL(24,12) AS service_payment"""
SELECT = {
    "inpatient_geo": GEO + """, DRG_Cd AS drg, Tot_Dschrgs::INTEGER AS discharges,
        Avg_Submtd_Cvrd_Chrg::DECIMAL(24,12) AS avg_charge,
        Avg_Tot_Pymt_Amt::DECIMAL(24,12) AS avg_total,
        Avg_Mdcr_Pymt_Amt::DECIMAL(24,12) AS avg_medicare""",
    "outpatient_geo": GEO + ", Srvc_Lvl AS service_level, HCPCS_Cd AS hcpcs, " + OP,
    "outpatient_provider": "Rndrng_Prvdr_CCN AS ccn, Rndrng_Prvdr_State_Abrvtn AS state, " + OP,
}
KEY = {"inpatient_geo": "geo_level,fips,drg", "outpatient_geo": "geo_level,fips,service_level,apc,hcpcs",
       "outpatient_provider": "ccn,apc"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inputs():
    """Accept only reviewed editions with one explicit source per table and year."""
    data = LOCK.read_bytes()
    require(sha256(data).hexdigest() == LOCK_SHA, "Review the CMS file selection")
    files = json.loads(data)["files"]
    require([(f["table"], f["year"]) for f in files] ==
            [(t, y) for t in YEARS for y in YEARS[t]], "Incomplete CMS editions")
    return files


def raw_file(f, fetch=False):
    """Refuse a changed download and never replace an archived input."""
    path = BRONZE / (f["sha256"] + ".csv")
    if fetch and not path.exists():
        BRONZE.mkdir(parents=True, exist_ok=True)
        require(f["url"].startswith("https://data.cms.gov/sites/default/files/"), "CMS URL")
        with urlopen(f["url"], timeout=120) as response:
            original = response.read(f["bytes"] + 1)
        require(sha256(original).hexdigest() == f["sha256"], "Changed CMS edition")
        with path.open("xb") as dest:
            dest.write(original)
    require(path.is_file() and path.resolve() == path and path.stat().st_size == f["bytes"]
            and sha256(path.read_bytes()).hexdigest() == f["sha256"], "Check CMS input " + str(path))
    return path


def facilities(db):
    """Materialize three non-overlapping schemas without joining billing grains."""
    # Stable source row numbers depend on file order. No permissive CSV parsing.
    db.execute("SET preserve_insertion_order=true")
    with TemporaryDirectory() as folder:
        for f in inputs():
            name, year = f["table"], f["year"]
            path = raw_file(f)
            if f["encoding"] != "utf-8":
                # Four historical provider files use Windows-1252. Transcode
                # a disposable copy while retaining the original byte stream.
                copy = Path(folder) / "provider.csv"
                copy.write_bytes(path.read_bytes().decode(f["encoding"]).encode("utf-8"))
                path = copy
            db.read_csv(str(path), all_varchar=True, header=True, parallel=False).create_view(
                "cms_csv", replace=True)
            statement = f"""SELECT {year} AS year, {SELECT[name]},
                (row_number() OVER () + 1)::INTEGER AS source_row FROM cms_csv"""
            if year == YEARS[name][0]:
                db.execute(f"CREATE TEMP TABLE {name} AS " + statement)
            else:
                db.execute(f"INSERT INTO {name} " + statement)
            n, unique = db.sql(f"""SELECT count(*), count(DISTINCT ({KEY[name]}))
                FROM {name} WHERE year={year}""").fetchone()
            require(n == unique == f["rows"], f"Check {name} grain and count for {year}")
        db.execute("DROP VIEW cms_csv")
    check_counts(db)
    db.execute("CREATE TEMP TABLE joint_activity AS " + GOLD.read_text(encoding="utf-8"))


def check_counts(db):
    """Blank cells remain NULL. CMS also reports five actual zeros without a price."""
    require(db.sql("""SELECT count(*) FROM inpatient_geo
        WHERE discharges IS NULL OR discharges <= 10 OR avg_medicare IS NULL""").fetchone() == (0,),
        "Inpatient disclosure changed")
    for table, zeros in (("outpatient_geo", 1), ("outpatient_provider", 4)):
        result = db.sql(f"""SELECT count_if(services=0), count_if(services IS NULL),
            count_if(services <> 0 AND services <= 10 OR beneficiaries <= 10
                OR ((services IS NULL OR services=0) <> (service_payment IS NULL)))
            FROM {table}""").fetchone()
        require(result[0] == zeros and result[1] > 0 and result[2] == 0, "Check suppression in " + table)


def attach(db):
    """Keep the professional claims cross-check outside the facility union."""
    from pipeline import psps
    facilities(db)
    psps.attach(db)
    return {name: db.table(name).count("*").fetchone()[0]
            for name in (*YEARS, "joint_activity", "claims_psps")}


def edition():
    """A separate release key keeps the older inpatient replay reproducible."""
    files = [LOCK, GOLD, ROOT / "config/psps.lock.json"]
    return sha256(b"".join(p.read_bytes() for p in files)).hexdigest()[:16]


def aligned(db):
    """Keep the same states for both settings and the reference year.

    Build from the procedure rows in Python. The browser repeats this
    calculation independently with a grouped SQL query. National service
    totals can differ from the sum of states, so never mix the two.
    """
    from collections import defaultdict
    from decimal import Decimal, ROUND_HALF_UP

    def rounded(value, quantum):
        return float(value.quantize(Decimal(quantum), rounding=ROUND_HALF_UP))

    places = defaultdict(dict)
    for year, fips, code, units, payment in db.sql("""
        SELECT year, fips, code, units, unit_payment FROM joint_activity WHERE geo_level='State'
    """).fetchall():
        require(units and payment and code not in places[year, fips], "Review state coverage")
        places[year, fips][code] = (units, payment)

    out = []
    for year in range(2018, 2025):
        for expanded in ([False, True] if year >= 2020 else [False]):
            states = 0
            volume = decline = weight = lower = 0
            weighted_gap = Decimal(0)
            for (y, fips), rows in places.items():
                if year != y or "27447" not in rows:
                    continue
                def rates(codes):
                    n = sum(rows[c][0] for c in codes)
                    return n, sum(rows[c][0] * rows[c][1] for c in codes) / n

                n, ip = rates(["470", "522"] if expanded else ["470"])
                m, op = rates(["27447", "27130"] if year >= 2020 else ["27447"])
                states += 1
                volume += m
                decline += places[2017, fips]["470"][0] - n
                lower += op < ip
                weight += n + m
                weighted_gap += (ip - op) * (n + m)
            require(states == 50 and decline > 0, "Check matched states and years")
            out.append(dict(year=year, expanded=expanded, lower_count=lower,
                            aligned_pct=rounded(Decimal(volume * 100) / decline, ".1"),
                            adjusted_gap=rounded(weighted_gap / weight, ".01")))
    return out


def overview(db):
    """Keep the national estimates and their state-level sensitivity separate."""
    columns = ["year", "code", "units", "unit_payment", "source_row"]
    rows = db.sql("""SELECT year, code, units, unit_payment, source_row
        FROM joint_activity WHERE geo_level='National' ORDER BY year, code""").fetchall()
    expected = {(y, c) for c, start in (("470", 2017), ("27447", 2018), ("27130", 2020), ("522", 2020))
                for y in range(start, 2025)}
    require({(r[0], r[1]) for r in rows} == expected and len(rows) == len(expected)
            and all(r[2] and r[3] for r in rows), "Review national joint rows")
    series = [dict(zip(columns, row, strict=True)) for row in rows]
    # Physician/supplier services may also appear in facility claims. The
    # chart always presents them separately and never adds the two sources.
    professional = db.sql("""SELECT year, setting, sum(submitted), count(submitted)
        FROM claims_psps WHERE setting IN ('IP','OP','ASC')
        GROUP BY year, setting ORDER BY year, setting""").fetchall()
    require(len(professional) == 24 and
            [(year, setting) for year, setting, _, n in professional if n != 2]
            == [(2017, "ASC"), (2019, "ASC")], "Check professional claim coverage")
    result = dict(id=edition(), rows=series, psps=professional, aligned=aligned(db))
    return PREFIX + json.dumps(result, separators=(",", ":"), default=str).encode() + b";\n"


def verify_public(assets):
    """Release check for the portable reader, without access to the Bronze archive."""
    data = assets[OUTPUT]
    require(sha256(data).hexdigest() == REVIEWED_SHA, "Review care setting chart")
    key = sha256(b"".join(assets[p] for p in
                 ("config/outpatient.lock.json", "warehouse/joint_activity.sql", "config/psps.lock.json")))
    require(json.loads(data[len(PREFIX):-2])["id"] == key.hexdigest()[:16], "Check setting sources")


def main():
    import duckdb
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Acquire missing, pinned facility files")
    parser.add_argument("--verify", action="store_true", help="Recalculate and compare the reviewed chart")
    args = parser.parse_args()
    if args.fetch:
        for source in inputs():
            raw_file(source, True)
        return
    with duckdb.connect() as db:
        db.execute("SET threads=1")
        print(attach(db))
        chart = overview(db)
    print(edition(), sha256(chart).hexdigest())
    require(sha256(chart).hexdigest() == REVIEWED_SHA, "Review chart before selecting")
    if args.verify:
        require((ROOT / OUTPUT).read_bytes() == chart, "Stale setting series")
    else:
        (ROOT / OUTPUT).write_bytes(chart)


if __name__ == "__main__":
    main()
