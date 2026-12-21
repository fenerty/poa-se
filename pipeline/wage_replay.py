"""Independent reconstruction of the documented perfRDD linear wage check.
This module reads data only. No publisher code is imported or executed.
"""
import csv
from collections import Counter
from io import BytesIO
import math
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import statsmodels.api as sm

from pipeline.investigations import NS, need
from pipeline.wage import table, index

MEMBERS = (
    "CMS-1632-CN Table 2.txt", "CMS 1655-CN2 FY 2017 Correction Notice Table 2.txt",
    "CMS 1677 FY 2018 CN Table 2.txt", "CMS_1694_CN_Table_2.txt", "CMS_1716_CN_Table_2.txt",
    "CMS-1735-CN Table 2.txt", "CMS 1752-F2 (Correcting Amendment) Table 2.txt",
    "CMS-1771-F Table 2.txt", "CMS-1785-CN Table 2.txt", "CMS-1808-IFC Tables 2.txt",
    "CMS-1833-F Tables 2.txt", "CMS-1849-CN Table 2.txt"
)
P25={20:84.57,21:84.69,22:84.37,23:84.27}


def vintage(path, year):
    name=MEMBERS[year-16]
    with ZipFile(path) as z:
        if year==25:
            with ZipFile(BytesIO(z.read("CMS-1808-IFC Tables 2, 3, 4A, 4B.zip"))) as sub:
                raw=table(sub,name)
        else:
            raw=table(z,name)
    header=[" ".join(col.split()) for col in raw[1]]
    begin=next(j for j,x in enumerate(header) if x.startswith("4Average Hourly"))
    need([x.split()[-1] for x in header[begin:begin+3]]==[str(y+2000) for y in range(year-2,year+1)],
         "Hourly wage years")
    rows={}
    for r in raw[2:]:
        if not r or not re.fullmatch("[0-9]{6}",r[0].strip()):
            continue
        c=r[0].strip()
        need(c not in rows,"Repeated numeric Table 2 identifier")
        rows[c]=r
    return header,rows,begin


def hourly_excel(path):
    """Read the annual wage triplet at H:J in the correction worksheet."""
    with ZipFile(path) as z:
        name,=[s for s in z.namelist() if s.endswith(".xlsx")]
        raw=z.read(name)
    with ZipFile(BytesIO(raw)) as b:
        sheets=ET.fromstring(b.read("xl/workbook.xml")).find(NS+"sheets")
        need(sheets[3].get("name")=="Table 2 CN","Correction sheet")
        labels=["".join(t.text or "" for t in item.iter(NS+"t"))
                for item in ET.fromstring(b.read("xl/sharedStrings.xml"))]
        out={}
        for row in ET.fromstring(b.read("xl/worksheets/sheet4.xml")).iter(NS+"row"):
            cells={}
            for cell in row.iter(NS+"c"):
                value=cell.findtext(NS+"v")
                if value:
                    cells[cell.get("r").rstrip("0123456789")]=labels[int(value)] if cell.get("t")=="s" else value
            c=cells.get("A","")
            if re.fullmatch("[0-9]{6}",c):
                need(c not in out,"Duplicate workbook provider")
                out[c]=[index(cells[k]) if cells.get(k,"").strip() else None for k in "HIJ"]
    return out


def read_inputs(paths):
    wages,exposure,counts={},{},[]
    for yr in range(16,28):
        header,rows,start=vintage(paths[f"t{yr}"],yr)
        counts.append(dict(year=yr+2000,table=len(rows),member=MEMBERS[yr-16]))
        triplets={c:[index(x) if x.strip() else None for x in r[start:start+3]] for c,r in rows.items()}
        if yr==27:
            break
        for c,values in triplets.items():
            for k,v in enumerate(values):
                if v is not None:
                    wages[c,yr-6+k]=v
        if yr>23:
            continue
        rural=next(i for i,h in enumerate(header) if "1886(d)(8)(E)" in h)
        payment=next(i for i,h in enumerate(header) if "Payment CBSA" in h or "Reclassified/" in h)
        flags=[payment,rural,header.index("MGCRB Reclass"),next(i for i,h in enumerate(header) if h.startswith("Lugar"))]
        by_id={}
        with paths[f"n{yr}"].open(encoding="latin1",newline="") as data:
            for r in csv.DictReader(data):
                if not r["provider"].strip():
                    continue
                c=r["provider"].strip().zfill(6)
                if re.fullmatch(r"\d{6}",c):
                    need(c not in by_id,"Duplicate impact CCN")
                    by_id[c]=r
        counts[-1].update(impact=len(by_id),joined=len(rows.keys() & by_id.keys()))
        for c,r in rows.items():
            if c[:2] in ("21","40") or c not in by_id:
                continue
            qcol=2 if yr<20 else start-3
            if yr>=20 and abs(float(r[qcol+2])-float(r[qcol+1]))>0.00015:
                continue
            exposure[c,yr]=(float(r[qcol])*100, bool(r[rural].strip()),
                            any(r[i].strip() for i in flags),r[1],by_id[c])
    corrected=hourly_excel(paths["t27"])
    need(triplets.keys()<=corrected.keys() and set(corrected)-set(triplets)=={"250078"},"Added provider")
    return wages,exposure,counts,triplets,corrected


def continuous(r,k):
    try:
        return float(r[k])
    except (ValueError,TypeError):
        return math.nan


def model(wages,exposure,update,held=None):
    # Replace only the latest nonmissing annual wage for a reporting period.
    w=wages.copy()
    for c,values in update.items():
        for k,value in enumerate(values):
            if value is not None:
                w[c,21+k]=value
    ids,design,annual,score,award=[],[],[],[],[]
    for (c,y),(q,rural,reclass,mix,r) in exposure.items():
        current=w.get((c,y))
        lag=w.get((c,y-4))
        prev=w.get((c,y-6))
        beds,adc,bills,res,share,dpp,ccr,typ,cmi=[continuous(r,k) for k in
            ("beds","adc","bills","resbed","mcr_pct","dshpct","opccr","ptype","tacmiv")]
        if not (current and lag and beds>0 and bills>0 and share<=1.5 and 0<=dpp<=1 and 0<=ccr<=3):
            continue
        if math.isnan(cmi):
            cmi=continuous({"cmi":mix},"cmi")
        geo=r["urgeo"].strip().upper()
        x=[1,math.log(lag/10000),math.log(lag/prev) if prev else 0,not prev,math.log(beds),
           min(adc/beds,1.5),res,cmi,share,100*dpp,math.log(bills),ccr,"URBAN" not in geo,
           geo=="LURBAN",reclass,rural,typ in (7,15,17,22),typ in (16,17),typ in (14,15),res>0]
        if not all(math.isfinite(z) for z in x):
            continue
        ids.append((c,y))
        annual.append(current)
        score.append(q)
        award.append(max(0,P25.get(y,0)-q)/2)
        design.append(x+[y==v for v in range(17,24)]+[continuous(r,"region")==v for v in range(2,10)])
    all_n=len(ids)
    x=np.array(design)
    q=np.array(score)
    a=np.array(award)
    low=q<100
    residual=q-x@np.linalg.lstsq(x[low],q[low],rcond=None)[0]
    left,right=np.quantile(residual[low & (a>0)],[.005,.995])
    keep=low & (residual>=left) & (residual<=right)
    if held is not None:
        keep=np.array([key in held for key in ids])
        need(int(sum(keep))==len(held),"Fixed sample coverage")
    kept={ids[i]:annual[i] for i in np.flatnonzero(keep)}
    clusters=np.array([int(c) for c,y in kept])
    # Refit the score in the retained sample, then include a cubic in its residual.
    x,q,a=x[keep],q[keep],a[keep]
    eta=q-x@np.linalg.lstsq(x,q,rcond=None)[0]
    reg=np.column_stack((a,x,eta,eta**2,eta**3))
    fit=sm.OLS(np.log(np.array(annual)[keep]/10000),reg).fit(cov_type="cluster",cov_kwds={"groups":clusters})
    beta,se=float(fit.params[0]),float(fit.bse[0])
    return dict(complete=all_n,rows=len(kept),providers=len(set(clusters)),dosed=int(sum(a>0)),
                slope=round(beta,10),se=round(se,10),ci95=[round(beta+z*se,10) for z in (-1.96,1.96)],
                score_r2=round(1-float(eta@eta)/float(((q-q.mean())**2).sum()),6)),kept


def verify(paths):
    wages,exposure,counts,old,new=read_inputs(paths)
    first,a=model(wages,exposure,old)
    second,b=model(wages,exposure,new)
    held,fixed=model(wages,exposure,new,held=a)
    need(a.keys()==fixed.keys(),"Changed fixed sample")
    diffs={k:b[k]-a[k] for k in a.keys() & b.keys() if a[k]!=b[k]}
    changes=Counter(y+2000 for c,y in a.keys() & b.keys() if a[c,y]!=b[c,y])
    def diff(x,y):
        return [[c,t+2000,x[c,t]] for c,t in sorted(x.keys()-y.keys())]
    need((first["complete"],first["rows"],first["providers"],first["dosed"])==(23163,14547,2213,2495)
         and round(first["slope"],4)==-.0014 and round(first["se"],4)==.0010,
         "Review public benchmark")
    need(changes=={2023:1302} and b.keys()-a.keys()=={("250078",23),("450097",19)}
         and a.keys()<=b.keys(),"Review sample changes")
    return dict(before=first,after=second,held=held,editions=counts,
                max_change=max(map(abs,diffs.values())),increases=sum(x>0 for x in diffs.values()),
                added=diff(b,a),removed=diff(a,b),changed={str(y):n for y,n in sorted(changes.items())},
                columns=[sum(old[c][i]!=new[c][i] for c in old) for i in range(3)])
