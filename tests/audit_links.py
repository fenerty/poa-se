"""Audit the local linkage release against a fixed baseline and raw source records, offline."""
from collections import Counter, defaultdict
import csv
from datetime import datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from statistics import median
import unicodedata
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BASE = "data/mission/86254ebb96738d22/mission-data.js"
BASE_SHA = "192b699a711177b4817421af83dda9a51e50af3fcd562c727780e8a95d1e898d"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def locked(meta):
    raw = (ROOT / meta["path"]).read_bytes()
    check(len(raw) == meta["bytes"] and sha256(raw).hexdigest() == meta["sha256"], meta["path"])
    return raw


def table(meta):
    stream = io.StringIO(locked(meta).decode(meta.get("encoding", "utf-8-sig")), newline="")
    return list(csv.DictReader(stream, strict=True))


def script(path, target="MOC_MISSION"):
    raw = (ROOT / path).read_bytes()
    if path == BASE:
        check(sha256(raw).hexdigest() == BASE_SHA, "Baseline release changed")
    prefix = "window." + target + " = "
    text = raw.decode().strip()
    check(text.startswith(prefix) and text.endswith(";"), path)
    return json.loads(text[len(prefix):-1])


def lock(name):
    return json.loads((ROOT / "config" / (name + ".lock.json")).read_bytes())


def tokens(value):
    text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().upper()
    return re.findall("[A-Z0-9]+", text.replace("&", " AND ").replace("'", ""))


NAMES = dict(ST="SAINT", MT="MOUNT", CTR="CENTER", HOSP="HOSPITAL", MED="MEDICAL",
             REG="REGIONAL", HLTH="HEALTH", MEM="MEMORIAL", UNIV="UNIVERSITY")
ROADS = dict(zip("NORTH SOUTH EAST WEST BOULEVARD STREET AVENUE ROAD COURT CIRCLE PLACE DRIVE HIGHWAY "
                 "LANE PARKWAY TERRACE FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH "
                 "ONE RT RTE".split(), "N S E W BLVD ST AVE RD CT CIR PL DR HWY LN PKWY TER 1ST 2ND 3RD "
                 "4TH 5TH 6TH 7TH 8TH 9TH 10TH 1 ROUTE ROUTE".split(), strict=True))


def phrase(value, hospital=False):
    words = tokens(value)
    while words and words[-1] in {"INC", "LLC", "CORPORATION", "CORP", "INCORPORATED", "LTD"}:
        words.pop()
    translation = NAMES
    if hospital:
        translation = dict(NAMES, CNTR="CENTER", REHAB="REHABILITATION")
        if words[:1] == ["THE"]:
            words = words[1:]
    return " ".join(translation.get(w, w) for w in words)


def place(r):
    address = " ".join(tokens(r["address"]))
    physical = re.split(r"\b(?:P ?O|POST OFFICE) BOX\b", address)[0].split()
    road = " ".join(ROADS.get(x, x) for x in physical)
    return r["state"], phrase(r["city"]), re.sub(r"\b([NS]) ([EW])\b", r"\1\2", road)


def street_parts(street):
    number, *parts = street.split()
    suffix = parts.pop() if parts and parts[-1] in "RD ST AVE DR LN BLVD PKWY CIR CT WAY PL TER".split() else ""
    directions = [p for p in parts if p in "N S E W NE NW SE SW".split()]
    return (number, "".join(p for p in parts if p not in directions)), directions, suffix


def source_index():
    # Retain the entire nonempty source row, including every composite locator.
    evidence, linked, locations = set(), defaultdict(set), defaultdict(list)
    for category in ("historical", "npi"):
        for r in table(lock(category)["output"]):
            if r["source"] == "PECOS":
                linked[r["npi"]].add(r["ccn"])
            if r["source"] != "NPPES" and r.get("npi_role", "primary") == "primary":
                if re.fullmatch(r"\d{6}", r["ccn"]) and phrase(r["name"], True):
                    locations[place(r)].append(r)
            evidence.add(tuple(sorted((k, v) for k, v in r.items() if v)))
    return evidence, linked, locations


def audit_proof(site, source, report):
    evidence, linked, locations = source
    tag = site["oid"] + "/" + site["listing"]
    begin, end, ccn = site["begin"], site["end"], site["ccn"]
    location = place(site)
    label = phrase(site["name"], True)
    check(all(location) and label and re.fullmatch(r"[0-9]{6}", ccn), tag + " incomplete identity")
    dated = [r for r in locations[location] if begin <= r["as_of"] <= end]
    ids = {r["ccn"] for r in dated if phrase(r["name"], True) == label}
    proof = [r for r in site["proof"] if r["use"] != "validation"]
    for r in proof:
        record = tuple(sorted((k, v) for k, v in r.items() if k != "use"))
        check(record in evidence, tag + " proof not present at the stated source locator")
        check(r["ccn"] == ccn and place(r) == location, tag + " contrary address or CCN")
        if r["source"] == "NPPES":
            check(r["use"] in ("registry", "alias") and linked[r["npi"]] == {ccn}
                  and r["shared_ccns"] == "1", tag + " shared NPI")
            check(r["name_kind"] in ("legal", "dba") and phrase(r["name"], True) == label,
                  tag + " wrong registry name")
            if r["use"] == "alias":
                when = r.get("name_created" if r["name_kind"] == "dba" else "updated")
                check(site["rule"] == "nppes" and r["npi_role"] == "primary"
                      and when and when <= end and r.get("enumerated") and r["enumerated"] <= end,
                      tag + " alias unavailable at fiscal close")
                check(any(p["use"] == "location" and p["source"] == "PECOS"
                          and all(p[k] == r[k] for k in ("npi", "enrollment_id", "enrollment_record"))
                          for p in proof), tag + " alias lacks corresponding primary enrollment")
        else:
            check(r["use"] in ("identity", "location") and begin <= r["as_of"] <= end
                  and r.get("npi_role", "primary") == "primary", tag + " undated or secondary identity")
            if r["use"] == "identity":
                check(phrase(r["name"], True) == label, tag + " name differs from anchor")

    rule = site["rule"]
    anchors = [r for r in proof if r["use"] == "identity"]
    if rule == "nppes":
        check(not ids and {r["ccn"] for r in dated} == {ccn} and any(r["use"] == "alias" for r in proof),
              tag + " no unique alias bridge")
    else:
        check(ids == {ccn} and anchors, tag + " no unique dated identity")
    state, city, street = place(report)
    check((state, city) == location[:2] and street and report["name"], tag + " report geography")
    zip5 = site["zip"][:5]
    zip_match = zip5.isdigit() and len(zip5) == 5 and zip5 == report["zip"][:5]
    if rule == "name":
        parts = zip(street_parts(street), street_parts(location[2]), strict=True)
        check(zip_match and phrase(report["name"], True) == label
              and all(a == b or not a or not b for a, b in parts), tag + " report name or street")
    else:
        check(rule in ("address", "nppes") and street == location[2] and
              (zip_match or any(len(zip5) == 5 and r["zip"][:5] == zip5 for r in anchors)), tag + " ZIP or street")
    check(site["audit"] != "other identity", tag + " held-out directory conflict")


def audit_pay(data, filing_ids, comparable):
    expected = json.loads(locked(lock("pay")["output"]))
    check(data == expected and data["year"] == 2024, "Compensation output differs from lock")
    stats, details = data["stats"], data["by_filing"]
    check(filing_ids == set(details) and stats["filings"] == len(details), "Compensation filing coverage")
    check(Counter(r["status"] for r in details.values()) == stats["reasons"], "Compensation exclusions")
    for oid, result in details.items():
        role = result["role"]
        check((role is not None) == (result["status"] == "Matched"), oid + " compensation status")
        if role:
            check(role["org"] + role["related"] + role["other"] == role["total"] ==
                  role["j_org"] + role["j_related"], oid + " pay reconciliation")
            check(set(role) == {"org", "related", "other", "total", "j_org", "j_related",
                                "part_vii_id", "schedule_j_id"}, oid + " unexpected role fields")
    for key in ("all", "single"):
        cohort = [details[f["oid"]]["role"] for f in comparable if key == "all" or f["listings"] == 1]
        values = sorted(r["total"] for r in cohort if r is not None)
        n = len(values)
        s = stats[key]
        check(n and (s["n"], s["median"], s["p25"], s["p75"]) ==
              (n, median(values), values[(n - 1) // 4], values[(3 * n - 1) // 4]), key + " pay distribution")
        for field, criterion in [("org_zero", lambda r: r["org"] == 0),
                                 ("related_positive", lambda r: r["related"] > 0)]:
            check(s[field] == sum(criterion(r) for r in cohort if r), key + " " + field)
    check(stats["all"]["n"] - stats["all"]["repeated_name_filings"] == stats["no_repeats"]["n"],
          "Shared name sensitivity totals")


def keys(rows):
    result = {(s["oid"], s["listing"]): s for s in rows}
    check(len(result) == len(rows), "Repeated Schedule H listing")
    return result


def iso(text):
    return datetime.strptime(text, "%m/%d/%Y").date().isoformat()


def audit_hcris(rows):
    """Follow FY2025 output locators back to RPT and ALPHA without reading numeric amounts."""
    edition, = lock("provisional")["editions"]
    cells = {"address": ("00100", "00100"), "city": ("00200", "00100"), "state": ("00200", "00200"),
             "zip": ("00200", "00300"), "name": ("00300", "00100"), "ccn": ("00300", "00200"),
             "begin": ("02000", "00100"), "end": ("02000", "00200")}
    expected = {}
    with ZipFile(io.BytesIO(locked(edition))) as archive:
        def records(kind):
            info = edition[kind]
            with archive.open(info["name"]) as stream:
                yield from csv.reader(io.TextIOWrapper(stream, encoding="ascii", newline=""), strict=True)

        rpt = list(records("rpt"))
        for row in rows:
            actual = rpt[int(row["record"]) - 1]
            check([actual[0], actual[2], actual[4], iso(actual[5]), iso(actual[6])] ==
                  [row[k] for k in ("report", "ccn", "status", "begin", "end")], "Provisional RPT disagreement")
            for key, cell in cells.items():
                locator = row[key + "_record"]
                if locator:
                    expected[int(locator)] = row["report"], cell, key, row[key]
                else:
                    check(key in ("begin", "end"), "Incomplete provisional address or identifier")
        for i, record in enumerate(records("alpha"), 1):
            if i in expected:
                report, cell, field, value = expected.pop(i)
                raw = record[4].strip()
                check(record[:4] == [report, "S200001", *cell] and
                      (iso(raw) if field in ("begin", "end") else raw) == value, f"Provisional ALPHA row {i}")
            if not expected:
                break
        check(not expected, "Unresolved provisional ALPHA locators")


def main():
    old, new = script(BASE), script("site/mission-data.js")
    before, after = keys(old["sites"]), keys(new["sites"])
    check(before.keys() == after.keys(), "Changed set of facility keys")
    check(sum(s["status"] == "matched" for s in before.values()) == 895, "Wrong direct baseline")
    stats = new["stats"]
    for key in ("all", "single", "reasons", "filings", "listings"):
        check(old["stats"][key] == stats[key], f"Linkage changed the filing totals for {key}")
    for name in ("pay", "npi", "historical", "provisional", "qies"):
        check(new["inputs"][name] == lock(name), f"Wrong {name} source lock")

    source = source_index()
    amounts = table(new["inputs"]["cost"])
    costs = Counter((r["Provider CCN"], iso(r["Fiscal Year Begin Date"]), iso(r["Fiscal Year End Date"]))
                    for r in amounts)
    later = defaultdict(list)
    for row in table(lock("provisional")["output"]):
        later[row["ccn"], row["begin"], row["end"]].append(row)
    filings = {f["oid"]: f for f in new["filings"]}
    selected = [f for f in filings.values() if f["comparison"] == "Comparable"]
    check(len({(f["ein"], f["starts"], f["ends"]) for f in selected}) == len(selected) == stats["all"]["n"],
          "Duplicated employer-period")
    audit_pay(new["pay"], set(filings), selected)

    counts, linked, groups = Counter(), defaultdict(set), []
    provisional = []
    qies = {r["ccn"]:r for r in table(lock("qies")["output"])}
    agreement = {"direct":Counter(), "added":Counter()}
    for pair, site in after.items():
        tag = "/".join(pair)
        prior = before[pair]
        check(prior["status"] == site["prior"] and
              all(prior[k] == site[k] for k in ("record", "begin", "end", "ein", "state", "city",
                                                 "address", "name", "license", "zip")), tag + " changed listing")
        ccn, rule = site["ccn"], site["rule"]
        check((site["status"] == "matched") == bool(ccn) == bool(rule), tag + " status")
        check((rule == "direct") == bool(prior["ccn"]), tag + " changed direct match")
        if not ccn:
            p = site["provisional"]
            if p:
                provisional.append(p)
                key = site["identity_ccn"], site["begin"], site["end"]
                check(site["status"] == "review" and site["begin"] >= "2024-10-01" and later[key] == [p]
                      and place(site) == place(p) and p["name"], tag + " invalid provisional locator")
                check(any(r["use"] == "identity" and r["ccn"] == p["ccn"]
                          and site["begin"] <= r["as_of"] <= site["end"]
                          and tuple(sorted((k, v) for k, v in r.items() if k != "use")) in source[0]
                          for r in site["proof"]), tag + " provisional identity lacks dated support")
            continue
        counts[rule] += 1
        q = qies.get(ccn)
        actual = [{k:v for k,v in row.items() if k!="use"}
                  for row in site["proof"] if row["use"] == "validation"]
        check(actual == ([{k:v for k,v in q.items() if v}] if q else []), tag+" QIES row mismatch")
        result = "absent"
        if q:
            result = "outside"
            if site["begin"] <= q["as_of"] <= site["end"]:
                same = place(site)[:2] == place(q)[:2]
                street_ok = same and place(site)[2] == place(q)[2]
                name_ok = same and phrase(site["name"],True) == phrase(q["name"],True)
                result = "both" if name_ok and street_ok else "street" if street_ok else "name" if name_ok else "inconclusive"
        check(result == site["qies"], tag+" independent QIES result differs")
        agreement["direct" if rule=="direct" else "added"][result]+=1
        check(not site["provisional"] and not site["identity_ccn"] and len(site["options"]) == 1,
              tag + " mixed financial and provisional evidence")
        index = str(site["options"][0])
        p = new["providers"][index]
        check(p["basis"] == "cost" and p["idx"] == int(index) == p["record"] - 1, tag + " source pointer")
        r = amounts[p["record"] - 1]
        key = ccn, site["begin"], site["end"]
        check(key == (p["ccn"], p["begin"], p["end"]) ==
              (r["Provider CCN"], iso(r["Fiscal Year Begin Date"]), iso(r["Fiscal Year End Date"])),
              tag + " wrong report period")
        check((p["report"], p["name"], p["state"], p["address"], p["city"], p["zip"]) ==
              (r["rpt_rec_num"], r["Hospital Name"], r["State Code"], r["Street Address"], r["City"], r["Zip Code"]),
              tag + " wrong provider source")
        for field, column in (("net", "Net Income"), ("service", "Net Income from Service to Patients"),
                              ("revenue", "Net Patient Revenue")):
            check(p[field] == (int(r[column]) if r[column] else None), tag + " wrong " + field)
        if rule == "direct":
            check(ccn == prior["ccn"] and site["options"] == prior["options"] and
                  old["providers"][index] == p, tag + " direct evidence changed")
        else:
            check(costs[key] == 1, tag + " multiple cost reports")
            audit_proof(site, source, p)
        check(ccn not in linked[site["oid"]], tag + " duplicate CCN on filing")
        linked[site["oid"]].add(ccn)
        filing = filings.get(site["oid"])
        if filing and filing["comparison"] == "Comparable":
            check((filing["starts"], filing["ends"], filing["ein"]) ==
                  (site["begin"], site["end"], site["ein"]), tag + " filing mismatch")
            groups.append((filing, p))

    enriched = stats["enrichment"]
    for kind,ct in agreement.items():
        check(dict(ct,n=sum(ct.values()),agree=ct["name"]+ct["street"]+ct["both"]) ==
              enriched["validation"][kind], "Cross-check counts differ")
    check(counts == enriched["rules"] and sum(counts.values()) - 895 == enriched["added"],
          "Incorrect linkage rule counts")
    check(len(provisional) == enriched["provisional"], "Incorrect provisional count")
    audit_hcris(provisional)
    check(all(f["linked_ccns"] == len(linked[f["oid"]]) for f in filings.values()), "CCN counts differ")
    check(len({f["oid"] for f, _ in groups}) == stats["linked_comparable"], "Linked comparison count")
    uses = Counter(p["ccn"] for _, p in groups)
    paired = [p["report"] for f, p in groups if uses[p["ccn"]] == 1 and f["listings"] == 1
              and f["expense_fraction"] is not None and p["disposition"] == "Included"]
    check(len(paired) == len(set(paired)) == stats["paired"], "Hospital pairs duplicate a report or changed")
    print(f"Verified {new['id']}: {dict(counts)}, {len(provisional)} provisional, {len(paired)} financial pairs, "
          f"{new['pay']['stats']['all']['n']} comparable pay observations.")


if __name__ == "__main__":
    main()
