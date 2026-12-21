"""Trace cost-report anomalies to publication rows without altering either source."""
import argparse
from collections import Counter
import csv
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
from itertools import islice
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import duckdb

from pipeline.holy_family import normalized
from pipeline.investigations import (ROOT, LOCK, PROJECTION, checked, digest, load,
                                     need, workbook_rows)

CONFIG = "config/publication.lock.json"
SQL = "warehouse/publication.sql"
OUTPUT = ROOT / "site/publication-data.js"
MONEY = {"R":"revenue","S":"expenses","U":"income","X":"charges"}
SHEET = "Downloadable"
FILES = [CONFIG, LOCK, SQL, "pipeline/publication.py", "pipeline/holy_family.py",
         "pipeline/research_trace.py", "pipeline/investigations.py", "pipeline/statements.py",
         "config/cms.lock.json", "config/worksheet.lock.json", "config/benefit_history.lock.json"]


def records(db, sql, params=None):
    result = db.execute(sql, params or [])
    fields = [k[0] for k in result.description]
    return [dict(zip(fields, row, strict=True)) for row in result.fetchall()]


def value(v):
    if v in ("NA","."):
        return None, "invalid" if v == "NA" else "missing"
    need(isinstance(v, Decimal) and v == int(v), "Expected integer dollars or explicit marker")
    return int(v), None


def inspect(cells, gross, charges, tolerance=500):
    """A component and its complement both look like the same total charge."""
    if charges is None or charges < 1_000_000 or gross is None or gross <= 0:
        return "outside", []
    parts = {k:v[0] for k,v in cells.items()
             if k.startswith("G2/") and k.endswith("/003") and 1700<=int(k[3:8])<2800}
    if len(parts)<2:
        return "insufficient_components", []
    if sum(parts.values())!=gross or cells.get("G2/02800/003",[None])[0]!=gross:
        return "unreconciled", []
    hits = [k for k,v in parts.items() if abs(v-charges)<=tolerance
            and abs(gross-v-charges)<=tolerance]
    return ("review" if hits else "tested"), sorted(hits)


def unique_periods(db, table):
    n, periods = db.execute(f"SELECT count(*), count(distinct (ccn,period_start,period_end)) "
                            f"FROM {table}").fetchone()
    need(n==periods, "Ambiguous provider period in "+table)
    return n


def screen(db, tmp, config):
    original = config["national"]
    base = f"data/national/{original}/"
    path = base+"evidence.csv"
    manifest = load(base+"manifest.json")
    need(manifest["id"]==original and digest(path)==manifest["files"][path]["sha256"]
         and digest(PROJECTION)==config["projection_sha256"], "National inputs changed")
    db.read_parquet(str(ROOT/PROJECTION)).create_view("reports")
    db.read_csv(str(ROOT/path), all_varchar=True).create_view("previous")
    db.execute("""CREATE TABLE baseline AS
        SELECT r.year AS file_year, r.report, r.rpt_row, r.ccn, r.begin AS period_start,
               r."end" AS period_end, r.state, r.gross, r.net, r.expenses, r.income, r.charges,
               p.signals AS previous_signals, r.cells
        FROM reports r JOIN previous p ON r.report=p.report AND r.ccn=p.ccn
            AND r.year=p.year::INTEGER AND r.begin=p.period_start::DATE AND r."end"=p.period_end::DATE""")
    for table in ("reports","previous","baseline"):
        need(db.execute(f"SELECT count(*), count(distinct report) FROM {table}").fetchone()
             == (86216,86216), "National report link "+table)
    unique_periods(db,"baseline")
    counts, hits = Counter(), []
    path = tmp/"screens.csv"
    with path.open("w",newline="",encoding="utf8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["report","screen_status","components"])
        cur=db.execute("SELECT report,cells,gross,charges FROM baseline ORDER BY report")
        while batch:=cur.fetchmany(1000):
            for rid,raw,gross,charges in batch:
                cells=json.loads(raw)
                reason, keys=inspect(cells,gross,charges)
                counts[reason]+=1
                writer.writerow([rid,reason,"|".join(keys)])
                if keys:
                    hits.append(dict(report=rid,keys=keys))
    db.read_csv(str(path),all_varchar=True).create_view("scores")
    db.execute("CREATE TABLE screened AS SELECT b.* EXCLUDE(cells), s.screen_status, s.components "
               "FROM baseline b JOIN scores s USING(report)")
    need(unique_periods(db,"screened")==86216, "Screen count")
    return dict(counts=counts, tested=counts["review"]+counts["tested"], hits=hits)


def ingest(db, tmp, metadata):
    line = 0
    rows = workbook_rows(checked(metadata), SHEET)
    _,head = next(rows)
    need([head[x] for x in ("A","C","D","E","K","R","S","U","X","DQ")] ==
         ["CCN#","Year","Fiscal Year Beginning","Fiscal Year Ending","State","Net Patient Revenue",
          "Operating Expenses","Net Income (Loss)","Hospital Charges","Multiple MCRs"],"Workbook labels")
    path = tmp/"source.csv"
    with path.open("w",newline="",encoding="utf8") as stream:
        writer=csv.writer(stream)
        for expected,(line,row) in enumerate(rows,2):
            need(line==expected and re.fullmatch(r"\d{6}",row["A"]) and row["DQ"] in (0,1),
                 f"Identity or multiple report flag at {line}")
            need(all(isinstance(row[k],Decimal) and row[k]==int(row[k]) for k in ("C","D","E")),
                 "Invalid year or date serial")
            begin,end=[date(1899,12,30)+timedelta(days=int(row[k])) for k in ("D","E")]
            need(begin<=end and end.year==row["C"],"Fiscal period")
            fields=[x for col in MONEY for x in value(row[col])]
            writer.writerow([line,row["A"],int(row["C"]),begin,end,row["K"],int(row["DQ"]),*fields])
    schema={"sheet_row":"INTEGER","ccn":"VARCHAR","fiscal_year":"INTEGER","period_start":"DATE",
            "period_end":"DATE","state":"VARCHAR","multiple_reports":"INTEGER"}
    for name in MONEY.values():
        schema.update({name:"BIGINT",name+"_marker":"VARCHAR"})
    db.read_csv(str(path),header=False,columns=schema,auto_detect=False,delimiter=",").create("published")
    need(unique_periods(db,"published")==line-1==64375, "Workbook row count")
    need(db.execute("SELECT count(distinct (ccn,fiscal_year)) FROM published").fetchone()[0]==64375,
         "Provider year is not unique")
    db.execute((ROOT/SQL).read_text(encoding="utf8"))
    need(unique_periods(db,"publication")==64375, "Join multiplied rows")
    need(db.execute("SELECT count(distinct sheet_row), count(report),count(distinct report), "
                    "count_if(period_status='state_conflict') FROM publication").fetchone()
         ==(64375,62610,62610,0),"Review coverage or ambiguous matches")
    sums=", ".join(f"count({k}),sum({k})" for k in MONEY.values())
    def totals(table):
        return db.execute(f"SELECT fiscal_year,count(*),{sums} FROM {table} GROUP BY 1 ORDER BY 1").fetchall()
    need(totals("published")==totals("publication"),"Published totals changed")
    return records(db,"SELECT * FROM annual ORDER BY fiscal_year")

def csv_matches(meta, field, key):
    with checked(meta).open(encoding=meta["encoding"],newline="") as stream:
        return [(i,r) for i,r in enumerate(csv.DictReader(stream),2) if r[field]==key]


def filing(meta, facilities, summary, config, begin, end):
    """A Schedule H facility is evidence of scope. Never allocate an EIN to its CCNs."""
    raw=checked(meta).read_bytes()
    root=ET.fromstring(raw)
    for el in root.iter():
        el.tag=el.tag.split("}")[-1]
    header=root.find("ReturnHeader")
    h=root.find("ReturnData/IRS990ScheduleH")
    need(header.findtext("Filer/EIN")==config["ein"] and header.findtext("ReturnTypeCd")=="990"
         and header.findtext("TaxPeriodBeginDt")==begin and header.findtext("TaxPeriodEndDt")==end,
         "Tax filer or dates differ")
    facility,=h.findall("HospitalFacilitiesGrp")
    need(h.findtext("HospitalFacilitiesCnt")=="1" and
         facility.findtext("StateLicenseNum")==config["license"],"Review scope of tax return")
    name=facility.findtext("BusinessName/BusinessNameLine1Txt").upper()
    need(name==summary["Hospital Name"]+" INC" and name==header.findtext(
        "Filer/BusinessName/BusinessNameLine1Txt").upper(), "Name conflict")
    for tag,field in (("AddressLine1Txt","Street Address"),("CityNm","City"),
                      ("StateAbbreviationCd","State Code"),("ZIPCd","Zip Code")):
        need(facility.findtext("USAddress/"+tag).upper()==summary[field].upper(), "Address conflict")
    (row,review),=csv_matches(facilities,"ORG_EIN",config["ein"])
    need(review["URL"]==meta["url"] and review["SH_05_HOSPITAL_STATE_LIC_NUM"]==config["license"]
         and review["TAX_PERIOD_BEGIN_DATE"]==begin and review["TAX_PERIOD_END_DATE"]==end
         and review["RETURN_AMENDED_X"]==review["RETURN_GROUP_X"]=="FALSE", "NCCS index mismatch")
    form=root.find("ReturnData/IRS990")
    group,=[g for g in form.findall("ProgramServiceRevenueGrp") if g.findtext("Desc")=="Net Patient Revenue"]
    patient=int(group.findtext("TotalRevenueColumnAmt"))
    surplus=int(form.findtext("CYRevenuesLessExpensesAmt"))
    need(int(form.findtext("CYTotalRevenueAmt"))-int(form.findtext("CYTotalExpensesAmt"))==surplus,
         "Filer income reconciliation")
    line,=[i for i,b in enumerate(raw.splitlines(),1) if b"<Desc>Net Patient Revenue</Desc>" in b]
    need(str(patient).encode() in raw.splitlines()[line+1], "Revenue line changed")
    return dict(patient=patient,income=surplus,xml_line=line+2,facility_row=row,
                oid=review["OBJECTID"],timestamp=header.findtext("ReturnTs"))


def verify_cells(meta, rid, cells, start):
    # Read the archived numeric file at its physical positions, including cells outside the projection.
    expected={row:(key,amt) for key,(amt,row) in cells.items()
              if key.startswith(("G2/","G3/","C0/")) and not key.endswith("/000")}
    selected={}
    with ZipFile(checked(meta)) as archive:
        member,=[k for k in archive.namelist() if k.lower().endswith("_nmrc.csv")]
        with archive.open(member) as f:
            for line,b in enumerate(islice(f,start-1,max(expected)),start):
                if not b.startswith((rid+",").encode()):
                    continue
                _,sheet,code,col,v=b.strip().decode("ascii").split(",")
                key=sheet[:2]+"/"+code+"/"+col[:3]
                if line in expected:
                    need(expected.pop(line)==(key,int(v)), "Worksheet locator changed")
                if key in ("G2/00100/001","G2/01000/001","G2/01700/001","C0/20000/006","C0/20000/007"):
                    need(key not in selected,"Duplicate worksheet cell")
                    selected[key]=[int(v),line]
    need(not expected and len(selected)==5, "Missing worksheet cells")
    need(len({v[0] for k,v in selected.items() if k.startswith("G2")})==1, "Routine-care rollup")
    return selected


def case(db, config, sources, cms, archived, index):
    docs={e["id"]:e for e in sources}
    figures=[]
    for year in config["years"]:
        (row,r),=csv_matches(cms[year],"Provider CCN",config["ccn"])
        begin,end=[date.fromisoformat(v).isoformat() for v in (f"{year-1}-10-01",f"{year}-09-30")]
        b,=records(db,"SELECT * FROM baseline WHERE report=?",[r["rpt_rec_num"]])
        need(b["ccn"]==config["ccn"] and b["file_year"]==year and b["state"]=="AZ" and
             b["period_start"].isoformat()==begin and b["period_end"].isoformat()==end and
             b["period_start"].strftime("%m/%d/%Y")==r["Fiscal Year Begin Date"] and
             b["period_end"].strftime("%m/%d/%Y")==r["Fiscal Year End Date"],"CMS identity changed")
        for field,label in (("gross","Total Patient Revenue"),("net","Net Patient Revenue"),
                            ("income","Net Income"),("charges","Combined Outpatient + Inpatient Total Charges")):
            need(b[field]==int(r[label]),"CMS summary mismatch")
        cells=json.loads(b["cells"])
        extra=verify_cells(archived[year],b["report"],cells,cells["C0/20000/008"][1]-2)
        cells.update(extra)
        def cell(key):
            return cells[key][0]
        for col,side in enumerate(("Inpatient","Outpatient"),1):
            need(cell(f"C0/20000/00{col+5}")==int(r[side+" Total Charges"]) and
                 cell(f"G2/02800/00{col}")==int(r[side+" Revenue"]), "Charges or revenue split")
        need(cell("C0/20000/006")+cell("C0/20000/007")==b["charges"] and
             cell("G2/02800/001")+cell("G2/02800/002")==b["gross"] and
             b["gross"]-cell("G3/00200/001")==b["net"] and
             b["net"]-b["expenses"]+cell("G3/02500/001")==b["income"],"Income bridge")
        tax=filing(docs["irs"+str(year)[-2:]], index[year-1], r, config, begin, end)
        pub,=records(db,"""SELECT sheet_row, revenue_check, income_check, screen_status,
                     expenses=cms_expenses AND charges=cms_charges AS agrees
                     FROM publication WHERE report=?""",[b["report"]])
        need(pub["agrees"] and pub["income_check"]=="exact","Check publication linkage")
        figures.append(dict(year=year,report=b["report"],rpt_row=b["rpt_row"],csv_row=row,
            begin=begin,end=end,net=b["net"],gross=b["gross"],income=b["income"],charges=b["charges"],
            cells={k:v for k,v in cells.items() if k.startswith(("G2/","G3/","C0/")) and not k.endswith("/000")},
            tax=tax,publication=pub))
    a,z=figures
    delta=a["cells"]["G2/01700/003"][0]
    need(a["publication"]["screen_status"]=="review" and z["publication"]["screen_status"]=="tested"
         and a["publication"]["revenue_check"]=="invalid" and z["publication"]["revenue_check"]=="exact",
         "Recheck provider history")
    need(a["gross"]-delta==a["charges"]+1 and a["charges"]+317==delta
         and a["cells"]["G2/01800/001"][0]==a["cells"]["C0/20000/006"][0]+1
         and a["cells"]["G2/02800/002"][0]==a["cells"]["C0/20000/007"][0], "Recheck component")
    atlas=normalized(checked(docs["atlasAZ"]))
    trends={}
    for k,old,new in (("asFiled",a["net"],z["net"]),("once",a["net"]-delta,z["net"]),
                      ("returns",a["tax"]["patient"],z["tax"]["patient"])):
        trends[k]=dict(before=old,after=new,pct=round(100*(new/old-1),6))
    for term in ("CCN "+config["ccn"],"Hospital Finance Atlas data release 2026Q4",
                 "Source report ID "+z["report"],"Figures are shown as filed",
                 f"Net patient revenue $155.8M ▼ −{abs(trends['asFiled']['pct']):.1f}% from 2023"):
        need(term in atlas, "Publisher anchor changed")
    for row in figures:
        need(f"{row['year']} {row['begin']} to {row['end']} ${row['net']/1e6:.1f}M" in atlas,
             "Published trend mismatch")
    return dict(years=figures,delta=delta,trends=trends)

def run(build=False):
    config=load(CONFIG)
    parent=load(LOCK)
    src,=[m for m in parent["editions"] if m["id"]=="all"]
    national=parent["national"]
    files={path:digest(path) for path in FILES+[f"data/national/{national}/manifest.json"]}
    cms,archives,index=({m["year"]:m for m in load(f"config/{name}.lock.json")["editions"]
                          if name!="benefit_history" or m["table"]=="facilities"}
                         for name in ("cms","worksheet","benefit_history"))
    sources=config["editions"]+[dict(src,locator="Downloadable / rows 2–64,376 / CCN, dates, R, S, U, X, DQ")]
    for year in config["years"]:
        for m,title,locator in ((cms[year],"Annual summary","Provider, fiscal dates, financials and charges"),
                                (archives[year],"Hospital worksheets","RPT and NMRC / C, G-2, G-3"),
                                (index[year-1],"Schedule H index","Part V / facility and IRS object ID")):
            sources.append(dict(m,publisher=m.get("publisher","CMS"),title=f"{title} · {m['year']}",
                                locator=locator,modified=m.get("modified",m.get("last_modified"))))
    with TemporaryDirectory() as folder, duckdb.connect(config={"threads":1}) as db:
        tmp=Path(folder)
        scan=screen(db,tmp,parent)
        need(scan["hits"]==[{"report":"818621","keys":["G2/01700/003"]}],"Review new matches")
        annual=ingest(db,tmp,src)
        detail=case(db,config,sources,cms,archives,index)
        by_status={f:dict(db.execute(f"SELECT {f}, count(*) FROM publication GROUP BY 1 ORDER BY 1").fetchall())
                   for f in ("period_status","revenue_check","income_check")}
        need(len(annual)==14 and sum(r["four_exact"] for r in annual)==60623 and
             sum(r["retained_exact"] for r in annual)==15,"Recheck national linkage")
        outputs={}
        for name,order in (("publication","sheet_row"),("screened","file_year,rpt_row")):
            path=tmp/(name+".parquet")
            db.sql(f"SELECT * FROM {name} ORDER BY {order}").to_parquet(str(path),compression="zstd")
            db.read_parquet(str(path)).create_view("reloaded_"+name)
            for a,b in ((name,"reloaded_"+name),("reloaded_"+name,name)):
                need(not db.sql(f"SELECT * FROM {a} EXCEPT ALL SELECT * FROM {b} LIMIT 1").fetchall(),
                     "Parquet round trip")
            outputs[path.name]=dict(bytes=path.stat().st_size,sha256=digest(path))
        data=dict(national=national, projection=parent["projection_sha256"], files=files,
                  duckdb=duckdb.__version__,outputs=outputs,sources=sources,annual=annual,
                  scan=scan, coverage=by_status,case=detail)
        def encode():
            return json.dumps(data,separators=(",",":"),allow_nan=False).replace("<",r"\u003c").encode()
        key=sha256(encode()).hexdigest()[:16]
        data["id"]=key
        blob=b"window.POA_PUBLICATION = "+encode()+b";\n"
        dest=ROOT/"data/publication"/key
        if build:
            dest.mkdir(parents=True,exist_ok=True)
        for name,meta in outputs.items():
            file=dest/name
            if build and not file.exists():
                with file.open("xb") as f:
                    f.write((tmp/name).read_bytes())
            need(digest(file)==meta["sha256"],"Warehouse artifact changed")
        if build:
            OUTPUT.write_bytes(blob)
        need(OUTPUT.read_bytes()==blob,"Publication audit differs from selected edition")
        print(key,scan["counts"],by_status,detail["trends"],outputs)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build",action="store_true")
    mode.add_argument("--verify",action="store_true")
    run(parser.parse_args().build)
