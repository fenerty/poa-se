"""Offline cross-check of the active panel with DuckDB, SciPy and statsmodels.

The locked officer-row selection is an input. Re-pool raw compensation, reconstruct
event membership and all possible controls, then refit using no application code.
"""
from collections import Counter, defaultdict
import csv
from datetime import date, timedelta
from hashlib import file_digest
import json
from math import isclose
from pathlib import Path
import unicodedata

import duckdb
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from statsmodels.regression.linear_model import OLS
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[1]
MEASURES = {"readmission": "READM_30_HF", "mortality": "MORT_30_HF"}
PRIMARY = ("margin", "benefit", *MEASURES)
DATES = ("pre_start", "pre_end", "post_start", "post_end")
DAY = timedelta(days=1)


def check(ok, what):
    if not ok:
        raise AssertionError(what)


def same(got, expected, what):
    if isinstance(expected, dict):
        check(isinstance(got, dict) and got.keys() >= expected.keys(), f"Missing fields in {what}")
        for key in expected:
            same(got[key], expected[key], f"{what}.{key}")
    elif isinstance(expected, (float, np.floating)):
        check(got is not None and isclose(got, expected, rel_tol=1e-10, abs_tol=1e-10),
              f"{what}: expected {expected}, saw {got}")
    else:
        check(got == expected, f"{what}: expected {expected}, saw {got}")


def verify(path, digest):
    with (ROOT / path).open("rb") as stream:
        check(file_digest(stream, "sha256").hexdigest() == digest, f"Bad digest {path}")
    return str(ROOT / path)


def lock(name):
    return json.loads((ROOT / "config" / f"{name}.lock.json").read_bytes())


def source(name):
    item = lock(name)["output"]
    with open(verify(item["path"], item["sha256"]), encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream, strict=True)


def indexed(rows):
    by_id = {}
    for row in rows:
        oid = row["oid"]
        check(oid and oid not in by_id, f"Duplicate or missing filing ID {oid}")
        by_id[oid] = row
    return by_id


def bundle():
    path = ROOT / "site/panel-data.js"
    raw = path.read_text(encoding="utf-8")
    prefix = "window.MOC_PANEL = "
    check(raw.startswith(prefix) and raw.endswith(";\n"), "Unexpected JavaScript wrapper")
    panel = json.loads(raw[len(prefix):-2])
    folder = ROOT / "data/panels" / panel["id"]
    meta = json.loads((folder / "manifest.json").read_bytes())
    check(meta["inputs"] == panel["inputs"] and meta["id"] == panel["id"], "Mixed panel versions")
    verify(path, meta["files"]["web/panel-data.js"]["sha256"])
    for f, digest in panel["inputs"]["files"].items():
        verify(f, digest)
    for name, digest in panel["inputs"]["locks"].items():
        verify(f"config/{name}.lock.json", digest)
    annual = verify(folder / "annual.parquet", meta["files"]["annual.parquet"]["sha256"])
    return panel, annual


def load(db, panel, path):
    paths = panel["inputs"]["files"]
    hist, = [f for f in paths if f.endswith("/provider_history.parquet")]
    fin, = [f for f in paths if f.endswith("/reports.parquet")]
    acts = defaultdict(set)
    for t in source("ownership"):
        for c in {t["buyer_ccn"], t["seller_ccn"]} - {""}:
            acts[c].add(date.fromisoformat(t["effective_date"]))
    reports, segments = {}, defaultdict(list)
    query = """SELECT h.ccn, h.report, h.year, h.begin, h.end, h.segment, h.included,
                      f.state, f.kind, f.rural_urban, f.beds, f.revenue, f.service_income
               FROM read_parquet(?) h JOIN read_parquet(?) f
                 ON (h.year,h.record,h.ccn,h.report,h.begin,h.end)
                  = (f.file_year,f.csv_record,f.ccn,f.report_id,f.starts,f.ends)"""
    for c, rep, yr, start, end, seg, included, st, kind, area, beds, rev, inc in db.execute(
            query, [str(ROOT / hist), str(ROOT / fin)]).fetchall():
        segments[c].append((start, end, seg))
        if included:
            key = c, rep, yr
            check(key not in reports and rev > 0, f"Bad report {key}")
            reports[key] = dict(begin=start, end=end, segment=seg, state=st, kind=kind, rural=area,
                                beds=beds, revenue=rev, service=inc, margin=100 * (inc / rev))
    data = db.execute("SELECT * FROM read_parquet(?)", [path])
    fields = [c[0] for c in data.description]
    rows = indexed(dict(zip(fields, row, strict=True)) for row in data.fetchall())
    floor = {r["oid"] for r in source("benefit_floors") if r["alternate_eligible"] == "1"}
    used = set()
    for f in source("benefit_history"):
        oid = f["oid"]
        r = rows[oid]
        check(oid not in used, f"Duplicate filing {oid}")
        used.add(oid)
        amount = float(f["expense_fraction"]) * 100 if f["expense_fraction"] else None
        same(r, dict(ein=f["ein"], year=int(f["year"]), begin=date.fromisoformat(f["begin"]),
                     end=date.fromisoformat(f["end"]), scope=int(f["listing_count"]), record=int(f["record"]),
                     benefit=amount if f["eligible"] == "1" else None, floor=amount if oid in floor else None,
                     valid=f["pay_eligible"] == "1"), oid)
        if r["valid"]:
            check(364 <= (r["end"] - r["begin"]).days <= 365 and r["scope"] > 0 and
                  r["begin"] <= date(r["year"], 12, 31) <= r["end"] and
                  f["partial"] == f["group_return"] == "0", f"Invalid issuer {oid}")
        if r["ccn"]:
            key = r["ccn"], r["report"], r["file_year"]
            same(r, reports.pop(key), oid)
            check(r["valid"] and r["scope"] == 1 and not any(
                r["begin"] <= dt <= r["end"] for dt in acts.get(r["ccn"], ())), f"Invalid provider {oid}")
        else:
            check(r["margin"] is None and not r["segment"], f"Unlinked outcome {oid}")
    check(used == rows.keys(), "Annual return universe differs")
    return rows, segments, acts


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text or "").casefold().split())


def exposures(db, rows):
    """Reconstruct all anonymous groups and exposure flags from selected raw records."""
    files = defaultdict(list)
    for e in lock("pay_history")["editions"]:
        files[e["part"]].append(verify(e["path"], e["sha256"]))
    role = lock("pay_history")["output"]
    db.execute("CREATE TEMP TABLE selection AS FROM read_csv(?, all_varchar=true)",
               [verify(role["path"], role["sha256"])])
    # This independent query reads only the selected Part VII or J locators from the full archives.
    names, pooled, split = defaultdict(set), defaultdict(set), defaultdict(set)
    label, group, keys = {}, {}, {}
    for oid, tid, name, title, officer, former, d, e, f in db.execute("""
            SELECT oid, TABLE_ID, F9_07_COMP_DTK_NAME_PERS, F9_07_COMP_DTK_TITLE,
                   F9_07_COMP_DTK_POS_OFF_X,F9_07_COMP_DTK_POS_FORMER_X,
                   F9_07_COMP_DTK_COMP_ORG,F9_07_COMP_DTK_COMP_RLTD,F9_07_COMP_DTK_COMP_OTH
            FROM selection JOIN read_parquet(?) ON oid = OBJECTID AND part_vii_id = TABLE_ID
            WHERE part_vii_id IS NOT NULL""", [files["part_vii"]]).fetchall():
        r = rows[oid]
        check(oid not in keys and r["valid"] and r["vii"] == tid and officer == "X" and not former,
              f"Invalid officer locator {oid}")
        person = normalize(name)
        key = r["year"], person
        names[key].add(r["ein"])
        keys[oid] = (key, normalize(title), (d, e, f))
    suffixes = ["BASE", "BONUS", "OTH", "DEFERRED", "BENFIT", "TOT"]
    fields = ",".join("SJ_02_COMP_DTK_" + k + "_" + side for side in ("ORG", "RLTD") for k in suffixes)
    amounts = {}
    for oid, tid, name, title, *dollars in db.execute(f"""
            SELECT oid, TABLE_ID, SJ_02_COMP_DTK_NAME_PERS, SJ_02_COMP_DTK_TITLE,{fields}
            FROM selection JOIN read_parquet(?, union_by_name=true) ON oid = OBJECTID AND schedule_j_id = TABLE_ID
            WHERE schedule_j_id IS NOT NULL""", [files["schedule_j"]]).fetchall():
        r = rows[oid]
        key, expected_title, vii = keys[oid]
        check(oid not in amounts and r["schedule_j"] == tid and key[1] == normalize(name) and
              (r["year"] < 2012 or normalize(title) == expected_title), f"Schedule J identity {oid}")
        a, b = tuple(map(int, dollars[:6])), tuple(map(int, dollars[6:]))
        p = tuple(x + y for x, y in zip(a[:5], b[:5], strict=True))
        check(sum(a[:5]) == a[5] and sum(b[:5]) == b[5] and
              tuple(map(int, vii)) == (sum(a[:3]), sum(b[:3]), sum(p[3:])), f"Compensation tie {oid}")
        same(r, dict(org=sum(a[:3]), related=sum(b[:3]), other=sum(p[3:]), pay=sum(p)), oid)
        amounts[oid] = p, a, b
        if sum(p) > 0:
            pooled[key, p].add(r["ein"])
            split[key, a, b].add(r["ein"])
    seen = set()
    for s in source("pay_history"):
        oid = s["oid"]
        r = rows[oid]
        check(oid not in seen and (oid in keys) == bool(s["name_person"]) and
              (oid in amounts) == (s["status"] == "Matched"), f"Missing source evidence {oid}")
        seen.add(oid)
        flag = exact = None
        n = 0
        if oid in keys:
            key = keys[oid][0]
            check(s["name_person"] == label.setdefault(key[1], s["name_person"]), f"Name label {oid}")
            others = len(names[key]) - 1
            same(s, dict(repeat=str(int(others > 0)), name_other_eins=str(others)), oid)
            if oid in amounts:
                p, a, b = amounts[oid]
                check(r["person"] == s["name_person"], f"Officer label {oid}")
                if sum(p) > 0:
                    check(s["group_id"] and group.setdefault((key, p), s["group_id"]) == s["group_id"],
                          f"Inconsistent group {oid}")
                    n = len(pooled[key, p]) - 1
                    flag = 1 if n else (0 if not others else None)
                    exact = 1 if len(split[key, a, b]) > 1 else (0 if not others else None)
        same(s, dict(shared="" if flag is None else str(flag), same_split="" if exact is None else str(exact)), oid)
        same(r, dict(exposure=flag, peer_n=n, status=s["status"], title=r["year"] >= 2012, person=s["person"],
                     group=s["group_id"], pay=int(s["pay"]) if s["pay"] else None,
                     part_only=int(s["vii_only_pay"]) if s["vii_only_pay"] else None), oid)
    check(len(set(label.values())) == len(label) and len(set(group.values())) == len(group)
          and seen == rows.keys(), "Compensation label collision or lost return")


def classify(rows):
    by_filer, peers = defaultdict(dict), defaultdict(set)
    for r in rows.values():
        if r["valid"]:
            y, ein = r["year"], r["ein"]
            check(y not in by_filer[ein], f"Duplicate eligible issuer {ein}/{y}")
            by_filer[ein][y] = r
            if r["exposure"] == 1:
                peers[r["group"]].add(ein)
    cases, candidates = {}, {}
    for ein, timeline in by_filer.items():
        first = min((y for y, r in timeline.items() if r["exposure"] == 1), default=9999)
        for y in sorted(timeline):
            prev, curr, after = timeline.get(y - 1), timeline[y], timeline.get(y + 1)
            if y < 2013 or y > first or curr["exposure"] is None or not prev or prev["exposure"] != 0:
                continue
            if prev["end"] + DAY != curr["begin"]:
                continue
            others = peers[curr["group"]] - {ein}
            seen = any(by_filer[p].get(y - 1, {}).get("exposure") is not None for p in others)
            upcoming = after["exposure"] if after and curr["end"] + DAY == after["begin"] else None
            continuous = bool(curr["ccn"] and curr["ccn"] == prev["ccn"] and prev["segment"] == curr["segment"])
            e = {k: curr[k] for k in ("ein", "oid", "ccn", "state", "kind", "segment", "rural")}
            e.update(t=y, prior_oid=prev["oid"], switched=y == first, linked=continuous, beds=prev["beds"],
                     new_name=curr["person"] != prev["person"], observed_peer=seen,
                     persists=upcoming == 1, after_known=upcoming is not None, values={}, excluded={})
            (cases if y == first else candidates)[curr["oid"]] = e
    return cases, candidates, by_filer


def fiscal(e, history):
    """Find the two boundary periods by actual dates independently of the tax-year label."""
    y = e["t"]
    left = [r for r in history.values() if r["end"].year < y]
    right = [r for r in history.values() if r["begin"].year > y]
    if not left or not right or y + 1 not in history or (
            history[y - 1]["end"].year == y and y - 2 not in history):
        return [], "Missing full fiscal window"
    a, b = max(left, key=lambda r: r["end"]), min(right, key=lambda r: r["begin"])
    if a["end"].year != y - 1 or b["begin"].year != y + 1:
        return [], "Fiscal alignment"
    seq = [history[z] for z in sorted(history) if a["year"] <= z <= b["year"]]
    if any(r["end"] + DAY != s["begin"] or r["year"] + 1 != s["year"] for r, s in zip(seq, seq[1:])):
        return [], "Nonconsecutive periods"
    return seq, None


def pair(pre, post, metric, y):
    clinical = metric in MEASURES
    result = {}
    for side, r, key in (("pre", pre, "before"), ("post", post, "after")):
        result[side + "_start"] = r["begin"].isoformat()
        result[side + "_end"] = r["end"].isoformat()
        if clinical:
            result[side + "_source"] = r["source"]
            result[side + "_row"] = int(r["source_record"])
            result[side + "_member"] = r["member"]
            result[key] = float(r["score"])
        else:
            result[side + "_source"] = r["oid"]
            result[side + "_row"] = r["record"]
            result[side + "_report"] = r["report"]
            result[key] = r[metric]
    lag = 2 if clinical else 1
    check(date(y - lag, 1, 1) <= pre["end"] < date(y, 1, 1) <= date(y, 12, 31) < post["begin"]
          <= date(y + lag, 12, 31), f"Overlapping or distant outcomes in {metric}/{y}")
    if clinical:
        result["pandemic"] = "1" in (pre["pandemic"], post["pandemic"])
        result["flags"] = "|".join(sorted(set((pre["flags"] + "|" + post["flags"]).split("|")) - {""}))
    result["change"] = result["after"] - result["before"]
    return result


def outcomes(events, history, segments, acts):
    rates, seen = defaultdict(list), set()
    ccns = {e["ccn"] for e in events if e["linked"]}
    for r in source("clinical_history"):
        k = r["ccn"], r["measure"], r["begin"], r["end"]
        check(k not in seen, f"Duplicate clinical window {k}")
        seen.add(k)
        if r["ccn"] in ccns and r["status"] == "reported" and r["score"] and not r["footnote"]:
            r["begin"], r["end"] = date.fromisoformat(r["begin"]), date.fromisoformat(r["end"])
            check(r["begin"] <= r["end"] and 0 <= float(r["score"]) <= 100, f"Invalid clinical row {k}")
            rates[k[:2]].append(r)
    for e in events:
        c, y = e["ccn"], e["t"]
        yes, no = e["values"], e["excluded"]
        seq, reason = fiscal(e, history[e["ein"]])
        for key in ("issuer", "margin", "benefit", "floor"):
            measure = "benefit" if key == "issuer" else key
            if key != "issuer" and not e["linked"]:
                no[key] = "No continuous single-provider link"
            elif not seq:
                no[key] = reason
            elif key != "issuer" and any(r["ccn"] != c or r["segment"] != e["segment"] for r in seq):
                no[key] = "No continuous link across full window"
            elif seq[0][measure] is None or seq[-1][measure] is None:
                no[key] = "Incomplete comparable Schedule H"
            else:
                if key != "issuer":
                    check(not any(seq[0]["begin"] <= d <= seq[-1]["end"] for d in acts.get(c, ())),
                          f"Transaction during financial pair {e['oid']}")
                yes[key] = pair(seq[0], seq[-1], measure, y)
        e["floor"] = yes.pop("floor", None)
        no.pop("floor", None)
        for metric, code in MEASURES.items():
            if not e["linked"]:
                no[metric] = "No continuous single-provider link"
                continue
            pre = [a for a in rates[c, code] if y - 2 <= a["end"].year < y]
            post = [b for b in rates[c, code] if y < b["begin"].year <= y + 2]
            if not pre or not post:
                no[metric] = "No two unflagged windows"
                continue
            choices = [(a, b) for a in pre for b in post if a["state"] == e["state"] == b["state"]
                       and a["population"] == b["population"] and "readm_before_planned_exclusion" not in a["flags"]]
            if not choices:
                no[metric] = "Population, measure or state break"
                continue
            a, b = min(choices, key=lambda z: (-z[0]["end"].toordinal(), z[1]["begin"]))
            if any(a["begin"] <= d <= b["end"] for d in acts.get(c, ())):
                no[metric] = "Ownership event in clinical window"
            elif any(seg != e["segment"] and max(a["begin"], start) <= min(b["end"], end)
                     for start, end, seg in segments[c]):
                no[metric] = "Provider continuity uncertain"
            else:
                yes[metric] = pair(a, b, metric, y)
    return len(seen)


def descriptive(values):
    result = dict(n=len(values))
    for k in ("before", "after", "change"):
        result[k] = float(np.mean([v[k] for v in values])) if values else None
    result["median"] = float(np.median([v["change"] for v in values])) if values else None
    return result


def summary(cases, metric):
    obs = [e for e in cases if metric in e["values"]]
    vals = [e["values"][metric] for e in obs]
    report = descriptive(vals)
    report["persist"] = descriptive([e["values"][metric] for e in obs if e["persists"]])
    report["changed"] = descriptive([e["values"][metric] for e in obs if e["new_name"] and e["observed_peer"]])
    report["reasons"] = dict(Counter(e["excluded"][metric] for e in cases if metric in e["excluded"]))
    if len(vals) > 1:
        j = int(np.argmax([abs(v["change"]) for v in vals]))
        omitted = [descriptive(vals[:i] + vals[i + 1:]) for i in range(len(vals))]
        changes = [v["change"] for v in omitted]
        report["influence"] = dict(oid=obs[j]["oid"], without=omitted[j], low=min(changes), high=max(changes))
    if metric == "benefit":
        report["category_floor"] = descriptive([e["floor"] for e in cases if e["floor"]])
    return report


def compare(metric, cases, candidates, history, systems, published):
    """Match by exact outcome windows, then minimize bed ratio (monotone in absolute log gap)."""
    matched, tags, contrasts, peers, controls = [], [], [], [], set()
    for e in cases:
        val = e["values"].get(metric)
        if not val or (e["beds"] or 0) <= 0 or e["rural"] not in {"U", "R"}:
            continue
        pool = []
        system = systems.get(e["ccn"])
        horizon = int(val["post_end"][:4])
        for x in candidates:
            v = x["values"].get(metric)
            if not v or (x["beds"] or 0) <= 0 or x["ccn"] == e["ccn"] or x["ein"] == e["ein"]:
                continue
            if system and systems.get(x["ccn"]) == system:
                continue
            if any(e[k] != x[k] for k in ("kind", "rural", "t")) or any(val[k] != v[k] for k in DATES):
                continue
            if any(t <= horizon and r["exposure"] == 1 for t, r in history[x["ein"]].items()):
                continue
            scale = max(x["beds"], e["beds"]) / min(x["beds"], e["beds"])
            if scale <= 2:
                pool.append((scale, x["ccn"], x["oid"], x))
        selected = [item[-1] for item in sorted(pool)[:3]]
        if not selected:
            continue
        val["peers"] = [x["oid"] for x in selected]
        controls.update(val["peers"])
        val["peer_change"] = float(np.mean([x["values"][metric]["change"] for x in selected]))
        val["contrast"] = val["change"] - val["peer_change"]
        peers.append(val["peer_change"])
        contrasts.append(val["contrast"])
        matched.append(e)
        membership = set()
        for r in [e, *selected]:
            membership.update({("ein", r["ein"]), ("ccn", r["ccn"])})
            if systems.get(r["ccn"]):
                membership.add(("system", systems[r["ccn"]]))
            for t in (r["t"], r["t"] - 1):
                membership.add(("role", history[r["ein"]][t]["person"]))
        tags.append(membership)
    n = len(matched)
    info = dict(n=n, groups=0, controls=len({c["ccn"] for c in candidates if c["oid"] in controls}),
                treated=None, comparison=None, difference=None, se=None, lo=None, hi=None, p=None, adj=None)
    if not matched:
        return info, controls
    # Find components of the event overlap graph. Published numeric labels can be arbitrary.
    graph = csr_matrix([[bool(a & b) for b in tags] for a in tags])
    g, groups = connected_components(graph, directed=False)
    labels = [published[e["oid"]]["values"][metric]["cluster"] for e in matched]
    check(len(set(zip(labels, groups, strict=True))) == len(set(labels)) == g, f"Wrong clustering {metric}")
    for e, label in zip(matched, labels, strict=True):
        e["values"][metric]["cluster"] = label
    info.update(groups=g, treated=np.mean([r["values"][metric]["change"] for r in matched]),
                comparison=np.mean(peers), difference=np.mean(contrasts))
    if n >= 10 and g >= 10:
        fit = OLS(contrasts, np.ones((n, 1))).fit(cov_type="cluster", use_t=True,
                cov_kwds=dict(groups=groups, use_correction=True, df_correction=True))
        same(fit.df_resid_inference, g - 1, metric + ".df")
        same(fit.params[0], info["difference"], metric + ".intercept")
        if fit.bse[0] > 0:
            lo, hi = fit.conf_int(alpha=0.05)[0]
            info.update(se=fit.bse[0], lo=lo, hi=hi, p=fit.pvalues[0])
    return info, controls


def records(actual, expected, history):
    check(expected.keys() == actual.keys(), "Event or comparator IDs differ")
    for oid, row in expected.items():
        evidence = {k: v for k, v in row.items() if k != "floor"}
        got = actual[oid]
        same(got, evidence, oid)
        check(got["excluded"] == row["excluded"] and got["values"].keys() == row["values"].keys(),
              f"Outcome membership differs {oid}")
        for metric, pair in row["values"].items():
            check(pair.keys() == got["values"][metric].keys(), f"Unexpected pair fields {oid}/{metric}")
        if MEASURES.keys() & row["values"].keys():
            y, years = row["t"], history[row["ein"]]
            # Check any linked full fiscal year bracketing the clinical comparison,
            # in addition to inspecting the entire CCN history and its transaction dates.
            for fiscal_row in years.values():
                if fiscal_row["end"].year == y - 1 or fiscal_row["begin"].year == y + 1:
                    check(not fiscal_row["ccn"] or fiscal_row["segment"] == row["segment"],
                          f"Clinical site differs from available fiscal evidence {oid}")


def counts(panel, rows, cases, candidates, segments, acts, clinical):
    annual = {r["year"]: r for r in panel["years"]}
    check(len(annual) == len(panel["years"]) == 16 and set(annual) == set(range(2009, 2025)), "Missing years")
    stats = dict(rows=len(rows), eins=len({r["ein"] for r in rows}), switches=len(cases),
                 candidates=len(candidates), linked_switches=sum(e["linked"] for e in cases),
                 persisted=sum(e["persists"] for e in cases), observed_next=sum(e["after_known"] for e in cases),
                 new_names=sum(e["new_name"] for e in cases), previous_peer=sum(e["observed_peer"] for e in cases),
                 clinical_rows=clinical, locations=sum(map(len, segments.values())), owners=len(acts))
    for y in annual:
        cohort = [r for r in rows if r["year"] == y]
        nums = dict(eligible=sum(r["valid"] for r in cohort), matched=sum(r["status"] == "Matched" for r in cohort),
                    part_only=sum(r["part_only"] is not None for r in cohort),
                    shared=sum(r["exposure"] == 1 for r in cohort), single=sum(r["exposure"] == 0 for r in cohort),
                    linked=sum(bool(r["ccn"]) for r in cohort))
        for k, v in nums.items():
            stats[k] = stats.get(k, 0) + v
        same(annual[y], dict(nums, filings=len(cohort), benefit=sum(r["benefit"] is not None for r in cohort),
                             switches=sum(e["t"] == y for e in cases) if y >= 2013 else None), str(y))
    same(panel["stats"], stats, "Overall counts")


def audit():
    panel, path = bundle()
    with duckdb.connect(config={"threads": "2"}) as db:
        rows, segments, acts = load(db, panel, path)
        exposures(db, rows)
    cases, candidates, history = classify(rows)
    clinical = outcomes([*cases.values(), *candidates.values()], history, segments, acts)
    counts(panel, list(rows.values()), list(cases.values()), candidates, segments, acts, clinical)
    systems = {r["ccn"]: r["system_id"] for r in source("systems") if r["system_id"]}
    actual = indexed(panel["events"])
    expected, selected = {}, set()
    for metric in (*PRIMARY, "issuer"):
        expected[metric] = summary(list(cases.values()), metric)
        if metric in PRIMARY:
            info, used = compare(metric, cases.values(), candidates.values(), history, systems, actual)
            expected[metric]["matched"] = info
            selected.update(used)
    records(actual, cases, history)
    records(indexed(panel["controls"]), {oid: candidates[oid] for oid in selected}, history)
    tests = [expected[m]["matched"] for m in PRIMARY]
    adj = multipletests([1 if t["p"] is None else t["p"] for t in tests], method="holm")[1]
    for test, p in zip(tests, adj, strict=True):
        if test["p"] is not None:
            test["adj"] = p
    same(panel["results"], expected, "Results")
    for k, report in expected.items():
        check(panel["results"][k]["reasons"] == report["reasons"], f"Exclusion counts {k}")
        print(k, "pairs", report["n"], "matched", report.get("matched", {}).get("n", "-"),
              "groups", report.get("matched", {}).get("groups", "-"))
    print("Verified", panel["id"], len(rows), "returns,", len(cases), "switches,",
          len(candidates), "potential comparisons,", len(selected), "selected control filings")


if __name__ == "__main__":
    audit()
