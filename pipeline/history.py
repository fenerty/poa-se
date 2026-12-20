"""Temporal identity evidence. Do not infer an owner between event dates."""
from collections import defaultdict, Counter
from datetime import date, timedelta

if __package__:
    from . import linkage
else:
    import linkage


def event_index(events):
    by_ccn=defaultdict(list)
    seen=set()
    for e in events:
        if e["source_record"] in seen:
            raise ValueError("Duplicate ownership source locator")
        seen.add(e["source_record"])
        # A CCN appearing on both sides still has only one event on this input row.
        for ccn in {e["seller_ccn"],e["buyer_ccn"]}-{""}:
            by_ccn[ccn].append(e)
    for items in by_ccn.values():
        items.sort(key=lambda e:(e["effective_date"],int(e["source_record"])))
    return by_ccn


def hits(events,start,end):
    return [int(e["source_record"]) for e in events if start<=e["effective_date"]<=end]


def continuity(last,r,events):
    if not last:
        return "First observation"
    if last["end"]>=r["begin"]:
        return "Overlapping periods"
    if hits(events,last["begin"],r["end"]):
        return "Transaction boundary"
    if (date.fromisoformat(last["end"])+timedelta(days=1)).isoformat()!=r["begin"]:
        return "Reporting gap"
    if r["year"]!=last["year"]+1 or not last["annual"] or not r["annual"]:
        return "Irregular report"
    if last["kind"]!=r["kind"]:
        return "Provider type changed"
    n,a,c,_=linkage.identity(r)
    pn,pa,pc,_=linkage.identity(last)
    if not r["state"] or r["state"]!=last["state"] or not c or c!=pc or not a or a!=pa:
        return "Location needs review"
    if not n or not pn:
        return "Name missing"
    return "Same site and name" if n==pn else "Same site, name differs"


def build(reports,events):
    grouped=defaultdict(list)
    for r in reports:
        grouped[r["ccn"]].append(r)
    types=Counter()
    for ccn,rs in grouped.items():
        local=events.get(ccn,[])
        prev=None
        episode=0
        rs.sort(key=lambda r:(r["begin"],r["end"],r["year"],r["record"]))
        for r in rs:
            r["events"]=hits(local,r["begin"],r["end"])
            r["link"]=continuity(prev,r,local)
            # Block any pair touched by a competing overlapping period, including a nested short report.
            if r["link"].startswith("Same site") and any(
                s is not prev and s is not r and s["end"]>=prev["begin"] and s["begin"]<=r["end"] for s in rs
            ):
                r["link"]="Overlapping periods"
            types[r["link"]]+=1
            r["previous"]=prev["report"] if prev else None
            if not r["link"].startswith("Same site"):
                episode+=1
            r["segment"]=ccn+"-"+str(episode)
            r["prior_ok"]=bool(prev and prev["included"] and r["included"] and r["link"]=="Same site and name")
            prev=r
    return grouped,dict(types)


def observations(db,editions,root):
    addresses={}
    for e in editions:
        for i,r in enumerate(linkage.csv_rows(root/e["path"],e["encoding"]),1):
            addresses[e["year"],i]=(r["Provider CCN"],r["rpt_rec_num"],r["Street Address"])
    rows=[]
    data=db.execute("""SELECT file_year,csv_record,report_id,ccn,hospital,city,state,zip,kind,starts,ends,
        days,disposition FROM finance ORDER BY ccn,starts,ends,file_year,csv_record""")
    for yr,i,rep,ccn,n,c,st,z,k,start,end,days,d in data.fetchall():
        a,b,address=addresses.pop((yr,i))
        if (a,b)!=(ccn,rep):
            raise ValueError("Financial report locator mismatch")
        rows.append(dict(year=yr,record=i,report=rep,ccn=ccn,name=n or "",city=c or "",state=st or "",
                         zip=z or "",kind=k or "",address=address,begin=str(start),end=str(end),
                         annual=days in (365,366),included=d=="Included"))
    if addresses:
        raise ValueError("Unexpected number of CMS reports")
    return rows


def boundary(event,grouped):
    """Closest observations on each side, never stitching two CCNs into a panel."""
    effective=event["effective_date"]
    def containing(ccn,when):
        matches=[r for r in grouped.get(ccn,[]) if r["begin"]<=when<=r["end"]]
        return [dict(report=r["report"],year=r["year"],record=r["record"]) for r in matches]
    before=(date.fromisoformat(effective)-timedelta(days=1)).isoformat()
    return dict(event,before=containing(event["seller_ccn"],before),
                after=containing(event["buyer_ccn"],effective))
