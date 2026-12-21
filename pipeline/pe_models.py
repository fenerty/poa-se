"""Independent offline reconstruction of Gao, Kim and Sevilir, Table 5."""
from io import BytesIO
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.stats import t

CONTROLS = "log_tothospbeds cmi pctmed pctmcaid pctop log_tot_pop log_fmr frac_black frac_asian".split()
FE = ["id", "matchid", "gap"]
TREAT = ["peacquirer", "nonpe_private"]


def panel(path):
    with ZipFile(path) as z:
        def read(file):
            name, = [k for k in z.namelist() if k.endswith("/data/" + file + ".dta")]
            return pd.read_stata(BytesIO(z.read(name)), convert_categoricals=False)
        full, pairs = read("full-sample"), read("matched-pair")
    assert full.shape == (68609, 63) and not full.duplicated(["id", "year"]).any()
    assert pairs.shape == (712, 14) and not pairs.duplicated(["matchid", "id"]).any()
    assert pairs.groupby("matchid").matchtreat.sum().eq(1).all()
    np.testing.assert_allclose(full.log_skilledfte, np.log1p(full.skilledfte), atol=3e-7, rtol=0)
    # Pairs can reuse a control. Keep one record per pair, hospital and year.
    x = pairs[["id","matchid","matchyear","matchtreat"]].merge(full, on="id", how="left",
                                                              validate="many_to_many", indicator=True)
    assert len(x) == 11937 and x._merge.eq("both").all()
    assert not x.duplicated(["matchid", "id", "year"]).any()
    x["gap"] = x.year - x.matchyear
    x = x[x.gap.between(-4,8)].copy()
    assert len(x) == 8194
    for k in TREAT:
        x[k+"_pair"] = x.groupby("matchid")[k].transform("max")
        x[k+"_late"] = x[k] * x.gap.ge(5)
    x["public"] = x.pebacked_publicacquirer + x.nonpebacked_publicacquirer
    all_years = x.copy()
    x = x[(x.peacquirer_pair.eq(1) | x.nonpe_private_pair.eq(1)) &
          x.groupby(["matchid","gap"]).public.transform("max").eq(0)].copy()
    assert len(x) == 4419
    return x, all_years[all_years.matchid.isin(x.matchid)].copy()


def absorb(x, cols, fe):
    # Orthogonal projection onto the complement of the three sets of intercepts.
    a = x[cols].to_numpy(dtype=float,copy=True)
    groups = []
    for col in fe:
        codes = pd.factorize(x[col])[0]
        groups.append((codes, np.bincount(codes)[:,None]))
    for _ in range(5000):
        delta = 0
        for codes, counts in groups:
            means = np.zeros((len(counts), a.shape[1]))
            np.add.at(means, codes, a)
            means /= counts
            delta = max(delta,abs(means).max())
            a -= means[codes]
        if delta < 1e-10:
            return a
    raise ValueError("Fixed effects failed to converge")


def fit(x, y, terms, tests):
    """Fit the common fixed-effect design and evaluate named linear contrasts."""
    fe, cluster = FE, "id"
    cols = terms + CONTROLS
    x = x.dropna(subset=cols + [y] + fe).copy()
    initial = len(x)
    while True:
        keep = np.logical_and.reduce([x.groupby(c)[c].transform("size").gt(1) for c in fe])
        if keep.all():
            break
        x = x[keep]
    a = absorb(x, [y]+cols, fe)
    Y, X = a[:,0], a[:,1:]
    beta, _, rank, _ = np.linalg.lstsq(X, Y, rcond=1e-9)
    assert rank == len(cols)
    error = Y-X@beta
    bread = np.linalg.inv(X.T@X)
    labels, ids = pd.factorize(x[cluster])
    n, g = len(x), len(ids)
    score = np.zeros((g,rank))
    np.add.at(score, labels, X*error[:,None])
    # Nested hospital FE are exempt from the small-sample penalty in reghdfe.
    k = rank + 1 + sum(x[c].nunique()-1 for c in fe if c != cluster)
    cov = (bread @ (score.T @ score) @ bread) * (n-1)/(n-k)*g/(g-1)
    def contrast(weights):
        vec = np.zeros(len(cols))
        vec[:len(weights)] = weights
        b = float(vec@beta)
        se = float(np.sqrt(vec@cov@vec))
        ci = t.ppf(.975, g-1)*se
        return dict(b=b, se=se, stat=b/se, p=float(2*t.sf(abs(b/se),g-1)),
                    pct=100*float(np.expm1(b)), lo=100*float(np.expm1(b-ci)), hi=100*float(np.expm1(b+ci)))
    return dict(n=n, clusters=g, singletons=initial-n, pairs=x.matchid.nunique(),
                **{name: contrast(weights) for name, weights in tests.items()})


def estimate(x, y="log_skilledfte", window="both", *, pe_only=False):
    if window == "early":
        x = x[x.gap.le(4)]
    elif window == "late":
        x = x[~x.gap.between(0,4)]
    elif window != "both":
        raise ValueError(window)

    if pe_only:
        # One original PE target changes buyer type at +8. Its non-PE late
        # interaction is identical to its non-PE flag. Retain one nuisance term.
        assert x.peacquirer_pair.eq(1).all()
        assert x.loc[x.nonpe_private.eq(1),"gap"].ge(5).all()
        cols, tests = ["peacquirer"], dict(pe=[1])
        if window == "both":
            cols.append("peacquirer_late")
            tests.update(rebound=[0,1],late=[1,1])
        if x.nonpe_private.any():
            cols.append("nonpe_private")
    else:
        cols = TREAT.copy()
        tests = dict(pe=[1], nonpe=[0,1], difference=[1,-1])
        if window == "both":
            cols += [k+"_late" for k in TREAT]
            tests.update(rebound=[0,0,1], late=[1,0,1],
                         nonpe_rebound=[0,0,0,1], nonpe_late=[0,1,0,1],
                         rebound_gap=[0,0,1,-1], late_gap=[1,-1,1,-1])
    return fit(x, y, cols, tests)


def shared(x):
    # Require both members in the same event years, with a baseline and both horizons.
    valid = x.dropna(subset=CONTROLS+["log_skilledfte","log_admin_ftes","total_ftes","skilledfte","admin_ftes"]).copy()
    synced = valid[valid.groupby(["matchid","gap"]).id.transform("size")==2].copy()
    synced["stage"] = np.select([synced.gap.lt(0),synced.gap.le(4)],[-1,0],default=1)
    return synced[synced.groupby("matchid").stage.transform("nunique")==3].copy()


def runs(x, y="log_skilledfte", *, pe_only=False):
    return {w:estimate(x,y,w,pe_only=pe_only) for w in ("early","late","both")}


def check_table(results):
    # Independently transcribed displayed beta and hospital-clustered t, Table 5.
    expected = {
        "core": [(-.1620,-4.74),(-.2868,-4.49),(-.0120,-.16),(-.3598,-2.20),
                 (-.1598,-4.75),(.0943,1.82),(-.2938,-4.69),(-.0666,-.62)],
        "admin":[(-.1656,-5.56),(-.0310,-.59),(-.2027,-3.31),(-.0314,-.23),
                 (-.1663,-5.65),(-.0649,-1.82),(-.0330,-.64),(-.0355,-.48)]
    }
    for outcome, pairs in expected.items():
        r = results[outcome]
        assert (r["early"]["n"]+r["early"]["singletons"],r["late"]["n"]+r["late"]["singletons"],
                r["both"]["n"]) == (3691,2231,4281)
        rows = [r[w][k] for w in ("early","late") for k in ("pe","nonpe")]
        rows += [r["both"][k] for k in ("pe","rebound","nonpe","nonpe_rebound")]
        for obs,(b,stat) in zip(rows,pairs,strict=True):
            assert (round(obs["b"],4),round(obs["stat"],2)) == (b,stat), (outcome,b,stat,obs)


def study(x, all_years):
    # Scenario recoding must not leak into subsequent follow-up analyses.
    x, all_years = x.copy(), all_years.copy()
    synced = shared(x)
    results = dict(core=runs(x),admin=runs(x,"log_admin_ftes"),shared=runs(synced))
    check_table(results)
    assert synced.matchid.nunique()==68 and len(synced)==1562
    results["full_pairs"] = estimate(synced[synced.groupby("matchid").id.transform("size")==26])

    # One factor at a time. This is a broad workforce sensitivity only.
    x["broad"] = np.log1p(x.total_ftes.astype(float)-x.admin_ftes)
    a = x.dropna(subset=CONTROLS+["log_skilledfte"])
    assert a.index.equals(x.dropna(subset=CONTROLS+["broad"]).index)
    assert (a.total_ftes >= a.admin_ftes + a.skilledfte).all()
    results["broad"] = runs(x,"broad")
    results["total"] = runs(x,"log_total_ftes")
    results["without_2006"] = estimate(x[x.matchyear.ne(2006)])
    # Follow the original private acquisition cohort through IPO. Keep later switches
    # as coded. Also freeze assignment at the original deal as a separate check.
    follow = all_years.copy()
    assert not follow.nonpebacked_publicacquirer.any()
    follow["peacquirer"] += follow.pebacked_publicacquirer
    follow["peacquirer_late"] = follow.peacquirer * follow.gap.ge(5)
    results["follow"] = runs(follow)
    results["follow_shared"] = estimate(shared(follow))
    results["follow_without_2006"] = estimate(follow[follow.matchyear.ne(2006)])
    for k in TREAT:
        deals = all_years.loc[all_years.gap.eq(0)&all_years[k].eq(1),"matchid"]
        all_years[k] = (all_years.matchid.isin(deals)&all_years.gap.ge(0)&all_years.matchtreat.eq(1)).astype(float)
        all_years[k+"_late"] = all_years[k]*all_years.gap.ge(5)
    results["original_assignment"] = estimate(all_years)
    def treated(frame, late):
        post = frame.gap.ge(5) if late else frame.gap.between(0,4)
        return frame.loc[post & frame.matchtreat.eq(1) & frame.peacquirer.eq(1)].dropna(
            subset=CONTROLS+["log_skilledfte"])
    first,last,restored = treated(x,False),treated(x,True),treated(follow,True)
    assert set(last.id) <= set(restored.id) <= set(first.id)
    results["coverage"] = dict(early=first.id.nunique(),late=last.id.nunique(),follow=restored.id.nunique(),
          newly_observed=len(set(restored.id)-set(last.id)),
          retained_pe_pairs=synced.loc[synced.peacquirer_pair.eq(1),"matchid"].nunique(),
          cohort2006=[f[f.matchyear.eq(2006)].id.nunique() for f in [first,last,restored]],
          counts_by_year=[treated(x,True).loc[lambda v:v.gap.eq(year),"id"].nunique() for year in range(5,9)])
    return results
