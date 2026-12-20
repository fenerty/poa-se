"""Reproducible annual panel and static, on-demand browser partitions."""
from collections import defaultdict,Counter
from hashlib import sha256,file_digest
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import UTC,datetime
import duckdb
import scipy
import capture, benefit_history, benefit_floors, pay_history, clinical_history
import panel_links, transitions, history, study, linkage

ROOT=Path(__file__).resolve().parents[1]
MODULES=(benefit_history,benefit_floors,pay_history,clinical_history)
MODELS=["pipeline/"+n+".py" for n in ("panel","panel_links","transitions","history","enrich","linkage",
    "study","regression","benefit_history","pay_history","benefit_floors","pay","clinical_history","capture")]
MODELS+=["docs/transition-plan.md"]
FIELDS="year oid begin end valid status exposure pay org related other part_only peer_n benefit file_reason ccn margin reason report file_year record site_record vii schedule_j anchor url".split()


def digest(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def inputs(deep):
    parent=study.assignment("site/study-data.js","MOC_STUDY")
    sources=parent["inputs"]
    locks={}
    for module in MODULES:
        if deep:
            module.run(verify=True)
        name=module.LOCK.stem.split(".")[0]
        lock=study.read(module.LOCK)
        for item in lock.get("editions",[])+[lock["output"]]+([lock["listings"]] if "listings" in lock else []):
            if digest(ROOT/item["path"])!=item["sha256"]:
                raise ValueError("Source changed "+item["path"])
        locks[name]=lock
    version=study.read("data/studies/"+parent["id"]+"/manifest.json")
    history_path="data/studies/"+parent["id"]+"/provider_history.parquet"
    finance_path="data/releases/"+sources["atlas"]+"/reports.parquet"
    files={"site/study-data.js":version["files"]["study-data.js"]["sha256"],
           "site/mission-data.js":sources["mission_js"],finance_path:sources["finance"],
           history_path:version["files"]["provider_history.parquet"]["sha256"],
           sources["ownership"]["output"]["path"]:sources["ownership"]["output"]["sha256"]}
    for path,expected in files.items():
        if digest(ROOT/path)!=expected:
            raise ValueError("Ancestor changed "+path)
    metadata=dict(study=parent["id"],files=files,duckdb=duckdb.__version__,scipy=scipy.__version__,
                  locks={k:digest(ROOT/"config"/(k+".lock.json")) for k in locks},
                  models={p:sha256((ROOT/p).read_text("utf-8").encode()).hexdigest() for p in MODELS})
    key=sha256(study.encode(metadata).encode()).hexdigest()[:16]
    return key,metadata,locks,ROOT/history_path,ROOT/finance_path,parent


def load(db,hpath,finance):
    data=db.execute("""SELECT h.* EXCLUDE (begin,"end"), h.begin::varchar AS begin,h.end::varchar AS "end",
            f.service_income AS service, f.revenue,f.beds,f.rural_urban AS rural
        FROM read_parquet(?) h JOIN read_parquet(?) f
        ON h.ccn=f.ccn AND h.report=f.report_id AND h.year=f.file_year AND h.record=f.csv_record
        ORDER BY h.year,h.record""",[str(hpath),str(finance)])
    cols=[v[0] for v in data.description]
    return [dict(zip(cols,r,strict=True)) for r in data.fetchall()]


def table(path):
    return list(linkage.csv_rows(ROOT/path))


def assemble(db,locks,hpath,finance,parent):
    m=study.assignment("site/mission-data.js","MOC_MISSION")
    providers=load(db,hpath,finance)
    study.expect(len(providers)==parent["stats"]["history"]["reports"],"CMS observation fan-out")
    facilities=table(benefit_history.LISTINGS)
    filings=table(benefit_history.OUTPUT)
    roles=table(pay_history.OUTPUT)
    annual=panel_links.connect(filings,facilities,roles,providers,m)
    floors={z["oid"]:z["alternate_eligible"]=="1" for z in table(benefit_floors.OUTPUT)}
    fractions={f["oid"]:f["expense_fraction"] for f in filings}
    for r in annual:
        value=fractions[r["oid"]]
        r["floor"]=100*float(value) if floors[r["oid"]] and value else None
        if r["benefit"] is not None and r["floor"]!=r["benefit"]:
            raise ValueError("Alternate cohort dropped standard filing")
    segments=defaultdict(list)
    for r in providers:
        segments[r["ccn"]].append(r)
    systems={c:v[0][0] for c,v in m["systems"].items() if v}
    measures=table(clinical_history.OUTPUT)
    owner=history.event_index(table(parent["inputs"]["ownership"]["output"]["path"]))
    ix,switches,controls=panel_links.events(annual)
    results,comparators=transitions.run(ix,switches,controls,measures,owner,segments,systems)
    alternate=[]
    for e in switches:
        path,_=transitions.window(e,ix)
        if path and e["linked"] and all(z["segment"]==e["segment"] for z in path):
            adjusted=transitions.financial(path,"floor")
            if adjusted:
                adjusted["change"]=adjusted["after"]-adjusted["before"]
                alternate.append(dict(values={"benefit":adjusted}))
    results["benefit"]["category_floor"]=transitions.means(alternate,"benefit")
    stats=dict(rows=len(annual),eins=len({f["ein"] for f in annual}),linked=sum(bool(r["ccn"]) for r in annual),
        switches=len(switches),candidates=len(controls),linked_switches=sum(r["linked"] for r in switches),
        persisted=sum(r["persists"] for r in switches),observed_next=sum(r["after_known"] for r in switches),
        new_names=sum(r["new_name"] for r in switches),previous_peer=sum(r["observed_peer"] for r in switches),
        clinical_rows=len(measures),locations=len(providers),owners=len(owner))
    years=[]
    for year in sorted({f["year"] for f in annual}):
        yr=[f for f in annual if f["year"]==year]
        years.append(dict(year=year,filings=len(yr),eligible=sum(r["valid"] for r in yr),
                    matched=sum(r["status"]=="Matched" for r in yr),
                    part_only=sum(bool(r["part_only"]) for r in yr),
                    shared=sum(r["exposure"]==1 for r in yr),single=sum(r["exposure"]==0 for r in yr),
                    benefit=sum(r["benefit"] is not None for r in yr),linked=sum(bool(r["ccn"]) for r in yr),
                    switches=sum(r["t"]==year for r in switches) if year>=2013 else None))
    for k in ("eligible","matched","part_only","shared","single"):
        stats[k]=sum(r[k] for r in years)
    if len({e["ein"] for e in switches})!=len(switches):
        raise ValueError("Recurring switch")
    return annual,providers,m,dict(results=results,events=switches,controls=comparators,years=years,stats=stats)


def js(path,var,body):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(("window."+var+" = "+study.encode(body)+";\n").encode())


def partition(folder,key,annual,providers,mission):
    # A browser request should never load the whole longitudinal warehouse.
    by_ein=defaultdict(list)
    index={}
    latest={}
    for r in annual:
        by_ein[r["ein"]].append([r[k] for k in FIELDS])
        latest[r["ein"]]=r["filer"]
    by_part=defaultdict(dict)
    for ein,rows in by_ein.items():
        bucket=sha256(ein.encode()).hexdigest()[:1]
        by_part[bucket][ein]=rows
        index[ein]=[latest[ein],bucket]
    for bucket,values in sorted(by_part.items()):
        js(folder/"web/panel"/key/(bucket+".js"),"MOC_PARTS['"+bucket+"']",values)
    js(folder/"web/panel"/key/"issuers.js","MOC_ISSUERS",index)
    options={}
    for r in providers:
        if r["included"]:
            options[r["ccn"]]=[r["ccn"],r["name"],r["city"],r["state"],r["year"],r["kind"],None,None]
    for s in mission["sites"]:
        if s["ccn"] in options:
            options[s["ccn"]][6]=s["ccn"]
    for r in annual:
        if r["ccn"] in options:
            options[r["ccn"]][7]=r["ein"]
    js(folder/"web/providers.js","MOC_PROVIDERS",dict(id=key,rows=sorted(options.values())))


def build(folder,key,metadata,locks,hpath,finance,parent):
    with duckdb.connect() as db:
        db.execute("SET threads=2")
        annual,providers,mission,result=assemble(db,locks,hpath,finance,parent)
        study.export(db,folder,"annual",annual)
        study.export(db,folder,"switches",result["events"])
        study.export(db,folder,"comparisons",result["controls"])
        study.expect(db.execute("SELECT count(DISTINCT oid) FROM annual").fetchone()[0]==len(annual),"Lost return IDs")
    partition(folder,key,annual,providers,mission)
    ledger=[]
    for name,lock in locks.items():
        for e in lock.get("editions",[]):
            row={k:e.get(k) for k in ("id","name","path","url","publisher_date","captured_at","bytes","rows","sha256")}
            row.update(lock=name,edition=e.get("edition") or str(e.get("year","")),publisher=e.get("publisher") or lock.get("publisher"))
            ledger.append(row)
    result.update(id=key,inputs=metadata,sources=ledger,fields=FIELDS,built=datetime.now(UTC).isoformat(timespec="seconds"))
    js(folder/"web/panel-data.js","MOC_PANEL",result)
    outputs={p.relative_to(folder).as_posix():dict(bytes=p.stat().st_size,sha256=digest(p))
             for p in sorted(folder.rglob("*")) if p.is_file()}
    (folder/"manifest.json").write_bytes((json.dumps(dict(id=key,inputs=metadata,files=outputs),indent=2)+"\n").encode())


def run(check=False,deep=False):
    args=inputs(deep or not check)
    key,metadata=args[:2]
    target=ROOT/"data/panels"/key
    if not target.exists() and not check:
        target.parent.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as tmp:
            build(Path(tmp),*args)
            Path(tmp).rename(target)
    manifest=study.read(target/"manifest.json")
    study.expect(manifest["id"]==key and manifest["inputs"]==metadata,"Wrong longitudinal release")
    needed={"annual.parquet","switches.parquet","comparisons.parquet","web/panel-data.js","web/providers.js",
            "web/panel/"+key+"/issuers.js"}
    study.expect(needed<=set(manifest["files"]),"Panel bundle incomplete")
    for name,meta in manifest["files"].items():
        study.verified(target/name,meta)
    for name,meta in sorted(manifest["files"].items(),key=lambda kv:kv[0]=="web/panel-data.js"):
        if name.startswith("web/"):
            page=ROOT/"site"/name[4:]
            if not check:
                capture.save(page,(target/name).read_bytes(),replace=name in {"web/panel-data.js","web/providers.js"})
            study.verified(page,meta)
    payload=study.assignment("site/panel-data.js","MOC_PANEL")
    study.expect(payload["id"]==key,"Wrong browser panel")
    print("Verified local longitudinal release",key,payload["stats"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--deep",action="store_true",help="Recompute annual extracts offline")
    run(**vars(parser.parse_args()))
