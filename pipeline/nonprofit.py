"""Restore pinned public files for the 2024 Schedule H study or verify them offline."""

import argparse
import csv
import hashlib
import io
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

if __package__:
    from .capture import save
else:
    from capture import save

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/nonprofit.lock.json")
RAW = Path("data/raw/nonprofit")
OID = "OID-202601349349309360"
NCCS = "https://nccs-efile.s3.us-east-1.amazonaws.com/public/efile_v3_1/"
SOURCES = {
    "benefits": NCCS + "SH-P01-T00-FAP-COMMUNITY-BENEFIT-POLICY-2024.CSV",
    "facilities": NCCS + "SH-P05-T01-HOSPITAL-FACILITY-2024.CSV",
    "lancaster": "https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202601349349309360_public.xml",
    "hospitals": "https://data.cms.gov/provider-data/sites/default/files/resources/"
                 "d3bf87c5505155f549d603688414f3c6_1793059553/Hospital_General_Information_2.csv",
}
KEYS = {
    "benefits": ("OBJECTID",),
    "facilities": ("OBJECTID", "TABLE_ID"),
    "hospitals": ("Facility ID",),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate(lock):
    editions = lock["editions"]
    require(sorted(e["id"] for e in editions) == sorted(SOURCES), "Unexpected nonprofit editions")
    for e in editions:
        key = e["id"]
        filename = key + (".xml" if key == "lancaster" else ".csv")
        require(e["path"] == (RAW / filename).as_posix() and e["url"] == SOURCES[key],
                f"Unexpected path or URL for {key}")
        require(re.fullmatch("[a-f0-9]{64}", e["sha256"]) and 0 < e["bytes"] < 10_000_000
                and e["rows"] > 0 and e["encoding"] == "utf-8-sig", f"Invalid metadata for {key}")
        date.fromisoformat(e["publisher_date"])
        require(datetime.fromisoformat(e["captured_at"]).tzinfo == UTC, f"Expected UTC for {key}")


def get(edition):
    with urllib.request.urlopen(edition["url"], timeout=60) as response:
        require(response.status == 200 and response.geturl() == edition["url"],
                f"Unexpected response for {edition['id']}")
        return response.read(edition["bytes"] + 1)


def inspect_csv(edition, data):
    """Check the whole file at its own grain. Retain just the two tables' example records."""
    key = edition["id"]
    rows = csv.DictReader(io.StringIO(data.decode(edition["encoding"]), newline=""), strict=True)
    seen, sample = set(), []
    for row in rows:
        require(None not in row and None not in row.values(), f"Unexpected field count in {key}")
        identity = tuple(row[field] for field in KEYS[key])
        require(all(identity) and identity not in seen, f"Missing or repeated {key} key {identity}")
        seen.add(identity)
        if key == "hospitals":
            require(len(row["Facility ID"]) == 6, "Invalid CMS facility ID")
            continue
        require(row["TAX_YEAR"] == "2024", f"Wrong tax year in {key}")
        if row["OBJECTID"] == OID:
            sample.append(row)
    require(len(seen) == edition["rows"], f"Wrong row count for {key}")
    return sample


def check_lancaster(xml, benefits, facilities):
    """Reconcile the filing, the two facility listings and the reported Schedule H amounts."""
    doc = ET.fromstring(xml)
    for node in doc.iter():
        node.tag = node.tag.removeprefix("{http://www.irs.gov/efile}")

    def text(node, field):
        value = node.findtext(field)
        require(value is not None and value.strip(), f"Missing XML field {field}")
        return value.strip()

    require(len(benefits) == 1, "Expected one Lancaster Part I row")
    filing = benefits[0]
    header = {
        "OBJECTID": OID, "URL": SOURCES["lancaster"],
        "ORG_EIN": text(doc, "ReturnHeader/Filer/EIN"),
        "TAX_PERIOD_BEGIN_DATE": text(doc, "ReturnHeader/TaxPeriodBeginDt"),
        "TAX_PERIOD_END_DATE": text(doc, "ReturnHeader/TaxPeriodEndDt"),
        "RETURN_TIME_STAMP": text(doc, "ReturnHeader/ReturnTs"),
        "TAX_YEAR": text(doc, "ReturnHeader/TaxYr"),
    }
    for row in [filing, *facilities]:
        for col, value in header.items():
            require(row[col] == value, f"Lancaster header mismatch for {col}")

    h = doc.find("ReturnData/IRS990ScheduleH")
    require(h is not None, "Missing Schedule H")
    for prefix, group in [("TOT", "TotalCommunityBenefitsGrp"), ("FA", "FinancialAssistanceAtCostTyp"),
                          ("MEDICAID", "UnreimbursedMedicaidGrp")]:
        for key, field in [("EXP_TOT_COM_BEN", "TotalCommunityBenefitExpnsAmt"),
                           ("REV_DIRECT_OFFSET", "DirectOffsettingRevenueAmt"),
                           ("EXP_NET_COM_BEN", "NetCommunityBenefitExpnsAmt"),
                           ("PCT_EXP_TOT", "TotalExpensePct")]:
            col = f"SH_01_{prefix}_{key}"
            require(Decimal(filing[col]) == Decimal(text(h, f"{group}/{field}")),
                    f"Lancaster amount mismatch for {col}")
        require(int(filing[f"SH_01_{prefix}_EXP_TOT_COM_BEN"]) -
                int(filing[f"SH_01_{prefix}_REV_DIRECT_OFFSET"]) ==
                int(filing[f"SH_01_{prefix}_EXP_NET_COM_BEN"]), f"Net expense mismatch for {prefix}")

    mapping = {
        "FACILITY_NUM": "FacilityNum", "NAME_L1": "BusinessName/BusinessNameLine1Txt",
        "ADDR_L1": "USAddress/AddressLine1Txt", "ADDR_CITY": "USAddress/CityNm",
        "ADDR_STATE": "USAddress/StateAbbreviationCd", "ADDR_ZIP": "USAddress/ZIPCd",
        "STATE_LIC_NUM": "StateLicenseNum", "FACILITY_GROUP": "FacilityReportingGroupCd",
    }
    listings = h.findall("HospitalFacilitiesGrp")
    require(sorted(tuple(r["SH_05_HOSPITAL_" + key] for key in mapping) for r in facilities) ==
            sorted(tuple(text(n, field) for field in mapping.values()) for n in listings),
            "Lancaster facility listings differ from XML")

    # Fiscal-year expenses and calendar-year compensation cover different populations.
    # Export aggregate amounts only. No person-level fields enter the summary.
    j = doc.findall("ReturnData/IRS990ScheduleJ/RltdOrgOfficerTrstKeyEmplGrp")
    return {
        "object_id": OID, "ein": header["ORG_EIN"], "period_begin": header["TAX_PERIOD_BEGIN_DATE"],
        "period_end": header["TAX_PERIOD_END_DATE"], "return_timestamp": header["RETURN_TIME_STAMP"],
        "facility_count": len(listings),
        "total_expenses": int(text(doc, "ReturnData/IRS990/CYTotalExpensesAmt")),
        "gross": int(filing["SH_01_TOT_EXP_TOT_COM_BEN"]),
        "offset": int(filing["SH_01_TOT_REV_DIRECT_OFFSET"]),
        "net": int(filing["SH_01_TOT_EXP_NET_COM_BEN"]),
        "assistance": int(filing["SH_01_FA_EXP_NET_COM_BEN"]),
        "medicaid": int(filing["SH_01_MEDICAID_EXP_NET_COM_BEN"]),
        "part_ix_line_5": int(text(doc, "ReturnData/IRS990/CompCurrentOfcrDirectorsGrp/TotalAmt")),
        "part_vii_rows": len(doc.findall("ReturnData/IRS990/Form990PartVIISectionAGrp")),
        "schedule_j_rows": len(j),
        "schedule_j_organization": sum(int(text(r, "TotalCompensationFilingOrgAmt")) for r in j),
        "schedule_j_related": sum(int(text(r, "TotalCompensationRltdOrgsAmt")) for r in j),
    }


def verify(lock, *, restore=False):
    validate(lock)
    samples, pending = {}, {}
    for e in lock["editions"]:
        key = e["id"]
        path = ROOT / e["path"]
        if restore and not path.exists():
            data = pending[path] = get(e)
        else:
            data = path.read_bytes()
        require(len(data) == e["bytes"] and hashlib.sha256(data).hexdigest() == e["sha256"],
                f"{key} differs from lock")
        if key == "lancaster":
            require(e["rows"] == 1, "Expected one XML return")
            samples[key] = data
        else:
            samples[key] = inspect_csv(e, data)

    summary = check_lancaster(samples["lancaster"], samples["benefits"], samples["facilities"])
    require(summary == lock["lancaster"], "Lancaster XML differs from locked summary")
    # Do not install replacements until every input passes, including the filing comparison.
    for path, data in pending.items():
        save(path, data)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Check local files only")
    args = parser.parse_args()
    try:
        lock = json.loads((ROOT / LOCK).read_bytes())
        summary = verify(lock, restore=not args.verify)
        for e in lock["editions"]:
            print(f"{e['id']:12} {e['rows']:5} records  {e['sha256']}")
        print(f"{summary['object_id']} confirmed against the XML return and both NCCS extracts.")
    except (OSError, ValueError, KeyError, csv.Error, InvalidOperation, ET.ParseError) as exc:
        parser.exit(1, f"Nonprofit verification failed: {exc}\n")


if __name__ == "__main__":
    main()
