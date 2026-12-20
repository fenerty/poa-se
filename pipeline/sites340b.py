"""Offline extraction of selected 340B registrations from one HRSA OPAIS daily workbook."""
import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/340b.lock.json")
OUTPUT = Path("site/340b-data.js")
SHEET = "xl/worksheets/sheet1.xml"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
EPOCH = datetime(1899, 12, 30)
FIELDS = {
    0: "340B ID", 1: "CE ID", 2: "Entity Type", 3: "Participating",
    4: "Participating Start Date", 5: "Termination Date", 7: "Entity Name",
    8: "Entity Sub-Division Name", 10: "Parent 340B ID", 11: "Parent CE ID",
    13: "CMS Certification Number", 17: "Street Address 1", 18: "Street Address 2",
    19: "Street Address 3", 20: "Street City", 21: "Street State", 22: "Street Zip"
}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(path):
    with (ROOT / path).open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def words(text):
    return " ".join(re.findall(r"[A-Z0-9]+", text.upper()))


def address_key(lines, city, state):
    """Conservative display grouping of address labels, never a property identifier."""
    line = next((words(s) for s in lines if re.match(r"^\d+\b", words(s))), "")
    if not line:
        return None
    line = re.sub(r"\s+\d+(ST|ND|RD|TH) FLOOR$", "", line)
    parts = line.split()
    if len(parts) > 1:
        parts[1] = {"NORTH": "N", "EAST": "E", "WEST": "W", "SOUTH": "S"}.get(parts[1], parts[1])
    suffixes = {"ROAD": "RD", "STREET": "ST", "DRIVE": "DR", "AVENUE": "AVE", "LANE": "LN",
                "BOULEVARD": "BLVD", "HIGHWAY": "HWY", "LA": "LN"}
    parts[-1] = suffixes.get(parts[-1], parts[-1])
    locality = re.sub("^MT ", "MOUNT ", words(city))
    return f"{' '.join(parts)}, {locality}, {state}"


def as_date(value):
    return (EPOCH + timedelta(days=int(value))).date().isoformat() if value else None


def cms_anchors(config):
    lock = json.loads((ROOT / "config/cms.lock.json").read_bytes())
    src, = (s for s in lock["editions"] if s["year"] == config["year"])
    require(config["sha256"] == src["sha256"] == sha(src["path"]), "Unexpected CMS edition")
    results = {}
    with (ROOT / src["path"]).open(encoding=src["encoding"], newline="") as handle:
        for number, row in enumerate(csv.DictReader(handle), 1):
            ccn = row["Provider CCN"]
            if number != config["records"].get(ccn):
                continue
            require(row["State Code"] == "PA", "Unexpected CMS state")
            results[ccn] = dict(ccn=ccn, name=row["Hospital Name"], city=row["City"], state=row["State Code"],
                                address=row["Street Address"], zip=row["Zip Code"][:5], report=row["rpt_rec_num"],
                                record=number, year=src["year"])
    require(results.keys() == config["records"].keys(), "Missing CMS anchor")
    return results


def register(path, source, anchors):
    """Stream just the first worksheet. Keep no billing, pharmacy or contact columns."""
    require(path.stat().st_size == source["bytes"] and sha(path) == source["sha256"], "Unexpected HRSA workbook")
    rows = []
    last = 0
    with ZipFile(path) as book:
        sheet = ET.fromstring(book.read("xl/workbook.xml")).find(f"{NS}sheets/{NS}sheet")
        require(sheet.get("name") == source["sheet"] and sheet.get("sheetId") == "1", "Wrong worksheet")
        meta = ET.fromstring(book.read("docProps/core.xml"))
        require(meta.findtext("{http://purl.org/dc/terms/}created") == source["workbook_created"], "Creation timestamp")
        with book.open(SHEET) as handle:
            for _, row in ET.iterparse(handle, events=("end",)):
                if row.tag != NS + "row":
                    continue
                n = int(row.get("r"))
                require(n == last + 1, f"Unexpected worksheet row {n}")
                last = n
                if n == 2:
                    stamp = EPOCH + timedelta(days=float(row[1].findtext(NS+"v")))
                    require(stamp.isoformat(timespec="seconds") == source["exported_local"]
                            and stamp.date().isoformat() == source["as_of"], "Export timestamp")
                elif n == source["header_row"]:
                    require(all("".join(row[i].itertext()) == key for i, key in FIELDS.items()), "HRSA headers")
                elif n > source["header_row"]:
                    # This edition writes every column sequentially, including empty cells.
                    require(len(row) == 46, f"Unexpected column count at row {n}")
                    ccn = "".join(row[13].itertext()).strip()
                    if ccn in anchors:
                        v = {i: "".join(row[i].itertext()).strip() for i in FIELDS}
                        require(v[3] in ("TRUE", "FALSE") and re.fullmatch(r"\d{5}", v[22]), f"Status or ZIP at {n}")
                        require(bool(v[10]) == bool(v[11]), f"Incomplete parent key at {n}")
                        lines = [v[i] for i in (17, 18, 19) if v[i]]
                        key = address_key(lines, v[20], v[21])
                        require(key, f"Unresolved address at {n}")
                        rows.append(dict(id=v[0], ce_id=v[1], type=v[2], ccn=ccn,
                                         parent=v[10] or None, parent_ce_id=v[11] or None,
                                         name=v[8] if v[10] else v[7], city=v[20], state=v[21], zip=v[22],
                                         address=", ".join(lines), address_key=key, active=v[3] == "TRUE",
                                         start=as_date(v[4]), end=as_date(v[5]), record=n))
                row.clear()
    require(last - source["header_row"] == source["rows"], "Unexpected worksheet row count")
    return rows


def link(rows):
    for field in ["id", "ce_id"]:
        require(len({r[field] for r in rows}) == len(rows), f"Repeated {field}")
    parents = {r["id"]: r for r in rows if not r["parent"]}
    children = [r for r in rows if r["parent"]]
    for r in children:
        parent = parents.get(r["parent"])
        require(parent and parent["ce_id"] == r["parent_ce_id"] and parent["ccn"] == r["ccn"],
                f"Unconfirmed parent at {r['record']}")
        require(not r["active"] or parent["active"], "Participating child of inactive parent")
        r["same_address"] = r["address_key"] == parent["address_key"]
    return list(parents.values()), children


def counts(children, as_of):
    active = [r for r in children if r["active"]]
    same = sum(r["same_address"] for r in active)
    return dict(children=len(children), active_children=len(active), same_address=same, other_address=len(active)-same,
                zips=len({r["zip"] for r in active}), addresses=len({r["address_key"] for r in active}),
                addresses_with_zip=len({(r["address_key"], r["zip"]) for r in active}),
                future_ends=sum(bool(r["end"]) and r["end"] > as_of for r in active))


def build(workbook=None):
    config = json.loads((ROOT / LOCK).read_bytes())
    source, = config["editions"]
    as_of = source["as_of"]
    providers = cms_anchors(config["cms"])
    path = Path(workbook) if workbook is not None else ROOT / source["path"]
    parents, sites = link(register(path, source, providers))
    for p in parents:
        p.update(counts([s for s in sites if s["parent"] == p["id"]], as_of))
    for ccn, p in providers.items():
        regs = [r for r in parents if r["ccn"] == ccn]
        p.update(parents=[r["id"] for r in regs], active_parents=[r["id"] for r in regs if r["active"]],
                 **counts([s for s in sites if s["ccn"] == ccn], as_of))
    summary = dict(parents=len(parents), active_parents=sum(r["active"] for r in parents),
                   providers=len(providers), matched_providers=sum(bool(r["parents"]) for r in providers.values()),
                   **counts(sites, as_of))
    require(all(summary[k] == v for k, v in config["checks"].items()), "Coverage changed")
    postal = defaultdict(list)
    for row in sites:
        if row["active"]:
            postal[row["zip"]].append(row)
    zips = []
    for code, group in sorted(postal.items()):
        cities = sorted({words(r["city"]) for r in group})
        zips.append(dict(zip=code, city=" / ".join(cities), count=len(group),
                         ccns=sorted({r["ccn"] for r in group})))
    inputs = dict(cms=config["cms"]["sha256"], files={str(p): sha(p) for p in
                  ("pipeline/sites340b.py", LOCK.as_posix(), "config/cms.lock.json")})
    result = dict(as_of=as_of, source=source, inputs=inputs, summary=summary,
                  parents=parents, providers=list(providers.values()), sites=sites, zips=zips)
    result["id"] = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()[:16]
    return result


def run(verify=False, workbook=None):
    payload = build(workbook)
    encoded = ("window.MOC_340B = " + json.dumps(payload, separators=(",", ":"), allow_nan=False) + ";\n").encode()
    if verify:
        require((ROOT / OUTPUT).read_bytes() == encoded, "340B site data differ")
    else:
        (ROOT / OUTPUT).write_bytes(encoded)
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Compare against the existing output without writing")
    parser.add_argument("--workbook", type=Path, help="Alternate path to the exact HRSA workbook")
    options = parser.parse_args()
    data = run(options.verify, options.workbook)
    print(data["id"], data["summary"])
