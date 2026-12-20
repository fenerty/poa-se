"""One validated return and one cost report per analysis row."""
from collections import Counter
if __package__:
    from . import history
else:
    import history

REGIONS={state:region for region,codes in {
    "Northeast":"CT ME MA NH RI VT NJ NY PA",
    "Midwest":"IN IL MI OH WI IA KS MN MO NE ND SD",
    "South":"DE DC FL GA MD NC SC VA WV AL KY MS TN AR LA OK TX",
    "West":"AZ CO ID NM MT UT NV WY AK CA HI OR WA"
}.items() for state in codes.split()}
CLINICAL={"readmission":"READM_30_HF","mortality":"MORT_30_HF"}


def clusters(mission,leaders):
    """Connect comparable filings through either system affiliation or a repeated name."""
    parent={f["oid"]:f["oid"] for f in mission["filings"] if f["comparison"]=="Comparable"}
    def find(oid):
        while oid!=parent[oid]:
            parent[oid]=parent[parent[oid]]
            oid=parent[oid]
        return oid
    seen={}
    def add(oid,key):
        other=seen.setdefault(key,oid)
        a,b=find(oid),find(other)
        parent[max(a,b)]=min(a,b)
    for row in mission["sites"]:
        if row["oid"] in parent and row["ccn"]:
            for sid,*_ in mission["systems"].get(row["ccn"],[]):
                add(row["oid"],("system",sid))
    for oid,role in leaders.items():
        add(oid,("name",role["name_cluster"]))
    return {oid:find(oid) for oid in parent}


def clinical(r,obs,events):
    if obs is None:
        return "No CMS record",None
    if obs["ccn"]!=r["ccn"] or obs["state"]!=r["state"]:
        return "Different provider or state",None
    if obs["begin"]>r["end"] or obs["end"]<r["begin"]:
        return "No period overlap",None
    if history.hits(events,obs["begin"],obs["end"]):
        return "Transaction in outcome window",None
    if obs["status"]!="reported" or obs["score"]=="":
        return "Unavailable",None
    if obs["footnote"]:
        return "CMS footnote",None
    score=float(obs["score"])
    if not 0<=score<=100:
        raise ValueError("Out-of-range rate")
    return "Included",score


def build(db,mission,leaders,observations,events,measures):
    finance=db.execute("""SELECT p.oid, p.ccn, p.report_id, f.beds, f.rural_urban, f.revenue,
        f.service_income, f.state, f.kind, f.starts, f.ends
        FROM paired_hospitals p JOIN finance f USING (ccn,report_id)
        WHERE file_year=2024 AND disposition='Included' ORDER BY p.oid""").fetchall()
    filings={f["oid"]:f for f in mission["filings"]}
    linked={s["oid"]:s for s in mission["sites"] if s["ccn"] and s["oid"] in filings
            and filings[s["oid"]]["listings"]==1}
    labels=clusters(mission,leaders)
    prior={ccn:(rep,100*service/revenue) for ccn,rep,service,revenue in db.execute(
        "SELECT ccn,report_id,service_income,revenue FROM finance WHERE file_year=2023 AND disposition='Included'"
    ).fetchall()}
    records={(r["ccn"],r["report"]):r for r in observations if r["year"]==2024}
    points={(s["ccn"],s["measure"]):s for s in measures}
    if len(points)!=len(measures):
        raise ValueError("Duplicate clinical observations")
    rows=[]
    for oid,ccn,report,beds,urban,revenue,service,state,kind,begin,end in finance:
        f,s,h=filings[oid],linked[oid],records[ccn,report]
        src=mission["providers"][str(s["options"][0])]
        if (f["comparison"]!="Comparable" or s["ccn"]!=ccn or
            (src["report"],src["service"],src["revenue"])!=(report,service,revenue)
            or (f["starts"],f["ends"])!=(str(begin),str(end))):
            raise ValueError("Mismatched financial evidence")
        role=mission["pay"]["by_filing"][oid]["role"]
        lr=leaders.get(oid)
        if bool(role)!=bool(lr):
            raise ValueError("Role coverage mismatch")
        pay=role["total"] if role and role["total"]>0 else None
        exposure=None
        if pay and (lr["components"] or not lr["repeat"]):
            exposure=int(lr["components"])
        why=("Transaction in reporting period" if h["events"] else "Missing controls"
             if not beds or beds<1 or urban not in ("R","U") or state not in REGIONS else "Included")
        row=dict(oid=oid,ccn=ccn,report=report,cluster=labels[oid],state=state,hospital=s["name"],
                 begin=str(begin),end=str(end),kind=kind,cah=int(kind=="CAH"),rural=int(urban=="R"),
                 beds=beds,region=REGIONS.get(state),eligible=why=="Included",reason=why,
                 confirmed=s["qies"] in ("both","name","street"), prior_ok=h["prior_ok"],
                 events=h["events"],pay=pay,shared=exposure,related=int(role["related"]>0) if pay else None,
                 same_split=lr["same_split"] if lr else None,
                 margin=100*service/revenue,benefit=100*f["expense_fraction"],assistance=100*f["assistance"]/f["net"])
        if h["prior_ok"] and prior[ccn][0]!=h["previous"]:
            raise ValueError("Wrong preceding report")
        row["prior_margin"]=prior[ccn][1] if h["prior_ok"] else None
        row["prior_report"]=h["previous"] if h["prior_ok"] else None
        row["system_id"]=lr["system_id"] if lr else None
        for key,measure in CLINICAL.items():
            obs=points.get((ccn,measure))
            status,value=clinical(row,obs,events.get(ccn,[]))
            row[key]=value
            row[key+"_status"]=status
            row[key+"_record"]=int(obs["source_record"]) if obs else None
            row[key+"_denominator"]=int(obs["denominator"]) if value is not None else None
        rows.append(row)
    if not len(rows)==len({r["oid"] for r in rows})==len({r["ccn"] for r in rows})==mission["stats"]["paired"]:
        raise ValueError("Join changed one-to-one population")
    accepted=[r for r in rows if r["eligible"]]
    stats=dict(pairs=len(rows),reasons=dict(Counter(r["reason"] for r in rows)),n=len(accepted),
               pay=sum(bool(r["pay"]) for r in accepted),shared=sum(r["shared"]==1 for r in accepted),
               other=sum(r["shared"]==0 for r in accepted),
               clinical={k:dict(Counter(r[k+"_status"] for r in accepted)) for k in CLINICAL})
    return rows,stats
