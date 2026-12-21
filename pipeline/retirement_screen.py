"""Compare Medicare retirement lines across reports, releases and wage-setting groups."""
import csv
from datetime import datetime
from io import BytesIO, StringIO
from zipfile import ZipFile

import duckdb

from pipeline import medicare, wage_floor
from pipeline.dempsey import _member
from pipeline.investigations import ROOT, need


def rows(db,query):
    result=db.execute(query)
    keys=[c[0] for c in result.description]
    return [dict(zip(keys,r)) for r in result.fetchall()]


def scalar(db,sql):
    return db.execute(sql).fetchone()[0]


def reports(db,lock):
    """Run the legacy eligibility rules on the verified, edition-keyed Medicare tables."""
    _, manifest = medicare.attach(db, medicare.selected_id())
    projections=lock["projections"]
    db.execute("""CREATE TEMP VIEW reports AS SELECT vintage,year,report,ccn,
        name,state,first_day,last_day,status,processed,rpt_row FROM filings""")
    db.execute("""CREATE TEMP VIEW cells AS SELECT e.vintage,c.report,c.part,c.line,c.amount,c.nmrc
        FROM worksheet_cells c JOIN editions e USING(edition)""")
    n,unique_keys=db.execute("SELECT count(*),count(distinct(vintage,report)) FROM reports").fetchone()
    need(n==unique_keys==manifest['counts']['reports'],"Report keys")
    need(scalar(db,"SELECT count(*)=count(distinct(vintage,report,part,line)) FROM cells"),"Duplicate S-3 cell")
    matched=scalar(db,"SELECT count(*) FROM cells JOIN reports USING(vintage,report)")
    need(matched==sum(m["rows"] for m in projections.values())==scalar(db,"SELECT count(*) FROM cells"),
         "Unlinked cells")
    db.execute((ROOT/"warehouse/retirement.sql").read_text("utf8"))
    need(scalar(db,"SELECT count(*) FROM joined")==n and
         scalar(db,"SELECT sum(benefits) FROM joined")==scalar(db,"SELECT sum(amount) FROM cells WHERE part=3 AND line=500"),
         "S-3 join changed totals")
    need(scalar(db,"SELECT count(*) FROM latest")==scalar(db,"SELECT count(distinct(ccn,year)) FROM latest"),
         "Multiple eligible annual reports")
    return matched


def membership(paths,states):
    """Attach dates and Part III totals to each distinct numeric provider in a winning group."""
    t=next(t for ed,t,_ in wage_floor._tables(paths["t27"]) if ed=="CN")
    wg,inbound,s3=wage_floor._puf(paths["w27"],"CN")
    with ZipFile(paths["w27"]) as outer:
        inner=outer.read(_member(outer,"Correction Notice Wage Index PUFs.zip"))
    with ZipFile(BytesIO(inner)) as z:
        header=z.open(_member(z,"S-3 Data PUF.txt")).readline().decode("cp1252").strip().split("\t")
    need(header[2:4]==["FYB","FYE"] and header[141:143]==["IIIWG5","IIIWG6"],"PUF benefit columns")
    members=[]
    campuses=[]
    for state in states:
        code=state["code"]
        if state["state"]=="PR":
            continue
        rural={k for k in wg if code in (t[k]["L"],t[k]["P"])}
        groups=(rural,{k for k in rural if not(t[k]["N"] or t[k]["O"])},rural|inbound.get(code,set()))
        winner=groups[state["winners"][0]]
        need(len(winner)==state["n"] and all(groups[i]==winner for i in state["winners"]),"Membership tie")
        for c in sorted(winner):
            if not c.isdigit():
                campuses.append(c)
                continue
            row,a=s3[c]
            dates=[datetime.strptime(d,"%Y%m%d").date().isoformat() for d in a[2:4]]
            members.append((state["state"],c,state["n"],state["frontier"],*dates,row,int(a[141]),int(a[142])))
    need(len(members)==len({m[1] for m in members})==847,"Cross-state providers")
    return members,campuses


def pools(db,paths,states):
    members,campuses=membership(paths,states)
    db.execute("""CREATE TEMP TABLE pools (pool VARCHAR,ccn VARCHAR,contributors INT,frontier BOOLEAN,
        first_day DATE,last_day DATE,s3_row INT,puf5 BIGINT,puf6 BIGINT)""")
    db.executemany("INSERT INTO pools VALUES (?,?,?,?,?,?,?,?,?)",members)
    db.execute("""CREATE TEMP TABLE cohort AS SELECT p.*,r.report,r.benefits,r.wages,
        r.benefits=puf5 AND r.wages=puf6 AS aligned
        FROM pools p LEFT JOIN latest r USING(ccn,first_day,last_day)""")
    need(db.execute("SELECT count(*),sum(puf5) FROM cohort").fetchone()==
         (len(members),sum(m[-2] for m in members)),"Wage group join")
    return campuses


def preliminary(db,path):
    with ZipFile(path) as z:
        raw=z.read(_member(z,"S-3 Data PUF.txt")).decode("cp1252")
    lines=csv.DictReader(StringIO(raw.replace("\r","")),delimiter="\t")
    result=[]
    for i,r in enumerate(lines,2):
        c=r["PROV"]
        if c not in {"070036","200009"}:
            continue
        dates=[datetime.strptime(r[k],"%Y%m%d").date() for k in ["FYB","FYE"]]
        rec,=db.execute("""SELECT report,benefits,wages FROM latest
            WHERE ccn=? AND first_day=? AND last_day=?""",[c,*dates]).fetchall()
        need(tuple(map(int,(r["IIIWG5"],r["IIIWG6"])))==rec[1:],"FY28 preliminary totals")
        result.append(dict(ccn=c,row=i,filing=r["FC_DATE"],report=rec[0],benefits=rec[1],wages=rec[2]))
    need([r["row"] for r in result]==[533,1246],"FY28 prelim dates")
    return result


def distribution(db,table,fields):
    result={}
    for label,join in [("national",""),("member"," JOIN cohort c USING(report)"),
                       ("aligned"," JOIN cohort c USING(report) WHERE c.aligned")]:
        result[label]=rows(db,"SELECT count(*) AS n, count(distinct a.ccn) AS providers, "+
                           fields+" FROM "+table+" a"+join)[0]
    return result


def panels(db):
    db.execute("""CREATE TEMP TABLE changes AS
        SELECT p.*, coalesce(p.dc,0)-coalesce(x.dc,0) AS delta1,
               p.pension_delta<=-1000000 AND delta1>=1000000 AS switch
        FROM pairs p JOIN latest x ON p.prev=x.report""")
    movements=distribution(db,"changes","""sum(opposing AND least(abs(pension_delta),abs(other_delta))>=1000000) AS large,
        sum(switch) AS switches,sum(switch AND pension>0) AS staying,
        count(distinct a.ccn) FILTER(switch) AS switch_providers""")
    # Mark the group for the BASE year of a change as well as the new year.
    switches=rows(db,"""SELECT a.ccn,a.name,a.prev,a.report,a.pension_delta,a.delta1,
        a.pension,x.pool AS base_pool,x.aligned AS base_aligned
        FROM changes a LEFT JOIN cohort x ON a.prev=x.report WHERE switch ORDER BY delta1 DESC,a.report""")
    revisions=distribution(db,"revisions","""sum(pension_delta<>0) AS changed,
        sum(opposing) AS opposing,sum(exact_swap) AS exact_swap,
        sum(exact_swap AND subtotal_delta=0) AS fixed_subtotal,
        sum(exact_swap AND benefit_delta=0) AS fixed_benefits,
        sum(opposing AND least(abs(pension_delta),abs(other_delta))>=1000000) AS large""")
    shifted=rows(db,"""SELECT a.ccn,a.name,a.prev,a.report,pension_delta,other_delta,
        subtotal_delta,benefit_delta,exact_swap,pool,contributors,aligned,
        least(abs(pension_delta),abs(other_delta))>=1000000 AS large
        FROM revisions a LEFT JOIN cohort USING(report)
        WHERE opposing ORDER BY abs(pension_delta) DESC,a.report""")
    windows=distribution(db,"windows","""sum(strict) AS positive, count(distinct a.ccn) FILTER(strict) AS positive_ccns,
        sum(excess>2) AS broad,sum(excess>=1000000) AS broad_large,sum(strict AND excess>2) AS peaks,
        count(distinct a.ccn) FILTER(strict AND excess>2) AS peak_ccns,
        count(distinct state) FILTER(strict AND excess>2) AS peak_states,
        sum(strict AND excess>=1000000) AS large""")
    peaks=rows(db,"""SELECT a.ccn,name,prev,a.report,following,p0,pension,p2,excess,strict,
        pool,contributors,aligned FROM windows a LEFT JOIN cohort USING(report)
        WHERE strict AND excess>2 OR contributors=1 OR pool IS NOT NULL AND excess>=1000000
        ORDER BY excess DESC,a.report""")
    breakdown=rows(db,"""SELECT year,count(*) AS n,sum(strict) AS positive,sum(strict AND excess>2) AS peaks
        FROM windows GROUP BY year ORDER BY year""")
    need(len(switches)==movements["national"]["switches"] and
         len(shifted)==revisions["national"]["opposing"] and
         sum(p["strict"] and p["excess"]>2 for p in peaks)==windows["national"]["peaks"],"Cohort join")
    return dict(movements=movements,switches=switches,revisions=revisions,shifted=shifted,
                windows=windows,peaks=peaks,breakdown=breakdown)


def verify(lock,paths,states):
    with duckdb.connect() as db:
        n=reports(db,lock)
        campuses=pools(db,paths,states)
        coverage=rows(db,"""SELECT count(*) AS n,count(report) AS matching,sum(aligned) AS aligned,
            count(distinct pool) AS states,sum(frontier) AS frontier FROM cohort""")[0]
        scope=rows(db,"""SELECT count(*) AS n,count(distinct ccn) AS providers,count(distinct state) AS states,
            sum(pension>0) AS positive FROM latest""")[0]
        flags=panels(db)
        prelim=preliminary(db,paths["w28"])
        cohort=rows(db,"""SELECT * REPLACE (CAST(first_day AS VARCHAR) AS first_day,
            CAST(last_day AS VARCHAR) AS last_day) FROM cohort ORDER BY pool,ccn""")
        # Carry the source row of every displayed figure. Report numbers may repeat across vintages.
        details=rows(db,"""SELECT vintage,year,report,ccn,rpt_row,CAST(first_day AS VARCHAR) AS start,
            CAST(last_day AS VARCHAR) AS finish,status,CAST(processed AS VARCHAR) AS processed,
            dc,annuity,nonqualified,pension,subtotal,benefits,wages,row1,row2,row3,row4,row24,row5
            FROM qualified WHERE
            vintage='early' AND report IN (SELECT prev FROM revisions WHERE opposing OR ccn='070036')
            OR vintage='current' AND (ccn IN ('070036','200009','300003','220177')
               OR report IN (SELECT report FROM revisions WHERE opposing)
               OR report IN (SELECT unnest([prev,report]) FROM changes WHERE switch)
               OR report IN (SELECT unnest([prev,report,following]) FROM windows WHERE excess>2))
            ORDER BY vintage,report""")
        ledger={("e" if r["vintage"]=="early" else "")+r["report"]:r for r in details}
        need(len(ledger)==len(details),"Filing identities")
        for f in flags["shifted"]:
            x,y=ledger["e"+f["prev"]],ledger[f["report"]]
            need(x["ccn"]==y["ccn"]==f["ccn"] and x["start"]==y["start"] and x["finish"]==y["finish"]
                 and y["benefits"]-x["benefits"]==f["benefit_delta"],"Same-period revision")
        need(scope["states"]==51 and coverage["states"]==48 and len(campuses)==7,"Coverage")
        return dict(cells=n,scope=scope,coverage=coverage,campuses=campuses,cohort=cohort,
                    ledger=ledger,prelim=prelim,**flags)
