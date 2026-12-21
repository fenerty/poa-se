"""Rebuild the Dempsey benefit bridge and a public use of FY2027 Table 2."""
import argparse
from decimal import Decimal as D
from hashlib import sha256
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline import dempsey, medicare, wage_replay
from pipeline.ancillary import serialize
from pipeline.investigations import ROOT, checked, digest, expect, load, need
from pipeline.wage import cents, table
from pipeline.wage_inputs import WageRun

LOCK="config/connecticut.lock.json"
OUTPUT=ROOT/"site/connecticut-data.js"
FILES=[LOCK,"pipeline/connecticut.py","pipeline/dempsey.py","pipeline/wage_replay.py",
       "pipeline/wage_inputs.py","pipeline/medicare.py","config/worksheet.lock.json","config/dsh-years.lock.json"]


def page(doc,n):
    return " ".join(doc.pages[n-1].extract_text().split())


def audit(paths,case):
    hospital=PdfReader(paths["jdh24"])
    packet=PdfReader(paths["jdh25"])
    expect(page(hospital,71),"Public Act 23-204","effective July 1, 2023","all retirement-related expenses")
    expect(page(hospital,55),"Alternate Retirement Plan","defined contribution","State of Connecticut covered")
    expect(page(hospital,56),"OPEB","paid by the State")
    expect(page(hospital,47),"55,514,986","43,644,786")
    expect(page(PdfReader(paths["ctstate"]),47),"July 1, 2023","State directly funds","Health Center")
    comp=PdfReader(paths["ctosc"])
    expect(page(comp,1),"OPEB are already built into","rates for retirement")
    expect(page(comp,4),"SERS Retirement Regular Employee","59.57%")
    expect(page(packet,67),"264,042,860","1,794,878","265,837,738","196,306,253")
    expect(page(packet,92),"2025 and 2024","$88.6 million and $98.2 million",
           "retirement and OPEB costs","includes administrative expenses")
    form=PdfReader(paths["form"])
    expect(page(form,12),"401k Employer Contributions","Qualified Defined Benefit Plan Cost",
           "PLAN ADMINISTRATIVE COSTS")
    rule=PdfReader(paths["rule"])
    expect(page(rule,95),"Line 4","qualified pension plan")
    expect(page(rule,96),"by or on behalf of the provider","plus the prior two cost reporting")
    expect(page(rule,97),"allocated share","3-year average")
    # Separate the audited accounting change from the measure reported for Medicare.
    expect(page(hospital,4),"$122.8 million","$33.4")
    expect(page(hospital,18),"264,042,860","196,168,993","89,392,316")
    movements=[43878,-58210998,54126531,27876506,28125609,70870731]
    expect(page(hospital,20),*[f"{n:,}" if n>0 else f"({-n:,})" for n in movements])
    need(all(r["salaries"][0]==264042862 for r in case["reports"]),"Salary cross-check")
    implied=case["bridge"]["implied"]
    line=case["reports"][-1]["state_retirement"][0]
    need(line==98153779 and implied-line==56358 and all(98150000<=x<98250000 for x in (line,implied)),
         "State funding rounding interval")
    next_year=case["next_year"]
    pension=next_year["cells"]["IVWG4"][0]
    need(next_year["state_retirement"][0]==next_year["cells"]["IVWG1"][0]==88538653
         and 3*pension==40744701,"Review following period")
    return dict(state_rounded=98200000,rounding=[98150000,98250000],difference=implied-line,
                movements=movements,reported=-89392316,excluding_entries=-89392316+sum(movements),
                comparison_total=3*pension)


def downstream(paths,wage):
    def text(key):
        return " ".join(paths[key].read_text("utf8").split())
    expect(text("prWage"),"14,547 hospital-years","2,213 hospitals","2,495 dosed","23,163",
           "Downloaded 2026-11-12","FY 2027: the CN","-0.0014 (0.0010)","clustered by hospital")
    expect(text("prCode"),r'2027: r"CMS-1849-CN Table 2\.txt"', "lab - 4", "ahw_cr_t",
           "years=(2016, 2023)", "0.005, 0.995")
    expect(text("prImpact"),"tacmiv","urgeo","impact{year}.csv")
    expect(text("prEval"),"Medicare low-wage boost","wage effect null","2026-11-12")
    expect(text("cleveland"),'datePublished":"2026-09-03',"0.8767 to 0.8812 for 20 of the 21")
    expect(text("bright"),"Final FY2027 Rate tables that were published by CMS on July 31, 2026")
    expect(text("medrates"),"$6,375.87 in Youngstown-Warren","[Table 3 CN]","retrieved Nov 14, 2026")
    expect(text("clinic"),"CLEVELAND CLINIC","0.8888 for FY 2027")
    with ZipFile(paths["t27"]) as archive:
        original=table(archive,"CN Table 2.txt")
        r,=[v for v in original if v[0]=="360180"]
        need(r[2:3]==["0.8767"] and r[5]=="0.8812","Check Cleveland comparison")
    fixed=next(v for v in wage["versions"]["examples"] if v["ccn"]=="360180")
    need(fixed["rate"]==8888 and fixed["impact"]=="0.8888","Cleveland correction")
    labor,other=map(D,wage["rates"]["base"]["2027"])
    amounts=[cents(labor*D(i)/10000+other) for i in (8812,8888)]
    need(amounts==[634360,637587],"Ohio published amount")
    return dict(before=8767,original=8812,revised=8888,amounts=amounts)


def inputs(prior):
    sources=load(LOCK)["editions"]
    required={"w27","t27","t24","p27","pre27","floor27pdf"}
    paths={s["id"]:checked(s) for s in prior["sources"] if s["id"] in required}
    need(paths.keys()==required,"Missing wage inputs")
    for s in sources:
        need(s["id"] not in paths,"Duplicate source identity")
        paths[s["id"]]=checked(s)
    return paths,sources


def verify(run=None):
    prior=(run or WageRun()).wage
    warehouse=medicare.selected_id()
    paths,sources=inputs(prior)
    controls=downstream(paths,prior)
    replay=wage_replay.verify(paths)
    case=dempsey.verify(paths)
    state=audit(paths,case)
    need([r["benefits"] for r in prior["ct"]["history"]]==[case["history"][i]["benefits"] for i in (0,2,5)],
         "Preliminary, proposed and corrected wage file lineage")
    need(warehouse==medicare.selected_id(),"Warehouse changed during the Connecticut replay")
    obj=dict(parent=prior["id"],warehouse=warehouse,sources=sources,files={k:digest(k) for k in FILES},
             case=case,state=state,controls=controls,replay=replay)
    obj["id"]=sha256(serialize(obj)).hexdigest()[:16]
    return obj


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    command=cli.add_mutually_exclusive_group(required=True)
    command.add_argument("--verify",action="store_true")
    command.add_argument("--build",action="store_true")
    options=cli.parse_args()
    obj=verify()
    data=b"window.POA_CT = "+serialize(obj)+b";\n"
    if options.build:
        OUTPUT.write_bytes(data)
    need(OUTPUT.read_bytes()==data,"Connecticut evidence changed")
    print(obj["id"],len(obj["sources"]),len(data),obj["case"]["bridge"],obj["replay"]["after"])
