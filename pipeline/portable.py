"""Package a deterministic, local browser edition without originals or private workspaces."""
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile
import re
import posixpath
if __package__:
    from . import capture
else:
    import capture

ROOT=Path(__file__).resolve().parents[1]
PAGES="origins trace campus editions news explore proof reversals national profile integrity signals community events index history mission study transitions guide tracker".split()
ASSETS="""origins.css origins.js origins-data.js 340b-data.js phc4-data.js trace.css trace.js research-trace-data.js
campus.js campus.css campus-data.js editions.js editions.css persistence-data.js
geisinger-data.js news.js news-data.js news.css edition-ledger.js dashboard.js portfolio.css proof-data.js proof.js reversals.js
national-data.js national.css national.js national-ledger.js profile.css profile.js integrity.css integrity.js integrity-ledger.js integrity-data.js mark.svg favicon.svg signals.js signals.css community.js events.js watch-data.js context-data.js watch-ledger.js atlas.js common.js evidence.js explore.js history-data.js history.js mission-data.js
mission.css mission.js monitor.js opportunities.js panel-data.js panel.css providers.js release.js
roadmap.js sources.js states.js study-data.js study.css study.js style.css transitions.js us-map.js""".split()
DOCS="""origins phc4 340b research-trace agent-triage campus persistence geisinger news portfolio proof proof-network proof-state proof-public
national financial-monitor sensitivity revisions eastern-maine integrity ad-east muscogee kauai watch hcris_trace community leadership-events alias-audit benefit_history clinical_history delivery historical identity-reviews leadership
mission monitor npi outcomes ownership pay pay_history provisional qies runbook study study-plan
transition-plan transition-reviews transitions verification""".split()
AUDITS=["tests/"+n+".py" for n in ("audit_links","audit_mission","audit_study","audit_transitions","replay")]
HOME="""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Present on Admission: Standard Error</title>
<meta http-equiv="refresh" content="0; url=site/explore.html"></head><body>
<p><a href="site/explore.html">Open Present on Admission: Standard Error</a></p></body></html>"""
NOTE="""Present on Admission: Standard Error
A second opinion on U.S. healthcare data.
By Austin Fenerty

Extract the entire archive, then open START.html in a browser.
The site works offline. Source links to publishers require internet access.
This review copy contains interactive displays, research notes and source metadata.
Start in site/origins.html for Geisinger and site/trace.html to follow a reported number.
Compare campus financials in site/campus.html. Inspect revisions in site/editions.html.
Open site/events.html for reviewed roles and site/news.html for unverified leads.
Open site/proof.html for the external evidence and site/reversals.html for state comparisons.
The table of reports behind the state comparisons is in data/proof under the selected release.
The raw national files and analytical warehouses stay in the full workspace.
Case trace JSON contains selected public worksheet cells. The original archives stay in the full project.
The main study concerns changes in reporting. It cannot establish appointment dates.
"""
# On the compact copy the tracker retains original publication links and source hashes.
# Never present omitted downloads as available.
PORTABLE=r"""
(()=>{
 const clean=()=>{
  for(const a of document.querySelectorAll('a[href^="../data/"]')){
   if(a.pathname.endsWith("/monitor/financial.json")||a.pathname.endsWith("/manifest.json")||
      a.pathname.endsWith("/monitor/latest.json")||/(?:drivers|persistence|campus|comparisons)\.csv$/.test(a.pathname)||/\/monitor\/(?:news|triage|triage-simulation|agent-suggestion|agent-receipt)\.json$/.test(a.pathname))continue;
   const description=document.createElement("span");
   description.className="small";
   description.textContent=a.textContent+" (full project)";
   a.replaceWith(description);
  }
 };
 const note=document.createElement("p");
 note.className="note";
 note.textContent="This edition includes selected extracts. Original downloads and analytical warehouses stay in the full project.";
 document.querySelector("#main .intro").after(note);
 clean();
 const ledger=document.getElementById("annualLedger");
 if(ledger)new MutationObserver(clean).observe(ledger,{childList:true});
})();
"""


def assignment(name):
    return json.loads((ROOT/"site"/name).read_bytes().split(b" = ",1)[1][:-2])


def validate_proof(assets, proof, national):
    """Check the selected browser bytes against both manifests and their release lineage."""
    inputs=proof["inputs"]
    encoded=json.dumps(inputs,separators=(",",":"),ensure_ascii=False,allow_nan=False).replace("<",r"\u003c")
    if inputs["national"]!=national["id"] or sha256(encoded.encode()).hexdigest()[:16]!=proof["id"]:
        raise ValueError("Proof uses a different national screen or input set")
    base="data/proof/"+proof["id"]+"/"
    parent="data/national/"+national["id"]+"/"
    meta=json.loads(assets[base+"manifest.json"])
    screen=json.loads(assets[parent+"manifest.json"])
    if (meta["id"]!=proof["id"] or meta["inputs"]!=inputs or meta["reviews"]!=proof["review"]["counts"]
            or meta["documents"]!=proof["review"]["documents"]
            or meta["stats"]!=proof["stats"] or meta["thresholds"]!=proof["thresholds"]
            or screen["id"]!=national["id"] or screen["inputs"]!=national["inputs"]):
        raise ValueError("Investigation manifest does not match the displayed release")
    for name,expected in inputs["files"].items():
        if name not in assets or sha256(assets[name]).hexdigest()!=expected:
            raise ValueError("Proof input changed or missing: "+name)
    expected={"site/proof-data.js":meta["files"]["proof-data.js"],
              base+"drivers.csv":meta["files"]["drivers.csv"],
              "site/national-data.js":screen["files"][parent+"national-data.js"]}
    for prefix in national["prefixes"]:
        path="site/national/"+national["id"]+"/"+prefix+".js"
        expected[path]=screen["files"][path]
    for name,info in expected.items():
        data=assets[name]
        if len(data)!=info["bytes"] or sha256(data).hexdigest()!=info["sha256"]:
            raise ValueError("Investigation artifact changed: "+name)


def verify_additions(assets, national, proof, watch):
    """A portable build must contain the same reviewed outputs as the selected project."""
    def check(path, digest):
        if sha256(assets[path]).hexdigest()!=digest:raise ValueError("Changed release dependency "+path)
    for k in ("campus","persistence","geisinger"):
        obj=assignment(k+"-data.js")
        for path,digest in obj["inputs"]["files"].items():check(path,digest)
        if k=="geisinger":
            key=obj.pop("id")
            if (key!=sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()[:16]
                    or obj["inputs"]["watch"]!=watch["id"] or obj["inputs"]["atlas"]!=national["inputs"]["atlas"]):
                raise ValueError("Geisinger evidence mismatch")
            continue
        base="data/"+k+"/"+obj["id"]+"/"
        meta=json.loads(assets[base+"manifest.json"])
        if (obj["inputs"]["national"]!=national["id"] or meta["inputs"]!=obj["inputs"] or
                meta["id"]!=obj["id"] or k=="campus" and obj["inputs"]["proof"]!=proof["id"]):
            raise ValueError("Changed financial evidence")
        check(base+k+".csv",meta["files"][k+".csv"]["sha256"])
        check("site/"+k+"-data.js",meta["files"][k+"-data.js"]["sha256"])
    origins=assignment("origins-data.js")
    pa=assignment("phc4-data.js")
    sites=assignment("340b-data.js")
    trace=assignment("research-trace-data.js")
    for files in (origins["inputs"]["files"],sites["inputs"]["files"],pa["inputs"]):
        for path,digest in files.items():check(path,digest)
    check("config/research-trace.json",trace["config_sha256"])
    folder="data/origins/"+origins["id"]+"/"
    manifest=json.loads(assets[folder+"manifest.json"])
    if (manifest["id"]!=origins["id"] or manifest["inputs"]!=origins["inputs"]
            or trace["national"]!=national["id"] or origins["inputs"]["watch"]!=watch["id"]
            or any(origins["inputs"][k]!=assignment(k+"-data.js")["id"] for k in ("study","mission"))
            or origins["filing"]["oid"]!=pa["filing"]["oid"] or origins["filing"]["net"]!=pa["filing"]["benefit"]):
        raise ValueError("Mismatched origins, filing or research evidence")
    check("site/origins-data.js",manifest["files"]["origins-data.js"]["sha256"])
    check(folder+"comparisons.csv",manifest["files"]["comparisons.csv"]["sha256"])
    lock=json.loads(assets["config/news.lock.json"])
    if lock["id"]!=assignment("news-data.js")["id"]:raise ValueError("News selection")
    for path,meta in lock["files"].items():check(path,meta["sha256"])


def collect():
    national=json.loads((ROOT/"site/national-data.js").read_bytes().split(b"window.MOC_NATIONAL = ")[1][:-2])
    proof=assignment("proof-data.js")
    watch=assignment("watch-data.js")
    case=assignment("integrity-data.js")
    if (case["inputs"]["watch"]!=watch["id"] or national["inputs"]["case"]!=case["id"]
            or national["inputs"]["watch"]!=watch["id"] or proof["inputs"]["national"]!=national["id"]):
        raise ValueError("Case reports use a different financial screen")
    panel=assignment("panel-data.js")
    if watch["inputs"]["panel"]!=panel["id"] or watch["id"]!=assignment("context-data.js")["id"]:
        raise ValueError("Inconsistent investigations")
    atlas=assignment("release.js")
    study=assignment("study-data.js")
    mission=assignment("mission-data.js")
    if not (panel["inputs"]["study"]==study["id"] and study["inputs"]["mission"]==mission["id"]
            and study["inputs"]["atlas"]==atlas["id"] and national["inputs"]["atlas"]==atlas["id"]):
        raise ValueError("Inconsistent releases")
    pid=panel["id"]
    paths=["site/"+p+".html" for p in PAGES]+["site/"+p for p in ASSETS]
    companion={"README.md","workflows/monitor.yml","requirements.txt","requirements-study.txt",
               "pipeline/pay.py","pipeline/provisional.py"}
    paths+=sorted(companion)
    paths+=["config/geisinger.json","config/news.lock.json","config/news-notes.json","data/monitor/news.json",
            "workflows/news.yml"]
    extra_csv=set()
    paths+=["pipeline/portable.py","pipeline/capture.py"]
    folder="data/origins/"+assignment("origins-data.js")["id"]+"/"
    paths+=[folder+"manifest.json",folder+"comparisons.csv","config/origins.lock.json",
            "config/340b.lock.json","config/phc4.lock.json","config/research-trace.json"]
    extra_csv.add(folder+"comparisons.csv")
    paths+=["data/monitor/"+stem+".json" for stem in ("triage","triage-simulation","agent-suggestion","agent-receipt")]
    for name in ("campus","persistence","geisinger","news","origins","sites340b","phc4","research_trace","news_triage","agent_review"):
        paths+=["pipeline/"+name+".py","tests/test_"+name+".py"]
        if name in ("campus","persistence"):
            key=assignment(name+"-data.js")["id"]
            folder="data/"+name+"/"+key+"/"
            paths+=[folder+"manifest.json",folder+name+".csv"]
            extra_csv.add(folder+name+".csv")
    base="data/proof/"+proof["id"]+"/"
    paths+=[base+"manifest.json",base+"drivers.csv","pipeline/drivers.py","pipeline/proof.py",
            "tests/test_drivers.py","tests/test_proof.py"]
    paths+=sorted(p.relative_to(ROOT).as_posix() for p in ROOT.glob("config/proof*.json"))
    paths+=sorted(p.relative_to(ROOT).as_posix() for p in ROOT.glob("docs/proof*.md") if p.stem not in DOCS)
    nid=national["id"]
    paths+=["site/national/"+nid+"/"+prefix+".js" for prefix in national["prefixes"]]
    paths+=["data/national/"+nid+"/manifest.json","data/monitor/financial.json",
            "config/revisions.lock.json","config/eastern-maine.json","tests/test_national.py",
            "tests/test_sensitivity.py","tests/test_revisions.py","tests/test_financial_monitor.py"]
    paths+=["pipeline/"+s+".py" for s in ("national","statements","national_rules","revisions","sensitivity","financial_monitor")]
    paths+=["data/integrity/"+case["id"]+"/manifest.json","tests/test_integrity.py","data/raw/cases/trace.json",
            "config/ad-east.json","config/kauai.json","config/muscogee.json","config/case-archives.lock.json",
            "pipeline/case_trace.py","pipeline/integrity.py","pipeline/texas_survey.py"]
    paths+=["data/watch/"+watch["id"]+"/manifest.json","config/leadership-events.json",
            "pipeline/screen.sql","tests/test_watch.py"]
    paths+=["site/data/"+atlas["id"]+"/"+x for x in ["manifest.json","release.js"]+[str(y)+".js" for y in atlas["years"]]]
    paths+=["site/panel/"+pid+"/"+name+".js" for name in ["issuers",*"0123456789abcdef"]]
    paths+=["docs/"+d+".md" for d in DOCS]+["PLAN.md","data/monitor/latest.json"]
    paths+=["data/"+folder+"/"+key+"/manifest.json" for folder,key in (
        ("studies",study["id"]),("mission",mission["id"]),("panels",pid))]
    paths+=["config/"+s+".lock.json" for s in ("worksheet","hcris_trace","loma","community","cms","geography","nonprofit","narratives","systems","npi",
        "historical","provisional","pay","qies","outcomes","ownership","pay_history","benefit_history",
        "benefit_floors","clinical_history")]
    paths+=["config/identity-reviews.json","config/link-reviews.json","pipeline/reconcile.py","warehouse/checks.sql",
            "warehouse/reports.sql","warehouse/mission.sql"]+AUDITS
    paths+=["pipeline/"+s+".py" for s in ("watch","community","hcris_trace","worksheet","study","history","regression","cohort","leadership","benefit_history",
        "benefit_floors","clinical_history","pay_history","transitions","panel_links","panel","linkage","enrich")]
    assets={"START.html":HOME.encode(),"index.html":HOME.encode(),"READ ME.txt":NOTE.encode()}
    for name in paths:
        p=ROOT/name
        allowed=p.suffix in (".svg",".js",".html",".json",".md",".css",".py",".sql") or name==base+"drivers.csv" or name in extra_csv or name=="workflows/news.yml" or name in companion
        if p.resolve()!=p.absolute() or p.is_symlink() or not allowed:
            raise ValueError("Unexpected review artifact "+name)
        b=p.read_bytes()
        if re.search(rb"(?:[A-Z]:[/\\]Users[/\\]|file:/{3})", b, re.IGNORECASE):
            raise ValueError("Local-only path in "+name)
        if name.endswith(".md"):
            # Archive originals stay behind. Retain their relative locations in the research notes.
            b=re.sub(rb'\[([^\]\n]+)\]\((\.\./data/raw/[^)]+)\)',
                     lambda m:m[0] if m[2][3:].decode() in paths else
                     m[1]+b" (full project, `"+m[2][3:]+b"`)",b)
        assets[name]=b+(PORTABLE.encode() if name=="site/evidence.js" else b"")
    validate_proof(assets,proof,national)
    verify_additions(assets,national,proof,watch)
    for name,blob in assets.items():
        if name.endswith((".md",".html")):
            for url in re.findall(r'(?:href="|src="|\]\()([^"?#)]+)',blob.decode("utf8")):
                if "://" in url or url.startswith(("data:","mailto:")):continue
                target=posixpath.normpath(posixpath.join(posixpath.dirname(name),url))
                if target not in assets:raise ValueError(f"Missing local target in {name}: {url}")
    return pid,assets


def run():
    pid,assets=collect()
    hashes={name:sha256(value).hexdigest() for name,value in sorted(assets.items())}
    assets["checksums.json"]=json.dumps(hashes,indent=2).encode()
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as archive:
        for name,data in sorted(assets.items()):
            archive.writestr(zipfile.ZipInfo(name),data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    payload=buf.getvalue()
    file=ROOT/"data/delivery"/("poa-se-"+sha256(payload).hexdigest()[:12]+".zip")
    capture.save(file,payload)
    with zipfile.ZipFile(file) as check:
        if set(check.namelist())!=set(assets) or any(check.read(k)!=v for k,v in assets.items()):
            raise ValueError("Portable package did not round trip")
    print(file.name,len(payload),"bytes",len(assets),"entries",pid)
    return file


if __name__=="__main__":
    run()
