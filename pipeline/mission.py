"""Pin tax-year 2024 evidence to a verified FY2024 finance release, then publish once."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, UTC
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import duckdb
import capture
import enrich
import historical
import npi
import pay
import provisional
import qies
import linkage
import narratives
import nonprofit
import systems

ROOT = Path(__file__).resolve().parents[1]
ACTIVE = ROOT/"site/mission-data.js"
PREFIX = "window.MOC_MISSION = "
MODEL = ["pipeline/mission.py", "pipeline/linkage.py","warehouse/mission.sql",
         "pipeline/nonprofit.py","pipeline/narratives.py","pipeline/systems.py",
         "pipeline/enrich.py","pipeline/historical.py","pipeline/npi.py","pipeline/pay.py","pipeline/provisional.py",
         "pipeline/qies.py","config/link-reviews.json"]


def expect(ok, note):
    if not ok:
        raise ValueError(note)


def unpack(path):
    return json.loads((ROOT/path).read_bytes())


def encode(obj):
    def scalar(v):
        return float(v) if isinstance(v,Decimal) else v.isoformat()
    return json.dumps(obj,default=scalar,ensure_ascii=False,allow_nan=False,separators=(",",":"))


def verify_inputs():
    finance = json.loads((ROOT/"site/release.js").read_bytes()[len("window.MOC_RELEASE = "):-2])
    e = next(e for e in finance["editions"] if e["year"]==2024)
    expect(e == next(row for row in unpack(capture.LOCK)["editions"] if row["year"]==2024),"Finance lock drift")
    expect(sha256((ROOT/e["path"]).read_bytes()).hexdigest()==e["sha256"],"Bad cost report hash")
    lock=unpack(nonprofit.LOCK)
    nonprofit.verify(lock)
    systems.run(verify=True)
    narratives.run(verify=True)
    extras={}
    for module in (historical,npi,pay,provisional,qies):
        module.run(verify=True)
        extras[module.__name__]=unpack(module.LOCK)
    model={s:sha256((ROOT/s).read_text("utf-8").encode()).hexdigest() for s in MODEL}
    snapshot=dict(finance=finance["id"],cost=e,nonprofit=lock,systems=unpack(systems.LOCK),
                  narratives=unpack("config/narratives.lock.json"),**extras,model=model,engine=duckdb.__version__)
    return sha256(encode(snapshot).encode()).hexdigest()[:16],snapshot


def case_study(inputs):
    # Part VI line 6 names a parent directly. Schedule R alone cannot prove control.
    xml=ET.parse(linkage.DIR/"lancaster.xml")
    for el in xml.iter():
        el.tag=el.tag.split("}")[-1]
    h=xml.find(".//IRS990ScheduleH")
    text=next(r.findtext("ExplanationTxt") for r in h.iter("SupplementalInformationDetail")
              if "PART VI, LINE 6 -" in r.findtext("FormAndLineReferenceDesc",""))
    expect("UNDER THE CONTROL OF ITS PARENT ORGANIZATION LANCASTER GENERAL HEALTH" in text
           and "23-2250941" in text and "AFFILIATE OF THE UNIVERSITY OF PENNSYLVANIA HEALTH SYSTEM" in text,
           "Revisit parent and system evidence")
    related=xml.findall(".//IRS990ScheduleR/IdRelatedTaxExemptOrgGrp")
    parent=next(x for x in related if x.findtext("EIN")=="232250941")
    expect(parent.findtext(".//BusinessNameLine1Txt")=="LANCASTER GENERAL HEALTH","Schedule R disagreement")
    result=dict(inputs["nonprofit"]["lancaster"])
    main=xml.find(".//IRS990")
    result.update(parent="Lancaster General Health",parent_ein="232250941",
                  affiliate="University of Pennsylvania Health System",
                  revenue=int(main.findtext("CYTotalRevenueAmt")),
                  surplus=int(main.findtext("CYRevenuesLessExpensesAmt")))
    expect(result["revenue"]-result["total_expenses"]==result["surplus"],"Part I surplus mismatch")
    # Compare a role on the same return. Never add Part VII and Schedule J totals.
    roles=[r for r in main.findall("Form990PartVIISectionAGrp") if r.findtext("TitleTxt")=="CEO LG Health"]
    expect(len(roles)==1,"Ambiguous Lancaster leadership role")
    role=roles[0]
    js=[j for j in xml.findall(".//IRS990ScheduleJ/RltdOrgOfficerTrstKeyEmplGrp")
        if j.findtext("PersonNm")==role.findtext("PersonNm") and j.findtext("TitleTxt")==role.findtext("TitleTxt")]
    expect(len(js)==1,"Schedule J role mismatch")
    org,other,benefits=[int(role.findtext(k)) for k in
        ["ReportableCompFromOrgAmt","ReportableCompFromRltdOrgAmt","OtherCompensationAmt"]]
    combined=sum(int(js[0].findtext(k)) for k in ["TotalCompensationFilingOrgAmt","TotalCompensationRltdOrgsAmt"])
    expect(org+other+benefits==combined,"Role compensation total does not tie")
    result["role"]=dict(org=org,related=other,other=benefits,total=combined)
    return result


def records(db,sql):
    result=db.execute(sql)
    keys=[d[0] for d in result.description]
    return [dict(zip(keys,row,strict=True)) for row in result.fetchall()]


def table(db,folder,name,data):
    # No type inference for identifier columns.
    file=folder/(name+".json")
    file.write_text(encode(data),encoding="utf-8")
    db.execute(f"CREATE TABLE {name} AS SELECT * FROM read_json(?,auto_detect=true,"
               "sample_size=-1,maximum_object_size=67108864,format='array',convert_strings_to_integers=false)",[str(file)])
    file.unlink()


def compile_mission(db,folder,inputs):
    sources={s["id"]:s for s in inputs["nonprofit"]["editions"]}
    index=linkage.Matcher(list(linkage.providers(inputs["cost"],sources["hospitals"])))
    sites=list(linkage.facilities(index))
    enrichment=enrich.enhance(sites,index.providers,reviews=unpack("config/link-reviews.json"))
    enrichment["provisional"]=enrich.crosscheck(sites,linkage.csv_rows(ROOT/inputs["provisional"]["output"]["path"]))
    enrichment["validation"]=enrich.validate(sites,linkage.csv_rows(ROOT/inputs["qies"]["output"]["path"]))
    payments=unpack(pay.OUTPUT)
    table(db,folder,"executive_pay",[dict(oid=oid,**info) for oid,info in payments["by_filing"].items()])
    db.execute("ALTER TABLE executive_pay ADD PRIMARY KEY (oid)")
    table(db,folder,"facilities",sites)
    table(db,folder,"provider_evidence",index.providers)
    db.execute("ALTER TABLE facilities ADD PRIMARY KEY (oid,listing)")
    db.execute("ALTER TABLE provider_evidence ADD PRIMARY KEY (idx)")
    db.execute("CREATE TEMP TABLE part_i AS SELECT * FROM read_csv(?,all_varchar=true,header=true,parallel=false) WITH ORDINALITY",
               [str(linkage.DIR/"benefits.csv")])
    for dest,source in [("systems",inputs["systems"]),("system_notes",inputs["narratives"])]:
        db.execute(f"CREATE TABLE {dest} AS SELECT * FROM read_csv(?,all_varchar=true,header=true,parallel=false,strict_mode=true)",
                   [str(ROOT/source["output"]["path"])])
    db.execute((ROOT/"warehouse/mission.sql").read_text("utf-8"))
    case=case_study(inputs)
    filings=records(db,"SELECT * FROM filings ORDER BY filer,oid")
    system_map=defaultdict(list)
    for r in records(db,"SELECT * FROM systems WHERE system_id IS NOT NULL ORDER BY ccn,system_id"):
        system_map[r["ccn"]].append([r["system_id"],r["system_name"],r["source_record"]])
    notes=defaultdict(list)
    for r in records(db,"SELECT * FROM system_notes ORDER BY oid,source_record::INTEGER"):
        preview=" ".join(r["description"].split()[:20])
        notes[r["oid"]].append([r["reference"],preview,int(r["source_record"])])
    expect(case["object_id"] in notes, "Missing Part VI narrative for Lancaster")
    by_id={r["oid"]:r for r in filings}
    expect(set(payments["by_filing"])==set(by_id),"Compensation coverage drift")
    role=payments["by_filing"][case["object_id"]]["role"]
    expect(role and all(role[k]==v for k,v in case["role"].items()),"Lancaster pay disagrees with original XML")
    expect(len(by_id)==sources["benefits"]["rows"] and len(sites)==sources["facilities"]["rows"],
           "Unexpected input counts")
    used=set()
    for site in sites:
        f=by_id.get(site["oid"])
        if f:
            expect((site["ein"],site["begin"],site["end"])==(f["ein"],str(f["starts"]),str(f["ends"])),
                   "Facility and filer disagree")
        used.update(site["options"])
    for f in filings:
        expect(re.fullmatch(r"https://(?:nccs-efile\.s3\.us-east-1|gt990datalake-rawdata\.s3)\.amazonaws\.com/[\w./-]+",f["xml"]),
               "Unexpected XML link")
    provider_map={i:index.providers[i] for i in sorted(used)}
    cost_rows={i:p for i,p in provider_map.items() if p["basis"]=="cost"}
    # Financial records are retrieved using release, CSV ordinal and report number.
    finance_file=ROOT/"data/releases"/inputs["finance"]/"reports.parquet"
    meta=unpack("site/data/"+inputs["finance"]+"/manifest.json")
    expect(sha256(finance_file.read_bytes()).hexdigest()==meta["warehouse"]["reports.parquet"]["sha256"],
           "Finance export mismatch")
    db.execute("""CREATE TABLE linked_reports AS SELECT file_year,ccn,report_id,csv_record,starts,ends,
        service_income,net_income,revenue,disposition,source_sha FROM read_parquet(?) WHERE file_year=2024""",
        [str(finance_file)])
    for r in records(db,"SELECT * FROM linked_reports"):
        p=cost_rows.get(r["csv_record"]-1)
        if p:
            expect((p["ccn"],p["report"],p["begin"],p["end"])==
                   (r["ccn"],r["report_id"],str(r["starts"]),str(r["ends"])),"Provider locator mismatch")
            p.update(service=r["service_income"],net=r["net_income"],revenue=r["revenue"],disposition=r["disposition"])
    expect(all("net" in p for p in cost_rows.values()),"Missing financial records")
    # Inner joins to comparison figures are deliberately by filing ID after deduplication.
    db.execute("""CREATE VIEW linked_facilities AS
       SELECT f.oid,f.listing,f.ccn,p.report AS report_id,p.record AS csv_record,r.starts,r.ends
       FROM facilities f JOIN provider_evidence p ON p.idx=f.options[1] AND p.ccn=f.ccn
       JOIN linked_reports r ON r.ccn=f.ccn AND r.report_id=p.report AND r.csv_record=p.record
       WHERE f.status='matched' AND r.starts=f.begin AND r.ends=f.end""")
    db.execute("""CREATE VIEW paired_hospitals AS
       SELECT f.oid,f.ccn,f.report_id,r.net_income,r.service_income
       FROM unique_providers l JOIN linked_facilities f USING(oid,ccn)
       JOIN linked_reports r ON r.report_id=f.report_id AND r.ccn=f.ccn
       WHERE r.disposition='Included'""")
    stats=dict(enrichment=enrichment,listings=len(sites),filings=len(filings),eins=len({r["ein"] for r in filings}),
               decisions=dict(Counter(s["status"] for s in sites)),
               reasons=dict(Counter(f["comparison"] for f in filings)),
               orphans=sum(s["oid"] not in by_id for s in sites),
               notes=len(set(notes)&set(by_id)))
    def count(sql):
        return db.execute(sql).fetchone()[0]
    stats["ccns"]=count("SELECT count(DISTINCT ccn) FROM linked_facilities")
    stats["linked"]=count("SELECT count(DISTINCT oid) FROM linked_facilities JOIN filings USING(oid)")
    stats["systems"]=count("SELECT count(DISTINCT system_id) FROM filing_systems JOIN filings USING(oid)")
    stats["mapped"]=count("SELECT count(DISTINCT oid) FROM filing_systems JOIN filings USING(oid)")
    stats["linked_comparable"]=count("SELECT count(DISTINCT oid) FROM linked_facilities JOIN comparisons USING(oid)")
    stats["paired"]=count("SELECT count(*) FROM paired_hospitals")
    expect(stats["paired"]==count("SELECT count(DISTINCT report_id) FROM paired_hospitals"),
           "Repeated report in hospital comparison")
    expect(count("SELECT count(*) FROM facilities WHERE (identity_ccn IS NOT NULL OR provisional IS NOT NULL) AND ccn IS NOT NULL")==0,
           "Provisional evidence leaked into financial links")
    expect(count("SELECT count(*) FROM executive_pay WHERE role IS NOT NULL AND (role.org+role.related+role.other<>role.total OR role.j_org+role.j_related<>role.total)")==0,
           "Pay schedules disagree")
    expect(count("SELECT count(*) FROM linked_facilities")==stats["decisions"]["matched"],"Linkage fan-out")
    expect(count("SELECT count(*) FROM (SELECT ein,starts,ends FROM comparisons GROUP BY ALL HAVING count(*)>1)")==0,
           "Double-counted filing period")
    expect(count("SELECT count(*) FROM (SELECT ccn FROM systems GROUP BY ALL HAVING count(*)>1)")==0,
           "Revisit ambiguous system relationships")
    for key,clause in [("all",""),("single","WHERE listings=1")]:
        stats[key]=records(db,f"""SELECT count(*) AS n,sum(net) AS net,sum(assistance) AS assistance,
                 sum(medicaid) AS medicaid FROM comparisons {clause}""")[0]
        observed=records(db,f"""SELECT count(*) AS n,median(role.total) AS median FROM pay_comparison {clause}""")[0]
        expect(all(payments["stats"][key][k]==v for k,v in observed.items()),"Pay cohort mismatch")
    # Ensure duplication across facility lines cannot change the filing-level result.
    check=count("""SELECT sum(net) FROM comparisons JOIN (SELECT DISTINCT oid FROM facilities) USING(oid)""")
    expect(check==stats["all"]["net"],"Unbalanced filing totals")
    for name in ("filings","facilities","filing_systems","executive_pay"):
        target=folder/(name+".parquet")
        db.execute(f"COPY {name} TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",[str(target)])
        expect(db.execute(f"""SELECT count(*) FROM ((SELECT * FROM {name} EXCEPT ALL SELECT * FROM read_parquet(?))
              UNION ALL (SELECT * FROM read_parquet(?) EXCEPT ALL SELECT * FROM {name}))""",
              [str(target),str(target)]).fetchone()[0]==0,"Parquet mismatch")
    return dict(filings=filings,sites=sites,providers=provider_map,systems=system_map,notes=notes,
                lancaster=case,stats=stats,pay=payments)


def run(check=False):
    key, inputs=verify_inputs()
    folder=ROOT/"data/mission"/key
    if not folder.exists() and not check:
        folder.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=folder.parent) as temp:
            tmp=Path(temp)
            with duckdb.connect(str(tmp/"mission.duckdb")) as connection:
                connection.execute("SET threads=2")
                payload=compile_mission(connection,tmp,inputs)
            payload.update(id=key,inputs=inputs,built=datetime.now(UTC).isoformat(timespec="seconds"))
            (tmp/"mission-data.js").write_bytes((PREFIX+encode(payload).replace("<",r"\u003c")+";\n").encode())
            outputs={p.name:dict(sha256=sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)
                     for p in tmp.iterdir()}
            (tmp/"manifest.json").write_text(json.dumps(dict(id=key,inputs=inputs,outputs=outputs),indent=2)+"\n",
                                             encoding="utf-8")
            tmp.rename(folder)
    manifest=unpack(folder/"manifest.json")
    expect(manifest["id"]==key and manifest["inputs"]==inputs,"Mission model or input mismatch")
    expect(set(manifest["outputs"])=={"mission.duckdb","mission-data.js","facilities.parquet",
                                     "filings.parquet","filing_systems.parquet","executive_pay.parquet"},"Incomplete bundle")
    for file,info in manifest["outputs"].items():
        data=(folder/file).read_bytes()
        expect(len(data)==info["bytes"] and sha256(data).hexdigest()==info["sha256"],"Artifact mismatch "+file)
    js=(folder/"mission-data.js").read_bytes()
    if not ACTIVE.exists() or ACTIVE.read_bytes()!=js:
        expect(not check,"Browser release mismatch")
        capture.save(ACTIVE,js,replace=True)
        print("Activated local mission release",key)
    else:
        print("Verified local mission release",key)
    print(json.loads(js[len(PREFIX):-2])["stats"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="Verify without writing")
    run(parser.parse_args().check)
