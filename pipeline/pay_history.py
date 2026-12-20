"""Recover or verify the national 2009–2024 CEO-role panel without exporting names."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import io
import json
from pathlib import Path
import re

import duckdb

if __package__:
    from . import capture, pay
else:
    import capture
    import pay

ROOT = Path(__file__).resolve().parents[1]
RAW = Path("data/raw/pay_history")
OUTPUT = RAW / "roles.csv"
LOCK = Path("config/pay_history.lock.json")
BENEFITS = Path("config/benefit_history.lock.json")
FILINGS = Path("data/raw/benefit_history/filings.csv")
YEARS = range(2009, 2025)
FIELDS = ("oid year ein status shared pay person repeat other_eins same_split org related other "
          "j_org j_related part_vii_id schedule_j_id begin end pay_eligible role_status name_other_eins "
          "name_person group_id j_title_schema vii_only_pay").split()
MONEY = ("BASE", "BONUS", "OTH", "DEFERRED", "BENFIT")
SOURCES = {"part_vii": "F9-P07-T01-COMPENSATION", "schedule_j": "SJ-P02-T01-COMPENSATION-DTK"}
HEADER = ("ORG_EIN", "TAX_PERIOD_BEGIN_DATE", "TAX_PERIOD_END_DATE",
          "RETURN_TYPE", "RETURN_PARTIAL_X", "RETURN_GROUP_X", "RETURN_AMENDED_X", "TAX_YEAR")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_rows(file, encoding="utf-8-sig"):
    with file.open(encoding=encoding, newline="") as stream:
        yield from csv.DictReader(stream, strict=True)


def validate(lock):
    expected = {(year, part) for year in YEARS for part in SOURCES}
    items = lock["editions"]
    require(len(items) == len(expected) and {(e["year"], e["part"]) for e in items} == expected,
            "Expected a Part VII and Schedule J file per year")
    for e in items:
        part, year = e["part"], e["year"]
        filename = f"{SOURCES[part]}-{year}.parquet"
        folder = RAW if year != 2024 else pay.RAW
        require(e["id"] == f"{part}-{year}" and e["url"] == pay.ORIGIN + filename and
                e["path"] == (folder / filename).as_posix() and 0 < e["bytes"] < 150_000_000 and
                re.fullmatch("[a-f0-9]{64}", e["sha256"]), f"Wrong compensation source for {part} {year}")
    require(lock["output"]["path"] == OUTPUT.as_posix() and lock["output"]["columns"] == FIELDS,
            "Unexpected compensation output")


def prepare(e, fetch):
    path = ROOT / e["path"]
    if fetch and not path.exists():
        data = capture.get(e["url"])
        require(len(data) == e["bytes"] and capture.digest(data) == e["sha256"], f"Changed source {e['id']}")
        capture.save(path, data)
    pay.verify_file(path, e)


def extract(db, e, headers):
    """Read all rows for hospital filing IDs, preserving nulls and exact row locators."""
    part, year = e["part"], e["year"]
    title_exists = part == "part_vii" or year >= 2012
    path = str(ROOT / e["path"])
    schema = {c[0] for c in db.execute("DESCRIBE SELECT * FROM read_parquet(?)", [path]).fetchall()}
    prefix = pay.PREFIX[part]
    require((prefix + "TITLE" in schema) == title_exists, f"Review title field in {e['id']}")
    require(db.execute("SELECT count(*) FROM read_parquet(?)", [path]).fetchone()[0] == e["rows"],
            f"Wrong national row count for {e['id']}")
    flags = ["POS_OFF_X", "POS_FORMER_X"] if part == "part_vii" else []
    fields = pay.VII if part == "part_vii" else pay.J
    keys = ["NAME_PERS", "TITLE", *flags, *fields]
    projection = [prefix + k if k != "TITLE" or title_exists else "NULL::VARCHAR" for k in keys]
    # All identifiers stay text. An OID points to a return, while TABLE_ID is local to a table.
    sql = f"""SELECT OBJECTID, TABLE_ID, {', '.join(HEADER)}, {', '.join(projection)}
              FROM read_parquet(?) SEMI JOIN cohort USING (OBJECTID)"""
    records, seen = defaultdict(list), set()
    no_names = no_titles = 0
    for row in db.execute(sql, [path]).fetchall():
        oid, tid = row[:2]
        require(tid and (oid, tid) not in seen, f"Repeated or blank table ID {e['id']} {oid}")
        seen.add((oid, tid))
        require(headers[oid] == row[2:10], f"Inconsistent filing key {e['id']} {oid}")
        item = dict(zip(keys, row[10:], strict=True), TABLE_ID=tid)
        item["NAME_PERS"] = pay.normalized(item["NAME_PERS"])
        item["TITLE"] = pay.normalized(item["TITLE"])
        no_names += not item["NAME_PERS"]
        no_titles += not item["TITLE"]
        records[oid].append(item)
    return records, dict(rows=len(seen), filings=len(records), no_person=no_names,
                         no_title=no_titles if title_exists else None, title_schema=title_exists)


def single_officer(vii):
    candidates = [r for r in vii if pay.TOKEN.search(pay.title_words(r))]
    if not candidates:
        return "No CEO title in Part VII", None
    if len(candidates) > 1:
        return "Multiple CEO titles", None
    row, = candidates
    title = pay.title_words(row)
    if row["POS_OFF_X"] != "X" or row["POS_FORMER_X"] or not pay.EXPLICIT.search(title) or pay.UNCERTAIN.search(title):
        return "Officer status or title uncertain", None
    name = row["NAME_PERS"]
    if name in {"", "none", "n/a", "unknown", "redacted", "confidential"}:
        return "No usable Part VII person", None
    if sum(r["NAME_PERS"] == name for r in vii) != 1:
        return "Repeated identity within Part VII", None
    return "Officer", row


def reconcile(v, js, title_schema):
    """In 2009–2011 Part II(A) asked for a name only. Never fill in a missing title."""
    if not js:
        return "No Schedule J rows", None
    matches = [r for r in js if r["NAME_PERS"] == v["NAME_PERS"]]
    if title_schema:
        candidates = [r for r in js if pay.TOKEN.search(pay.title_words(r))]
        if len(candidates) > 1:
            return "Multiple CEO titles", None
        if not candidates:
            return "No CEO title on Schedule J", None
        if candidates[0]["NAME_PERS"] != v["NAME_PERS"] or candidates[0]["TITLE"] != v["TITLE"]:
            return "Name or title differs", None
    if not matches:
        return "No same-name Schedule J entry", None
    if len(matches) != 1:
        return "Repeated identity within Schedule J", None
    j, = matches
    if any(v[k] is None for k in pay.VII) or any(j[k] is None for k in pay.J):
        return "Missing compensation detail", None
    lines = []
    for side, key in (("ORG", "COMP_ORG"), ("RLTD", "COMP_RLTD")):
        line = tuple(int(j[k + "_" + side]) for k in MONEY)
        if sum(line) != int(j["TOT_" + side]):
            return "Schedule J components differ", None
        if sum(line[:3]) != int(v[key]):
            return "Reportable compensation differs", None
        lines.append(line)
    if sum(sum(line[3:]) for line in lines) != int(v["COMP_OTH"]):
        return "Other compensation differs", None
    return "Matched", (j["TABLE_ID"], tuple(lines))


def observation(vii, schedule, year, filing):
    status, v = single_officer(vii)
    detail = dict(oid=filing["oid"], ein=filing["ein"], begin=filing["begin"], end=filing["end"],
                  year=year, pay_eligible=filing["pay_eligible"], j_title_schema=int(year >= 2012))
    if v:
        status, match = reconcile(v, schedule, year >= 2012)
    detail["role_status"] = status
    if filing["pay_eligible"] != "1":
        detail["status"] = filing["pay_reason"] or "Excluded filing"
        return detail
    if not (filing["begin"] <= f"{year}-12-31" <= filing["end"]):
        detail["status"] = "Period omits calendar year end"
        return detail
    detail["status"] = status
    if not v:
        return detail
    detail.update(_person=v["NAME_PERS"], part_vii_id=v["TABLE_ID"])
    if status == "Matched":
        tid, lines = match
        org, related, other = [int(v[k]) for k in pay.VII]
        detail.update(org=org, related=related, other=other, pay=org + related + other,
                      j_org=sum(lines[0]), j_related=sum(lines[1]), schedule_j_id=tid, _lines=lines)
    elif (status in {"Missing compensation detail", "No Schedule J rows", "No CEO title on Schedule J",
                     "No same-name Schedule J entry"} and all(v[k] is not None for k in pay.VII)):
        total = sum(int(v[k]) for k in pay.VII)
        if total > 0:
            detail["vii_only_pay"] = total
    return detail


def assign(rows):
    """Group employers within calendar year. Only opaque ordinals leave this routine."""
    seen, peers, splits = defaultdict(set), defaultdict(list), defaultdict(set)
    people = {}
    rows.sort(key=lambda r: (r["year"], r["oid"]))
    for r in rows:
        if "_person" not in r:
            continue
        person = r.pop("_person")
        label = people.setdefault(person, f"P{len(people)+1:06}")
        r["name_person"] = label
        key = (r["year"], label)
        seen[key].add(r["ein"])
        if r["status"] != "Matched":
            continue
        r["person"] = label
        lines = r.pop("_lines")
        if r["pay"] > 0:
            components = tuple(a + b for a, b in zip(*lines, strict=True))
            peers[key, components].append((r, lines))
            splits[key, lines].add(r["ein"])

    for r in rows:
        if "name_person" in r:
            n = len(seen[r["year"], r["name_person"]]) - 1
            r.update(name_other_eins=n, repeat=int(n > 0))
    ranks = Counter()
    for ((year, person), _), members in peers.items():
        ranks[year] += 1
        group = f"G{year}-{ranks[year]:05}"
        others = len({r["ein"] for r, _ in members}) - 1
        for r, lines in members:
            r.update(group_id=group, other_eins=others)
            if others:
                r["shared"] = 1
            elif not r["repeat"]:
                r["shared"] = 0
            if len(splits[(year, person), lines]) > 1:
                r["same_split"] = 1
            elif not r["repeat"]:
                r["same_split"] = 0
    return rows


def coverage(rows, sources):
    result = {"rows": len(rows), "pay_eligible": sum(r["pay_eligible"] == "1" for r in rows),
              "matched": sum(r["status"] == "Matched" for r in rows),
              "positive": sum(r.get("pay", 0) > 0 for r in rows),
              "vii_only": sum("vii_only_pay" in r for r in rows),
              "observed_name": sum("name_person" in r for r in rows),
              "shared": sum(r.get("shared") == 1 for r in rows),
              "no_repeat": sum(r.get("shared") == 0 for r in rows),
              "same_split": sum(r.get("same_split") == 1 for r in rows),
              "ambiguous": sum(r.get("pay", 0) > 0 and "shared" not in r for r in rows),
              "statuses": dict(sorted(Counter(r["status"] for r in rows).items()))}
    if sources:
        result["tables"] = sources
    return result


def build(lock):
    benefits = json.loads((ROOT / BENEFITS).read_bytes())
    source = benefits["output"]
    require(source["path"] == FILINGS.as_posix() and source["sha256"] == lock["filings_sha256"],
            "Schedule H cohort changed")
    pay.verify_file(ROOT / FILINGS, source)
    cohort = defaultdict(dict)
    employers, observed = set(), set()
    for r in read_rows(ROOT / FILINGS):
        oid, year = r["oid"], int(r["year"])
        require(year in YEARS and oid not in observed and r["pay_eligible"] in ("1", "0"),
                f"Duplicate or unknown filing {oid}")
        observed.add(oid)
        if r["pay_eligible"] == "1":
            key = year, r["ein"]
            require(key not in employers and r["group_return"] == r["partial"] == "0",
                    f"Competing or ineligible employer-year for {oid}")
            employers.add(key)
        cohort[year][oid] = r
    require(len(observed) == source["rows"], "Wrong Schedule H coverage")
    items = {e["year"]: e for e in benefits["editions"] if e["table"] == "benefits"}
    rows, metadata = [], defaultdict(dict)
    with duckdb.connect(":memory:") as db:
        db.execute("SET threads=2; SET memory_limit='384MB'")
        for year in YEARS:
            item = items[year]
            require(item["sha256"] == lock["part_i_sha256"][str(year)], f"Part I changed for {year}")
            path = ROOT / item["path"]
            pay.verify_file(path, item)
            headers = {r["OBJECTID"]: tuple(r[k] or None for k in HEADER) for r in read_rows(path)}
            require(set(headers) == set(cohort[year]) and len(headers) == item["rows"], f"Wrong OIDs for {year}")
            db.execute("CREATE OR REPLACE TEMP TABLE cohort AS SELECT OBJECTID FROM read_csv(?,all_varchar=true)",
                       [str(path)])
            tables = {}
            for e in lock["editions"]:
                if e["year"] == year:
                    tables[e["part"]], meta = extract(db, e, headers)
                    metadata[year][e["part"]] = meta
            for oid, filing in cohort[year].items():
                require(headers[oid][:3] == (filing["ein"], filing["begin"], filing["end"]),
                        f"Filer or dates changed for {oid}")
                rows.append(observation(tables["part_vii"][oid], tables["schedule_j"][oid], year, filing))
            del tables
    assign(rows)
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    overall = coverage(rows, None)
    overall["annual"] = {str(year): coverage([r for r in rows if r["year"] == year], metadata[year])
                         for year in YEARS}
    return out.getvalue().encode(), overall


def run(*, verify=False, fetch=False):
    require(not (verify and fetch), "Cannot fetch while verifying offline")
    lock = json.loads((ROOT / LOCK).read_bytes())
    validate(lock)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda e: prepare(e, fetch), lock["editions"]))
    data, counts = build(lock)
    require(counts == lock["counts"] and capture.digest(data) == lock["output"]["sha256"]
            and len(data) == lock["output"]["bytes"], "Recomputed historical pay differs from lock")
    if not verify:
        capture.save(ROOT / OUTPUT, data)
    pay.verify_file(ROOT / OUTPUT, lock["output"])
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Restore missing raw pay extracts and output")
    mode.add_argument("--verify", action="store_true", help="Check original bytes and recompute offline")
    summary = run(**vars(parser.parse_args()))
    print(json.dumps({k: v for k, v in summary.items() if k != "annual"}, indent=2))
