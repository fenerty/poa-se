"""Trace one disputed margin from pinned HCRIS archives without modifying the financial series."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import UTC, datetime
from hashlib import file_digest
import io
import json
from pathlib import Path
import re
import urllib.request
import zipfile

if __package__:
    from .capture import digest, save
else:
    from capture import digest, save

ROOT = Path(__file__).resolve().parents[1]
RAW = Path("data/raw/hcris_trace")
OUTPUT = RAW / "trace.json"
LOCK = Path("config/hcris_trace.lock.json")
CMS = "https://downloads.cms.gov/FILES/HCRIS/"
NBER = "https://data.nber.org/hcris/2552-10/web_update/HOSP10FY2014.zip"
MAIN, CHILD = "050327", "050778"
YEARS = (2012, 2013, 2014, 2015)
STATUS = {"1": "As submitted", "2": "Settled without audit", "3": "Settled with audit",
          "4": "Reopened", "5": "Amended"}
G2, G3, S3, C = "G200000", "G300000", "S300001", "C000001"
PUF = {
    "gross": "Total Patient Revenue", "allowances": "Less Contractual Allowance and Discounts on Patients' Accounts",
    "net": "Net Patient Revenue", "expenses": "Less Total Operating Expense",
    "service": "Net Income from Service to Patients", "income": "Net Income",
    "beds": "Number of Beds", "bed_days": "Total Bed Days Available",
    "patient_days": "Total Days (V + XVIII + XIX + Unknown)",
    "discharges": "Total Discharges (V + XVIII + XIX + Unknown)",
    "inpatient": "Inpatient Revenue", "outpatient": "Outpatient Revenue",
    "charges": "Combined Outpatient + Inpatient Total Charges",
    "routine_beds": "Hospital Number of Beds For Adults & Peds",
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def iso(value):
    return datetime.strptime(value, "%m/%d/%Y").date().isoformat() if value else None


def inputs(lock):
    expected = [(f"cms-{year}", year, f"HOSP10FY{year}.ZIP", CMS + f"HOSP10FY{year}.ZIP")
                for year in YEARS] + [("nber-2014", 2014, "NBER-HOSP10FY2014.zip", NBER)]
    for e, (key, year, filename, url) in zip(lock["editions"], expected, strict=True):
        require(e["id"] == key and e["year"] == year and e["path"] == (RAW / filename).as_posix()
                and e["url"] == url and 0 < e["bytes"] < 180_000_000
                and re.fullmatch("[0-9a-f]{64}", e["sha256"]) and
                datetime.fromisoformat(e["captured_at"]).tzinfo == UTC, f"Unexpected source {key}")
    require(lock["output"]["path"] == OUTPUT.as_posix(), "Unexpected trace destination")
    puf = json.loads((ROOT / "config/cms.lock.json").read_bytes())["editions"]
    subset = {r["year"]: r for r in puf if r["year"] in YEARS}
    require({str(k): v["sha256"] for k, v in subset.items()} == lock["puf_sha256"],
            "CMS summary edition changed")
    return subset


def archive_file(e, fetch):
    path = ROOT / e["path"]
    if fetch and not path.exists():
        with urllib.request.urlopen(e["url"], timeout=240) as response:
            require(response.status == 200 and response.geturl() == e["url"], "Unexpected archive response")
            data = response.read(e["bytes"] + 1)
        require(len(data) == e["bytes"] and digest(data) == e["sha256"], f"Publisher changed {e['id']}")
        save(path, data)
    with path.open("rb") as stream:
        require(path.stat().st_size == e["bytes"] and file_digest(stream, "sha256").hexdigest() == e["sha256"],
                f"Archive changed {e['id']}")
    return path


def reports(stream, children):
    selected, seen = {}, set()
    rows = csv.reader(io.TextIOWrapper(stream, encoding="ascii", newline=""), strict=True)
    for count, r in enumerate(rows, 1):
        require(len(r) == 18 and r[0].isdigit() and r[0] not in seen, f"Invalid RPT row {count}")
        seen.add(r[0])
        if r[2] not in {MAIN, CHILD}:
            continue
        selected[r[0]] = dict(report=r[0], ccn=r[2], record=count, status=r[4], status_label=STATUS[r[4]],
                              begin=iso(r[5]), end=iso(r[6]), processed=iso(r[7]), receipt=iso(r[17]),
                              npr=iso(r[15]), transmittal=r[10], cells={})
    require(sum(r["ccn"] == MAIN for r in selected.values()) == 1 and
            sum(r["ccn"] == CHILD for r in selected.values()) == (2 if children else 0),
            "Unexpected number of provider periods")
    return selected, len(seen)


def selected_lines(stream, ids, block_size=4 * 1024 * 1024):
    """Read the entire member to verify CRC. Emit one-based physical line locators.

    All target records in these archives are single physical lines. Match the
    whole report field at the beginning of the line, even across block splits.
    """
    pattern = re.compile(rb"(?m)^(?:" + b"|".join(re.escape(k.encode("ascii")) for k in ids) + rb"),[^\n]*")
    prefixes = [k.encode("ascii") + b"," for k in ids]
    count, tail = 0, b""
    while True:
        chunk = stream.read(block_size)
        data = tail + chunk
        if chunk:
            pos = data.rfind(b"\n") + 1
            data, tail = data[:pos], data[pos:]
            require(len(tail) < 1024 * 1024, "Oversized HCRIS line")
        start = 0
        # A cheap byte search skips blocks with no selected record. The regular
        # expression validates the full report key and record boundary.
        if any(k in data for k in prefixes):
            for match in pattern.finditer(data):
                count += data.count(b"\n", start, match.start())
                start = match.start()
                yield count + 1, match[0].rstrip(b"\r").decode("latin1")
        count += data.count(b"\n", start)
        if not chunk:
            break


def keep(sheet, line, col, member, main):
    if member == "alpha":
        if sheet == "S200001":
            return (line in {1, 2, 3} and col == 1) or (line == 3 and col in {2, 5})
        return main and col == 0 and ((sheet == G2 and line == 27) or
                (sheet == "A000000" and line in {92, 101}) or (sheet == "A800000" and line == 45))
    if sheet == G3:
        return col == 1 and line in {1, 2, 3, 4, 5, 25, 26, 28, 29}
    if sheet == S3:
        return ((line in {1, 14} and col in {2, 3, 8, 15}) or (line in {22, 28} and col == 8))
    if sheet == G2:
        return ((17 <= line <= 28 and col in {1, 2, 3}) or (line == 43 and col == 2))
    if sheet == C:
        return ((line == 200 and col in {5, 6, 7, 8}) or
                (main and line in {92, 101} and col in {6, 7, 8}))
    return main and (sheet, line, col) in {("B100000", 101, 16), ("H210002", 20, 16)}


def cells(stream, member, selected):
    for no, physical in selected_lines(stream, selected):
        row = next(csv.reader([physical], strict=True))
        require(len(row) == 5, f"Split or malformed {member} row {no}")
        report, sheet, code, col, raw = row
        if sheet not in {G2, G3, S3, C, "S200001", "A000000", "A800000", "B100000", "H210002"}:
            continue
        # Some unrelated CMS columns have letter suffixes such as 05A.
        if not (code.isdigit() and col.isdigit()):
            continue
        r = selected[report]
        if not keep(sheet, int(code[:3]), int(col[:3]), member, r["ccn"] == MAIN):
            continue
        key = f"{sheet}/{code}/{col}"
        require(key not in r["cells"] and re.fullmatch(r"\d{5}/\d{5}", f"{code}/{col}"),
                f"Duplicate or invalid worksheet key {report}/{key}")
        value = int(raw) if member == "nmrc" else raw.strip()
        r["cells"][key] = dict(member=member, record=no, value=value)


def cell(r, sheet, line, col=1, *, required=True):
    key = f"{sheet}/{line:03}00/{col:03}00"
    record = r["cells"].get(key)
    require(record is not None or not required, f"Missing {r['report']}/{key}")
    return record["value"] if record else None


def revenue(r):
    """Aggregate base and subscript rows once. Line 17 is already a subtotal."""
    parts = {}
    for col, label in enumerate(("inpatient", "outpatient", "total"), 1):
        lines = [(int(k.split("/")[1][:3]), d["value"]) for k, d in r["cells"].items()
                 if k.startswith(G2 + "/") and k.endswith(f"/{col:03}00")]
        subtotal = sum(value for line, value in lines if 17 <= line < 27)
        other = [value for line, value in lines if line == 27]
        total = cell(r, G2, 28, col)
        require(total == subtotal + sum(other), f"G-2 line 28 mismatch in {r['report']}/{col}")
        parts[label] = dict(subtotal=subtotal, line27=sum(other) if other else None,
                            delta=sum(other) - subtotal if other else None, line28=total)
    for field in ("subtotal", "line27", "line28"):
        require((parts["inpatient"][field] or 0) + (parts["outpatient"][field] or 0)
                == (parts["total"][field] or 0), f"G-2 column totals disagree for {field}")
    return parts


def describe(r):
    require(cell(r, "S200001", 3, 2) == r["ccn"], "RPT and S-2 disagree")
    comps = revenue(r)
    gross, allowances, net, expenses, service = [cell(r, G3, line) for line in range(1, 6)]
    require(gross == comps["total"]["line28"] and expenses == cell(r, G2, 43, 2) and
            gross - allowances == net and net > 0 and net - expenses == service, "G-3 tie failed")
    require(cell(r, C, 200, 6) + cell(r, C, 200, 7) == cell(r, C, 200, 8), "C line 200 tie failed")
    r.update(name=cell(r, "S200001", 3), address=cell(r, "S200001", 1),
             gross=gross, allowances=allowances, net=net, expenses=expenses, service=service,
             income=cell(r, G3, 29), margin=100 * service / net, components=comps,
             line22=cell(r, G2, 22, 2, required=False), line27=comps["total"]["line27"],
             label27=cell(r, G2, 27, 0, required=False), inpatient=comps["inpatient"]["line28"],
             outpatient=comps["outpatient"]["line28"], charges=cell(r, C, 200, 8),
             routine_beds=cell(r, S3, 1, 2), beds=cell(r, S3, 14, 2), bed_days=cell(r, S3, 14, 3),
             patient_days=cell(r, S3, 14, 8), discharges=cell(r, S3, 14, 15),
             observation_days=cell(r, S3, 28, 8, required=False))
    if r["ccn"] == MAIN:
        r.update(observation_charges=cell(r, C, 92, 8), home_health_charges=cell(r, C, 101, 7))
        r["home_health_gap"] = r["line22"] - r["home_health_charges"]
    return r


def extract(e, fetch):
    expected = {}
    archived = e["url"] == NBER
    for part in ("rpt", "alpha", "nmrc"):
        name = f"HOSP10_{e['year']}_{part}.csv"
        expected[part] = name.upper() if archived else name
    with zipfile.ZipFile(archive_file(e, fetch)) as z:
        require(sorted(z.namelist()) == sorted(expected.values()), "Unexpected ZIP members")
        members = {}
        for part, name in expected.items():
            meta = z.getinfo(name)
            require(0 < meta.file_size < 800_000_000, f"Unexpected member length {name}")
            members[part] = dict(name=name, bytes=meta.file_size, crc32=f"{meta.CRC:08x}")
            with z.open(name) as stream:
                if part == "rpt":
                    selected, count = reports(stream, e["year"] == 2015)
                else:
                    cells(stream, part, selected)
    for r in selected.values():
        r.update(edition=e["id"], year=e["year"])
        describe(r)
    return list(selected.values()), dict(members=members, rows=count, selected=sorted(selected))


def match_puf(records, subset):
    for year, item in subset.items():
        path = ROOT / item["path"]
        require(digest(path.read_bytes()) == item["sha256"], f"Changed CMS annual summary {year}")
        expected = {r["report"]: r for r in records if r["year"] == year}
        with path.open(encoding=item["encoding"], newline="") as stream:
            for n, p in enumerate(csv.DictReader(stream, strict=True), 1):
                if p["Provider CCN"] not in {MAIN, CHILD}:
                    continue
                r = expected.pop(p["rpt_rec_num"])
                require(r["ccn"] == p["Provider CCN"] and r["begin"] == iso(p["Fiscal Year Begin Date"])
                        and r["end"] == iso(p["Fiscal Year End Date"]), "Provider or fiscal dates differ")
                for k, field in PUF.items():
                    require(r[k] == int(p[field]), f"Annual CMS summary differs {year}/{r['report']}/{field}")
                r["puf_record"] = n
        require(not expected, f"Missing annual summaries in {year}")


def diagnostic(base, focus, amended):
    require(focus["report"] == "742827" and amended["report"] == "621835" and
            focus["ccn"] == amended["ccn"] == base["ccn"] == MAIN and
            (focus["begin"], focus["end"]) == (amended["begin"], amended["end"]), "Wrong revision pair")
    peer = focus["components"]
    fields = ("inpatient", "outpatient", "gross", "allowances", "net", "expenses", "service", "income",
              "bed_days", "patient_days", "discharges", "charges", "observation_charges", "observation_days")
    require(all(focus[k] == amended[k] for k in fields) and peer == amended["components"],
            "Revision no longer supports the same financial trace")
    keys = focus["cells"].keys() | amended["cells"].keys()
    changed = [key for key in sorted(keys) if
               focus["cells"].get(key, {}).get("value") != amended["cells"].get(key, {}).get("value")]
    require(all(not k.startswith((G2, G3)) for k in changed), "Selected financial cells changed across revisions")
    # Keep the reported margin untouched. This mechanical removal illustrates leverage only.
    delta = focus["line27"]
    net = focus["net"] - delta
    service = focus["service"] - delta
    require(net > 0, "No positive denominator for the diagnostic")
    margin = 100 * service / net
    return dict(change_pp=focus["margin"] - base["margin"], revision_changed_cells=changed,
                inpatient_repeat=peer["inpatient"]["delta"] == 0,
                outpatient_gap=peer["outpatient"]["delta"],
                outpatient_gap_using_c101=peer["outpatient"]["delta"] + focus["home_health_gap"],
                c200_less_c92_minus_line27=focus["charges"] - focus["observation_charges"] - delta,
                line27_removed=dict(gross=focus["gross"] - delta, net=net, service=service, margin=margin,
                                    change_pp=margin - base["margin"], diagnostic_only=True))


def build(lock, fetch):
    subset = inputs(lock)
    current, archived, evidence = [], [], {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for e, (records, details) in zip(lock["editions"], pool.map(lambda e: extract(e, fetch), lock["editions"]),
                                         strict=True):
            (archived if e["url"] == NBER else current).extend(records)
            evidence[e["id"]] = details
    match_puf(current, subset)
    years = [r for r in current if r["ccn"] == MAIN]
    children = sorted((r for r in current if r["ccn"] == CHILD), key=lambda r: r["begin"])
    amended, = archived
    require(tuple(r["year"] for r in years) == YEARS, "Unexpected fiscal coverage")
    trace = dict(ccn=MAIN, years=years, amended=amended, children=children,
                 diagnostics=diagnostic(years[0], years[2], amended))
    stats = dict(rows=len(current) + 1, cms_summary_ties=len(current),
                 cells=sum(len(r["cells"]) for r in current + archived))
    return (json.dumps(trace, ensure_ascii=False, separators=(",", ":")) + "\n").encode(), stats, evidence


def run(*, verify=False, fetch=False):
    require(not (verify and fetch), "--verify is offline")
    lock = json.loads((ROOT / LOCK).read_bytes())
    data, stats, evidence = build(lock, fetch)
    for e in lock["editions"]:
        require(all(e[k] == v for k, v in evidence[e["id"]].items()), f"Archive inventory changed {e['id']}")
    out = lock["output"]
    require(stats == lock["counts"] and out["rows"] == stats["rows"] and len(data) == out["bytes"] and
            digest(data) == out["sha256"], "Recomputed trace differs from the pinned version")
    if not verify:
        save(ROOT / OUTPUT, data)
    require((ROOT / OUTPUT).read_bytes() == data, "Local trace changed")
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="restore missing HCRIS ZIPs against the lock")
    mode.add_argument("--verify", action="store_true", help="recompute all evidence offline without writes")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
