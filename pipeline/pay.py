"""Build the 2024 CEO-role study from pinned NCCS files, or audit the summary offline."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
import json
from pathlib import Path
import re
from statistics import median
import unicodedata

import duckdb

if __package__:
    from . import capture
else:
    import capture


ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/pay.lock.json")
RAW = Path("data/raw/pay")
OUTPUT = RAW / "summary.json"
ORIGIN = "https://nccs-efile.s3.us-east-1.amazonaws.com/public/efile_v3_1/"
FILES = {"part_vii": "F9-P07-T01-COMPENSATION-2024.parquet",
         "schedule_j": "SJ-P02-T01-COMPENSATION-DTK-2024.parquet"}
PREFIX = {"part_vii": "F9_07_COMP_DTK_", "schedule_j": "SJ_02_COMP_DTK_"}
VII = ["COMP_ORG", "COMP_RLTD", "COMP_OTH"]
J = [key + "_" + side for side in ("ORG", "RLTD")
     for key in ("BASE", "BONUS", "OTH", "DEFERRED", "BENFIT", "TOT")]
TOKEN = re.compile(r"\b(?:C\s*E\s*O|COCEO|CHIEF EXEC(?:UTIVE)?(?: OFFICER)?)\b")
EXPLICIT = re.compile(r"\b(?:C\s*E\s*O|CHIEF EXECUTIVE OFFICER)\b")
UNCERTAIN = re.compile(
    r"\d|\b(?:FORMER|PAST|PRIOR|RETIRED|INTERIM|ACTING|ASST|ASSISTANT|ASSOCIATE|DEPUTY|"
    r"CO|COCEO|ELECT|EMERITUS|DESIGNATE|TEMPORARY|THRU|UNTIL|THROUGH|PART YEAR|PART YR|"
    r"TO|BEG|FROM|ENDED|START|EFFECTIVE|VICE CEO|OFFICE OF|ADVISOR|ADVISER)\b"
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def normalized(value):
    return " ".join(unicodedata.normalize("NFKC", value or "").casefold().split())


def title_words(row):
    return " ".join(re.findall(r"[A-Z0-9]+", row["TITLE"].upper()))


def role(vii, schedule):
    """One filing at a time. Do not link identities across returns or sum both forms."""
    candidates = [r for r in vii if TOKEN.search(title_words(r))]
    on_j = [r for r in schedule if TOKEN.search(title_words(r))]
    if not candidates:
        return "No CEO title in Part VII", None
    if len(candidates) > 1 or len(on_j) > 1:
        return "Multiple CEO titles", None
    row = candidates[0]
    words = title_words(row)
    if (row["POS_OFF_X"] != "X" or row["POS_FORMER_X"] or
            not EXPLICIT.search(words) or UNCERTAIN.search(words)):
        return "Officer status or title uncertain", None
    if not schedule:
        return "No Schedule J rows", None
    if not on_j:
        return "No CEO title on Schedule J", None
    j = on_j[0]
    person = row["NAME_PERS"]
    if not person or person != j["NAME_PERS"] or row["TITLE"] != j["TITLE"]:
        return "Name or title differs", None
    if any(sum(r["NAME_PERS"] == person for r in table) != 1 for table in (vii, schedule)):
        return "Repeated identity within filing", None
    if any(row[k] is None for k in VII) or any(j[k] is None for k in J):
        return "Missing compensation detail", None
    org, related, other = [row[k] for k in VII]
    # B(i–iii) component sums reconcile by payer. C and D tie to the combined Part VII F.
    for side, reportable in (("ORG", org), ("RLTD", related)):
        b = sum(j[k + "_" + side] for k in ("BASE", "BONUS", "OTH"))
        if b + j["DEFERRED_" + side] + j["BENFIT_" + side] != j["TOT_" + side]:
            return "Schedule J components differ", None
        if b != reportable:
            return "Reportable compensation differs", None
    total = org + related + other
    if total != j["TOT_ORG"] + j["TOT_RLTD"]:
        return "Other compensation differs", None
    return "Matched", dict(org=org, related=related, other=other, total=total,
                           part_vii_id=row["TABLE_ID"], schedule_j_id=j["TABLE_ID"],
                           j_org=j["TOT_ORG"], j_related=j["TOT_RLTD"])


def read_roles(db, edition, benefits):
    key = edition["id"]
    fields = ["NAME_PERS", "TITLE"]
    if key == "part_vii":
        fields += ["POS_OFF_X", "POS_FORMER_X"]
    money = VII if key == "part_vii" else J
    columns = fields + money
    names = ", ".join("r." + PREFIX[key] + k for k in columns)
    path = str(ROOT / edition["path"])
    require(db.execute("SELECT count(*) FROM read_parquet(?)", [path]).fetchone()[0] == edition["rows"],
            f"Wrong source count for {key}")
    # Project only selected fields and filter by filing before any person-level processing.
    selected = db.execute(f"""
        SELECT r.OBJECTID, r.TABLE_ID, r.ORG_EIN, r.TAX_PERIOD_BEGIN_DATE, r.TAX_PERIOD_END_DATE,
               r.RETURN_TYPE, r.RETURN_PARTIAL_X, r.RETURN_GROUP_X, r.RETURN_AMENDED_X, r.TAX_YEAR, {names}
        FROM read_parquet(?) r SEMI JOIN cohort USING(OBJECTID)
    """, [path])
    by_oid, seen = defaultdict(list), set()
    for row in selected.fetchall():
        oid, tid = row[:2]
        require(tid and (oid, tid) not in seen, f"Missing or duplicate {key} row in {oid}")
        seen.add((oid, tid))
        expected = tuple(benefits[oid][k] for k in
                         ("ORG_EIN", "TAX_PERIOD_BEGIN_DATE", "TAX_PERIOD_END_DATE", "RETURN_TYPE",
                          "RETURN_PARTIAL_X", "RETURN_GROUP_X", "RETURN_AMENDED_X", "TAX_YEAR"))
        require(row[2:10] == expected, f"{key} filing identity changed for {oid}")
        entry = dict(zip(columns, row[10:], strict=True), TABLE_ID=tid)
        for k in ("NAME_PERS", "TITLE"):
            entry[k] = normalized(entry[k])
        for k in money:
            if entry[k] is not None:
                require(re.fullmatch(r"-?\d+", entry[k]), f"Invalid amount in {key} {oid}.{tid}")
                entry[k] = int(entry[k])
        by_oid[oid].append(entry)
    return by_oid


def period(r):
    return r["ORG_EIN"], r["TAX_PERIOD_BEGIN_DATE"], r["TAX_PERIOD_END_DATE"]


def comparable(benefits, listings):
    """Independently enforce the Schedule H study's filing-period and dollar rules."""
    groups = defaultdict(list)
    for oid, row in benefits.items():
        groups[period(row)].append(oid)
    selected = set()
    for (_, begin, end), ids in groups.items():
        if len(ids) > 1:
            ids = [oid for oid in ids if benefits[oid]["RETURN_AMENDED_X"] == "TRUE"]
        if len(ids) != 1:
            continue
        oid = ids[0]
        r = benefits[oid]
        if not listings[oid] or r["RETURN_TYPE"] != "990" or r["RETURN_GROUP_X"] != "FALSE":
            continue
        days = (date.fromisoformat(end) - date.fromisoformat(begin)).days + 1
        if r["RETURN_PARTIAL_X"] != "FALSE" or days not in (365, 366) or days != int(r["RETURN_TAXPER_DAYS"]):
            continue
        amounts = [r["SH_01_" + suffix].strip() for suffix in (
            "TOT_EXP_TOT_COM_BEN", "TOT_REV_DIRECT_OFFSET", "TOT_EXP_NET_COM_BEN",
            "FA_EXP_NET_COM_BEN", "MEDICAID_EXP_NET_COM_BEN")]
        if not all(amounts):
            continue
        gross, offset, net, assistance, medicaid = map(int, amounts)
        if gross - offset == net > 0 and min(assistance, medicaid) >= 0 and assistance + medicaid <= net:
            selected.add(oid)
    return selected


def distribution(observations):
    """Observations are (local normalized name, exported role) pairs, one per filing."""
    names = Counter(name for name, _ in observations)
    amounts = sorted(r["total"] for _, r in observations)
    n = len(amounts)
    return dict(n=n, median=median(amounts) if n else None,
                p25=amounts[(n - 1) // 4] if n else None,
                p75=amounts[(3 * n - 1) // 4] if n else None,
                related_positive=sum(r["related"] > 0 for _, r in observations),
                org_zero=sum(r["org"] == 0 for _, r in observations),
                repeated_name_filings=sum(count for count in names.values() if count > 1))


def build(lock):
    with (ROOT / "data/raw/nonprofit/benefits.csv").open(encoding="utf-8-sig", newline="") as fp:
        rows = list(csv.DictReader(fp, strict=True))
    benefits = {r["OBJECTID"]: r for r in rows}
    require(len(benefits) == len(rows) and all(r["TAX_YEAR"] == "2024" for r in rows),
            "Expected unique tax year 2024 Part I rows")
    listings = Counter()
    with (ROOT / "data/raw/nonprofit/facilities.csv").open(encoding="utf-8-sig", newline="") as fp:
        for r in csv.DictReader(fp, strict=True):
            oid = r["OBJECTID"]
            if oid in benefits:
                require(period(benefits[oid]) == period(r), f"Listing identity changed for {oid}")
                listings[oid] += 1
    chosen = comparable(benefits, listings)
    with duckdb.connect(":memory:") as db:
        db.execute("SET threads=2; SET memory_limit='384MB'")
        db.execute("CREATE TEMP TABLE cohort AS SELECT OBJECTID FROM read_csv(?, all_varchar=true)",
                   [str(ROOT / "data/raw/nonprofit/benefits.csv")])
        tables = {e["id"]: read_roles(db, e, benefits) for e in lock["editions"]}

    stats = {"filings": len(benefits)}
    for key, data in tables.items():
        stats[key + "_rows"] = sum(map(len, data.values()))
        stats[key + "_filings"] = len(data)
    results, people = {}, {}
    for oid in sorted(benefits):
        v = tables["part_vii"].get(oid, [])
        j = tables["schedule_j"].get(oid, [])
        _, begin, end = period(benefits[oid])
        if not (begin <= "2024-12-31" <= end):
            status, pay = "Period omits December 31, 2024", None
        else:
            status, pay = role(v, j)
        results[oid] = dict(status=status, role=pay)
        if pay:
            people[oid] = next(r["NAME_PERS"] for r in v if r["TABLE_ID"] == pay["part_vii_id"])

    # Report one observation per selected return. A name recurrence is a sensitivity flag only.
    sample = [(people[oid], results[oid]["role"]) for oid in chosen if oid in people]
    single = [(people[oid], results[oid]["role"]) for oid in chosen if oid in people and listings[oid] == 1]
    frequency = Counter(person for person, _ in sample)
    stats.update(reasons=dict(Counter(r["status"] for r in results.values())), matched=len(people),
                 comparable=len(chosen), comparable_single=sum(listings[oid] == 1 for oid in chosen),
                 all=distribution(sample), single=distribution(single),
                 no_repeats=distribution([(name, r) for name, r in sample if frequency[name] == 1]))
    return dict(year=2024, stats=stats, by_filing=results)


def verify_file(path, meta):
    require(path.stat().st_size == meta["bytes"], f"Size differs for {path.name}")
    with path.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == meta["sha256"],
                f"Digest differs for {path.name}")


def encoded(summary):
    return (json.dumps(summary, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n").encode()


def run(*, verify=False, fetch=False):
    require(not (verify and fetch), "Cannot fetch during offline verification")
    lock = json.loads((ROOT / LOCK).read_bytes())
    require([e["id"] for e in lock["editions"]] == list(FILES), "Wrong compensation inputs")
    require(lock["output"]["path"] == OUTPUT.as_posix(), "Unexpected summary path")
    reference = json.loads((ROOT / "config/nonprofit.lock.json").read_bytes())
    expected = {e["id"]: e["sha256"] for e in reference["editions"] if e["id"] in ("benefits", "facilities")}
    require(expected == lock["schedule_h"], "Part I or V edition differs from pay cohort")
    for key, digest in expected.items():
        entry = next(e for e in reference["editions"] if e["id"] == key)
        require(entry["path"] == f"data/raw/nonprofit/{key}.csv", "Unexpected Schedule H file")
        verify_file(ROOT / entry["path"], entry)

    for e in lock["editions"]:
        file = FILES[e["id"]]
        require(e["url"] == ORIGIN + file and e["path"] == (RAW / file).as_posix(),
                "Unexpected compensation file or source URL")
    for e in lock["editions"]:
        path = ROOT / e["path"]
        if fetch and not path.exists():
            data = capture.get(e["url"])
            require(len(data) == e["bytes"] and capture.digest(data) == e["sha256"], "Publisher bytes changed")
            capture.save(path, data)
            del data
        verify_file(path, e)
    result = build(lock)
    payload = encoded(result)
    output = lock["output"]
    require(len(payload) == output["bytes"] and capture.digest(payload) == output["sha256"],
            "Recomputed pay summary differs from lock")
    if not verify:
        capture.save(ROOT / OUTPUT, payload)
    verify_file(ROOT / OUTPUT, output)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Restore missing Parquet inputs and summary")
    mode.add_argument("--verify", action="store_true", help="Recompute and check the summary offline")
    print(json.dumps(run(**vars(parser.parse_args()))["stats"], indent=2))
