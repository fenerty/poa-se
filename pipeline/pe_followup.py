"""Follow-up to Table 5. The author and public registries are never linked by facility."""
import html
from io import BytesIO
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd

from pipeline.pe_models import CONTROLS, estimate, fit, runs, shared


def check_context(paths, registry):
    """Use aggregate evidence only. Preserve the boundary between voting control and listing."""
    anchors = {
        "proxy12": ("approximately 61.7%", "Bain Capital", "KKR", "20.4%"),
        "proxy13": ("Until February 15, 2013, Hercules Holding II", "controlled a majority"),
        "proxy14": ("November 1, 2013", "fell below 10%"),
    }
    for key, terms in anchors.items():
        page = paths[key].read_text("latin1")
        words = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())
        assert all(term in words for term in terms), key
    hca = registry[registry.year.eq(2006)]
    assert len(hca)==152 and hca.hca_flag.eq("1").all()
    assert hca.deal_id.nunique()==1 and hca.close.eq("2006-11-17").all()
    floated = hca[hca.deal_exit_type.eq("IPO")]
    assert len(floated)==139 and floated.exit.eq("2011-03-10").all()
    return hca


def transactions(package, x, full, hca, chosen):
    with ZipFile(package) as bundle:
        name, = [n for n in bundle.namelist() if n.endswith("/data/hospital-acquisition.dta")]
        deals = pd.read_stata(BytesIO(bundle.read(name)), convert_categoricals=False)
    assert deals.shape == (2139,7)
    private = deals[deals.peacquirer.eq(1) & deals.publicacquirer.eq(0)]
    sizes = private[private.year.eq(2006)].groupby("dealid").id.nunique()
    assert sorted(sizes.tolist()) == [1,1,1,1,1,3,144]
    biggest = sizes.idxmax()
    targets = x[x.matchtreat.eq(1) & x.gap.eq(0) & x.peacquirer.eq(1)]
    assert targets.id.is_unique and targets.matchid.is_unique and targets.year.eq(targets.matchyear).all()
    linked = targets.merge(private[["id","year","dealid"]], on=["id","year"], how="left",
                           validate="1:1", indicator="deal_link")
    assert len(linked)==len(targets)==177
    assert linked.loc[linked.deal_link.ne("both"),"year"].tolist()==[2016]
    wave = linked[linked.year.eq(2006)]
    fixed = linked[linked.matchid.isin(chosen)]
    assert wave.dealid.notna().all() and fixed.dealid.notna().all()
    main = wave[wave.dealid.eq(biggest)]
    assert len(wave)==102 and len(main)==101 and set(main.matchid).isdisjoint(chosen)

    # Compare state counts only, never assign a masked hospital a public name.
    states = main.mstate.value_counts()
    reference = hca.hospital_state.value_counts()
    assert states.sum()==101 and reference.sum()==152
    assert states.le(reference.reindex(states.index,fill_value=0)).all()
    sub = full[full.matchid.isin(main.matchid) & full.matchtreat.eq(1) & full.gap.ge(5)]
    public = sub.groupby("year").id.nunique()
    assert public.tolist()==[96,96,95,94] and sub.pebacked_publicacquirer.eq(1).all()
    assert sub.id.nunique()==96 and sub.dropna(subset=CONTROLS+["log_skilledfte"]).shape[0]==381
    info = dict(year=2006, deal=int(biggest), sizes=sorted(sizes.tolist(),reverse=True),
                records=int(sizes.sum()), matched=len(wave), dominant=len(main),
                linked=int(linked.dealid.notna().sum()), states=len(states),
                public_states=len(reference), public_registry=len(hca),
                registry_ipo=int(hca.deal_exit_type.eq("IPO").sum()),
                newly_public=public.tolist(), fixed_deals=fixed.dealid.nunique(),
                largest_fixed=fixed.groupby("dealid").size().max())
    return set(main.matchid), set(sub.matchid), info


def trajectories(targets):
    """One vote per target. Arithmetic means of available core FTEs within each period."""
    assert targets.matchtreat.eq(1).all() and not targets.duplicated(["id","gap"]).any()
    phase = np.select([targets.gap.lt(0), targets.gap.le(4)],[-1,0],default=1)
    means = targets.assign(phase=phase).groupby(["id","phase"]).skilledfte.mean().unstack()
    assert means.notna().all().all()
    before, early, late = (means[i] for i in (-1,0,1))
    loss = early.lt(before)
    return dict(n=len(means), period_rows=np.bincount(phase+1), means=means.mean().tolist(),
                fell=loss.sum(), improved=(loss & late.gt(early)).sum(),
                restored=(loss & late.ge(before)).sum(), near=(loss & late.ge(.95*before)).sum(),
                above=(~loss & late.ge(before)).sum(),
                down10=early.lt(.90*before).sum(),
                down10_restored=(early.lt(.90*before) & late.ge(before)).sum())


def fixed_comparison(x, chosen):
    just = x[x.matchid.isin(chosen)].copy()
    valid = just.dropna(subset=CONTROLS+["log_skilledfte"])
    controls = valid[valid.matchtreat.eq(0)]
    target = valid[valid.matchtreat.eq(1) & (valid.gap.lt(0) | valid.peacquirer.eq(1))]
    assert len(valid)==1200 and len(target)==602
    assert controls.matchid.nunique()==51 and controls.id.nunique()==44
    assert target.groupby("matchid").gap.min().lt(0).all()
    assert target[target.gap.between(0,4)].matchid.nunique()==52
    assert target[target.gap.ge(5)].matchid.nunique()==52
    # One target switches to non-PE at +8. Keep the study's coding and check censoring.
    switch, = valid.loc[valid.nonpe_private.eq(1),"matchid"]
    censored = just[~(just.matchid.eq(switch) & just.gap.eq(8))]
    paired = shared(just)
    assert paired.matchid.nunique()==48 and len(paired)==1104
    original_controls = x[x.matchid.isin(chosen) | x.peacquirer_pair.eq(0)]
    assert original_controls.matchid.nunique()==97
    assert original_controls.loc[original_controls.peacquirer.eq(1),"matchid"].isin(chosen).all()
    both = runs(just,pe_only=True)
    assert both["both"]["clusters"]==96
    complete = target[target.groupby("matchid").gap.transform("size").eq(13)]
    full_levels = just[just.matchtreat.eq(1) & (just.gap.lt(0) | just.peacquirer.eq(1))].dropna(
        subset=["skilledfte"])
    early = x[x.gap.le(4)].copy()
    early["kept"] = early.peacquirer * early.matchid.isin(chosen)
    early["other"] = early.peacquirer - early.kept
    split = fit(early,"log_skilledfte",["kept","other","nonpe_private"],
                dict(kept=[1],other=[0,1],gap=[1,-1]))
    omissions = []
    for yr, group in just.groupby("matchyear"):
        test = estimate(just[just.matchyear.ne(yr)],pe_only=True)
        omissions.append(dict(year=int(yr), removed=group.matchid.nunique(),
                              early=test["pe"]["pct"],late=test["late"]["pct"],
                              change=test["rebound"]["pct"],p=test["rebound"]["p"]))
    return dict(only=both, original_design=runs(original_controls),
                synchronized=runs(paired,pe_only=True), censored=estimate(censored,pe_only=True),
                control_ids=controls.id.nunique(), controls_observed=controls.matchid.nunique(),
                unique_rows=len(valid.drop_duplicates(["id","year"])),
                raw=trajectories(target), available=trajectories(full_levels),
                complete=trajectories(complete), omissions=omissions, split=split,
                late_years=target[target.gap.ge(5)].groupby("gap").id.nunique().tolist())


def analyze(paths, registry, x, full):
    valid = x.dropna(subset=CONTROLS+["log_skilledfte"])
    targets = valid[valid.matchtreat.eq(1)&valid.peacquirer.eq(1)]
    chosen = set(targets.loc[targets.gap.ge(5),"matchid"])
    assert len(chosen)==52
    hca = check_context(paths,registry)
    main, returned, info = transactions(paths["package"],x,full,hca,chosen)
    fixed = fixed_comparison(x,chosen)
    # Only add excluded pair-years for the largest transaction. Restore both sides
    # together. Keep all other deals, exclusions and observed buyer switches intact.
    public = full.groupby(["matchid","gap"]).public.transform("max").eq(1)
    assert int((~public).sum()) == len(x)
    assert set(full.index[~public])==set(x.index)
    timeline = {}
    for end in (2011,2012,2013,2014):
        restore = public & full.matchid.isin(main) & full.year.le(end)
        extended = full[~public | restore].copy()
        extended["peacquirer"] += extended.pebacked_publicacquirer
        extended["peacquirer_late"] = extended.peacquirer * extended.gap.ge(5)
        # Follow-up limited to the end date even for unmatched control-only years.
        within = extended[extended.matchid.isin(returned) & extended.year.le(end)]
        timeline[end] = dict(added=int(restore.sum()), model=estimate(extended),
                             inside=estimate(within,pe_only=True))
    original_pairs = x[x.peacquirer_pair.eq(1)]
    return dict(deal=info,fixed=fixed,timeline=timeline,
                drop_deal=runs(x[~x.matchid.isin(main)]),
                all_early=estimate(original_pairs,window="early",pe_only=True),
                omitted_early=estimate(original_pairs[~original_pairs.matchid.isin(chosen)],
                                       window="early",pe_only=True),
                deal_early=estimate(x[x.matchid.isin(main)],window="early",pe_only=True))
