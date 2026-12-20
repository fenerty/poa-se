"""Check two Texas hospital survey extracts offline. The CCN links are manually reviewed."""
import hashlib
import io
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/ad-east.json"
FACILITIES = {
    "670102": ("AD Hospital East LLC", "Houston", "HARRIS"),
    "670321": ("Advanced Dallas Hospitals And Clinics", "Dallas", "DALLAS"),
}
FINANCE = "2023-Charity-Care"
VOLUME = "2023UtilizationReport"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def _cells(source):
    """Read only referenced shared strings and integer literals, never evaluate formulas."""
    path = ROOT / source["path"]
    raw = path.read_bytes()
    if len(raw) != source["bytes"] or hashlib.sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError(f"Texas survey file changed: {path.name}")
    refs = [coord for fields in source["cells"].values() for coord in fields.values()]
    wanted = set(refs)
    if len(refs) != len(wanted) or set(source["cells"]) != FACILITIES.keys():
        raise ValueError("Duplicate cells or incomplete facility mapping")
    with ZipFile(io.BytesIO(raw)) as archive:
        def xml(name):
            return ET.fromstring(archive.read("xl/" + name))
        sheet, = [s for s in xml("workbook.xml").findall(".//{*}sheet")
                  if s.get("name") == source["sheet"]]
        target, = [r.get("Target") for r in xml("_rels/workbook.xml.rels")
                   if r.get("Id") == sheet.attrib[REL]]
        strings = ["".join(s.itertext()) for s in xml("sharedStrings.xml")]
        values = {}
        for c in xml(target).findall(".//{*}c"):
            ref = c.attrib["r"]
            if ref not in wanted:
                continue
            raw_value = c.findtext("{*}v")
            if not raw_value or ref in values or c.find("{*}f") is not None:
                raise ValueError(f"Expected one literal value at {ref} in {path.name}")
            value = int(raw_value)
            values[ref] = strings[value] if c.get("t") == "s" else value
    if set(values) != wanted:
        raise ValueError(f"Missing cells in {path.name}")
    return {ccn: {key: values[coord] for key, coord in fields.items()}
            for ccn, fields in source["cells"].items()}


def verify():
    """Return a keyed comparison. Never merge into Medicare totals or infer an exact period."""
    inputs = [s for s in json.loads(CONFIG.read_bytes())["sources"] if "sheet" in s]
    if len(inputs) != 2 or {s["sheet"] for s in inputs} != {FINANCE, VOLUME}:
        raise ValueError("Expected both locked Texas hospital survey extracts")
    sheets = {s["sheet"]: _cells(s) for s in inputs}
    result = {}
    for ccn, (name, city, county) in FACILITIES.items():
        f, u = sheets[FINANCE][ccn], sheets[VOLUME][ccn]
        # In these rows, city values occupy C even though the utilization header says D.
        if (f["name"], f["city"]) != (name, city) or (u["name"], u["city"], u["county"]) != (name, city, county):
            raise ValueError(f"Texas facility identity changed for {ccn}")
        # The two Dallas ownership cells disagree. Do not choose one for the analysis.
        if (f["ownership"], u["ownership"]) != ("NP" if ccn == "670321" else "FP", "FORPROFIT"):
            raise ValueError(f"Recheck reported ownership categories for {ccn}")
        if f["inpatient"] + f["outpatient"] != f["gross"] or not 0 < f["net"] < f["gross"]:
            raise ValueError(f"Unexpected gross or net patient revenue for {ccn}")
        if u["days_open"] != 365:
            raise ValueError(f"Unexpected days open for {ccn}")
        row = {k: f[k] for k in ("net", "inpatient", "outpatient", "gross")}
        row.update({k: u[k] for k in ("days_open", "staffed_beds", "admissions", "inpatient_days")})
        if not all(type(v) is int and v > 0 for v in row.values()):
            raise ValueError(f"Expected positive whole numbers for {ccn}")
        result[ccn] = dict(name=name, city=city, **row)
    return result


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
