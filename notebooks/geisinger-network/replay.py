"""Exploratory evidence notebook. No network, source promotion, outreach or site changes."""

from hashlib import file_digest
from itertools import combinations
import json
import logging
from statistics import mean, median
from pathlib import Path
import re
import sys
from zipfile import ZipFile

import duckdb
from pypdf import PdfReader

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.origins import encounter_rows


def check(ok, note):
    if not ok:
        raise ValueError(note)


def checked(meta):
    path = ROOT / meta["path"]
    check(path.resolve().is_relative_to(ROOT / "data/raw"), "Unexpected source location")
    with path.open("rb") as f:
        check(file_digest(f, "sha256").hexdigest() == meta["sha256"], "Source changed "+path.name)
    return path


def operating(rows):
    revenue = sum(r["net"] for r in rows)
    result = sum(r["service"] for r in rows)
    check(revenue > 0 and result == revenue-sum(r["expenses"] for r in rows), "Service result")
    return dict(count=len(rows), revenue=revenue, result=result, margin=100*result/revenue)


def claim_check(db, files, urls):
    brief = files["prism"].read_text("utf8")
    index = files["system"].read_text("utf8")
    links = {urls[f"gp{i}"].removeprefix("https://hospitalprism.com") for i in range(14)}
    check(links == set(re.findall('href="(/hospitals/[^"]+)"', index)), "Profile list changed")
    text = " ".join(re.sub("<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", brief)).split())
    check("AI-composed" in text, "Attribution")
    published = {2021:(7,2.70,222,8.2),2022:(8,2.92,72,3.0),2023:(8,3.24,147,4.5),2024:(9,3.90,489,12.5)}
    observations, absent, seen = [], [], set()
    for i in range(14):
        key = f"gp{i}"
        raw = files[key].read_text("utf8").replace(chr(92)+'"', '"')
        # Read literal financial fields only. Do not execute code from the HTML.
        matches = re.findall(r'\{"hospital_id":\d+,"fiscal_year":\d+,"provider_number":"\d+"[^{}]+\}', raw)
        rows = [o for o in map(json.loads,matches) if o["fiscal_year"] in published]
        if not rows:
            absent.append(key)
        for o in rows:
            ccn, begin, end = o["provider_number"], o["fiscal_year_begin"], o["fiscal_year_end"]
            year = o["fiscal_year"]
            check(end == f"{year}-06-30" and (ccn,year) not in seen, "Period or duplicate provider")
            seen.add((ccn,year))
            (v,) = db.execute('SELECT year,report,net,expenses,service,income,cells FROM f '
                              'WHERE ccn=? AND begin=? AND "end"=?',[ccn,begin,end]).fetchall()
            dims = ("net_patient_revenue","total_operating_expenses","operating_income","net_income")
            check(v[2:6] == tuple(o[k] for k in dims) and v[2]-v[3]==v[4], "Check Prism vs HCRIS "+ccn)
            cells = json.loads(v[6])
            observations.append(dict(source=key,ccn=ccn,year=year,begin=begin,end=end,file_year=v[0],
                                     report=v[1],net=v[2],expenses=v[3],service=v[4],income=v[5],
                                     nmrc_rows=[cells[f"G3/{n:03}00/001"][1] for n in (3,4,5,29)]))
    check(len(observations)==32 and len(absent)==5, "Check observed panel")
    common = set.intersection(*({r["ccn"] for r in observations if r["year"]==y} for y in published))
    check(len(common)==7, "Constant cohort")
    result = {}
    for y,(count,billions,millions,rate) in published.items():
        check(f"FY{y}: ${millions}M operating income, {rate:.1f}% margin" in text and
              f"FY{y}: ${billions:.2f}B NPR, {count} hospitals" in text, "Printed claim")
        cohort = [r for r in observations if r["year"] == y]
        a = operating(cohort)
        check((a["count"],round(a["revenue"]/1e9,2),round(a["result"]/1e6)) ==
              (count,billions,millions), "Rounded values failed")
        check((round(a["margin"],1)==rate) == (y!=2022), "Revisit three controls")
        result[y] = dict(published=rate,replay=a,constant=operating([r for r in cohort if r["ccn"] in common]))
    # Give the rounded values their full half-unit intervals.
    limits = [100*71.5/2925,100*72.5/2915]
    check(limits[1]<2.95,"Rounding may account for printed margin")
    matches = []
    group = [r for r in observations if r["year"]==2022]
    for size in range(1,9):
        for subset in combinations(group,size):
            m = operating(subset)
            if round(m["margin"],1)==3.0:
                matches.append(dict(ccns=[r["ccn"] for r in subset],**m))
    check(len(matches)==5 and not any(round(m["result"]/1e6)==72 and round(m["revenue"]/1e9,2)==2.92
                                      for m in matches), "Check 2022 alternatives")
    rates=[100*r["service"]/r["net"] for r in group]
    check((round(mean(rates),2),round(median(rates),2))==(-12.66,1.35), "Equal hospital weights")
    # Distinct hypothesis, using only full-year non-specialty providers in the eight.
    six = operating([r for r in group if r["ccn"] not in ("393047","390337")])
    check(six["result"]==88118850 and round(six["margin"],1)==3,"Six-provider sensitivity")
    return dict(years=result,records=observations,no_matching_records=absent,common=sorted(common),
                margin_interval=limits,subsets_matching_rate=matches,six=six)


def overlap(selected, a, b):
    left, right = selected[a],selected[b]
    def split(rows):
        check(all(n is None for z,n,_,_ in rows if not z),"Visible blank ZIP")
        vals = {z:n for z,n,_,_ in rows if z}
        check(len(vals)==sum(bool(z) for z,*_ in rows), "Duplicate provider ZIP")
        visible = {z:n for z,n in vals.items() if n is not None}
        return vals, visible, sum(visible.values()), len(vals)-len(visible)
    x,u,t,h = split(left)
    y,v,s,k = split(right)
    union = x.keys() | y.keys()
    joint = u.keys() & v.keys()
    check(t>0 and s>0 and sum(u.get(z,0) for z in union)==t and sum(v.get(z,0) for z in union)==s,
          "ZIP reconciliation")
    def bound(low):
        impute, scale = (1,10) if low else (10,1)
        return min(1.,sum(min((x[z] or impute)/(t+scale*h),(y[z] or impute)/(s+scale*k))
                          for z in sorted(x.keys() & y.keys())))
    return dict(ccns=[a,b],rows=[[r[0][3],r[-1][3]] for r in (left,right)],visible_totals=[t,s],
                visible_zips=[len(u),len(v)],hidden=[h,k],blank_skipped=[len(left)-len(x),len(right)-len(y)],
                both_visible=len(joint),both_listed=len(x.keys() & y.keys()),
                common_visible_mass=[sum(r[z] for z in joint) for r in (u,v)],
                visible_overlap=100*sum(min(u[z]/t,v[z]/s) for z in sorted(joint)),
                conservative_limits=[100*bound(True),100*bound(False)])


def geography(source):
    pairs = [("390006","390013"),("390006","390256"),("390006","390268"),("390006","310064"),
             ("390048","390268"),("390006","390045"),("390337","391301"),("390337","390045"),
             ("390001","390237"),("390270","390137"),("390270","390185")]
    selected, _ = encounter_rows(source,{c for pair in pairs for c in pair})
    out = [overlap(selected,*pair) for pair in pairs]
    check(out[0]["conservative_limits"][0]>out[1]["conservative_limits"][1], "Overlap order")
    return out


def transactions(db,files,archives):
    def page(key,n):
        return " ".join(PdfReader(files[key]).pages[n-1].extract_text().split())
    hershey = page("corpus",17)
    check(all(s in hershey for s in ("23-2891807","JULY 1, 2000","ACCOUNTING PURPOSES ONLY")),
          "Hershey unwind")
    check("23-2891807" in page("gc",59) and "06-30-2008" in page("gc",1), "Clinic affiliate schedule")
    check("effective November 1, 2020" in page("a2021",10), "Separation date")
    check("November 1, 2020" in page("g2021",11) and "without a divestiture" in page("separation",15),
          "Holy Spirit dates")
    bridge = page("g2021",10)
    check(all(s in bridge for s in ("765,448","763,891","1,557","(20,550)","(18,993)","(912,709)","(931,702)")),
          "Discontinued operations")
    check(765448-763891-20550-912709==-931702, "Geisinger reconciliation, thousands")
    periods = db.execute("""SELECT ccn,report,begin,"end",net,expenses,service,income FROM f
        WHERE report in ('785252','820980','750015','785142','832874','694947','824832','841560')
        ORDER BY ccn,begin""").fetchall()
    data = {v[1]:dict(ccn=v[0],begin=str(v[2]),end=str(v[3]),days=(v[3]-v[2]).days+1,
                      revenue=v[4],expenses=v[5],service=v[6],income=v[7]) for v in periods}
    check(len(data)==8 and all(v[4]-v[5]==v[6] for v in periods),"Periods")
    early,late = data["785252"],data["820980"]
    check((early["days"],late["days"])==(184,365), "Short period")
    ratio = late["revenue"]/early["revenue"]
    item = data["694947"]
    expected = {"NMRC":{8454604:307490933,8454606:174,8454607:2847174,8454608:280196933,
                        8454610:24447000,8454630:-303855000},
                "ALPHA":{1768695:"DISC. OPERATIONS FOR PENDING SALE",1768705:"DISC. OPERATIONS FOR PENDING SALE"}}
    archive = next(r for r in archives if r["year"] == 2017)
    with ZipFile(checked(archive)) as z:
        for kind,rows in expected.items():
            (member,) = [n for n in z.namelist() if n.upper().endswith(kind+".CSV")]
            with z.open(member) as stream:
                for n,line in enumerate(stream,1):
                    if n in rows:
                        fields = line.strip().decode("ascii").split(",")
                        check(fields[0]=="694947" and fields[4]==str(rows[n]),"Holy Spirit cell")
                    if n == max(rows):
                        break
                check(n==max(rows),"Truncated source")
    need_expense = 307490933+174-2847174
    check(need_expense-280196933==item["expenses"],"Expense bridge")
    new_service = item["revenue"]-need_expense
    other = item["income"]-item["service"]
    check(new_service+other+280196933 == item["income"] == -27441809,"Fixed bottom line")
    chna = page("chna",84)
    check(all(s in chna for s in ("36.5%","170 participants","268 participants")), "Enrollment")
    study = json.loads(files["trialXML"].read_bytes())["resultList"]["result"][0]
    check(study["id"]=="38147326" and "-0.10 (95% CI, -0.46 to 0.25" in study["abstractText"], "Trial")
    return dict(periods=data,atlanticare_change_pct=[100*(ratio-1),100*(ratio*184/365-1)],
                holy_spirit_scenario=dict(service=new_service,expense=need_expense,
                                         margin=100*new_service/item["revenue"],income=item["income"]),
                enrollment_change_pct=100*(268-170)/170)


def main():
    check(Path.cwd().resolve()==ROOT,"Run from the project root")
    inventory=json.loads((BASE/"sources.json").read_bytes())
    check(len(inventory["files"])==len({m["id"] for m in inventory["files"]})==42, "Source inventory")
    files={m["id"]:checked(m) for m in inventory["files"]}
    urls={m["id"]:m["url"] for m in inventory["files"]}
    with duckdb.connect() as db:
        db.read_parquet(str(checked(inventory["projection"]))).create_view("f")
        data = dict(as_of=inventory["as_of"],scope=inventory["scope"],
                    geisinger=claim_check(db,files,urls),pairs=geography(inventory["hsa"]),
                    transactions=transactions(db,files,inventory["worksheets"]))
    payload = (json.dumps(data,indent=2,allow_nan=False)+"\n").encode()
    out=BASE/"replay.json"
    if sys.argv[1:]==["--save"]:
        with out.open("xb") as handle:
            handle.write(payload)
    else:
        check(sys.argv[1:]==[] and out.read_bytes()==payload,"Replay differs")
    print("Verified",len(files),"copies,",len(data["geisinger"]["records"]),"profile records,",
          len(data["pairs"]),"ZIP comparisons and",len(data["transactions"]["periods"]),"additional fiscal reports.")
    print("FY2022 subsets matching the rate alone:",len(data["geisinger"]["subsets_matching_rate"]))


if __name__=="__main__":
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    main()
