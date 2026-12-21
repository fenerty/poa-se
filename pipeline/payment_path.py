"""Trace worksheet amounts to Medicare pricing inputs and later hospital reports."""
import argparse
import csv
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from io import BufferedReader, TextIOWrapper
from itertools import islice
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from pathlib import Path

import duckdb
from pypdf import PdfReader

from pipeline.ancillary import serialize
from pipeline.investigations import ROOT, checked, digest, expect, load, need
from pipeline.portable import assignment


LOCKS = ("payments", "dsh-years", "aspirus-proof", "rates")
FILES = ("pipeline/payment_path.py", "pipeline/aspirus_proof.py", "pipeline/dsh_years.py",
         "pipeline/rates.py", "pipeline/dsh_charge.py", "pipeline/ancillary.py",
         "site/ancillary-data.js", "config/worksheet.lock.json", "config/ancillary.lock.json")
OUT = ROOT / "site/payments-data.js"
CA = {"050007","050324","050775"}
FY_START, FY_END = date(2024,10,1), date(2025,9,30)
# Frozen NMRC line windows for E Part A, including both annual and prorated values.
BANDS = {
    2023: (("819886","330182",4141183,4141202),("837478","330286",15617389,15617409)),
    2024: (("812212","050007",2716615,2716623),("841238","050775",13897620,13897624)),
    2025: (("830085","050324",399293,399297),("836643","050775",4695926,4695930),
           ("839049","050007",8852171,8852179)),
}


def whole(value):
    return int(Decimal(value).quantize(Decimal("1"),rounding=ROUND_HALF_UP))


def read_reports(path, year):
    """Read raw HCRIS dates and worksheet cells. Do not assign calendar reports to one FFY."""
    ids = {rid:ccn for rid,ccn,_,_ in BANDS[year]}
    out = {}
    with ZipFile(path) as z:
        name = f"HOSP10_{year}_"
        with z.open(name+"rpt.csv") as f:
            for pos,line in enumerate(csv.reader(TextIOWrapper(f,encoding="ascii")),1):
                rid,ccn = line[0],line[2]
                if year==2025 and ccn in {"240047","241308"}:
                    need(line[6]!="06/30/2025","Check for overlapping Minnesota reports")
                if rid not in ids:
                    continue
                need(ccn==ids[rid] and rid not in out,"Provider mismatch")
                start,end,processed = [datetime.strptime(v,"%m/%d/%Y").date().isoformat() for v in line[5:8]]
                out[rid] = dict(ccn=ccn,report=rid,rpt_row=pos,year=year,start=start,end=end,
                                processed=processed,status=line[4],cells={})
        need(set(out)==set(ids),"HCRIS coverage")
        with BufferedReader(z.open(name+"nmrc.csv"),buffer_size=1024*1024) as f:
            previous = 0
            for rid,_,first,last in BANDS[year]:
                cells = out[rid]["cells"]
                for n,b in enumerate(islice(f,first-1-previous,last-previous),first):
                    report,sheet,l,c,value = b.decode("ascii").strip().split(",")
                    need(rid==report,"NMRC locator")
                    if year==2023:
                        if sheet not in ("S100001","S100002") or (l,c)!=("03000","00100"):
                            continue
                        key = sheet
                    else:
                        need(sheet=="E00A18A" and l in ("03500","03501","03502","03503","03600"),
                             "E part A coordinates")
                        key = l+"/"+c
                    need(key not in cells,"Duplicate NMRC cell")
                    cells[key] = [value,n]
                previous=last
    return list(out.values())


def verify_pricing(paths, years):
    """Match each provider-year to the operating rate in the contemporaneous contractor file."""
    expect(paths["psfPage"].read_text("utf8"), "maintain the Provider Specific File",
           "affects computations for the Prospective Payment System")
    results=[]
    with TemporaryDirectory() as dest, duckdb.connect(config={"threads":2}) as db:
        for y in years:
            year=y["year"]
            source="ipsf"+str(year)[2:]
            with ZipFile(paths[source]) as z:
                name,=[n for n in z.namelist() if "/IPSF_INP_2" in n and n.endswith(".parquet")]
                path=Path(dest)/(source+".parquet")
                path.write_bytes(z.read(name))
            db.read_parquet(str(path)).create_view(source)
            n,providers=db.sql(f"SELECT count(*),count(distinct providerCcn) FROM {source}").fetchone()
            need((n,providers)=={2025:(326973,9402),2026:(340395,9430),2027:(345738,9438)}[year],
                 "PSF coverage")
            codes = {r["ccn"] for r in y["records"]}
            need(codes==(CA if year==2025 else CA-{"050007"}) and len(codes)==len(y["records"]),
                 "Provider-year uniqueness")
            for r in y["records"]:
                start = date(year-1,10,1)
                rows=db.execute(f"""SELECT effectiveDate, uncompensatedCareAmount FROM {source}
                      WHERE providerCcn=? AND effectiveDate>=? AND effectiveDate<?
                      ORDER BY effectiveDate""",[r["ccn"],start,date(year,10,1)]).fetchall()
                need(rows and rows[0][0]==start and len(set(d for d,v in rows))==len(rows)
                     and all(Decimal(str(v))*100==r["claim_cents"] for d,v in rows),
                     "No exact October match or rate changed during the snapshot")
                results.append(dict(year=year,ccn=r["ccn"],source=source,member=name,
                                    sha256=digest(path),rows=n,providers=providers,
                                    effective=[d.isoformat() for d,v in rows],claim_cents=r["claim_cents"]))
    need(len(results)==7,"PSF rows")
    return results


def verify_filing(paths, fy25, filings):
    """Compare Table 18, full-precision annual projections and E Part A on a common period."""
    with ZipFile(paths["t18"]) as z:
        rows=z.read("CMS-1808-IFC Table 18.txt").decode("cp1252").splitlines()
    need(rows[2].startswith("PROV\tFactor 3"),"Table 18 header")
    records=[]
    for row in fy25["records"]:
        ccn=row["ccn"]
        (number,data),=[(i,t.split("\t")) for i,t in enumerate(rows,1) if t.startswith(ccn+"\t")]
        factor = Decimal(data[1])
        projection=Decimal(row["published_cents"])/100
        need(data[2]=="YES" and abs(projection/fy25["pool"]-factor)<Decimal("0.000000000501"),
             "Table 18 provider or share")
        pieces=[]
        for r in filings:
            if r["ccn"]!=ccn:
                continue
            start,end=map(date.fromisoformat,(r["start"],r["end"]))
            first,last=max(FY_START,start),min(FY_END,end)
            days=(last-first).days+1
            need(days>0,"Wrong FFY")
            col="00100" if start>FY_START else "00200"
            cells=r["cells"]
            annual=int(cells["03502/"+col][0])
            prorated=int(cells["03503/"+col][0])
            if "03501/"+col in cells:
                need(Decimal(cells["03501/"+col][0])==factor and
                     int(cells["03500/"+col][0])==fy25["pool"],"Wrong rate or pool")
            # Test six-place day fractions separately from exact fractions. The
            # Mills split differs by $1 each way under exact day arithmetic.
            share=(Decimal(days)/365).quantize(Decimal(".000001"),rounding=ROUND_HALF_UP)
            residual=prorated-whole(Decimal(annual)*days/365)
            need(annual in (whole(factor*fy25["pool"]),whole(projection))
                 and prorated==whole(annual*share) and abs(residual)<=1 and
                 sum(int(v[0]) for k,v in cells.items() if k.startswith("03503/"))==
                 int(cells["03600/00100"][0]),"Whole dollars or report shares")
            pieces.append(dict(**r,first=str(first),last=str(last),days=days,column=col,
                               annual=annual,prorated=prorated,exact_day_residual=residual))
        need(pieces[0]["first"]==str(FY_START) and pieces[-1]["last"]==str(FY_END)
             and all((date.fromisoformat(b["first"])-date.fromisoformat(a["last"])).days==1
                     for a,b in zip(pieces,pieces[1:])) and sum(p["days"] for p in pieces)==365,
             "Dates do not cover FY2025 exactly once")
        total=sum(p["prorated"] for p in pieces)
        need(all(p["annual"]==total for p in pieces),"Proration residual")
        records.append(dict(ccn=ccn,factor=str(factor),row=number,parts=pieces,amount=total,
                            residual_cents=total*100-row["published_cents"]))
    need({r["ccn"]:r["amount"] for r in records}==
         {"050007":1205600,"050324":1080234,"050775":705953},"FY2025 filings")
    return records


def controls(data, filings):
    ny=[]
    for c in data["years"][-1]["ny"]:
        r,=[x for x in filings if x["ccn"]==c["ccn"]]
        need(r["start"]=="2023-01-01" and r["end"]=="2023-12-31" and
             set(r["cells"])=={"S100001","S100002"},"S-10 coverage")
        value,={int(v[0]) for v in r["cells"].values()}
        ny.append(dict(**r,eligible=c["eligible"],ucc=c["ucc"],filed=value,row=c["row"]))
    need({x["ccn"]:(x["eligible"],x["ucc"]==x["filed"]) for x in ny}==
         {"330182":(False,True),"330286":(True,False)},"Reassess NY cases")
    return ny


def context(paths):
    report=PdfReader(paths["rwmc"])
    text=lambda p:" ".join(p.extract_text().split())
    expect(text(report.pages[8]),"$151,957","$15,452,275","$22,088,961","22,102,908")
    expect(text(report.pages[9]),"DRG 478","$7,765","no longer qualified","$39,021","$14,261",
           "$3.1 million","260 FY 1999")
    ratios=[str((Decimal(22088961)/(22102908+amount)).quantize(Decimal("0.001")))
            for amount in (151957,15452275)]
    need(ratios==["0.993","0.588"],"Historical cost ratios")
    expect(paths["nant"].read_text("utf8"),"55 other hospitals","$133.6 million","$156,000",
           "set the rural floor","underpayments")
    expect(text(PdfReader(paths["psfRule"]).pages[11]),"MACs shall enter the updated estimated",
           "data element 57 in the PSF")
    guide=PdfReader(paths["s10guide"])
    expect(text(guide.pages[259]),"Line 35.02","hospital UCP determined by CMS")
    expect(text(guide.pages[260]),"Line 35.03","pro rata share")
    expect(text(guide.pages[261]),"Line 36","total UCP adjustment")
    rule=PdfReader(paths["fy25rule"])
    expect(text(rule.pages[852]),"greater than 3 standard deviations above")
    expect(text(rule.pages[861]),"focus the audit on the FY 2021 cost reports")
    return dict(ratios=ratios)


def verify():
    from pipeline import aspirus_proof, dsh_years, rates
    parent=assignment("ancillary-data.js")
    locks=[f"config/{k}.lock.json" for k in LOCKS]
    sources=[m for lock in locks for m in load(lock)["editions"]]
    paths={m["id"]:checked(m) for m in sources}
    need(len(paths)==len(sources),"Duplicate source IDs")
    for m in parent["sources"]:
        if m["id"] in ("s10guide","fy25rule"):
            paths[m["id"]]=checked(m)
    zips={m["year"]:checked(m) for m in load("config/worksheet.lock.json")["editions"]
          if m["year"] in (2023,2024)}
    zips[2025]=paths["h25"]
    reports={year:read_reports(path,year) for year,path in zips.items()}
    dsh=dsh_years.verify()
    years=[dsh["all_three"],*dsh["years"][1:]]
    need([y["year"] for y in years]==[2025,2026,2027] and
         sum(y["delta_cents"] for y in years)==dsh["combined_cents"]==37274103 and
         sum(y["recipients"] for y in years)==dsh["recipients"]==7036,"Joint portfolio")
    result=dict(parent=parent["id"],sources=sources,files={p:digest(p) for p in (*FILES,*locks)},
                dsh=dsh,psf=verify_pricing(paths,years),
                filings=verify_filing(paths,years[0],reports[2024]+reports[2025]),
                controls=controls(dsh,reports[2023]),history=context(paths),
                aspirus=aspirus_proof.verify(),rates=rates.verify())
    result["id"]=sha256(serialize(result)).hexdigest()[:16]
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    result=verify()
    blob=b"window.POA_PAYMENTS = "+serialize(result)+b";\n"
    if args.build:
        OUT.write_bytes(blob)
    need(OUT.read_bytes()==blob,"Payment evidence changed")
    print(result["id"],len(result["sources"]),len(blob),result["dsh"]["combined_cents"])
