"""Rebuild dated, role-specific observations from locked identifiers and facility records."""
import csv
from datetime import datetime
import io
import json
import re

from pipeline import linkage, npi, ownership, qies, systems
from pipeline.investigations import checked, load, need
from pipeline.medicare import scalar

LOCKS = ["npi", "ownership", "qies", "nonprofit", "systems", "benefit_history", "cms"]
FILES = [f"config/{name}.lock.json" for name in LOCKS] + [
    "pipeline/provider_sources.py", "pipeline/linkage.py", "pipeline/npi.py",
    "pipeline/ownership.py", "pipeline/systems.py", "pipeline/qies.py", "config/provider-reviews.json"]


def address_key(address, city, state, zipcode):
    """Only for candidate discovery. Keep street numbers, directionals and the original text."""
    street = linkage.street((address or "").upper().replace("SAINT ", "ST "))
    street = re.sub(r" SUITE \d+$", "", street).replace(" LA BREE ", " LABREE ")
    place = " ".join("HEIGHTS" if t == "HTS" else t for t in linkage.words(city or ""))
    postal = (zipcode or "")[:5]
    if street and place and state and re.fullmatch(r"\d{5}", postal):
        return "|".join((street, place, state, postal))
    return None


def table(db, name, columns, data):
    """Type dates and identifiers explicitly. Never infer a numeric CCN, ZIP, NPI or EIN."""
    types = {"i": "INTEGER", "s": "VARCHAR", "d": "DATE", "b": "BOOLEAN"}
    fields = [(field, types[kind]) for field, kind in (spec.split(":") for spec in columns.split())]
    schema = ", ".join(f'"{key}" {kind}' for key, kind in fields)
    db.execute(f"CREATE TABLE {name} ({schema})")
    for pos in range(0, len(data), 12000):
        chunk = [dict(zip((k for k, _ in fields), row, strict=True)) for row in data[pos:pos+12000]]
        db.execute(f"INSERT INTO {name} SELECT unnest(?::STRUCT({schema})[],recursive:=true)", [chunk])
    need(scalar(db, f"SELECT count(*) FROM {name}") == len(data), "Wrong row count "+name)


def read_sources():
    locks = {k: load(f"config/{k}.lock.json") for k in LOCKS}
    specs = {}
    for group, names in (("npi", ["enrollments", "additional", "nppes"]), ("qies", ["qies"]),
                         ("ownership", ["ownership"]), ("nonprofit", ["hospitals"]),
                         ("benefit_history", ["facilities-2023"])):
        for name in names:
            specs[name], = [r for r in locks[group]["editions"] if r["id"] == name]
    specs["systems"] = dict(locks["systems"], id="systems", edition="2023 mirror")
    summary, = [r for r in locks["cms"]["editions"] if r["year"] == 2023]
    specs["cms23"] = dict(summary, name="CMS summary cost reports", edition="FY2023")
    paths = {k:checked(s) for k,s in specs.items()}
    return locks, specs, paths


def enrollment(db, locks, paths):
    links = list(npi.pecos_links(paths["enrollments"].read_bytes(), paths["additional"].read_bytes()))
    records, edges = [], []
    for r, index, number, role, extra in links:
        if role == "primary":
            records.append([r["CCN"], r["ENROLLMENT ID"], r["ASSOCIATE ID"], r["ORGANIZATION NAME"],
                            r["DOING BUSINESS AS NAME"] or None, r["ADDRESS LINE 1"], r["ADDRESS LINE 2"],
                            r["CITY"], r["STATE"] or None, r["ZIP CODE"], index, npi.PECOS])
        edges.append([r["CCN"], r["ENROLLMENT ID"], number, role, index, int(extra) if extra else None, npi.PECOS])
    table(db, "enrollments", """ccn:s enrollment_id:s associate:s legal:s dba:s address:s address2:s
          city:s state:s zip:s source_row:i as_of:d""", records)
    table(db, "npi_links", """ccn:s enrollment_id:s npi:s role:s enrollment_row:i additional_row:i as_of:d""", edges)
    subsets = locks["npi"]["subsets"]
    data, stats = npi.normalize(links, *(checked(subsets[k]).read_bytes() for k in ("npidata", "othername")))
    need(data == checked(locks["npi"]["output"]).read_bytes() and stats == locks["npi"]["counts"],
         "NPI bridge differs from its source projection")
    # Remove enrollment repetition, never collapse distinct other-name records.
    registry = {}
    for r in csv.DictReader(io.StringIO(data.decode("utf8"))):
        if r["source"] != "NPPES":
            continue
        key = (r["npi"],r["name_kind"],int(r["source_record"]))
        row = [*key, r["name"], r["address"], r["address2"], r["city"], r["state"], r["zip"],
               r["as_of"], r["enumerated"] or None, r["updated"] or None, r["name_created"] or None,
               address_key(r["address"], r["city"], r["state"], r["zip"])]
        need(registry.setdefault(key,row) == row, "Conflicting NPPES observation")
    table(db, "organization_names", """npi:s kind:s source_row:i name:s address:s address2:s city:s state:s
          zip:s as_of:d enumerated:d updated:d name_created:d location_key:s""", list(registry.values()))


def location_sources(db, locks, paths, specs):
    locations = []
    def add(source, ccn, name, address, city, state, zipcode, row, as_of,
            report=None, first=None, last=None):
        locations.append([source,ccn,name,address,city,state,zipcode,row,as_of,report,first,last,
                          address_key(address,city,state,zipcode)])
    pages = [json.loads(line) for line in paths["qies"].read_bytes().splitlines()]
    normalized, stats = qies.normalize(pages)
    need(normalized == checked(locks["qies"]["output"]).read_bytes() and stats == locks["qies"]["counts"],
         "QIES directory changed")
    for r in csv.DictReader(io.StringIO(normalized.decode("utf8"))):
        add("qies", r["ccn"], r["name"], r["address"], r["city"],r["state"],r["zip"],
            int(r["source_record"]),r["as_of"])
    def iso(field):
        return datetime.strptime(field, "%m/%d/%Y").date().isoformat()
    for key in ("hospitals","cms23"):
        with paths[key].open(encoding=specs[key]["encoding"],newline="") as f:
            for i,r in enumerate(csv.DictReader(f,strict=True),1):
                if key == "hospitals":
                    add(key, r["Facility ID"],r["Facility Name"],r["Address"],r["City/Town"],r["State"],
                        r["ZIP Code"],i,specs[key]["publisher_date"])
                else:
                    add(key,r["Provider CCN"],r["Hospital Name"],r["Street Address"],r["City"],r["State Code"],
                        r["Zip Code"],i,specs[key]["modified"],r["rpt_rec_num"],
                        iso(r["Fiscal Year Begin Date"]),iso(r["Fiscal Year End Date"]))
        need(i == specs[key]["rows"], "Directory coverage "+key)
    table(db,"provider_locations","""source:s ccn:s name:s address:s city:s state:s zip:s source_row:i
          as_of:d report:s first_day:d last_day:d location_key:s""", locations)
    systems.validate_lock(locks["systems"])
    normalized, stats = systems.normalize(paths["systems"].read_bytes())
    need(normalized == checked(locks["systems"]["output"]).read_bytes() and stats == locks["systems"]["counts"],
         "System affiliation projection")
    table(db,"system_listings","ccn:s system_id:s system_name:s year:i source_row:i",
          [[r["ccn"],r["system_id"] or None,r["system_name"] or None,2023,int(r["source_record"].split()[-1])]
           for r in csv.DictReader(io.StringIO(normalized.decode("utf8")))])
    normalized, _ = ownership.normalize(paths["ownership"].read_bytes())
    need(normalized == checked(locks["ownership"]["output"]).read_bytes(),"Ownership projection")
    table(db,"ownership_history","""effective:d kind:s buyer_ccn:s buyer_enrollment:s buyer_associate:s
          seller_ccn:s seller_enrollment:s seller_associate:s source_row:i""",
          [[r["effective_date"],r["transaction_type"],r["buyer_ccn"],r["buyer_enrollment_id"],r["buyer_associate_id"],
            r["seller_ccn"],r["seller_enrollment_id"],r["seller_associate_id"],int(r["source_record"])]
           for r in csv.DictReader(io.StringIO(normalized.decode("utf8")))])


def listings(db, paths, specs):
    sites = []
    key = "facilities-2023"
    with paths[key].open(encoding=specs[key]["encoding"], newline="") as f:
        for i,r in enumerate(csv.DictReader(f,strict=True),1):
            need(r["TAX_YEAR"] == "2023" and r["RETURN_GROUP_X"] in ("TRUE","FALSE"), "Schedule H edition")
            facility = "SH_05_HOSPITAL_"
            fields = [r[facility+"ADDR_"+k] for k in ("L1","CITY","STATE","ZIP")]
            sites.append([r["OBJECTID"],r["TABLE_ID"],r["ORG_EIN"],r["ORG_NAME_L1"],r[facility+"NAME_L1"],
                          r["TAX_PERIOD_BEGIN_DATE"],r["TAX_PERIOD_END_DATE"],r["RETURN_GROUP_X"]=="TRUE",
                          r[facility+"SUBORD_EIN"] or None,r[facility+"STATE_LIC_NUM"] or None,*fields,
                          i,address_key(*fields)])
    need(len(sites) == specs[key]["rows"], "Schedule H row count")
    table(db,"tax_sites","""oid:s tid:s ein:s filer:s name:s first_day:d last_day:d group_return:b
          subordinate:s license:s address:s city:s state:s zip:s source_row:i location_key:s""", sites)
    review = load("config/provider-reviews.json")
    table(db,"reviews","ccn:s source_row:i ein:s qies_record:i reason:s",review["reviews"])


def populate(db):
    locks, specs, paths = read_sources()
    enrollment(db,locks,paths)
    location_sources(db,locks,paths,specs)
    listings(db,paths,specs)
    return list(specs.values())
