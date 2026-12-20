"""Independent check of docs/study-plan.md. Requires pandas, NumPy and statsmodels for QA only."""

from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta
from hashlib import sha256
import io
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.regression.linear_model import OLS
from statsmodels.stats.multitest import multipletests


ROOT = Path(__file__).resolve().parents[1]
FAMILIES = {
    "primary": [("pay", "margin"), ("pay", "benefit"), ("margin", "benefit"),
                ("shared", "margin"), ("shared", "benefit"), ("shared", "readmission"), ("shared", "mortality")],
    "secondary": [("pay", "readmission"), ("pay", "mortality"), ("pay", "assistance"),
                  ("shared", "assistance"), ("related", "margin"), ("related", "benefit")],
}
REGIONS = {
    "Northeast": "ME NH VT MA RI CT NY NJ PA",
    "Midwest": "OH IN IL MI WI IA KS MN MO NE ND SD",
    "South": "DE DC FL GA MD NC SC VA WV AL KY MS TN AR LA OK TX",
    "West": "AZ CO ID NM MT UT NV WY AK CA HI OR WA",
}


def require(condition, label):
    if not condition:
        raise ValueError(label)


def close(actual, expected, label):
    if expected is None:
        require(actual is None, f"{label} expected null, got {actual}")
    else:
        require(actual is not None and math.isclose(actual, expected, rel_tol=1e-8, abs_tol=1e-10),
                f"{label} expected {expected}, got {actual}")


def payload(file, prefix):
    text = (ROOT / "site" / file).read_text(encoding="utf-8").strip()
    require(text.startswith(prefix) and text.endswith(";"), "Bad JSON wrapper in " + file)
    return json.loads(text[len(prefix):-1])


def table(meta):
    raw = (ROOT / meta["path"]).read_bytes()
    require(sha256(raw).hexdigest() == meta["sha256"], "Input changed " + meta["path"])
    return csv.DictReader(io.StringIO(raw.decode(meta["encoding"]), newline=""), strict=True)


def connected_components(filings, membership, leadership):
    """Build a bipartite graph over the full eligible filing pool before taking any model sample."""
    edges = defaultdict(set)
    for oid in filings:
        labels = {("system", sid) for sid in membership[oid]}
        if oid in leadership:
            labels.add(("name", leadership[oid]["name_cluster"]))
        edges[oid].update(labels)
        for label in labels:
            edges[label].add(oid)
    group = {}
    for oid in filings:
        if oid in group:
            continue
        frontier = [oid]
        while frontier:
            current = frontier.pop()
            if current not in group:
                group[current] = oid
                frontier.extend(edges[current])
    return group


def same_partition(labels, expected, field):
    # Group names are arbitrary. The partitions must agree in both directions.
    pairs = set(zip(labels, expected, strict=True))
    require(len(pairs) == len(set(labels)) == len(set(expected)), "Wrong " + field + " grouping")


def validate_rows(study, mission):
    rows = study["rows"]
    require(len(rows) == len({r["oid"] for r in rows}) == len({r["ccn"] for r in rows}) == 480,
            "Expected 480 distinct hospitals and returns")
    filings = {f["oid"]: f for f in mission["filings"] if f["comparison"] == "Comparable"}
    leadership = study["leadership"]["by_filing"]
    details = mission["pay"]["by_filing"]
    require(set(leadership) == {oid for oid in filings if details[oid]["role"]}, "Role coverage drift")
    sources = json.loads((ROOT / "config/cms.lock.json").read_bytes())
    cost = next(e for e in sources["editions"] if e["year"] == 2024)
    require(cost == mission["inputs"]["cost"], "Finance input changed")
    reports = {row["rpt_rec_num"]: row for row in table(cost)}
    prior = {r["rpt_rec_num"]: r for r in table(next(e for e in sources["editions"] if e["year"] == 2023))}
    events = defaultdict(set)
    for e in table(json.loads((ROOT / "config/ownership.lock.json").read_bytes())["output"]):
        for ccn in (e["buyer_ccn"], e["seller_ccn"]):
            events[ccn].add(e["effective_date"])
    observations = list(table(json.loads((ROOT / "config/outcomes.lock.json").read_bytes())["output"]))
    outcomes = {(r["ccn"], r["measure"]): r for r in observations}
    require(len(outcomes) == len(observations), "Duplicate clinical observation")
    mapped = [s for s in mission["sites"] if s["status"] == "matched" and s["oid"] in filings]
    multiplicity = Counter(s["ccn"] for s in mapped)
    membership, pairs = defaultdict(set), {}
    for site in mapped:
        ccn, oid = site["ccn"], site["oid"]
        f = filings[oid]
        membership[oid].update(a[0] for a in mission["systems"].get(ccn, []) if a[0])
        p = mission["providers"][str(site["options"][0])]
        if (multiplicity[ccn] == f["listings"] == 1 and f["expense_fraction"] is not None
                and p["disposition"] == "Included"):
            pairs[oid, ccn] = (p["report"], site["qies"] in ("both", "name", "street"))
    require(set(pairs) == {(r["oid"], r["ccn"]) for r in rows}, "One-to-one study cohort differs")
    groups = connected_components(filings, membership, leadership)
    same_partition([r["cluster"] for r in rows], [groups[r["oid"]] for r in rows], "connected cluster")
    states = {state: region for region, codes in REGIONS.items() for state in codes.split()}
    regions = []
    for r in rows:
        oid, ccn = r["oid"], r["ccn"]
        report, confirmed = pairs[oid, ccn]
        require((r["report"], r["confirmed"]) == (report, confirmed), oid + " financial link or QIES flag")
        f, raw = filings[oid], reports[report]
        start, end = [datetime.strptime(raw["Fiscal Year " + k + " Date"], "%m/%d/%Y").date().isoformat()
                      for k in ("Begin", "End")]
        require((ccn, start, end) == (raw["Provider CCN"], f["starts"], f["ends"]), oid + " fiscal period")
        state, kind = raw["State Code"], raw["CCN Facility Type"]
        regions.append(states[state])
        beds = int(raw["Number of Beds"]) if raw["Number of Beds"] else None
        rural = {"R": 1, "U": 0}.get(raw["Rural Versus Urban"])
        cah = {"STH": 0, "CAH": 1}.get(kind)
        eligible = bool(beds and beds > 0 and rural is not None and cah is not None
                        and not any(start <= d <= end for d in events[ccn]))
        require(eligible == r["eligible"], oid + " transaction or controls screen")
        if eligible:
            require((r["beds"], r["rural"], r["cah"]) == (beds, rural, cah), oid + " controls")
        close(r["margin"], 100 * int(raw["Net Income from Service to Patients"]) / int(raw["Net Patient Revenue"]),
              oid + " operating margin")
        close(r["benefit"], 100 * f["expense_fraction"], oid + " expense share")
        close(r["assistance"], 100 * f["assistance"] / f["net"], oid + " assistance mix")
        role = details[oid]["role"]
        expected_system = next(iter(membership[oid])) if role and len(membership[oid]) == 1 else None
        require(r["system_id"] == expected_system, oid + " follow-up affiliation")
        if r["prior_ok"]:
            prev = prior[r["prior_report"]]
            a, b = [datetime.strptime(prev["Fiscal Year " + k + " Date"], "%m/%d/%Y").date()
                    for k in ("Begin", "End")]
            require((prev["Provider CCN"], prev["State Code"], prev["CCN Facility Type"]) == (ccn, state, kind)
                    and (b - a).days + 1 in (365, 366) and b + timedelta(days=1) == date.fromisoformat(start)
                    and not any(a.isoformat() <= d <= end for d in events[ccn]), oid + " prior report")
            close(r["prior_margin"], 100 * int(prev["Net Income from Service to Patients"]) /
                  int(prev["Net Patient Revenue"]), oid + " prior margin")
        else:
            require(r["prior_report"] is None and r["prior_margin"] is None, oid + " invalid prior report")
        positive = bool(role and role["total"] > 0)
        close(r["pay"], role["total"] if positive else None, oid + " pay")
        close(r["related"], int(role["related"] > 0) if positive else None, oid + " related payer")
        expected_shared = None
        if positive:
            flag = leadership[oid]
            if flag["components"] or not flag["repeat"]:
                expected_shared = int(flag["components"])
        close(r["shared"], expected_shared, oid + " leadership proxy")
        require(r["same_split"] == (leadership[oid]["same_split"] if role else None), oid + " payer split")
        for key, measure in [("mortality", "MORT_30_HF"), ("readmission", "READM_30_HF")]:
            record = outcomes.get((ccn, measure))
            rate = None
            if (record and record["score"] and not record["footnote"] and record["state"] == state
                    and record["begin"] <= end and record["end"] >= start
                    and not any(record["begin"] <= d <= record["end"] for d in events[ccn])):
                rate = float(record["score"])
            close(r[key], rate, oid + " " + key)
            require(r[key + "_record"] == (int(record["source_record"]) if record else None),
                    oid + " " + key + " source record")
            require(r[key + "_denominator"] == (int(record["denominator"]) if rate is not None else None),
                    oid + " " + key + " denominator")
    same_partition([r["region"] for r in rows], regions, "Census region")


def estimate(frame, x, y, mode="main"):
    sample = frame.loc[frame["eligible"]].dropna(subset=[x, y]).copy()
    if mode == "split":
        sample = sample.loc[(sample["shared"] == 0) | (sample["same_split"] == True)]
    if mode in ("confirmed", "history"):
        sample = sample.loc[sample["confirmed" if mode == "confirmed" else "prior_ok"]]
    n = len(sample)
    groups, labels = pd.factorize(sample["cluster"])
    g = len(labels)
    require((groups >= 0).all(), "Missing cluster")
    binary = x in ("shared", "related")
    if g < 30 or (binary and any(len(set(groups[sample[x].eq(level).to_numpy()])) < 10 for level in (0, 1))):
        return {"n": n, "g": g, "beta": None, "lo": None, "hi": None, "p": None}

    factor = sample[x].astype(float)
    if x == "pay":
        factor = np.log2(factor)
    elif x == "margin":
        factor = factor / 5
    outcome = sample[y].astype(float)
    if mode == "clipped":
        outcome = outcome.clip(*outcome.quantile([.01, .99]))
        if not binary:
            factor = factor.clip(*factor.quantile([.01, .99]))
    design = pd.DataFrame({"constant": 1.0, "exposure": factor, "size": np.log2(sample["beds"])})
    for variable in ["rural", "cah"]:
        if sample[variable].nunique() > 1:
            design[variable] = sample[variable]
    design = design.join(pd.get_dummies(sample["region"], prefix="area", drop_first=True, dtype=float))
    require(np.isfinite(design.to_numpy()).all(), f"Non-finite predictors for {x} and {y}")
    if np.linalg.matrix_rank(design) != design.shape[1]:
        return {"n": n, "g": g, "beta": None, "lo": None, "hi": None, "p": None}
    fit = OLS(outcome, design, missing="raise").fit(
        cov_type="cluster", cov_kwds={"groups": groups, "use_correction": True, "df_correction": True}, use_t=True)
    require(fit.df_resid_inference == g - 1, "Wrong cluster reference distribution")
    low, high = fit.conf_int(alpha=.05).loc["exposure"]
    raw = OLS(outcome, design[["constant", "exposure"]]).fit().params["exposure"]
    result = dict(n=n, g=g, beta=fit.params["exposure"], lo=low, hi=high, p=fit.pvalues["exposure"],
                  raw=raw, se=fit.bse["exposure"])
    if mode == "main":
        # Deleting one cluster may destroy identifiability, particularly for a rare indicator.
        values = []
        for i in range(g):
            keep = groups != i
            reduced = OLS(outcome.to_numpy()[keep], design.to_numpy()[keep]).fit()
            if reduced.model.rank == design.shape[1]:
                values.append(reduced.params[1])
        result.update(omissions=len(values), omit_min=min(values, default=None), omit_max=max(values, default=None))
    return result


def validate_family(frame, name, models):
    tests = FAMILIES[name]
    require([(r["x"], r["y"]) for r in models] == tests, name + " family order or size changed")
    estimates = [estimate(frame, x, y) for x, y in tests]
    adjusted = multipletests([r["p"] if r["p"] is not None else 1.0 for r in estimates], method="holm")[1]
    for actual, expected, correction in zip(models, estimates, adjusted, strict=True):
        label = f"{name} {actual['x']} to {actual['y']}"
        expected["adj"] = None if expected["p"] is None else correction
        for field, value in expected.items():
            close(actual[field], value, f"{label} {field}")
        modes = {"confirmed", "history", "clipped"}
        if actual["x"] == "shared":
            modes.add("split")
        checks = actual["checks"]
        require(len(checks) == len(modes) and {r["mode"] for r in checks} == modes, label + " sensitivities")
        for item in checks:
            mode = item["mode"]
            alt = estimate(frame, actual["x"], actual["y"], mode)
            for field, value in alt.items():
                close(item[field], value, f"{label} {mode} {field}")
    withheld = sum(e["p"] is None for e in estimates)
    print(f"{name}: {len(models)} checks agreed, including {withheld} withheld tests.")


def validate_followup(frame, results):
    """Post hoc steps use a single complete sample. They never enter either planned family."""
    sample = frame.loc[frame["eligible"] & frame["prior_ok"]].dropna(subset=["shared", "pay", "prior_margin"])
    groups, labels = pd.factorize(sample["cluster"])
    design = pd.DataFrame({"constant": 1., "beds": np.log2(sample["beds"]),
                           "rural": sample["rural"], "cah": sample["cah"]})
    design = design.join(pd.get_dummies(sample["region"], prefix="region", drop_first=True, dtype=float))
    exposures = {"shared": sample["shared"], "pay": np.log2(sample["pay"])}
    expected = {}
    for exposure, term in exposures.items():
        matrix = design.copy()
        matrix[exposure] = term
        for step in ("base", "joint", "prior"):
            if step == "joint":
                matrix["other"] = exposures["shared" if exposure == "pay" else "pay"]
                matrix["affiliated"] = sample["system_id"].notna().astype(float)
            elif step == "prior":
                matrix["prior_margin"] = sample["prior_margin"]
            fit = OLS(sample["margin"], matrix, missing="raise").fit(
                cov_type="cluster", cov_kwds={"groups": groups, "use_correction": True,
                                             "df_correction": True}, use_t=True)
            require(fit.model.rank == matrix.shape[1], f"Post hoc {step} rank")
            low, high = fit.conf_int().loc[exposure]
            expected[exposure, step] = dict(n=len(sample), g=len(labels), beta=fit.params[exposure],
                                            lo=low, hi=high)
    require(len(results) == len(expected), "Post hoc model count")
    for result in results:
        key = result["x"], result["mode"]
        for field, value in expected.pop(key).items():
            close(result[field], value, f"Post hoc {key} {field}")
    print(f"Post hoc checks agreed on {len(sample)} observations in {len(labels)} clusters.")


def main():
    study = payload("study-data.js", "window.MOC_STUDY = ")
    mission = payload("mission-data.js", "window.MOC_MISSION = ")
    validate_rows(study, mission)
    frame = pd.DataFrame(study["rows"])
    print(f"Reconciled {len(frame)} pairs, {int(frame['eligible'].sum())} eligible, and the cluster partition.")
    for name in FAMILIES:
        validate_family(frame, name, study["models"][name])
    validate_followup(frame, study["models"]["followup"])


if __name__ == "__main__":
    main()
