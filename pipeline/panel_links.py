"""Annual, one-return to one-provider links with evidence for any borrowed alias."""
from collections import Counter,defaultdict
from datetime import date
if __package__:
    from .enrich import signature
else:
    from enrich import signature


def adjacent(x,y):
    return bool(x and y and x["ein"]==y["ein"] and y["year"]==x["year"]+1 and
                (date.fromisoformat(y["begin"])-date.fromisoformat(x["end"])).days==1)


def connect(filings,sites,roles,reports,mission):
    """Do not infer a CCN from EIN or street alone. Preserve misses for review."""
    by_site=defaultdict(list)
    for s in sites:
        by_site[s["oid"]].append(s)
    by_role={r["oid"]:r for r in roles}
    if len(by_role)!=len(roles) or set(by_role)!={f["oid"] for f in filings}:
        raise ValueError("Filing and role identifiers do not reconcile")
    prior={s["oid"]:s for s in mission["sites"] if s["ccn"] and s["oid"] in by_role and
           len(by_site[s["oid"]])==1}
    on_date=defaultdict(list)
    by_ccn=defaultdict(list)
    for p in reports:
        if not p["included"]:
            continue
        p["key"]=signature(p)
        on_date[p["begin"],p["end"],p["key"][:3]].append(p)
        by_ccn[p["begin"],p["end"],p["ccn"]].append(p)
    anchors=defaultdict(list)
    annual=[]
    for f in filings:
        oid=f["oid"]
        r=by_role[oid]
        if any(f[k]!=r[k] for k in ("year","ein","begin","end","pay_eligible")):
            raise ValueError("Conflicting fiscal evidence "+oid)
        row=dict(oid=oid,ein=f["ein"],year=int(f["year"]),filer=f["filer"],begin=f["begin"],end=f["end"],
                 record=int(f["record"]),scope=int(f["listing_count"]),url=f["url"],
                 exposure=int(r["shared"]) if r["shared"] in ("0","1") else None,
                 person=r["person"],group=r.get("group_id",""),pay=int(r["pay"]) if r["pay"] else None,
                 title=r["j_title_schema"]=="1",status=r["status"],valid=f["pay_eligible"]=="1",
                 part_only=int(r["vii_only_pay"]) if r["vii_only_pay"] else None,
                 org=int(r["org"]) if r["org"] else None,related=int(r["related"]) if r["related"] else None,
                 other=int(r["other"]) if r["other"] else None,
                 peer_n=int(r["other_eins"] or 0),vii=r["part_vii_id"],schedule_j=r["schedule_j_id"],
                 benefit=100*float(f["expense_fraction"]) if f["eligible"]=="1" and f["expense_fraction"] else None,
                 relaxed=100*float(f["expense_fraction"]) if f["total_eligible"]=="1" and f["expense_fraction"] else None,
                 file_reason=f["reason"],ccn=None,report=None,reason="",anchor=None,
                 site_record=None,margin=None,segment=None,state=None,kind=None,beds=None,rural=None,
                 service=None,revenue=None,file_year=None,hospital=None,site=None)
        annual.append(row)
        if len(by_site[oid])!=row["scope"]:
            raise ValueError("Filing has different number of listings")
        if not row["valid"]:
            row["reason"]="Outside annual filing cohort"
            continue
        if row["scope"]!=1 or row["year"]<2010:
            row["reason"]="No single hospital listing"
            continue
        s=by_site[oid][0]
        if any(f[k]!=s[k] for k in ("ein","begin","end")):
            raise ValueError("Wrong facility parent")
        row["site_record"]=int(s["record"])
        row["site"]=s["name"]
        key=signature(s)
        if not all(key):
            row["reason"]="Incomplete physical identity"
            continue
        same=on_date[f["begin"],f["end"],key[:3]]
        exact=[p for p in same if p["key"]==key]
        accepted=None
        if row["year"]==2024:
            # Reuse the pinned assignment. Do not override its review or manual hold.
            current=prior.get(oid)
            if current:
                if int(current["record"])!=row["site_record"] or signature(current)!=key:
                    raise ValueError("Part V differs from baseline")
                candidates=by_ccn[f["begin"],f["end"],current["ccn"]]
                if len(candidates)==1 and not any(p["ccn"]!=current["ccn"] for p in exact):
                    accepted=candidates[0]
            if not accepted:
                row["reason"]="No accepted annual 2024 report"
                continue
            row["reason"]="Published local linkage"
        elif len(exact)==1:
            accepted=exact[0]
            row["reason"]="Exact dated identity"
        elif len(exact)>1:
            row["reason"]="Competing exact reports"
            continue
        if accepted:
            row["_report"]=accepted
            if not accepted["events"] and accepted["key"][:3]==key[:3]:
                anchors[row["ein"],key,accepted["segment"],accepted["key"]].append(row)
        else:
            row["_key"]=key
            row["_same"]=same
    for row in annual:
        if "_key" not in row:
            continue
        key=row.pop("_key")
        options=row.pop("_same")
        possible=[(p,anchors.get((row["ein"],key,p["segment"],p["key"]))) for p in options]
        valid=[(p,a) for p,a in possible if a]
        if len(valid)==1:
            p,a=valid[0]
            row["_report"]=p
            row["anchor"]=min(a,key=lambda x:(abs(row["year"]-x["year"]),x["oid"]))["oid"]
            row["reason"]="Same site and verified alias"
        else:
            row["reason"]="Conflicting aliases" if valid else "No same-period identity"
    uses=Counter((r["_report"]["year"],r["_report"]["report"]) for r in annual if "_report" in r)
    for r in annual:
        p=r.pop("_report",None)
        if not p:
            continue
        if uses[p["year"],p["report"]]!=1:
            r["reason"]="Report on multiple single-hospital returns"
            continue
        if p["events"]:
            r["reason"]="Ownership event in report"
            continue
        r.update(ccn=p["ccn"],report=p["report"],file_year=p["year"],state=p["state"],kind=p["kind"],
                 beds=p["beds"],rural=p["rural"],margin=100*p["service"]/p["revenue"],hospital=p["name"],
                 segment=p["segment"],service=p["service"],revenue=p["revenue"])
    return sorted(annual,key=lambda r:(r["year"],r["ein"],r["oid"]))


def annual_index(annual):
    # Exclude ambiguous issuer-years even if two periods would otherwise each qualify.
    candidates=[r for r in annual if r["valid"]]
    multiplicity=Counter((r["ein"],r["year"]) for r in candidates)
    return {(r["ein"],r["year"]):r for r in candidates if multiplicity[r["ein"],r["year"]]==1}


def events(annual):
    ix=annual_index(annual)
    group=defaultdict(set)
    previous=defaultdict(list)
    singles=[]
    switches=[]
    for (ein,y),r in ix.items():
        if r["exposure"]==1:
            group[y,r["group"]].add(ein)
            previous[ein].append(y)
    for (ein,y),r in sorted(ix.items(),key=lambda k:k[0][::-1]):
        b=ix.get((ein,y-1))
        if y<2013 or not adjacent(b,r) or b["exposure"]!=0 or r["exposure"] is None:
            continue
        if any(t<y for t in previous[ein]):
            continue
        later=ix.get((ein,y+1))
        peers=group[y,r["group"]]-{ein} if r["exposure"]==1 else set()
        if r["exposure"] and not peers:
            raise ValueError("Shared role lacks a distinct eligible peer")
        observed=[p for p in peers if ix.get((p,y-1),{}).get("exposure") is not None]
        event=dict(ein=ein,t=y,oid=r["oid"],prior_oid=b["oid"],ccn=r["ccn"],
                   segment=r["segment"],kind=r["kind"],rural=r["rural"],beds=b["beds"],
                   linked=bool(r["ccn"] and r["segment"]==b["segment"]),switched=bool(r["exposure"]),
                   new_name=b["person"]!=r["person"],observed_peer=bool(observed),
                   persists=bool(adjacent(r,later) and later["exposure"]==1),
                   after_known=bool(adjacent(r,later) and later["exposure"] is not None))
        (switches if event["switched"] else singles).append(event)
    return ix,switches,singles
