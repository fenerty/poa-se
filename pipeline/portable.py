"""Package a deterministic, local browser edition without originals or private workspaces."""
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile
import re
import posixpath
if __package__:
    from . import maine_job_record
    from . import capture, catalog, datavibes, dbt_replay, claims_receipt, financial_receipt, inpatient_receipt, ledger_inputs, portfolio_inputs, study_replay, study_years, outpatient, benchmark, interval_replay, withdrawal, interval_join, roster, interval_width, hospital_studies, markup_study, workspace
else:
    import maine_job_record
    import capture, catalog, datavibes, dbt_replay, claims_receipt, financial_receipt, inpatient_receipt, ledger_inputs, portfolio_inputs, study_replay, study_years, outpatient, benchmark, interval_replay, withdrawal, interval_join, roster, interval_width, hospital_studies, markup_study, workspace

ROOT=Path(__file__).resolve().parents[1]
PAGES="library dashboard reconciliation relationships observatory dempsey retirement connecticut federal wage payments ancillary retained arizona staffing labor holy-family profitability california origins trace campus editions news explore proof reversals national profile integrity signals community events index history mission study transitions guide tracker".split()
ASSETS="""home.js home-figures.js lineage.js lineage-code.js lineage.css payment-cases.css home.css library.css library.js ledger-inputs.js reference.css reference.js reconciliation-release.js reconciliation-ledger.js reconciliation-data.js reconciliation.js reconciliation.css relationships-release.js relationships-ledger.js relationships-data.js relationships-rows.js relationships.js relationships.css medicare-release.js medicare-ledger.js observatory-data.js observatory-rows.js observatory.js observatory.css dempsey-data.js dempsey.js retirement-data.js retirement.js connecticut-data.js connecticut.js wage-data.js wage.js payments-data.js payments.js ancillary-data.js ancillary.js retained-data.js retained.js publication-data.js arizona.js staffing-data.js staffing.js staffing.css labor-data.js labor.js labor.css investigations-data.js investigations.js investigations.css community-lead.css community-lead.js origins-lead.js origins.css origins.js origins-data.js 340b-data.js phc4-data.js trace.css trace.js research-trace-data.js
campus.js campus.css campus-data.js editions.js editions.css persistence-data.js
geisinger-data.js news.js news-data.js news.css edition-ledger.js dashboard.js portfolio.css proof-data.js proof.js reversals.js
national-data.js national.css national.js national-ledger.js profile.css profile.js integrity.css integrity.js integrity-ledger.js integrity-data.js mark.svg favicon.svg signals.js signals.css community.js events.js watch-data.js context-data.js watch-ledger.js atlas.js common.js evidence.js explore.js history-data.js history.js mission-data.js
mission.css mission.js monitor.js opportunities.js panel-data.js panel.css providers.js release.js
roadmap.js sources.js states.js study-data.js study.css study.js style.css transitions.js us-map.js""".split()
DOCS="""project-history warehouse-readiness reconciliation relationships medicare dempsey retirement connecticut wage payments ancillary retained publication staffing labor investigations origins phc4 340b research-trace agent-triage campus persistence geisinger news portfolio proof proof-network proof-state proof-public
national financial-monitor sensitivity revisions eastern-maine integrity ad-east muscogee kauai watch hcris_trace community leadership-events alias-audit benefit_history clinical_history delivery historical identity-reviews leadership
mission monitor npi outcomes ownership pay pay_history provisional qies runbook study study-plan
transition-plan transition-reviews transitions verification""".split()
AUDITS=["tests/"+n+".py" for n in ("audit_links","audit_mission","audit_study","audit_transitions","replay")]
HOME="""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Present on Admission: Standard Error</title>
<meta http-equiv="refresh" content="0; url=site/financial.html"></head><body>
<p><a href="site/financial.html">Open Present on Admission: Standard Error</a></p></body></html>"""
NOTE="""Present on Admission: Standard Error
A second opinion on U.S. healthcare data.
By Austin P. Fenerty

Extract the entire archive, then open START.html in a browser.
The site works offline. Source links to publishers require internet access.
Compare the ranking with Maine’s accounts, then test an exclusion in the national dashboard.
Open Case studies at site/library.html to choose a question or search the full index.
Open site/observatory.html to trace a wage difference or site/dashboard.html for state comparisons.
Open site/financial.html to follow the shared financial warehouse from a dashboard to its source rows.
Open site/claims.html to compare inpatient volume, explore hospitals, and model Medicare reimbursement.
Open site/catalog.html to browse tables, trace their sources, and run read-only SQL offline.
Use https://apf.fyi/poa-se/site/catalog.html?mode=warehouse for the public DuckDB warehouse.
Choose Methods for assumptions or Sources & checks for source editions and checksums.
Earlier leadership studies and experimental analyses remain searchable in the research archive.

The raw national files and analytical warehouses stay in the full workspace.
Case trace JSON contains selected public worksheet cells. The original archives stay in the full project.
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
    for files in (origins["inputs"]["files"],sites["inputs"]["files"],pa["inputs"],trace["inputs"]["files"]):
        for path,digest in files.items():check(path,digest)
    check("config/research-trace.json",trace["config_sha256"])
    publication=assignment("publication-data.js")
    for path, digest in publication["files"].items():
        check(path,digest)
    audit_id=publication.pop("id")
    packed=json.dumps(publication,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    if audit_id!=sha256(packed.encode()).hexdigest()[:16] or publication["national"]!=national["id"]:
        raise ValueError("Changed publication audit")
    staffing=assignment("staffing-data.js")
    for path, digest in staffing["files"].items():
        check(path,digest)
    staffing_id=staffing.pop("id")
    packed=json.dumps(staffing,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    if staffing_id!=sha256(packed.encode()).hexdigest()[:16]:
        raise ValueError("Changed staffing edition")
    labor=assignment("labor-data.js")
    for path, digest in labor["files"].items():
        check(path,digest)
    labor_id=labor.pop("id")
    packed=json.dumps(labor,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    if labor_id!=sha256(packed.encode()).hexdigest()[:16]:
        raise ValueError("Changed labor edition")
    investigations=assignment("investigations-data.js")
    for path, digest in investigations["files"].items():
        check(path,digest)
    case_id=investigations.pop("id")
    packed=json.dumps(investigations,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    if (case_id!=sha256(packed.encode()).hexdigest()[:16] or investigations["national"]!=national["id"]
            or investigations["atlas"]!=assignment("release.js")["id"]):
        raise ValueError("Changed investigation edition")
    retained=assignment("retained-data.js")
    for path, digest in retained["files"].items():
        check(path,digest)
    retained_id=retained.pop("id")
    packed=json.dumps(retained,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    if (retained_id!=sha256(packed.encode()).hexdigest()[:16] or retained["publication"]!=audit_id
            or retained["investigations"]!=case_id):
        raise ValueError("Changed retained income audit")
    ancillary=assignment("ancillary-data.js")
    for path,digest in ancillary["files"].items():
        check(path,digest)
    ancillary_id=ancillary.pop("id")
    packed=json.dumps(ancillary,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    if (ancillary_id!=sha256(packed.encode()).hexdigest()[:16] or ancillary["publication"]!=audit_id
            or ancillary["retained"]!=retained_id):
        raise ValueError("Changed national charge review")
    payment=assignment("payments-data.js")
    for path,digest in payment["files"].items():
        check(path,digest)
    pay_id=payment.pop("id")
    packed=json.dumps(payment,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    if pay_id!=sha256(packed.encode()).hexdigest()[:16] or payment["parent"]!=ancillary_id:
        raise ValueError("Changed payment path")
    wage=assignment("wage-data.js")
    for path,digest in wage["files"].items():
        check(path,digest)
    wage_id=wage.pop("id")
    packed=json.dumps(wage,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    if wage_id!=sha256(packed.encode()).hexdigest()[:16] or wage["parent"]!=pay_id:
        raise ValueError("Changed wage investigation")
    ct=assignment("connecticut-data.js")
    for path,digest in ct["files"].items():
        check(path,digest)
    ct_id=ct.pop("id")
    packed=json.dumps(ct,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    if ct_id!=sha256(packed.encode()).hexdigest()[:16] or ct["parent"]!=wage_id:
        raise ValueError("Changed Connecticut follow-up")
    retirement=assignment("retirement-data.js")
    for path,digest in retirement["files"].items():
        check(path,digest)
    retirement_id=retirement.pop("id")
    packed=json.dumps(retirement,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    if retirement_id!=sha256(packed.encode()).hexdigest()[:16] or retirement["parent"]!=ct_id:
        raise ValueError("Changed national retirement screen")
    evidence=assignment("dempsey-data.js")
    for path,digest in evidence["files"].items():
        check(path,digest)
    evidence_id=evidence.pop("id")
    packed=json.dumps(evidence,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    if evidence_id!=sha256(packed.encode()).hexdigest()[:16] or evidence["parent"]!=retirement_id:
        raise ValueError("Changed Dempsey record comparison")
    warehouse=assignment("medicare-release.js")
    manifest=warehouse["manifest"]
    obs=assignment("observatory-data.js")
    for record in (manifest, obs):
        for path, expected in record["files"].items():
            check(path, expected)
    canonical=json.dumps(manifest, sort_keys=True, separators=(",",":"), allow_nan=False).encode()
    obs_id=obs.pop("id")
    compact=json.dumps(obs,allow_nan=False,separators=(",",":")).replace("<",r"\u003c").encode()
    if not (sha256(canonical).hexdigest()[:16]==warehouse["id"]==obs["warehouse"]==
            ct["warehouse"]==retirement["warehouse"] and obs["counts"]==manifest["counts"]
            and obs_id==sha256(compact).hexdigest()[:16]):
        raise ValueError("Inconsistent Medicare warehouse or Observatory")
    rel=assignment("relationships-release.js")
    detail=assignment("relationships-data.js")
    for record in (rel["manifest"], detail):
        for path, expected in record["files"].items():
            check(path,expected)
    canonical=json.dumps(rel["manifest"],sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    view=detail.pop("id")
    packed=json.dumps(detail,allow_nan=False,separators=(",",":")).replace("<",r"\u003c").encode()
    if not (sha256(canonical).hexdigest()[:16]==rel["id"]==detail["release"]
            and sha256(packed).hexdigest()[:16]==view==rel["view"]
            and rel["manifest"]["warehouse"]==detail["warehouse"]==warehouse["id"]
            and rel["manifest"]["counts"]==detail["counts"] and rel["manifest"]["wage"]==detail["wage"]):
        raise ValueError("Inconsistent provider relationships")
    rec=assignment("reconciliation-release.js")
    rows=assignment("reconciliation-data.js")
    for path,expected in rec["manifest"]["files"].items():
        check(path,expected)
    def fingerprint(obj):
        return sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()[:16]
    if not (rows.pop("id")==rec["id"]==fingerprint(rec["manifest"])
            and rec["manifest"]["evidence"]==fingerprint(rows)
            and rows["parent"]==rec["manifest"]["parent"]==rel["id"]
            and rec["manifest"]["warehouse"]==warehouse["id"]
            and rows["counts"]==rec["manifest"]["counts"]):
        raise ValueError("Inconsistent wage reconciliation")
    rank=trace["ranking"]
    atlas=assignment("release.js")
    if rank["atlas"]!=atlas["id"] or rank["summary"] not in atlas["editions"]:
        raise ValueError("Ranking uses a different cost-report edition")
    key=trace.pop("id")
    compact=json.dumps(trace,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    if key!=sha256(compact.encode()).hexdigest()[:16]:
        raise ValueError("Changed research trace")
    folder="data/origins/"+origins["id"]+"/"
    manifest=json.loads(assets[folder+"manifest.json"])
    if (manifest["id"]!=origins["id"] or manifest["inputs"]!=origins["inputs"]
            or trace["national"]!=national["id"] or origins["inputs"]["watch"]!=watch["id"]
            or any(origins["inputs"][k]!=assignment(k+"-data.js")["id"] for k in ("study","mission"))
            or origins["filing"]["oid"]!=pa["filing"]["oid"] or origins["filing"]["net"]!=pa["filing"]["benefit"]):
        raise ValueError("Mismatched origins, filing or research evidence")
    check("site/origins-data.js",manifest["files"]["origins-data.js"]["sha256"])
    check("site/origins-lead.js",manifest["files"]["origins-lead.js"]["sha256"])
    lead=assignment("origins-lead.js")
    if (any(lead[k]!=origins[k] for k in ("id","suppression","filing"))
            or lead["examples"]!={k:origins["examples"][k] for k in ("390006","390270")}
            or manifest["suppression"]!=origins["suppression"]):
        raise ValueError("Homepage differs from selected origins release")
    check(folder+"comparisons.csv",manifest["files"]["comparisons.csv"]["sha256"])
    lock=json.loads(assets["config/news.lock.json"])
    if lock["id"]!=assignment("news-data.js")["id"]:raise ValueError("News selection")
    for path,meta in lock["files"].items():check(path,meta["sha256"])


def reject_local_paths(name, data):
    if re.search(rb"(?:[A-Z]:[/\\]Users[/\\]|file:/{3})", data, re.IGNORECASE):
        raise ValueError("Local-only path in "+name)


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
    companion={"README.md","docs/medicare-lineage.png","workflows/monitor.yml","requirements.txt","requirements-study.txt","requirements-audit.txt","tests/check-site.cjs",
               "tests/warehouse-browser.cjs","tests/national-metrics.cjs","tests/medallion.cjs","tests/datavibes-smoke.cjs","tests/maine-job.cjs",
               "site/vendor/dm-sans-latin.woff2","site/vendor/dm-mono-latin.woff2",
               "pipeline/pay.py","pipeline/provisional.py"}
    paths+=sorted(companion)
    paths+=["config/geisinger.json","config/news.lock.json","config/news-notes.json","data/monitor/news.json",
            "workflows/news.yml"]
    extra_csv=set()
    for name in ("reconciliation","wage_cells","uw_wage","wage_related"):
        paths+=["pipeline/"+name+".py","tests/test_"+name+".py"]
    paths+=["pipeline/portfolio_inputs.py","tests/test_portfolio_inputs.py","pipeline/ledger_inputs.py","tests/test_ledger_inputs.py"]
    paths+=["pipeline/wage_bridge.py","pipeline/wage_transition.py"]
    paths+=["config/provider-reviews.json","pipeline/provider_sources.py","pipeline/relationships.py",
            "pipeline/provider_wage.py","pipeline/relationship_view.py","pipeline/qies.py","pipeline/systems.py",
            "warehouse/relationships.sql","tests/test_relationships.py","tests/test_provider_wage.py"]
    paths+=["pipeline/medicare.py","pipeline/medicare_identity.py","pipeline/observatory.py",
            "pipeline/wage_inputs.py","pipeline/npi.py","pipeline/ownership.py",
            "warehouse/medicare.sql","warehouse/wage_comparison.sql","tests/test_medicare.py",
            "tests/test_medicare_identity.py","tests/test_wage_inputs.py"]
    paths+=["config/dempsey.lock.json","pipeline/dempsey_records.py","pipeline/dempsey_mac.py",
            "pipeline/dempsey_ohs.py","pipeline/dempsey_state.py","tests/test_dempsey_records.py"]
    paths+=["config/retirement.lock.json","pipeline/retirement.py","pipeline/retirement_extract.py",
            "pipeline/retirement_screen.py","warehouse/retirement.sql","pipeline/retirement_rates.py",
            "pipeline/retirement_plans.py","pipeline/retirement_audits.py","tests/test_retirement.py"]
    paths+=["config/connecticut.lock.json","pipeline/connecticut.py","pipeline/dempsey.py",
            "pipeline/wage_replay.py","tests/test_connecticut.py"]
    paths+=["config/"+k+".lock.json" for k in ("wage","wage-case","wage-floor","wage-precedents")]
    for name in ("wage","wage_case","wage_floor","wage_precedents"):
        paths+=["pipeline/"+name+".py","tests/test_"+name+".py"]
    paths+=["config/"+k+".lock.json" for k in ("payments","rates","dsh-years","aspirus-proof")]
    for name in ("payment_path","rates","dsh_years","aspirus_proof"):
        paths+=["pipeline/"+name+".py","tests/test_"+name+".py"]
    paths+=["config/ancillary.lock.json","pipeline/ancillary.py","pipeline/ancillary_extract.py",
            "pipeline/ancillary_screen.py","warehouse/ancillary.sql","pipeline/digit_audit.py",
            "pipeline/aspirus.py","pipeline/duluth.py","pipeline/dsh_charge.py",
            "tests/test_ancillary.py","tests/test_digit_audit.py"]
    paths+=["config/retained.lock.json","pipeline/retained.py","pipeline/hendrick.py","tests/test_retained.py"]
    paths+=["pipeline/portable.py","pipeline/capture.py","config/publication.lock.json",
            "warehouse/publication.sql","pipeline/publication.py","tests/test_publication.py"]
    folder="data/origins/"+assignment("origins-data.js")["id"]+"/"
    paths+=[folder+"manifest.json",folder+"comparisons.csv","config/origins.lock.json",
            "config/pe-staffing.lock.json","pipeline/pe_models.py","pipeline/pe_followup.py",
            "config/labor.lock.json","config/investigations.lock.json","config/340b.lock.json","config/phc4.lock.json","config/research-trace.json"]
    extra_csv.add(folder+"comparisons.csv")
    paths+=["data/monitor/"+stem+".json" for stem in ("triage","triage-simulation","agent-suggestion","agent-receipt")]
    for name in ("campus","persistence","geisinger","news","origins","sites340b","phc4","research_trace","investigations","staffing","labor","holy_family","news_triage","agent_review"):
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
    paths+=["site/stack-guide.css","site/stack-guide.js"]
    paths+=[maine_job_record.OUTPUT,"site/maine-job.js","site/maine-job.css","site/maine-job-sql.js",
            "pipeline/maine_job_record.py","tests/test_maine_job_record.py","tests/test_maine_job.py"]
    paths+=["site/paired.html","site/paired.css","site/paired.js","site/paired-story.js","site/paired-evidence.js"]
    paths+=["site/filing-trace.js","site/filing-trace.css",datavibes.JS,datavibes.CSS,datavibes.LOCK,"pipeline/datavibes.py","site/datavibes.css"]
    paths+=["site/financial.html","site/financial.js","site/financial.css","site/financial-release.js",
            "docs/financial.md","tests/test_warehouse_readiness.py"]
    # The landing page uses ten ranking records from the briefing. Only the
    # workspace loads the full browser extract. No private DuckDB session,
    # temporary database, or local service metadata belongs in this list.
    paths+=["site/theme.js","site/theme.css","site/archive-theme.css","site/datavibes.svg",
            "site/medallion.js","site/vendor/dm-sans-license.md","site/vendor/dm-mono-license.md",
            "site/catalog.html","site/catalog.css","site/catalog.js","site/catalog-engine.js",
            "site/launchpad.js","site/offline-metrics.js","site/workspace.js","site/workspace.css",
            workspace.OUTPUT,"pipeline/workspace.py",
            catalog.OUTPUT,"site/vendor/sql-wasm-inline.js","site/vendor/sql-js-license.md",
            "docs/catalog.md","pipeline/catalog.py","tests/test_catalog.py"]
    # Include the publication contract for review. The Pages builder alone
    # supplies the hosting marker, Wasm dependencies, and Parquet files.
    paths+=["site/duckdb.js","site/warehouse-client.js","site/warehouse-metrics.js","site/national-metrics.js",
            "pipeline/pages.py","pipeline/public_warehouse.py","pipeline/duckdb_wasm.py",
            "tests/test_pages.py","tests/test_public_warehouse.py","tests/test_warehouse_metrics.py",
            "docs/public-fields.md"]
    paths+=["pipeline/"+module+".py" for module in
            ("financial","financial_silver","financial_gold","financial_research","financial_view","financial_receipt")]
    paths+=["tests/test_"+module+".py" for module in
            ("financial","financial_silver","financial_gold","financial_research")]
    paths+=["warehouse/financial_"+part+".sql" for part in ("coverage","silver","gold","research","views")]
    # Ship only the small verified briefing, SQL and receipts. Neither the
    # original CMS extracts nor local Parquet releases travel with the site.
    # Only reviewed display projections and the two offline dbt configuration
    # files travel. Original CSVs, archives, and warehouse tables stay local.
    history=inpatient_receipt.decode((ROOT/"site/inpatient-release.js").read_bytes())
    dbt_config=("dbt/dbt_project.yml","dbt/profiles.yml")
    # Include the reviewed statement as source. Only Pages loads it, since
    # the ZIP has neither the warehouse projection nor the DuckDB engine.
    paths += [dbt_replay.OUTPUT,"pipeline/dbt_replay.py","tests/test_dbt_replay.py","tests/test_datavibes.py"]
    paths += ["pipeline/datavibes_import.py","pipeline/datavibes_release.py",
              "tests/test_datavibes_import.py","tests/test_datavibes_release.py"]
    paths+=["site/inpatient-release.js","config/inpatient-history.lock.json","config/claims-legacy.lock.json",
            "pipeline/inpatient.py","pipeline/inpatient_capture.py","pipeline/inpatient_receipt.py",
            "pipeline/claims_legacy.py","warehouse/inpatient_history.sql","warehouse/inpatient_research.sql",
            "warehouse/claims_legacy.sql","docs/inpatient-history.md","docs/claims-legacy.md",
            "docs/claims-research.md","tests/test_inpatient.py","tests/test_claims_legacy.py",
            "dbt/README.md","dbt/models/maine_revenue.sql","dbt/tests/maine_worksheet.sql",*dbt_config]
    paths+=[path for path,_ in inpatient_receipt.shards(history["manifest"])]
    paths+=[study_replay.OUTPUT,"site/study-replay.js","site/state-mix.js","pipeline/study_replay.py","tests/test_study_replay.py"]
    # The two new chapters share the pinned Parquet releases. Their small
    # display rows and the actual SQL are also available to offline readers.
    paths+=["site/hospital-stories.js","site/hospital-stories.css","site/hospital-studies-data.js",
            "warehouse/bayonne.sql","warehouse/hospital_income.sql","pipeline/hospital_studies.py",
            "tests/test_hospital_studies.py","config/hospital-studies.sha256","docs/hospital-studies.md",
            "site/markup-data.js","warehouse/markup_study.sql","pipeline/markup_study.py",
            "config/worksheet.lock.json","config/markup-crosswalk.json","config/markup-study.sha256","tests/test_markup_study.py","docs/markup-study.md"]
    paths+=[interval_width.OUTPUT,interval_width.MODEL,interval_width.RECEIPT,
            "pipeline/interval_width.py","docs/interval-width.md","tests/test_interval_width.py"]
    paths+=[roster.OUTPUT,roster.MODEL,"pipeline/roster.py","docs/roster.md",
            "tests/test_roster.py","tests/roster.R"]
    paths+=[interval_join.OUTPUT,interval_join.MODEL,"pipeline/interval_join.py","docs/interval-join.md",
            "tests/test_interval_join.py","tests/interval_join.R"]
    paths+=[withdrawal.OUTPUT,"site/withdrawal.js","warehouse/withdrawal_replay.sql","pipeline/withdrawal.py",
            "pipeline/withdrawal_order.py","docs/withdrawal.md","docs/withdrawal-order.md","docs/edac.md",
            "tests/test_withdrawal.py","tests/test_withdrawal_order.py","tests/test_withdrawal_days.py"]
    paths+=[interval_replay.OUTPUT,"warehouse/interval_replay.sql","pipeline/interval_replay.py",
            "pipeline/interval_order.py","docs/interval-order.md","tests/test_interval_replay.py",
            "tests/test_interval_order.py"]
    paths+=[benchmark.OUTPUT,"site/checks.js","pipeline/benchmark.py","pipeline/geography.py","pipeline/enrollment.py",
            "warehouse/medicare_checks.sql","config/benchmark.lock.json","config/medicare-geography.lock.json",
            "config/enrollment.lock.json","docs/benchmark.md","docs/geography.md","docs/enrollment.md",
            "tests/test_benchmark.py","tests/test_geography.py","tests/test_enrollment.py"]
    paths+=[outpatient.OUTPUT,"site/outpatient.js","pipeline/outpatient.py","pipeline/psps.py",
            "warehouse/joint_activity.sql","config/outpatient.lock.json","config/psps.lock.json",
            "docs/outpatient-sources.md","docs/psps.md","tests/test_outpatient.py","tests/test_psps.py"]
    paths+=[study_years.OUTPUT,"site/study-years.js","pipeline/study_years.py","tests/test_study_years.py"]
    paths+=["site/claims.html","site/claims.js","site/claims.css","site/claims-release.js",
            "docs/claims.md","docs/claims-methods.md","config/claims-provider.lock.json",
            "config/claims-service.lock.json","pipeline/claims.py","pipeline/claims_view.py",
            "pipeline/claims_receipt.py","tests/test_claims.py"]
    for part in ("origins","service","payment","bridge"):
        paths+=["pipeline/claims_"+part+".py","warehouse/claims_"+part+".sql",
                "tests/test_claims_"+part+".py"]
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
        allowed=name in (interval_join.MODEL,"tests/interval_join.R",roster.MODEL,"tests/roster.R",interval_width.MODEL,interval_width.RECEIPT,
                         "config/hospital-studies.sha256","config/markup-study.sha256") or p.suffix in (".svg",".js",".html",".json",".md",".css",".py",".sql") or name==base+"drivers.csv" or name in extra_csv or name=="workflows/news.yml" or name in dbt_config or name in companion
        if p.resolve()!=p.absolute() or p.is_symlink() or not allowed:
            raise ValueError("Unexpected review artifact "+name)
        b=p.read_bytes()
        reject_local_paths(name, b)
        if name.endswith(".md"):
            # Archive originals stay behind. Retain their relative locations in the research notes.
            b=re.sub(rb'\[([^\]\n]+)\]\((\.\./data/raw/[^)]+)\)',
                     lambda m:m[0] if m[2][3:].decode() in paths else
                     m[1]+b" (full project, `"+m[2][3:]+b"`)",b)
        assets[name]=b+(PORTABLE.encode() if name=="site/evidence.js" else b"")
    ledger_inputs.verify(assets["site/ledger-inputs.js"],mission,study,panel,atlas["id"])
    portfolio_inputs.verify(assets,assignment,national)
    parent=financial_receipt.verify_portable(assets, dict(atlas=atlas["id"], national=national["id"],
                                                          medicare=assignment("medicare-release.js")["id"]))
    claims_parent=claims_receipt.verify_portable(assets, parent)
    inpatient_receipt.verify_portable(assets, claims_parent)
    study_replay.verify_public(assets)
    study_years.verify_public(assets)
    outpatient.verify_public(assets)
    benchmark.verify_public(assets)
    interval_replay.verify_public(assets)
    withdrawal.verify_public(assets)
    interval_join.verify_public(assets)
    roster.verify_public(assets)
    interval_width.verify_public(assets)
    hospital_studies.verify_public(assets)
    markup_study.verify_public(assets)
    catalog.verify_public(assets)
    workspace.verify_public(assets)
    datavibes.verify_public(assets)
    dbt_replay.verify_public(assets)
    maine_job_record.verify_public(assets)
    for path, digest in {
        # @databricks/design-system 2.0.21, dist/assets/fonts/dm-sans/
        # DMSans-variable.woff2. Its embedded copyright and OFL link match
        # the Google Fonts license at ofl/dmsans/OFL.txt included below.
        "site/vendor/dm-sans-latin.woff2": "177628e7287755e9c42cb9adcee0d7b59183e2c1c9480a047005b39d806089c2",
        "site/vendor/dm-sans-license.md": "7ec15e79c59bc14b86436a17e5eb7926b46cbcaeb08e1a7e6c110b415e6eb2a2",
        # @fontsource/dm-mono 5.3.1, files/dm-mono-latin-400-normal.woff2
        # and its OFL 1.1 LICENSE. Ship both original files in every edition.
        "site/vendor/dm-mono-latin.woff2": "e1896b13b2b1bb112fac2f9571bd6c40e118746e77a4511edbf43fbb41bf3e1e",
        "site/vendor/dm-mono-license.md": "d2766c396a8534cba53340f8af2037749b6a0a1dd3587348c917a70e779d2e32",
        "site/vendor/sql-wasm-inline.js": "b2e4d04078fbf750e1d8d4b5b1a6e8e704aa770b88ff2a9a424838ba4ae95259",
        "site/vendor/sql-js-license.md": "60a3f6e4d7b29b4321359e683b36cf198d24f58e24582070f56e6fa89d5ee2be"
    }.items():
        if sha256(assets[path]).hexdigest()!=digest:
            raise ValueError("Unexpected bundled asset or license for "+path)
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
