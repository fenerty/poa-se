"""Reconcile the original hospital reports to the versions used to set Medicare rates."""
import argparse
import csv
from decimal import Decimal as D
from hashlib import sha256
from io import BytesIO, StringIO
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline import dempsey, dempsey_mac, dempsey_ohs, dempsey_state
from pipeline.ancillary import serialize
from pipeline.investigations import ROOT, checked, digest, expect, load, need
from pipeline.wage_inputs import WageRun
from pipeline.retirement_rates import exposure
from pipeline.wage import index

LOCK="config/dempsey.lock.json"
OUTPUT=ROOT/"site/dempsey-data.js"
FILES=[LOCK,"pipeline/dempsey_records.py","pipeline/dempsey_mac.py","pipeline/dempsey_ohs.py",
       "pipeline/dempsey_state.py","pipeline/dempsey.py","pipeline/retirement_rates.py","pipeline/wage.py",
       "config/worksheet.lock.json","config/connecticut.lock.json","config/dsh-years.lock.json",
       "config/retirement.lock.json","config/wage.lock.json","pipeline/wage_inputs.py"]


def sources():
    borrowed={"ctearly","ctjan","ctapr","jdh24","jdh25","ctosc","dshPools27","rule",
              "pre27","p27","w27","w28"}
    paths={s["id"]:checked(s) for n in ("connecticut","wage","retirement","dsh-years")
           for s in load("config/"+n+".lock.json")["editions"] if s["id"] in borrowed}
    need(paths.keys()==borrowed,"Dempsey parent sources")
    meta,=[s for s in load("config/worksheet.lock.json")["editions"] if s["year"]==2023]
    paths["current"]=checked(meta)
    receipts=load(LOCK)["editions"]
    for r in receipts:
        k=r["id"]
        need(k not in paths,"Duplicate receipt")
        paths[k]=checked(r)
    return paths,receipts


def coordinates(path,report):
    """Keep actual Alpha labels and numeric rows. The same letter can mean different things by year."""
    result={}
    with ZipFile(path) as z:
        for kind in ("alpha","nmrc"):
            with z.open(dempsey._member(z,"_"+kind+".csv")) as src:
                prefix=(report+",A600").encode()
                tail=b""
                previous=0
                while True:
                    data=src.read(4194304)
                    block,_,tail=(tail+data).rpartition(b"\n") if data else (tail,b"",b"")
                    if prefix in block:
                        for n,line in enumerate(block.splitlines(),previous+1):
                            if not line.startswith(prefix):
                                continue
                            _,sheet,r,c,value=line.decode("latin1").strip().split(",",4)
                            if sheet in ("A6000Q0","A600WI0","A600WJ0"):
                                cells=result.setdefault(sheet,{}).setdefault(kind,{})
                                key=(int(r),int(c))
                                need(key not in cells,"Repeated A-6 coordinate")
                                cells[key]=(n,value)
                    if not data:
                        break
                    previous+=block.count(b"\n")+1
    return result


def reclasses(paths,case):
    initial=coordinates(paths["ctearly"],"793196")
    later=coordinates(paths["current"],"830234")
    need(set(initial)=={"A6000Q0"} and set(later)=={"A6000Q0","A600WI0","A600WJ0"},"A-6 groups")
    for kind,old in initial["A6000Q0"].items():
        project=lambda rows:{k:v[1] for k,v in rows.items()}
        need(project(old)==project(later["A6000Q0"][kind]),"A-6 Q changed")
    out={}
    for key,code,label,count in (("A6000Q0","Q","RECL IN-KIND RETIREMENT COST TO A&G",45),
                                 ("A600WI0","WI","WAGE INDEX",46),("A600WJ0","WJ","WAGE INDEX",4)):
        alpha,nmrc=(later[key][s] for s in ("alpha","nmrc"))
        def span(cells):
            seq=sorted(t[0] for t in cells.values())
            need(seq==list(range(seq[0],seq[-1]+1)),"Non-contiguous row range")
            return [seq[0],seq[-1]]
        # WI skips line 38. Join actual line numbers instead of renumbering them.
        lines=sorted({r//100 for r,c in alpha})
        need(len(alpha)==count*2 and len(lines)==count and {i*100 for i in lines}|{50000}==
             {r for r,c in nmrc} and all(alpha[j*100,0][1]==label and alpha[j*100,100][1]==code
             for j in lines),"A-6 reclassification labels")
        def val(i,c):
            return nmrc.get((i*100,c*100),(None,"0"))[1]
        columns=[4,5,8,9]
        totals=[sum(int(val(j,c)) for j in lines) for c in columns]
        need(totals==[int(val(500,c)) for c in columns] and sum(totals[:2])==sum(totals[2:]),"A-6 balancing")
        out[code]=dict(alpha=span(alpha),numeric=span(nmrc),rows=count,totals=totals,label=label)
        if code=="WJ":
            transfers=[dict(to=val(i,3),amount=int(val(i,4)),origin=val(i,7)) for i in range(1,5)]
            need(all(v["origin"]=="5.06" and v["amount"]==int(val(i,8))
                     for i,v in enumerate(transfers,1)),"WJ transfers")
            need([v["to"] for v in transfers]==["7","8","9","16"],"WJ cost centers")
            out[code]["transfers"]=transfers
    need(out["Q"]["totals"]==[0,93291538,0,93291538] and
         out["WJ"]["totals"]==[5012879,0,5012879,0],"Q and WJ totals")
    early,late=[row["cells"] for row in case["reports"]]
    t=out["WI"]["totals"]
    need(t[0]-t[2]==late["IIWG1"][0]-early["IIWG1"][0]==55723,"Salary reclassification")
    return out


def wage_sources(paths,reports):
    # Public S-3 files do not expose individual retirement lines. Verify the totals they do carry.
    matches=[]
    for y,keys in [(2022,("jdpre25","jdcn25")),(2023,("jdpre26","jdcn26")),
                   (2024,("pre27","w27")),(2025,("w28",))]:
        for j,key in enumerate(keys):
            with ZipFile(paths[key]) as z:
                if key in ("jdcn25","w27"):
                    data=z.read(dempsey._member(z,"Correction Notice Wage Index PUFs.zip"))
                    with ZipFile(BytesIO(data)) as nested:
                        text=nested.read(dempsey._member(nested,"S-3 Data PUF.txt"))
                else:
                    text=z.read(dempsey._member(z,"S-3 Data PUF.txt"))
            reader=csv.DictReader(StringIO(text.decode("cp1252").replace("\r","")),delimiter="\t")
            n,r=next_unique(reader)
            filing=reports[y-2022]
            basis=filing["latest"] if j else filing
            need((r["FYB"],r["FYE"])==(str(y-1)+"0701",str(y)+"0630") and
                 all(f"IVWG{i}" not in r for i in (1,4)),"Wrong PUF scope")
            pair=[int(r[k]) for k in ("IIIWG5","IIIWG6")]
            need(pair==[basis["benefits"],basis["wages"]],"Wage filing totals "+key)
            matches.append(dict(ending=y,fy=y+3,source=key,revised=bool(j),row=n,
                                created=r["FC_DATE"],benefits=pair[0],wages=pair[1]))
    need([m["row"] for m in matches[:4]]==[546,526,541,530],"Earlier PUF locators")
    return matches


def next_unique(reader):
    target,=[(n,r) for n,r in enumerate(reader,2) if r.get("PROV")==dempsey.CCN]
    return target


def schedules(paths,ohs,state):
    d23,d24,d25=[PdfReader(paths[k]) for k in ("audit23","jdh24","jdh25")]
    def page(doc,n):
        return " ".join(doc.pages[n-1].extract_text().split())
    expect(page(d23,50),"Total Hospital SERS contributions","55,514,986","43,644,786","36,809,634")
    expect(page(d23,57),"ARP were approximately $10.1 million and $8.4 million")
    expect(page(d24,47),"Total Hospital payroll covered by SERS","136,452,110","55,514,986","43,644,786")
    expect(page(d24,71),"Contractually required contributions","55,515","43,645","State covers all retirement")
    expect(page(d25,81),"State assumed responsibility","Hospital did not make any payments to SERS or TRS")
    expect(page(d25,97),"Contractually required contributions $ - $ - $ 55,515 $ 43,645")
    expect(page(d25,99),"OPEB CONTRIBUTIONS","31,656","23,549")
    expect(page(PdfReader(paths["swcap24"]),3),"59.57%","12.23%","30.55%")
    expect(page(PdfReader(paths["rule"]),97),"each year of the 3-year average","applied consistently over time")
    _,prior,base,following=ohs["reports"]
    paid=[36809634,43644786,55514986]
    anchor=sum(paid[1:])
    required=3*base["latest"]["line4"]-anchor
    residual=3*base["line4"]-anchor
    need((required,residual)==(56373158,-32518264),"Conditional SERS comparison")
    minimum=base["latest"]["line4"]-prior["latest"]["line4"]
    need(minimum==22050085 and minimum-following["line4"]==ohs["latest_gap"],"Endpoint sensitivity")
    arp=state["years"]["2025"]["arp_positive_cents"]
    need(arp==2774813996 and following["line1"]*100-arp==6079051304,"Agency scope check")
    return dict(sers=paid,prior_two=anchor,implied_original=residual,implied_later=required,
                three_year_mean=sum(paid)//3,covered=136452110,following_threshold=minimum,
                excess_over_agency_arp_cents=following["line1"]*100-arp)


def impact(paths,case,retirement):
    # These prices hold the FY2027 geography, survey, wage denominator and normalization fixed.
    _,first,last,_,_=dempsey._read(paths)
    filed=dempsey._price(first,int(first["IIIWG5"]),case["factors"])
    revised=dempsey._price(last,int(last["IIIWG5"]),case["factors"])
    need(filed["floor"]=="1.1697" and revised==case["revised"] and index(filed["floor"])>10626,
         "FY27 price and competing variants")
    existing=retirement["ct"]
    check=exposure(existing["records"],D(existing["labor_cents"])/100,dempsey.CCN,
                   index(revised["floor"]),filed,revised["benefits"]-filed["benefits"])
    need(check["all"]==existing["all"] and check["peers"]==existing["peers"] and
         all(a["before"]==b["before"] for a,b in zip(check["records"],existing["records"])),
         "Same provider protections for both starting points")
    return dict(filed=filed,revised=revised,benefit_only=case["scenario"],all=check["all"],
                peers=check["peers"],outcomes=check["outcomes"],without_special=check["no_hsp"])


def verify(run=None):
    run=run or WageRun()
    retirement=run.retirement
    case=run.connecticut["case"]
    paths,receipts=sources()
    for term in ["wage","cost","sers","pension"]:
        s=paths["uc"+term]
        expect(s.read_text("utf8"),"Nothing Found","Public Records at UConn")
    expect(paths["ucrecords"].read_text("utf8"),"publicrecords@uconn.edu","logged and posted publicly")
    ohs=dempsey_ohs.verify(paths,retirement["screen"]["ledger"])
    state=dempsey_state.verify(paths)
    mac=dempsey_mac.verify(paths)
    cross=wage_sources(paths,ohs["reports"])
    need(mac["s3"][1]["benefits"]==cross[5]["benefits"]==case["revised"]["benefits"],"April benefit tie")
    obj=dict(parent=retirement["id"],warehouse=retirement["warehouse"],
             sources=receipts,files={f:digest(f) for f in FILES},
             ohs=ohs,state=state,mac=mac,puf=cross,checks=schedules(paths,ohs,state),
             rates=impact(paths,case,retirement),moves=reclasses(paths,case))
    obj["id"]=sha256(serialize(obj)).hexdigest()[:16]
    return obj


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    command=cli.add_mutually_exclusive_group(required=True)
    command.add_argument("--verify",action="store_true")
    command.add_argument("--build",action="store_true")
    options=cli.parse_args()
    result=verify()
    payload=b"window.POA_DEMPSEY = "+serialize(result)+b";\n"
    if options.build:
        OUTPUT.write_bytes(payload)
    need(OUTPUT.read_bytes()==payload,"Dempsey record evidence changed")
    print(result["id"],len(result["sources"]),len(payload),result["checks"],result["rates"]["all"])
