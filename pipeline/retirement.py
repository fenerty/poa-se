"""Build the national pension screen and distinguish audit evidence from rate sensitivities."""
import argparse
from hashlib import sha256

from pypdf import PdfReader

from pipeline import medicare, retirement_audits, retirement_plans, retirement_rates, retirement_screen
from pipeline.ancillary import serialize
from pipeline.investigations import ROOT, checked, digest, expect, load, need
from pipeline.wage_inputs import WageRun

LOCK="config/retirement.lock.json"
OUTPUT=ROOT/"site/retirement-data.js"
FILES=[LOCK,"config/worksheet.lock.json","config/connecticut.lock.json","config/wage.lock.json",
       "config/payments.lock.json","pipeline/retirement.py","pipeline/retirement_extract.py",
       "pipeline/retirement_screen.py","warehouse/retirement.sql","pipeline/retirement_audits.py",
       "pipeline/retirement_plans.py","pipeline/retirement_rates.py","pipeline/wage_floor.py",
       "pipeline/wage.py","pipeline/dempsey.py","pipeline/statements.py","pipeline/wage_inputs.py",
       "pipeline/medicare.py"]


def payroll(paths,ct,ledger):
    """Test whether the regular ARP formula alone can account for the next year's line 1."""
    audit=PdfReader(paths["jdh25"])
    def page(n):
        return " ".join(audit.pages[n-1].extract_text().split())
    expect(page(54),"JOHN DEMPSEY HOSPITAL","2025 AND 2024","Salaries and wages","295,034,052")
    expect(page(84),"Alternate Retirement Plan","employer must contribute 7% of eligible compensation",
           "employer must contribute 6.5% of eligible compensation")
    expect(page(85),"did not make any contributions","funded by the State")
    expect(page(92),"$88.6 million and $98.2 million","retirement and OPEB costs","administrative expenses")
    expect(" ".join(PdfReader(paths["arp"]).pages[0].extract_text().split()),"401(a)",
           "The State contributes 7% of your compensation","The State contributes 6.5% of your compensation")
    a=ct["case"]["next_year"]
    wages=a["salaries"][0]
    line=ledger[a["report"]]["dc"]
    need(wages+1==295034052 and line==a["state_retirement"][0]==88538653,"Payroll or retirement line")
    # Apply the higher tier to all salary dollars, ignoring participation and compensation limits.
    required,remainder=divmod(line*100,7)
    need(remainder==0 and required>wages and line<88550000,"ARP-only salary check")
    return dict(report=a["report"],salary=wages,audited=295034052,line1=line,rate_pct=[6.5,7],
                all_salary_cents=wages*7,required_salary=required,audit_pages=[54,84,85,92],
                note="A single-plan plausibility check. The difference is not an adjustment to eligible costs.")


def verify(run=None):
    run=run or WageRun()
    ct=run.connecticut
    warehouse=medicare.selected_id()
    need(warehouse==ct["warehouse"],"Mixed Medicare warehouse selections")
    lock=load(LOCK)
    borrowed={"t19","n19","ctearly","w27","t27","form","rule","jdh25"}
    paths={r["id"]:checked(r) for name in ("wage","connecticut")
           for r in load("config/"+name+".lock.json")["editions"] if r["id"] in borrowed}
    need(borrowed==paths.keys(),"Earlier wage files")
    for item in lock["editions"]:
        need(item["id"] not in paths,"Repeated retirement input")
        paths[item["id"]]=checked(item)
    screen=retirement_screen.verify(lock,paths,run.wage["floor"]["cn"]["states"])
    ledger=screen["ledger"]
    ct_peak,=[p for p in screen["peaks"] if p["strict"] and p["excess"]>=1000000 and p["pool"]]
    need(ct_peak["pool"]=="CT" and ct_peak["contributors"]==1 and ct_peak["aligned"] and
         ct_peak["excess"]==8468518 and ct_peak["report"]==ct["case"]["reports"][-1]["report"],
         "Check the sole large peak in FY27 rural groups")
    need(all(ledger[k]["benefits"]==ct["case"]["history"][i]["benefits"]
             for k,i in [("e793196",0),("830234",-1)]) and
         screen["prelim"][0]["report"]==ct_peak["following"] and
         ledger[ct_peak["following"]]["dc"]==ct["case"]["next_year"]["state_retirement"][0],
         "Dempsey report links")
    me,=[v for v in screen["shifted"] if v["ccn"]=="200009"]
    need(me["pool"]=="ME" and me["contributors"]==10 and me["aligned"] and
         me["benefit_delta"]==3381925 and ledger["e"+me["prev"]]["nonqualified"]==41722363 and
         ledger[me["report"]]["pension"]==36906216 and
         ledger[screen["prelim"][1]["report"]]["nonqualified"]==38368143,"Maine scope")
    need(warehouse==medicare.selected_id(),"Warehouse changed during the retirement replay")
    obj=dict(parent=ct["id"],warehouse=warehouse,sources=lock["editions"],files={f:digest(f) for f in FILES},
             audits=retirement_audits.verify(paths),screen=screen,maine=retirement_plans.verify(paths),
             payroll=payroll(paths,ct,ledger),
             ct=retirement_rates.verify(ct["case"],run.wage["floor"]["singles"],ct_peak["excess"]))
    obj["id"]=sha256(serialize(obj)).hexdigest()[:16]
    return obj


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    command=cli.add_mutually_exclusive_group(required=True)
    command.add_argument("--verify",action="store_true")
    command.add_argument("--build",action="store_true")
    options=cli.parse_args()
    result=verify()
    payload=b"window.POA_RETIREMENT = "+serialize(result)+b";\n"
    if options.build:
        OUTPUT.write_bytes(payload)
    need(OUTPUT.read_bytes()==payload,"Retirement evidence changed")
    print(result["id"],len(result["sources"]),len(payload),result["screen"]["windows"]["national"],
          result["audits"]["az"]["replay"]["elsewhere"],result["ct"]["threshold"]["peers"])
