"""Matched changes around first observed shared reporting. Calendar windows exclude T."""
from collections import Counter,defaultdict
import math
from statistics import fmean,median
from scipy.stats import t as student
if __package__:
    from .panel_links import adjacent
    from .regression import holm
    from .history import hits
else:
    from panel_links import adjacent
    from regression import holm
    from history import hits

ENDPOINTS=("margin","benefit","readmission","mortality")
MEASURES={"READM_30_HF":"readmission","MORT_30_HF":"mortality"}


def window(event,ix):
    """Last fiscal period entirely before and first one entirely after the compensation year."""
    ein,y=event["ein"],event["t"]
    pre=ix[ein,y-1]
    if pre["end"]>=f"{y}-01-01":
        pre=ix.get((ein,y-2))
    post=ix.get((ein,y+1))
    if not pre or not post:
        return [],"Missing full fiscal window"
    if not (pre["end"][:4]==str(y-1) and post["begin"][:4]==str(y+1)):
        return [],"Fiscal alignment"
    path=[ix.get((ein,i)) for i in range(pre["year"],y+2)]
    if not all(adjacent(x,z) for x,z in zip(path,path[1:])):
        return [],"Nonconsecutive periods"
    return path,None


def rates_index(measures):
    series=defaultdict(list)
    seen=set()
    for r in measures:
        key=(r["ccn"],r["measure"],r["begin"],r["end"])
        if key in seen:
            raise ValueError("Repeated outcome period "+str(key))
        seen.add(key)
        if r["status"]=="reported" and not r["footnote"] and r["score"]:
            if not 0<=float(r["score"])<=100:
                raise ValueError("Invalid rate")
            series[r["ccn"],MEASURES[r["measure"]]].append(r)
    return series


def clinical_window(event,metric,series,events,segments):
    y,c=event["t"],event["ccn"]
    dates=series[c,metric]
    older=[r for r in dates if str(y-2)<=r["end"][:4]<str(y)]
    newer=[r for r in dates if str(y)<r["begin"][:4]<=str(y+2)]
    if not older or not newer:
        return None,"No two unflagged windows"
    pairs=[(a,b) for a in older for b in newer if a["population"]==b["population"] and
           a["state"]==b["state"]==event["state"] and "readm_before_planned_exclusion" not in a["flags"]]
    if not pairs:
        return None,"Population, measure or state break"
    pre,post=max(pairs,key=lambda p:(p[0]["end"],-int(p[1]["begin"].replace("-",""))))
    if hits(events.get(c,[]),pre["begin"],post["end"]):
        return None,"Ownership event in clinical window"
    if any(r["segment"]!=event["segment"] and r["end"]>=pre["begin"] and r["begin"]<=post["end"]
           for r in segments.get(c,[])):
        return None,"Provider continuity uncertain"
    return dict(before=float(pre["score"]),after=float(post["score"]),
                pre_start=pre["begin"],pre_end=pre["end"],post_start=post["begin"],post_end=post["end"],
                pre_source=pre["source"],post_source=post["source"],
                pre_row=int(pre["source_record"]),post_row=int(post["source_record"]),
                pre_member=pre["member"],post_member=post["member"],
                flags="|".join(sorted({k for r in (pre,post) for k in r["flags"].split("|") if k})),
                pandemic=any(r["pandemic"]=="1" for r in (pre,post))),None


def financial(path,metric):
    a,b=path[0],path[-1]
    if a[metric] is None or b[metric] is None:
        return None
    return dict(before=a[metric],after=b[metric],pre_start=a["begin"],pre_end=a["end"],
                post_start=b["begin"],post_end=b["end"],pre_source=a["oid"],post_source=b["oid"],
                pre_row=a["record"],post_row=b["record"],pre_report=a["report"],post_report=b["report"])


def assess(e,ix,series,events,segments):
    r=ix[e["ein"],e["t"]]
    e.update(state=r["state"],hospital=r["hospital"] or r["site"] or r["filer"],values={},excluded={})
    path,why=window(e,ix)
    if path:
        a=financial(path,"benefit")
        if a:
            e["values"]["issuer"]=a.copy()
        else:
            e["excluded"]["issuer"]="Incomplete comparable Schedule H"
    else:
        e["excluded"]["issuer"]=why
    for metric in ENDPOINTS:
        if not e["linked"]:
            e["excluded"][metric]="No continuous single-provider link"
            continue
        if metric in ("margin","benefit"):
            if not path:
                e["excluded"][metric]=why
                continue
            if any(z["segment"]!=e["segment"] for z in path):
                e["excluded"][metric]="No continuous link across full window"
                continue
            pair=financial(path,metric)
            if not pair:
                e["excluded"][metric]="Incomplete comparable Schedule H"
                continue
        else:
            pair,note=clinical_window(e,metric,series,events,segments)
            if note:
                e["excluded"][metric]=note
                continue
        e["values"][metric]=pair
    for pair in e["values"].values():
        pair["change"]=pair["after"]-pair["before"]
    return e


def coordinates(e,m):
    v=e["values"][m]
    return (e["t"],e["kind"],e["rural"],v["pre_start"],v["pre_end"],v["post_start"],v["post_end"])


def match(switches,singles,ix,systems,m):
    pool=defaultdict(list)
    for c in singles:
        if m not in c["values"] or not c["beds"] or c["beds"]<=0 or c["rural"] not in ("U","R"):
            continue
        v=c["values"][m]
        if any(ix.get((c["ein"],y),{}).get("exposure")==1
               for y in range(c["t"]+1,int(v["post_end"][:4])+1)):
            continue
        pool[coordinates(c,m)].append(c)
    selected=[]
    for e in switches:
        if m not in e["values"] or not e["beds"] or e["beds"]<=0:
            continue
        candidates=[]
        for c in pool[coordinates(e,m)]:
            if c["ccn"]==e["ccn"] or c["ein"]==e["ein"]:
                continue
            if systems.get(c["ccn"]) and systems.get(c["ccn"])==systems.get(e["ccn"]):
                continue
            gap=abs(math.log2(c["beds"]/e["beds"]))
            if gap<=1:
                candidates.append((gap,c["ccn"],c["oid"],c))
        comparisons=[z[3] for z in sorted(candidates)[:3]]
        if not comparisons:
            continue
        peer=fmean(c["values"][m]["change"] for c in comparisons)
        v=e["values"][m]
        v.update(peers=[c["oid"] for c in comparisons],peer_change=peer,contrast=v["change"]-peer)
        selected.append((e,comparisons))
    return selected


def estimate(pairs,m,ix,systems):
    """Use one contrast per switch. Connect cases sharing any employer, provider, executive or system."""
    parent=list(range(len(pairs)))
    def find(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    owners={}
    for i,(e,controls) in enumerate(pairs):
        for r in [e]+controls:
            tags=[("provider",r["ccn"]),("ein",r["ein"]),("system",systems.get(r["ccn"]))]
            tags.extend(("role",ix[r["ein"],year]["person"]) for year in (r["t"]-1,r["t"]))
            for key in tags:
                if key[1]:
                    a,b=find(i),find(owners.setdefault(key,i))
                    parent[max(a,b)]=min(a,b)
    values=[e["values"][m] for e,_ in pairs]
    n=len(values)
    stats=dict(n=n,groups=len(set(find(i) for i in range(n))),controls=len({p["ccn"] for _,cs in pairs for p in cs}),
               treated=None,comparison=None,difference=None,se=None,lo=None,hi=None,p=None,adj=None)
    if not values:
        return stats
    delta=fmean(v["contrast"] for v in values)
    stats.update(treated=fmean(v["change"] for v in values),comparison=fmean(v["peer_change"] for v in values),
                 difference=delta)
    residual=Counter()
    for i,v in enumerate(values):
        v["cluster"]=find(i)
        residual[find(i)]+=v["contrast"]-delta
    g=stats["groups"]
    if min(g,n)>=10:
        se=math.sqrt(sum(d*d for d in residual.values())*g/(g-1))/n
        if se>0:
            half=float(student.ppf(.975,g-1))*se
            stats.update(se=se,lo=delta-half,hi=delta+half,p=float(2*student.sf(abs(delta/se),g-1)))
    return stats


def means(switches,metric):
    values=[e["values"][metric] for e in switches if metric in e["values"]]
    return dict(n=len(values),median=median(v["change"] for v in values) if values else None,
                **{k:fmean(v[k] for v in values) if values else None for k in ("before","after","change")})


def run(ix,switches,singles,measures,events,segments,systems):
    series=rates_index(measures)
    all_events=switches+singles
    for e in all_events:
        assess(e,ix,series,events,segments)
    results={}
    used=set()
    for m in ENDPOINTS+("issuer",):
        detail=means(switches,m)
        subset=[e for e in switches if m in e["values"]]
        if len(subset)>1:
            high=max(subset,key=lambda e:abs(e["values"][m]["change"]))
            leave=[(sum(e["values"][m]["change"] for e in subset)-ex["values"][m]["change"])/(len(subset)-1)
                   for ex in subset]
            detail["influence"]=dict(oid=high["oid"],without=means([e for e in subset if e is not high],m),
                                      low=min(leave),high=max(leave))
        detail.update(persist=means([e for e in switches if e["persists"]],m),
                      changed=means([e for e in switches if e["new_name"] and e["observed_peer"]],m),
                      reasons=dict(Counter(e["excluded"][m] for e in switches if m in e["excluded"])))
        if m!="issuer":
            pairs=match(switches,singles,ix,systems,m)
            used.update(c["oid"] for e,cs in pairs for c in cs)
            detail["matched"]=estimate(pairs,m,ix,systems)
        results[m]=detail
    adjusted=holm([results[m]["matched"]["p"] for m in ENDPOINTS])
    for m,p in zip(ENDPOINTS,adjusted,strict=True):
        results[m]["matched"]["adj"]=p
    return results,[c for c in singles if c["oid"] in used]
