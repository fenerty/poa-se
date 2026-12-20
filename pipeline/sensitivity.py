"""Exact-report sensitivity of the frozen study populations. See docs/sensitivity.md."""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

import duckdb
import numpy as np

if __package__:
    from . import panel_links, regression, transitions
else:
    import panel_links, regression, transitions

ROOT = Path(__file__).resolve().parents[1]
METRICS = (*transitions.ENDPOINTS, "issuer")


def _verified(path, meta):
    body = (ROOT / path).read_bytes()
    if len(body) != meta["bytes"] or sha256(body).hexdigest() != meta["sha256"]:
        raise ValueError(f"Snapshot changed: {path}")
    return body


def _load(name, variable, folder):
    path = Path("site") / (name + "-data.js")
    raw = (ROOT / path).read_bytes()
    prefix = f"window.MOC_{variable} = ".encode()
    if not raw.startswith(prefix) or not raw.endswith(b";\n"):
        raise ValueError(f"Invalid assignment: {path}")
    data = json.loads(raw[len(prefix):-2])
    base = Path("data") / folder / data["id"]
    meta = json.loads((ROOT / base / "manifest.json").read_bytes())
    files = meta["outputs" if folder == "mission" else "files"]
    _verified(path, files[("web/" if folder == "panels" else "") + path.name])
    return data, base, files


def _county_fit(rows):
    # A retained county or system can connect previously separate study groups.
    answer = []
    for key, step in (("poverty_pct", 5), ("uninsured_pct", 5), ("unemployment_pct", 1)):
        sample = [r for r in rows if r[key] is not None and r["benefit"] is not None]
        parent = {}

        def root(k):
            parent.setdefault(k, k)
            while parent[k] != k:
                parent[k] = parent[parent[k]]
                k = parent[k]
            return k

        for r in sample:
            for tag in ("s" + (r["system_id"] or r["oid"]), "c" + r["cluster"]):
                parent[root(tag)] = root("f" + r["fips"])
        groups = [root("f" + r["fips"]) for r in sample]
        fit = dict(key=key, step=step, n=len(sample), g=len(set(groups)), p=None)
        if fit["g"] >= 30:
            cols = [np.ones(len(sample)), [r[key] / step for r in sample],
                    np.log2([r["beds"] for r in sample])]
            dummies = [[r[k] for r in sample] for k in ("rural", "cah")]
            for region in sorted({r["region"] for r in sample})[1:]:
                dummies.append([r["region"] == region for r in sample])
            matrix = np.column_stack(cols + [d for d in dummies if len(set(d)) > 1])
            if np.linalg.matrix_rank(matrix) == matrix.shape[1]:
                fit.update(regression.fit(matrix, np.array([r["benefit"] for r in sample]), groups))
            else:
                fit["reason"] = "Predictors not separable"
        else:
            fit["reason"] = "Too few independent groups"
        answer.append(fit)
    for r, adj in zip(answer, regression.holm([r["p"] for r in answer]), strict=True):
        r["adj"] = adj
    return answer


def _models(rows, followup):
    # All other fields, including the presence of a prior link, survive a margin-only mask.
    result = {"followup": followup}
    for family, tests in (("primary", regression.PRIMARY), ("secondary", regression.SECONDARY)):
        block = [regression.analyze(rows, x, y) for x, y in tests]
        for r, adj in zip(block, regression.holm([r["p"] for r in block]), strict=True):
            r["adj"] = adj
            modes = ["confirmed", "history", "clipped"] + (["split"] if r["x"] == "shared" else [])
            r["checks"] = [regression.analyze(rows, r["x"], r["y"], mode) for mode in modes]
        result[family] = block
    return result


def _study(rows, current, prior):
    clean = [r for r in rows if r["report"] not in current and r["prior_report"] not in prior]
    fixed = [r for r in clean if r["prior_ok"] and r["shared"] is not None]
    # Keep the same sample in all six nested specifications, including the prior-margin step.
    followup = []
    if len({r["cluster"] for r in fixed}) >= 30:
        try:
            followup = regression.followup(fixed)
        except ValueError as exc:
            if str(exc) != "Not estimable":
                raise
    dependent = _models([dict(r, margin=None) if r["report"] in current else r for r in rows], followup)
    complete = _models(clean, followup) if len(clean) != len(rows) else dependent
    scope = {}
    for field in ("margin", "pay", "shared", "benefit", "assistance", "readmission", "mortality"):
        observed = [r for r in rows if r[field] is not None]
        count = sum(r["report"] in current for r in observed)
        scope[field] = dict(n=len(observed), current_hits=count, hits=count if field == "margin" else 0,
                            complete_n=sum(r[field] is not None for r in clean))
    return dict(n=len(rows), current_hits=len(current), prior_hits=len(prior), complete_n=len(clean), scope=scope,
                followup_n=len(fixed), current_ids=sorted(current), prior_ids=sorted(prior),
                dependent=dependent, complete=complete)


def _mission(rows):
    def partition(field):
        result = {}
        for sign in ("negative", "nonnegative"):
            sub = [r for r in rows if (r[field] < 0) == (sign == "negative")]
            result["loss" if sign == "negative" else sign] = dict(n=len(sub), **{
                k: median(r[k] for r in sub) if sub else None for k in ("benefit", "assistance", "medicaid")})
        return result
    return dict(net=partition("net"), service=partition("service"))


def _paired_rows(mission, study):
    # The original one-to-one mission sample precedes exclusion for missing controls or transactions.
    filings = {f["oid"]: f for f in mission["filings"] if f["comparison"] == "Comparable"}
    sites = {s["oid"]: s for s in mission["sites"] if s["ccn"] and s["oid"] in filings
             and filings[s["oid"]]["listings"] == 1}
    result = []
    for r in study["rows"]:
        f, s = filings[r["oid"]], sites[r["oid"]]
        p = mission["providers"][str(s["options"][0])]
        if (p["report"], p["ccn"], f["starts"], f["ends"]) != (r["report"], r["ccn"], r["begin"], r["end"]):
            raise ValueError("Mission link differs from the study")
        result.append(dict(report=r["report"], net=p["net"], service=p["service"],
                           benefit=100*f["expense_fraction"], assistance=100*f["assistance"]/f["net"],
                           medicaid=100*f["medicaid"]/f["net"], direct=s["rule"] == "direct",
                           qies=r["confirmed"]))
    if len(result) != mission["stats"]["paired"] or len({r["report"] for r in result}) != len(result):
        raise ValueError("Non-unique mission pair")
    return result


def _historical(panel, annual, systems, flagged):
    """Retain the original peer sets. Remove the whole matched set if a member is exposed."""
    people = panel_links.annual_index(annual)
    controls = {c["oid"]: c for c in panel["controls"]}
    exposed = defaultdict(set)
    for row in annual:
        if row["report"] in flagged:
            exposed[row["ein"]].add((row["year"], row["report"], row["starts"], row["ends"]))
    scope, dependent, complete = {}, {}, {}
    for metric in METRICS:
        selected = [e for e in panel["events"] if metric in e["values"]]
        cases = {}
        affected_peers = {}
        sets = set()
        direct, peer_direct, direct_sets = set(), set(), set()
        for event in selected:
            for row in [event, *(controls[k] for k in event["values"][metric].get("peers", []))]:
                v = row["values"][metric]
                linked = {v.get("pre_report"), v.get("post_report")} & flagged
                if linked and metric == "margin":
                    (direct if row is event else peer_direct).add(row["oid"])
                    if row is not event:
                        direct_sets.add(event["oid"])
                # Check both anchor years and all linked filing periods overlapping the study span.
                window = {report for year, report, start, end in exposed[row["ein"]]
                          if year in (row["t"]-1, row["t"]) or
                          (start <= v["post_end"] and end >= v["pre_start"])}
                affected = linked | window
                if affected:
                    target = cases if row is event else affected_peers
                    target[row["oid"]] = sorted(affected)
                    if row is not event:
                        sets.add(event["oid"])
        scope[metric] = dict(n=len(selected), hits=len(direct), peer_hits=len(peer_direct),
                             linked_hits=len(cases), linked_peer_hits=len(affected_peers),
                             peer_sets=len(sets), direct_peer_sets=len(direct_sets), cases=cases, peers=affected_peers,
                             direct=sorted(direct), peer_direct=sorted(peer_direct))

        def refit(drop, drop_control):
            kept = [e for e in selected if e["oid"] not in drop]
            result = transitions.means(kept, metric)
            if metric != "issuer":
                pairs = []
                for e in kept:
                    v = e["values"][metric]
                    peers = v.get("peers", [])
                    if not peers or drop_control.intersection(peers):
                        continue
                    # estimate sets cluster on its input. Give it a private outcome record.
                    pairs.append((dict(e, values={metric: v.copy()}), [controls[k] for k in peers]))
                result["matched"] = transitions.estimate(pairs, metric, people, systems)
            return result

        dependent[metric] = refit(direct, peer_direct)
        complete[metric] = refit(set(cases), set(affected_peers))
    for block in (dependent, complete):
        family = [block[k]["matched"] for k in transitions.ENDPOINTS]
        for r, adj in zip(family, regression.holm([r["p"] for r in family]), strict=True):
            r["adj"] = adj
    return dict(n=scope["margin"]["n"], hits=scope["margin"]["hits"],
                peer_hits=scope["margin"]["peer_hits"], scope=scope, dependent=dependent, complete=complete)

def run(broad, narrow):
    """Compute three local snapshots from exact, string-valued CMS report numbers."""
    for ids in (broad, narrow):
        if not isinstance(ids, (set, frozenset)) or any(
            not isinstance(i, str) or not i.isascii() or not i.isdigit() for i in ids
        ):
            raise ValueError("Supply sets of CMS report numbers as strings")
    broad, narrow = frozenset(broad), frozenset(narrow)
    mission, _, _ = _load("mission", "MISSION", "mission")
    study, _, _ = _load("study", "STUDY", "studies")
    panel, folder, files = _load("panel", "PANEL", "panels")
    county, watch_folder, _ = _load("context", "COUNTIES", "watch")
    watch = json.loads((ROOT / watch_folder / "manifest.json").read_bytes())["inputs"]
    if (study["inputs"]["mission"] != mission["id"] or panel["inputs"]["study"] != study["id"]
            or watch["study"] != study["id"] or watch["panel"] != panel["id"]
            or watch["atlas"] != study["inputs"]["atlas"]):
        raise ValueError("Mixed study releases")
    _verified(folder / "annual.parquet", files["annual.parquet"])
    with duckdb.connect(config={"threads": 1}) as db:
        fields = "ein year person report valid starts ends".split()
        annual = [dict(zip(fields, item, strict=True)) for item in db.execute(
            'SELECT ein, year, person, report, valid, begin::VARCHAR, "end"::VARCHAR FROM read_parquet(?)',
            [str(ROOT / folder / "annual.parquet")]).fetchall()]

    eligible = [r for r in study["rows"] if r["eligible"]]
    pairs = _paired_rows(mission, study)
    linked = {r["report"]: r for r in eligible}
    counties = []
    for h in county["hospitals"]:
        if not h["fips"]:
            continue
        r = linked[h["report"]]
        v, = [x for x in county["series"][h["fips"]] if x[0] == 2024]
        area = dict(zip(county["fields"], v, strict=True))
        if r["oid"] != h["oid"] or r["ccn"] != h["ccn"] or r["state"] != area["state"]:
            raise ValueError("Different county link")
        counties.append({**r, **area})
    if len(counties) != county["matched"]:
        raise ValueError("County population changed")
    systems = {ccn: entries[0][0] for ccn, entries in mission["systems"].items() if entries}
    countymodels = _county_fit(counties)
    prior_reports = {r["prior_report"] for r in eligible if r["prior_report"]}

    @lru_cache(None)
    def study_fit(now, prior):
        return _study(eligible, now, prior)

    def case(ids):
        now, prior = ids.intersection(linked), ids.intersection(prior_reports)
        clean = [r for r in counties if r["report"] not in ids]
        surviving = [r for r in pairs if r["report"] not in ids]
        paired = _mission(surviving)
        return dict(flagged=len(ids), study=study_fit(now, prior),
                    county=dict(n=len(counties), hits=len(counties)-len(clean), dependent=countymodels,
                                complete=_county_fit(clean) if len(clean) < len(counties) else countymodels),
                    mission=dict(n=len(pairs), hits=len(pairs)-len(surviving), dependent=paired, complete=paired,
                                 filing_n=mission["stats"]["all"]["n"], pay_n=mission["pay"]["stats"]["all"]["n"],
                                 direct=_mission([r for r in surviving if r["direct"]]),
                                 qies=_mission([r for r in surviving if r["qies"]])),
                    leadership=_historical(panel, annual, systems, ids))

    return dict(baseline=case(frozenset()), broad=case(broad), narrow=case(narrow))
