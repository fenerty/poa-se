"""Versioned identity evidence for the Medicare warehouse. No financial relabeling."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from pipeline import capture, medicare, provider_sources, provider_wage, relationship_view
from pipeline.ancillary import serialize
from pipeline.investigations import ROOT, digest, need
from pipeline.medicare import records, scalar

HOME = ROOT/"data/relationships"
FILES = set([*provider_sources.FILES,*provider_wage.FILES,"pipeline/medicare.py",
             "pipeline/relationships.py","warehouse/relationships.sql"])
ORDER = {
    "enrollments":"enrollment_id", "npi_links":"enrollment_row,additional_row NULLS FIRST",
    "organization_names":"npi,kind,source_row", "provider_locations":"source,source_row",
    "system_listings":"source_row", "ownership_history":"source_row", "tax_sites":"source_row",
    "tax_candidates":"ccn,report,source_row", "provider_periods":"ccn,first_day,last_day,report",
    "provider_events":"ccn,report,source_row", "shared_identifiers":"a,b,npi", "wage_exceptions":"ccn",
    "wage_lineage":"puf_row"
}


def unique(db, table, key):
    need(scalar(db,f"SELECT count(*)=count(DISTINCT ({key})) FROM {table}"),f"Repeated {table} key {key}")


def reconcile(db):
    """Match the entire population before inspecting any provider's dollars."""
    unique(db,"provider_periods","edition,report")
    unique(db,"shared_identifiers","a,b,npi")
    unique(db,"provider_events","report,source_row")
    unique(db,"tax_candidates","report,oid,tid")
    need(scalar(db,"SELECT count(*) FROM tax_candidates WHERE rule='reviewed'")==12 and
         not scalar(db,"""SELECT count(*) FROM tax_candidates WHERE rule='reviewed'
                          AND (directory_agrees IS NOT TRUE OR report_options<>1 OR listing_options<>1)"""),
         "Recheck reviewed tax and hospital locations")
    before = db.execute("""SELECT count(*),count(benefits),sum(benefits),sum(wages)
        FROM wage_reports WHERE edition='hcris-2023'""").fetchone()
    after = db.execute("""SELECT count(*),count(benefits),sum(benefits),sum(wages)
        FROM provider_periods JOIN wage_reports USING(edition,report,ccn,first_day,last_day)""").fetchone()
    need(before==after and before[0]==scalar(db,"SELECT count(*) FROM provider_periods"),
         "Provider evidence changed a report or dollar total")
    need(not scalar(db,"""SELECT count(*) FROM shared_identifiers WHERE
        (same_associate AND NOT same_primary AND NOT same_enrollment
         AND different_location AND corroborated) IS NOT TRUE"""), "Review new identifier combinations")
    need(not scalar(db,"""SELECT count(*) FROM shared_identifiers s
        JOIN provider_periods a ON a.ccn=s.a JOIN provider_periods b ON b.ccn=s.b
        JOIN enrollments ea ON ea.ccn=s.a JOIN enrollments eb ON eb.ccn=s.b
        WHERE a.first_day<>b.first_day OR a.last_day<>b.last_day OR ea.legal<>eb.legal"""),
         "Shared name or period changed")
    result, = records(db,"""SELECT count(*) AS reports,count(DISTINCT ccn) AS providers,
        count(enrollment_id) AS enrolled,count(qies_record) AS qies,count(directory_record) AS directory,
        count(summary_record) AS summaries,countif(report<>summary_report) AS different_ids,
        countif(directory_agrees) AS same_directory_location FROM provider_periods""")
    result["shared_reports"] = scalar(db,"""SELECT count(*) FROM provider_periods
       WHERE ccn IN (SELECT a FROM shared_identifiers UNION SELECT b FROM shared_identifiers)""")
    result.update(records(db,"""SELECT count(DISTINCT npi) AS shared_npis, count(DISTINCT (a,b)) AS pairs,
        count(DISTINCT (a,b)) FILTER (shared_return) AS tax_pairs,
        count(match) AS registered_matches,countif(a_role<>b_role) AS mixed_roles
        FROM shared_identifiers""")[0])
    result.update(records(db,"""SELECT count(*) AS associate_groups,sum(n) AS associate_reports
        FROM (SELECT count(*) AS n FROM provider_periods WHERE associate IS NOT NULL
            GROUP BY associate,first_day,last_day HAVING count(DISTINCT ccn)>1)""")[0])
    result.update(records(db,"""SELECT count(*) AS tax_edges,count(DISTINCT report) AS tax_reports,
        countif(rule='reviewed') AS reviewed,countif(report_options>1) AS nonunique
        FROM tax_candidates""")[0])
    # Count connected components without treating common membership as equivalence.
    groups = []
    for a,b in db.execute("SELECT DISTINCT a,b FROM shared_identifiers").fetchall():
        group = {a,b}
        for old in groups.copy():
            if old & group:
                group.update(old)
                groups.remove(old)
        groups.append(group)
    result["groups"] = len(groups)
    need(result == dict(reports=6109,providers=6046,enrolled=5912,qies=5963,directory=5158,summaries=6109,
        different_ids=963,same_directory_location=4796,shared_reports=16,shared_npis=11,pairs=9,
        tax_pairs=6,registered_matches=8,mixed_roles=7,associate_groups=236,associate_reports=873,
        tax_edges=1821,tax_reports=1740,reviewed=12,nonunique=36,groups=7),
        "Provider population drift "+str(result))
    return result


def resolve_wages(db, parent):
    """A separate historical lookup. Never change the selected edition's identity checks."""
    wage = provider_wage.build(db)
    ids = {(s["ccn"],s["row"],s["first_day"],s["last_day"]) for s in parent["identity"]["puf_unmatched"]}
    cases = {(r["ccn"],r["history"][-1]["row"],r["early"]["first_day"],r["early"]["last_day"])
             for r in wage["cases"]}
    need(cases == ids and len(cases)==wage["count"],"Changed exception population")
    db.execute("""CREATE TABLE wage_lineage AS
        WITH links AS (
             SELECT ccn,first_day,last_day,puf_row,edition,report,
                    puf_benefits*100 AS benefits_cents,(puf_wages*100)::BIGINT AS wages_cents
             FROM identity_checks WHERE puf_row IS NOT NULL
             UNION ALL
             SELECT ccn,first_day,last_day,puf_row,'ctearly',early_report,benefits_cents,wages_cents
             FROM wage_exceptions
        )
        SELECT l.*,r.rpt_row,r.row5,r.row6,r.benefits*100 AS filed_benefits_cents,
               r.wages*100 AS filed_wages_cents,l.benefits_cents-r.benefits*100 AS benefit_delta_cents,
               l.wages_cents-r.wages*100 AS wage_delta_cents
        FROM links l JOIN wage_reports r USING (edition,report,ccn,first_day,last_day)""")
    n,unique_rows,ccns = db.execute("""SELECT count(*),count(DISTINCT puf_row),count(DISTINCT ccn)
        FROM wage_lineage""").fetchone()
    need(n==unique_rows==ccns==parent["identity"]["puf_rows"],"Untraced wage row or repeated match")
    amounts = db.execute("""SELECT sum(benefits_cents),sum(wages_cents) FROM wage_lineage""").fetchone()
    totals = db.execute("""SELECT sum(benefits_cents),sum(wages_cents) FROM (
        SELECT puf_benefits*100 AS benefits_cents,puf_wages*100 AS wages_cents
        FROM identity_checks WHERE puf_row IS NOT NULL UNION ALL
        SELECT benefits_cents,wages_cents FROM wage_exceptions)""").fetchone()
    need(amounts==totals, "Wage-file totals changed")
    wage["coverage"] = records(db,"""SELECT edition,count(*) AS reports,
        countif(benefit_delta_cents=0 AND wage_delta_cents=0) AS agree,
        countif(benefit_delta_cents<>0 OR wage_delta_cents<>0) AS differ
        FROM wage_lineage GROUP BY edition ORDER BY edition""")
    need([(r["edition"],r["reports"],r["agree"],r["differ"]) for r in wage["coverage"]]
         == [("ctearly",2,1,1),("hcris-2023",3005,2887,118)],"Review wage agreement")
    return wage


def build(db):
    db.execute("SET threads=1")
    warehouse,parent = medicare.attach(db,medicare.selected_id())
    sources = provider_sources.populate(db)
    for table,key in (("enrollments","enrollment_id"),("npi_links","enrollment_id,npi"),
                      ("provider_locations","source,source_row"),("tax_sites","oid,tid"),
                      ("reviews","ccn"),("system_listings","ccn")):
        unique(db,table,key)
    db.execute((ROOT/"warehouse/relationships.sql").read_text("utf8"))
    counts = reconcile(db)
    wage = resolve_wages(db,parent)
    # These sources are reused across the two checks. Store one receipt per physical file.
    seen = {}
    for source in sources+wage["sources"]:
        need(seen.setdefault(source["path"],source)["sha256"] == source["sha256"],"Mixed source editions")
    return dict(warehouse=warehouse,schema=1,engine=duckdb.__version__,counts=counts,
                sources=list(seen.values()),files={k:digest(k) for k in sorted(FILES)},
                wage=wage)


def validate(folder,key):
    manifest = json.loads((folder/"manifest.json").read_bytes())
    need(medicare.fingerprint(manifest)==key and set(manifest["tables"])==set(ORDER),
         "Provider identity manifest drift")
    for name,meta in manifest["tables"].items():
        path = folder/(name+".parquet")
        need(path.stat().st_size==meta["bytes"] and digest(path)==meta["sha256"],"Changed provider table "+name)
    return manifest


def attach(db, key=None):
    """Attach the selected relationship tables and the exact parent used to calculate them."""
    if key is None:
        key = json.loads((HOME/"selected.json").read_bytes())["id"]
    need(len(key)==16 and all(s in "0123456789abcdef" for s in key),"Invalid provider release")
    manifest = validate(HOME/key,key)
    medicare.attach(db,manifest["warehouse"])
    for table in ORDER:
        db.read_parquet(str(HOME/key/(table+".parquet"))).create_view(table)
    return key,manifest


def browser(info,key,view):
    data = dict(warehouse=info["warehouse"],release=key,counts=info["counts"],wage=info["wage"],**view,
                files={k:digest(k) for k in ("pipeline/relationship_view.py","site/relationships-rows.js")})
    data["id"] = sha256(serialize(data)).hexdigest()[:16]
    return {"relationships-data.js":b"window.POA_RELATIONSHIPS = "+serialize(data)+b";\n",
            "relationships-release.js":b"window.POA_PROVIDER_RELEASE = "+
                serialize(dict(id=key,view=data["id"],manifest=info))+b";\n"}


def run(select):
    HOME.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=HOME,prefix=".stage-") as stage:
        folder = Path(stage)/"candidate"
        folder.mkdir()
        with duckdb.connect() as db:
            info = build(db)
            info["tables"] = {t:medicare.export(db,folder,t,k) for t,k in ORDER.items()}
            key = medicare.fingerprint(info)
            assets = browser(info,key,relationship_view.project(db))
        capture.save(folder/"manifest.json",medicare.packed(info))
        validate(folder,key)
        dest = HOME/key
        if select and not dest.exists():
            folder.rename(dest)
        need(validate(dest,key)==info and medicare.selected_id()==info["warehouse"],"Mixed editions")
        for name,blob in assets.items():
            file = ROOT/"site"/name
            if select and (not file.exists() or file.read_bytes()!=blob):
                capture.save(file,blob,replace=True)
            need(file.read_bytes()==blob, "Unexpected "+name)
        pointer = HOME/"selected.json"
        payload = medicare.packed(dict(id=key))
        if select and (not pointer.exists() or pointer.read_bytes()!=payload):
            capture.save(pointer,payload,replace=True)
        need(pointer.read_bytes()==payload,"Changed provider selection")
        print(key,info["counts"])
        print(sum(t["bytes"] for t in info["tables"].values()),"Parquet bytes",
              sum(map(len,assets.values())),"browser bytes")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build",action="store_true")
    mode.add_argument("--verify",action="store_true")
    run(parser.parse_args().build)
