"""Compile the standalone, versioned study and the provider history from verified inputs."""
import argparse
from collections import Counter
from datetime import datetime,UTC
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import numpy
import scipy

import capture
import cohort
import history
import leadership
import linkage
import outcomes
import ownership
import regression

ROOT=Path(__file__).resolve().parents[1]
MODELS=["pipeline/"+name+".py" for name in ("study","history","ownership","leadership","cohort","regression",
                                           "outcomes","pay","linkage","capture")]
MODELS+=["docs/study-plan.md","config/identity-reviews.json"]
TABLES=("provider_history","ownership_events","analysis_rows","role_evidence","clinical_rates")
COLS="year record report name address city state zip kind begin end included link segment events".split()


def expect(test,reason):
    if not test:
        raise ValueError(reason)


def encode(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")


def read(path):
    return json.loads((ROOT/path).read_bytes())


def verified(path,meta):
    b=(ROOT/path).read_bytes()
    expect(len(b)==meta["bytes"] and sha256(b).hexdigest()==meta["sha256"],"Unexpected input "+str(path))
    return b


def assignment(path,name):
    raw=(ROOT/path).read_bytes()
    prefix=("window."+name+" = ").encode()
    expect(raw.startswith(prefix) and raw.endswith(b";\n"),"Bad assignment "+str(path))
    return json.loads(raw[len(prefix):-2])


def inputs():
    release=assignment("site/release.js","MOC_RELEASE")
    mission=assignment("site/mission-data.js","MOC_MISSION")
    expect(mission["inputs"]["finance"]==release["id"],"Mixed atlas and mission releases")
    financial=Path("data/releases")/release["id"]/"reports.parquet"
    warehouse=Path("data/mission")/mission["id"]/"mission.duckdb"
    atlas=read("site/data/"+release["id"]+"/manifest.json")
    prior=read(warehouse.parent/"manifest.json")
    verified("site/release.js",atlas["site"]["release.js"])
    verified(financial,atlas["warehouse"]["reports.parquet"])
    verified("site/mission-data.js",prior["outputs"]["mission-data.js"])
    verified(warehouse,prior["outputs"]["mission.duckdb"])
    for e in release["editions"]:
        verified(e["path"],e)
    ownership.run(verify=True)
    outcomes.run(verify=True)
    for e in mission["inputs"]["pay"]["editions"]:
        verified(e["path"],e)
    locks=dict(atlas=release["id"],mission=mission["id"],ownership=read(ownership.LOCK),outcomes=read(outcomes.LOCK),
               mission_js=prior["outputs"]["mission-data.js"]["sha256"],db=prior["outputs"]["mission.duckdb"]["sha256"],
               finance=atlas["warehouse"]["reports.parquet"]["sha256"],
               model={f:sha256((ROOT/f).read_text(encoding="utf-8").encode()).hexdigest() for f in MODELS},
               engine=dict(duckdb=duckdb.__version__,numpy=numpy.__version__,scipy=scipy.__version__))
    key=sha256(encode(locks).encode()).hexdigest()[:16]
    return key,locks,release,mission,financial,warehouse


def export(db,folder,table,rows):
    raw=folder/(table+".jsonl")
    target=folder/(table+".parquet")
    with raw.open("w",encoding="utf-8") as handle:
        for r in rows:
            handle.write(encode(r)+"\n")
    db.execute(f"CREATE TEMP TABLE {table} AS SELECT * FROM read_json(?,format='newline_delimited',"
               "sample_size=-1,convert_strings_to_integers=false)",[str(raw)])
    db.execute(f"COPY {table} TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",[str(target)])
    actual=db.execute(f"""SELECT count(*) FROM ((SELECT * FROM {table} EXCEPT ALL SELECT * FROM read_parquet(?))
        UNION ALL (SELECT * FROM read_parquet(?) EXCEPT ALL SELECT * FROM {table}))""",[str(target),str(target)]).fetchone()[0]
    expect(actual==0 and db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]==len(rows),"Export changed "+table)
    raw.unlink()


def build(folder,key,locks,release,mission,finance,warehouse):
    raw=list(linkage.csv_rows(ROOT/ownership.OUTPUT))
    rates=list(linkage.csv_rows(ROOT/outcomes.OUTPUT))
    events=history.event_index(raw)
    with duckdb.connect(str(ROOT/warehouse),read_only=True) as db:
        db.execute("SET threads=2")
        db.execute("CREATE TEMP VIEW finance AS SELECT * FROM read_parquet('"+str(ROOT/finance).replace("'","''")+"')")
        reports=history.observations(db,release["editions"],ROOT)
        grouped,links=history.build(reports,events)
        traced=[history.boundary(e,grouped) for e in raw]
        leaders=leadership.derive(mission)
        rows,stats=cohort.build(db,mission,leaders["by_filing"],reports,events,rates)
        models=regression.run(rows)
        # Preserve the prior release as a reporting link, while flagging owner-period risk on every listing.
        overlaps={}
        for s in mission["sites"]:
            if not s["ccn"]:
                continue
            during=[dict(record=int(e["source_record"]),date=e["effective_date"],kind=e["transaction_type"])
                    for e in events.get(s["ccn"],[]) if s["begin"]<=e["effective_date"]<=s["end"]]
            if during:
                overlaps[str(s["record"])]=during
        reviews=read("config/identity-reviews.json")
        expected={(s["ccn"],s["record"]) for s in mission["sites"] if s["ccn"] and s["rule"]!="direct"
                  and s["qies"] not in ("both","street","name")}
        expect(len(expected)==len(reviews) and expected=={(e["ccn"],e["record"]) for e in reviews},
               "Revisit the QIES exceptions")
        role_rows=[dict(oid=oid,**v) for oid,v in leaders["by_filing"].items()]
        for table,records in zip(TABLES,(reports,traced,rows,role_rows,rates),strict=True):
            export(db,folder,table,records)
    counts=dict(reports=len(reports),ccns=len(grouped),events=len(raw),event_ccns=len(events),links=links,
                same=sum(e["buyer_ccn"]==e["seller_ccn"] for e in raw),types=dict(Counter(e["transaction_code"] for e in raw)),
                event_reports=sum(bool(r["events"]) for r in reports),
                both=sum(len(e["before"])==len(e["after"])==1 for e in traced),
                screened=sum(bool(events.get(r["ccn"])) for r in rows),
                earliest=min(e["effective_date"] for e in raw),latest=max(e["effective_date"] for e in raw))
    stats["history"]=counts
    info=dict(id=key,inputs=locks,stats=stats,models=models,leadership=leaders,rows=rows,overlaps=overlaps,
              built=datetime.now(UTC).isoformat(timespec="seconds"))
    timeline=dict(id=key,columns=COLS,events=traced,reviews=reviews,
                  records={c:[[r[k] for k in COLS] for r in rs] for c,rs in grouped.items()})
    for name,var,data in (("study","STUDY",info),("history","HISTORY",timeline)):
        (folder/(name+"-data.js")).write_bytes(("window.MOC_"+var+" = "+encode(data)+";\n").encode())
    files={f.name:dict(bytes=f.stat().st_size,sha256=sha256(f.read_bytes()).hexdigest()) for f in sorted(folder.iterdir())}
    (folder/"manifest.json").write_bytes((json.dumps(dict(id=key,inputs=locks,files=files),indent=2)+"\n").encode())


def run(check=False):
    args=inputs()
    key,locks=args[:2]
    target=ROOT/"data/studies"/key
    if not target.exists() and not check:
        target.parent.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as scratch:
            build(Path(scratch),*args)
            Path(scratch).rename(target)
    manifest=read(target/"manifest.json")
    expect(manifest["id"]==key and manifest["inputs"]==locks,"Study version mismatch")
    expect(set(manifest["files"])=={k+".parquet" for k in TABLES}|{"study-data.js","history-data.js"},"Partial study")
    for name,meta in manifest["files"].items():
        verified(target/name,meta)
    for name in ("history-data.js","study-data.js"):
        path=ROOT/"site"/name
        if not check:
            capture.save(path,(target/name).read_bytes(),replace=True)
        verified(path,manifest["files"][name])
    result=assignment("site/study-data.js","MOC_STUDY")
    expect(result["id"]==key and result["inputs"]==locks,"Mixed study evidence")
    print("Verified local study",key,result["stats"])
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    run(parser.parse_args().check)
