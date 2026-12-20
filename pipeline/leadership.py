"""Derive filing-level evidence for recurring CEO roles without publishing names."""
from collections import defaultdict
import csv
import json
from pathlib import Path

import duckdb

if __package__:
    from . import pay
else:
    import pay


ROOT = Path(__file__).resolve().parents[1]
LEVELS = (("name", "repeat"), ("pay", "shared"), ("component", "components"), ("split", "same_split"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def cohort(mission):
    """Select one reconciled role per comparable filing. Recheck revision ownership."""
    returns = mission["filings"]
    details = mission["pay"]["by_filing"]
    require(len(returns) == len(details) and {r["oid"] for r in returns} == set(details),
            "Expected one role decision for each filing")
    periods = defaultdict(list)
    for row in returns:
        periods[row["ein"], row["starts"], row["ends"]].append(row)
    selected = {}
    for (ein, start, end), versions in periods.items():
        eligible = [r for r in versions if r["comparison"] == "Comparable"]
        if not eligible:
            continue
        require(len(eligible) == 1, "Repeated comparable employer-period")
        row = eligible[0]
        if len(versions) > 1:
            require(row["amended"] and sum(r["amended"] for r in versions) == 1,
                    "A superseded or ambiguous filing entered the cohort")
        oid = row["oid"]
        info = details[oid]
        require((info["status"] == "Matched") == (info["role"] is not None), f"Pay status mismatch {oid}")
        if info["role"] is None:
            continue
        require(ein and not row["group_return"] and not row["partial"] and start <= "2024-12-31" <= end,
                f"Unexpected compensation period or group {oid}")
        selected[oid] = row
    require(len(selected) == mission["pay"]["stats"]["all"]["n"], "Compensation cohort changed")
    return selected


def affiliations(mission, selected):
    """Independently map only accepted financial links to the locked 2023 system extract."""
    meta = mission["inputs"]["systems"]
    require(meta["year"] == 2023 and meta == json.loads((ROOT / "config/systems.lock.json").read_bytes()),
            "Unexpected system evidence")
    output = meta["output"]
    path = ROOT / output["path"]
    pay.verify_file(path, output)
    system_map = defaultdict(set)
    with path.open(encoding=output["encoding"], newline="") as file:
        for row in csv.DictReader(file, strict=True):
            require(row["year"] == "2023", "Wrong affiliation year")
            if row["system_id"]:
                system_map[row["ccn"]].add(row["system_id"])
    assigned = defaultdict(set)
    for site in mission["sites"]:
        oid, ccn = site["oid"], site["ccn"]
        if oid not in selected or site["status"] != "matched":
            continue
        require(ccn and not site.get("provisional") and len(site["options"]) == 1,
                f"Ambiguous hospital evidence {oid}")
        provider = mission["providers"][str(site["options"][0])]
        require((provider["basis"], provider["ccn"], provider["begin"], provider["end"]) ==
                ("cost", ccn, selected[oid]["starts"], selected[oid]["ends"]), f"Wrong provider period {oid}")
        require(system_map[ccn] == {link[0] for link in mission["systems"].get(ccn, [])},
                f"System evidence differs for {ccn}")
        assigned[oid].update(system_map[ccn])
    return assigned


def source_roles(mission, selected):
    """Re-read only the selected returns. Keep names and component vectors in memory."""
    lock = json.loads((ROOT / pay.LOCK).read_bytes())
    require(lock == mission["inputs"]["pay"] and mission["pay"]["year"] == 2024,
            "Compensation release differs from lock")
    pay.verify_file(ROOT / lock["output"]["path"], lock["output"])
    require(json.loads((ROOT / lock["output"]["path"]).read_bytes()) == mission["pay"],
            "Compensation summary drift")
    benefits = next(e for e in mission["inputs"]["nonprofit"]["editions"] if e["id"] == "benefits")
    require(benefits["sha256"] == lock["schedule_h"]["benefits"], "Wrong Part I cohort")
    pay.verify_file(ROOT / benefits["path"], benefits)
    with (ROOT / benefits["path"]).open(encoding=benefits["encoding"], newline="") as file:
        headers = {r["OBJECTID"]: r for r in csv.DictReader(file, strict=True) if r["OBJECTID"] in selected}
    for oid, filing in selected.items():
        require(pay.period(headers[oid]) == (filing["ein"], filing["starts"], filing["ends"]),
                f"Filing key differs for {oid}")
    with duckdb.connect(":memory:") as db:
        db.execute("SET threads=2; SET memory_limit='384MB'")
        db.execute("CREATE TEMP TABLE cohort(OBJECTID VARCHAR PRIMARY KEY)")
        db.executemany("INSERT INTO cohort VALUES (?)", [(oid,) for oid in sorted(selected)])
        tables = {}
        for e in lock["editions"]:
            pay.verify_file(ROOT / e["path"], e)
            tables[e["id"]] = pay.read_roles(db, e, headers)

    roles = {}
    for oid in selected:
        vii, schedule = tables["part_vii"][oid], tables["schedule_j"][oid]
        status, role = pay.role(vii, schedule)
        require(status == "Matched" and role == mission["pay"]["by_filing"][oid]["role"],
                f"Reconciled role differs for {oid}")
        j, = (r for r in schedule if r["TABLE_ID"] == role["schedule_j_id"])
        require(j["NAME_PERS"] and j["NAME_PERS"] not in {"n/a", "unknown", "redacted", "none"},
                f"Missing or placeholder role identity {oid}")
        # Column E is the sum of these five amounts. Column F is a prior-year disclosure.
        vector = tuple(tuple(j[key + "_" + side] for key in ("BASE", "BONUS", "OTH", "DEFERRED", "BENFIT"))
                       for side in ("ORG", "RLTD"))
        require(sum(map(sum, vector)) == role["total"], f"Schedule J payer detail differs for {oid}")
        roles[oid] = j["NAME_PERS"], vector
    return roles


def classify(selected, roles, systems):
    """Nested labels are ordered by member filing IDs. No identifier is derived from a name string."""
    result = {}
    groups = {level: defaultdict(list) for level, _ in LEVELS}
    for oid in sorted(selected):
        person, lines = roles[oid]
        pooled = tuple(a + b for a, b in zip(*lines, strict=True))
        total = sum(pooled)
        groups["name"][person].append(oid)
        # A nonpositive value is never corroboration, even if the values agree.
        key = (person, total) if total > 0 else (person, total, oid)
        groups["pay"][key].append(oid)
        groups["component"][key, pooled].append(oid)
        groups["split"][key, lines].append(oid)
        ids = systems.get(oid, set())
        result[oid] = dict(amended=selected[oid]["amended"], system_count=len(ids),
                           system_id=next(iter(ids)) if len(ids) == 1 else None)

    counts = dict(n=len(selected), eins=len({r["ein"] for r in selected.values()}))
    for level, flag in LEVELS:
        recurring = 0
        for index, group in enumerate(sorted(groups[level].values()), 1):
            employers = {selected[o]["ein"] for o in group}
            recurring += len(employers) > 1
            for oid in group:
                result[oid][level + "_cluster"] = f"{level[0].upper()}{index:04}"
                result[oid][level + "_eins"] = len(employers)
                result[oid][flag] = len(employers) > 1
        counts[level + "_groups"] = recurring

    for group in groups["pay"].values():
        for oid in group:
            own = result[oid]["system_id"]
            peers = {result[o]["system_id"] for o in group
                     if selected[o]["ein"] != selected[oid]["ein"] and result[o]["system_id"]}
            result[oid]["system"] = bool(own and own in peers)
            result[oid]["system_conflict"] = bool(own and peers - {own})
    for flag in ("amended", "repeat", "shared", "components", "same_split", "system", "system_conflict"):
        counts[flag] = sum(r[flag] for r in result.values())
    counts["mapped"] = sum(r["system_id"] is not None for r in result.values())
    counts["shared_mapped"] = sum(r["shared"] and r["system_id"] is not None for r in result.values())
    counts["system_groups"] = len({r["pay_cluster"] for r in result.values() if r["system"]})
    counts["conflict_groups"] = len({r["pay_cluster"] for r in result.values() if r["system_conflict"]})
    return {"stats": counts, "by_filing": result}


def derive(mission):
    """Return JSON-ready filing flags. Ineligible or missing observations have no entry."""
    selected = cohort(mission)
    return classify(selected, source_roles(mission, selected), affiliations(mission, selected))
