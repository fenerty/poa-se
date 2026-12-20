"""Assemble the NCCS Schedule H filing panel without allocating dollars to sites."""
import argparse
import csv
import io
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

if __package__:
    from .capture import digest, get, save
else:
    from capture import digest, get, save


ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/benefit_history.lock.json")
RAW = Path("data/raw/benefit_history")
OUTPUT = RAW / "filings.csv"
LISTINGS = RAW / "listings.csv"
YEARS = tuple(range(2009, 2025))
BASE = "https://nccs-efile.s3.us-east-1.amazonaws.com/public/efile_v3_1/"
TABLES = {"benefits": "SH-P01-T00-FAP-COMMUNITY-BENEFIT-POLICY",
          "facilities": "SH-P05-T01-HOSPITAL-FACILITY"}
FILING_FIELDS = ("oid year ein filer begin end listing_count pay_eligible eligible reason net "
                 "assistance medicaid expense_fraction record url licensed_count total_eligible "
                 "gross offsets submitted amended group_return partial pay_reason").split()
SITE_FIELDS = ("oid listing year ein filer begin end number name address city state zip license "
               "record licensed_hospital has_filing").split()


def raw_path(table, year):
    if year == 2024:
        return Path("data/raw/nonprofit") / f"{table}.csv"
    return RAW / f"{table}-{year}.csv"


def validate(lock):
    items = lock["editions"]
    keys = [(e["year"], e["table"]) for e in items]
    if keys != [(year, key) for year in YEARS for key in TABLES]:
        raise ValueError("Expected both Schedule H tables for every year in order")
    for item in items:
        year, key = item["year"], item["table"]
        if (item["path"] != raw_path(key, year).as_posix()
                or item["url"] != BASE + TABLES[key] + f"-{year}.CSV"
                or item["id"] != f"{key}-{year}" or not 0 < item["bytes"] < 10_000_000
                or item["encoding"] != "utf-8-sig" or not item["rows"]
                or datetime.fromisoformat(item["captured_at"]).tzinfo is None):
            raise ValueError(f"Unexpected NCCS source for {key} {year}")


def check(data, item):
    if len(data) != item["bytes"] or digest(data) != item["sha256"]:
        raise ValueError(f"Size or SHA-256 mismatch for {item['path']}")


def read_table(item, fetch=False):
    path = ROOT / item["path"]
    if fetch and not path.exists():
        data = get(item["url"])
        check(data, item)
        save(path, data)
    data = path.read_bytes()
    check(data, item)
    rows = csv.DictReader(io.StringIO(data.decode(item["encoding"]), newline=""), strict=True)
    if digest("\n".join(rows.fieldnames or []).encode()) != item["header_sha256"]:
        raise ValueError(f"Header changed for {item['id']}")
    count = 0
    for count, row in enumerate(rows, 1):
        if (None in row or None in row.values() or row["TAX_YEAR"] != str(item["year"])
                or not re.fullmatch("OID-[0-9]{18}", row["OBJECTID"])
                or not re.fullmatch("[0-9]{9}", row["ORG_EIN"])):
            raise ValueError(f"Malformed {item['id']} record {count}")
        yield count, row
    if count != item["rows"]:
        raise ValueError(f"Source row count changed for {item['id']}")


def identity(row):
    return (row["ORG_EIN"], row["TAX_PERIOD_BEGIN_DATE"], row["TAX_PERIOD_END_DATE"])


def filer(row):
    return (row["ORG_NAME_L1"] + " " + row["ORG_NAME_L2"]).strip()


def flag(row, name):
    value = row["RETURN_" + name + "_X"]
    if value not in ("TRUE", "FALSE"):
        raise ValueError(f"Unexpected {name} flag on {row['OBJECTID']}")
    return value == "TRUE"


def amount(row, suffix):
    value = row["SH_01_" + suffix].strip()
    return int(value) if value else None


def return_reason(row, versions, amendments, listings):
    """Resolve amendments and period rules before examining any dollar fields."""
    if versions > 1:
        if amendments != 1:
            return "Unresolved revisions"
        if not flag(row, "AMENDED"):
            return "Superseded original"
    _, begin, end = identity(row)
    days = (date.fromisoformat(end) - date.fromisoformat(begin)).days + 1
    if row["RETURN_TYPE"] != "990":
        return "Other return type"
    if flag(row, "PARTIAL") or days not in (365, 366) or days != int(row["RETURN_TAXPER_DAYS"]):
        return "Partial or short period"
    if flag(row, "GROUP"):
        return "Group return"
    if not listings:
        return "No facility listing"
    return ""


def benefits_reason(net, gross, offsets, assistance, medicaid):
    """Apply the same ordered dispositions as warehouse/mission.sql."""
    if net is None or net <= 0:
        return "Net amount missing or nonpositive"
    if offsets is None or gross is None:
        return "Gross or offset missing"
    if gross - offsets != net:
        return "Reported totals do not tie exactly"
    if assistance is None or medicaid is None:
        return "Missing component"
    if min(assistance, medicaid) < 0 or assistance + medicaid > net:
        return "Inconsistent component share"
    return "Comparable"


def write_year(year, benefits, sites, filings_out, listings_out, seen, periods):
    by_oid = {}
    versions, amendments, listed, licensed = Counter(), Counter(), Counter(), Counter()
    for number, row in benefits:
        oid = row["OBJECTID"]
        if oid in seen or oid in by_oid:
            raise ValueError(f"Duplicate Part I filing {oid}")
        if identity(row) in periods:
            raise ValueError(f"Filing period repeated across years for {oid}")
        if not row["URL"].startswith(("https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/",
                                      "https://nccs-efile.s3.us-east-1.amazonaws.com/xml2/v2_3_patch/")):
            raise ValueError(f"Unknown XML origin for {oid}")
        if not row["URL"].endswith("/" + oid[4:] + "_public.xml"):
            raise ValueError(f"XML locator mismatch for {oid}")
        by_oid[oid] = number, row
        versions[identity(row)] += 1
        amendments[identity(row)] += flag(row, "AMENDED")
    periods.update(versions)
    site_ids = set()
    for number, row in sites:
        oid, listing = row["OBJECTID"], row["TABLE_ID"]
        if not listing or oid in seen or (oid, listing) in site_ids:
            raise ValueError(f"Duplicate or invalid Part V key {oid} {listing}")
        site_ids.add((oid, listing))
        ein, begin, end = identity(row)
        if oid in by_oid and (identity(by_oid[oid][1]) != identity(row)
                              or filer(by_oid[oid][1]) != filer(row)):
            raise ValueError(f"Inconsistent Part V identity for {oid}")
        site = {k.removeprefix("SH_05_HOSPITAL_"): v for k, v in row.items()
                if k.startswith("SH_05_HOSPITAL_")}
        if site["LIC_X"] not in ("X", ""):
            raise ValueError(f"Unexpected licensed hospital field for {oid}")
        checked = int(site["LIC_X"] == "X")
        listed[oid] += 1
        licensed[oid] += checked
        # TY2009 has no facility number. State license numbers begin in TY2013.
        listings_out.writerow([oid, listing, year, ein, filer(row), begin, end,
                               site.get("FACILITY_NUM", ""), (site["NAME_L1"] + " " + site["NAME_L2"]).strip(),
                               site["ADDR_L1"], site["ADDR_CITY"], site["ADDR_STATE"], site["ADDR_ZIP"],
                               site.get("STATE_LIC_NUM", ""), number, checked, int(oid in by_oid)])
    seen.update(by_oid)
    seen.update(listed)
    reasons = Counter()
    counts = Counter()
    for oid, (number, row) in by_oid.items():
        key = identity(row)
        ein, begin, end = key
        base_reason = return_reason(row, versions[key], amendments[key], listed[oid])
        pay_reason = base_reason
        if not pay_reason and not begin <= f"{year}-12-31" <= end:
            pay_reason = "Period omits calendar year end"
        net, gross, offsets, assistance, medicaid = (amount(row, part) for part in (
            "TOT_EXP_NET_COM_BEN", "TOT_EXP_TOT_COM_BEN", "TOT_REV_DIRECT_OFFSET",
            "FA_EXP_NET_COM_BEN", "MEDICAID_EXP_NET_COM_BEN"))
        fraction = row["SH_01_TOT_PCT_EXP_TOT"].strip()
        if fraction and not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", fraction):
            raise ValueError(f"Malformed expense fraction for {oid}")
        reason = base_reason or benefits_reason(net, gross, offsets, assistance, medicaid)
        eligible = int(reason == "Comparable")
        total = int(not base_reason and bool(fraction) and net is not None and net > 0
                    and gross is not None and offsets is not None and gross - offsets == net)
        filings_out.writerow([oid, year, ein, filer(row), begin, end, listed[oid], int(not pay_reason),
                              eligible, reason, net, assistance, medicaid, fraction, number, row["URL"],
                              licensed[oid], total, gross, offsets, row["RETURN_TIME_STAMP"],
                              int(flag(row, "AMENDED")), int(flag(row, "GROUP")), int(flag(row, "PARTIAL")),
                              pay_reason])
        reasons[reason] += 1
        counts.update({"eligible": eligible, "total_eligible": total, "pay_eligible": int(not pay_reason),
                       "missing_assistance": int(assistance is None), "missing_medicaid": int(medicaid is None),
                       "missing_fraction": int(not fraction), "no_listings": int(not listed[oid])})
    orphans = set(listed) - set(by_oid)
    return dict(year=year, filings=len(by_oid), listings=len(site_ids), licensed_listings=licensed.total(),
                orphan_oids=len(orphans), orphan_rows=sum(listed[oid] for oid in orphans),
                **counts, reasons=dict(sorted(reasons.items())))


def build(lock, fetch=False):
    validate(lock)
    seen, periods, annual = set(), set(), []
    filings, sites = io.StringIO(newline=""), io.StringIO(newline="")
    out = csv.writer(filings, lineterminator="\n")
    listings_out = csv.writer(sites, lineterminator="\n")
    out.writerow(FILING_FIELDS)
    listings_out.writerow(SITE_FIELDS)
    for benefits, facilities in zip(lock["editions"][::2], lock["editions"][1::2], strict=True):
        annual.append(write_year(benefits["year"], read_table(benefits, fetch), read_table(facilities, fetch),
                                 out, listings_out, seen, periods))
    totals = {k: sum(row[k] for row in annual) for k in annual[0] if k not in ("year", "reasons")}
    return filings.getvalue().encode("utf-8"), sites.getvalue().encode("utf-8"), totals, annual


def run(*, fetch=False, verify=False):
    """Rebuild the panel from annual source bytes and verify both table contracts."""
    if verify and fetch:
        raise ValueError("--verify is offline")
    lock = json.loads((ROOT / LOCK).read_bytes())
    filings, sites, counts, annual = build(lock, fetch)
    if counts != lock["counts"] or annual != lock["annual"]:
        raise ValueError("Schedule H coverage differs from the lock")
    products = [(OUTPUT, filings, lock["output"], FILING_FIELDS, "filings"),
                (LISTINGS, sites, lock["listings"], SITE_FIELDS, "listings")]
    for path, payload, item, fields, key in products:
        if (item["path"] != path.as_posix() or item["columns"] != fields
                or item["rows"] != counts[key]):
            raise ValueError(f"Unexpected {key} contract")
        check(payload, item)
    for path, payload, item, _, _ in products:
        if not verify:
            save(ROOT / path, payload)
        check((ROOT / path).read_bytes(), item)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Restore missing NCCS files")
    mode.add_argument("--verify", action="store_true", help="Verify the local filing panel offline")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
