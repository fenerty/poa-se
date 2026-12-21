"""Test statewide Medicare wage changes, file versions and fixed-volume exposure."""
import argparse
import csv
from decimal import Decimal as D, ROUND_HALF_UP
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import duckdb

from pipeline import wage_case, wage_floor, wage_precedents
from pipeline.ancillary import serialize
from pipeline.investigations import ROOT, checked, digest, expect, load, need
from pipeline.wage_inputs import PAYMENT_EDITION, ipsf27

LOCKS = ("wage", "wage-case", "wage-floor", "wage-precedents")
FILES = ("pipeline/wage.py","pipeline/wage_case.py","pipeline/wage_floor.py","pipeline/wage_precedents.py",
         "pipeline/ancillary.py","config/worksheet.lock.json","config/dsh-years.lock.json",
         "config/payments.lock.json","pipeline/wage_inputs.py")
OUT = ROOT/"site/wage-data.js"


def table(z, suffix):
    names = [n for n in z.namelist() if n.endswith(suffix)]
    need(len(names)==1,"Review ZIP members for "+suffix)
    return list(csv.reader(StringIO(z.read(names[0]).decode("cp1252")),delimiter="\t"))


def index(s):
    return int((D(s)*10000).quantize(D("1"),rounding=ROUND_HALF_UP))


def keyed(rows):
    data={}
    for n,r in enumerate(rows,1):
        if not r or not (len(r[0])==6 and r[0].isdigit()):
            continue
        need(r[0] not in data,"Nonunique provider")
        data[r[0]]=(n,r)
    return data


def impact(paths, year, correction):
    with ZipFile(paths["i"+str(year)[2:]]) as z:
        name=(" - Correction Notice.txt" if correction else " - Final Rule.txt") if year==2027 else "Impact File.txt"
        rows=table(z,name)
    need(rows[1][11]==f"FY {year} Wage Index" and rows[1][42:45:2]==
         ["CASETA"+str(year-1983),"TACMIV"+str(year-1983)],"Wrong impact volume")
    result=keyed(rows)
    need(len(result)==sum(bool(r and r[0]) for r in rows[2:])==(3199 if year==2024 else 3074+int(correction)),"Impact rows")
    return result


def rates(paths):
    """Read data resources only. Never execute the downloaded Pricer."""
    pricer={}
    with ZipFile(paths["java"]) as outer:
        with ZipFile(BytesIO(outer.read("ipps-pricer-application-2.14.1-sources.zip"))) as z:
            for year,codes in ((2024,("34","16740")),(2027,("36","45780","25060","07","22","30"))):
                name=f"cbsa-wage-index-{year}.csv"
                rows=list(csv.DictReader(StringIO(z.read(name).decode("cp1252"))))
                for code in codes:
                    (n,r),=[(n,r) for n,r in enumerate(rows,2) if r["cbsa"]==code]
                    need(r["effectiveDate"]==str(year-1)+"1001","Effective date")
                    pricer[code]=dict(year=year,row=n,geo=r["geographicWageIndex"],reclass=r["reclassifiedWageIndex"])
    need((pricer["34"]["geo"],pricer["16740"]["reclass"],pricer["36"]["geo"],
          pricer["45780"]["geo"],pricer["25060"]["reclass"])==
         ("0.8803","0.9140","0.8888","0.8690","0.7276"),"Cross-check pricing tables")
    base={}
    for year in (2024,2027):
        with ZipFile(paths["pay"+str(year)[2:]]) as z:
            data=table(z,"CN Tables 1A - 1E.txt" if year==2027 else "F Tables 1A - 1E.txt")
        expect(data[6][0],"TABLE 1B.","62 PERCENT")
        expect(data[7][0],"Submitted Quality Data","Meaningful EHR User")
        base[str(year)]=[s.strip().replace("$","").replace(",","") for s in data[9][:2]]
    need(base=={"2024":["4028.62","2469.15"],"2027":["4245.76","2602.24"]},"Table 1B")
    return dict(pricer=pricer,base=base)


def cents(amount):
    return int((amount*100).quantize(D("1"),rounding=ROUND_HALF_UP))


def apply_rate(changes, impact_rows, labor, source, excluded=()):
    """Hold case mix and volume fixed. No extrapolation for missing or terminated providers."""
    records=[]
    seen=set()
    for c,old,new in changes:
        need(c not in seen and 0<old<new<=10000,"Duplicate or wrong labor share")
        seen.add(c)
        row=dict(ccn=c,before=old,after=new)
        records.append(row)
        if c not in impact_rows or c in excluded:
            row["reason"]="no_impact" if c not in impact_rows else "termination"
            continue
        n,r=impact_rows[c]
        need(c==r[0] and D(r[42])>=0 and D(r[44])>=0,"Impact row")
        units=D(r[42])*D(r[44])
        row.update(impact_row=n,name=r[1],hospital_specific=bool(r[35]),cases=r[42],case_mix=r[44],
                   effect=cents(units*D(labor)*(new-old)/10000))
    keep=[r for r in records if "effect" in r]
    need(len(keep)==len(seen.intersection(impact_rows).difference(excluded)),"Join loss")
    def total(group):
        amount=sum(D(v["cases"])*D(v["case_mix"])*D(labor)*(v["after"]-v["before"])/10000 for v in group)
        return dict(count=len(group),cents=cents(amount))
    return dict(records=records,all=total(keep),peers=total([r for r in keep if r["ccn"]!=source]),
                no_hsp=total([r for r in keep if not r["hospital_specific"]]))


def nc_amount(paths, case, base):
    original=impact(paths,2024,False)
    changes=[(r["ccn"],index(r["before"]),index(r["after"])) for r in case["changes"] if r["ccn"].startswith("34")]
    need(all(index(original[c][1][11])==old for c,old,_ in changes if c in original),"NC base index")
    result=apply_rate(changes,original,base["2024"][0],"340064")
    need(result["all"]==dict(count=39,cents=50677944) and
         {r["ccn"] for r in result["records"] if "reason" in r}=={"340037","340186"},"NC model coverage")
    return result


def price_file(paths):
    """Check the actual routing fields and any terminated provider numbers in the model."""
    source,=[s for s in load("config/payments.lock.json")["editions"] if s["id"]=="ipsf27"]
    blob=ipsf27(checked(source))
    with TemporaryDirectory() as tmp, duckdb.connect() as db:
        path=Path(tmp)/"psf.parquet"
        path.write_bytes(blob)
        db.read_parquet(str(path)).create_view("psf")
        rows=db.sql("""SELECT providerCcn, effectiveDate, terminationDate, cbsaActualGeographicLocation,
                       cbsaWageIndexLocation FROM psf
                       WHERE (providerCcn LIKE '36%' OR providerCcn='250078')
                       AND effectiveDate<='2026-10-01'
                       QUALIFY rank() OVER(PARTITION BY providerCcn ORDER BY effectiveDate DESC)=1
                       ORDER BY providerCcn""").fetchall()
    data={c:dict(effective=str(d),end=str(t) if t else None,area=g,wage=w) for c,d,t,g,w in rows}
    need(len(data)==len(rows),"Ambiguous latest FY27 provider record")
    need(data["360068"]==dict(effective="2026-10-01",end=None,area="45780",wage=None)
         and data["250078"]["wage"]=="25060","Pricing geography")
    return data


def files(paths,tables,early,late):
    """Separate correction-labelled text from the named Excel correction worksheets."""
    hashes={}
    with ZipFile(paths["t27"]) as z:
        for name in ("2","3","4A"):
            raw,other=[z.read(f"CMS-1849-{k} Table {name}.txt") for k in ("F","CN")]
            need(raw==other,"CMS replaced "+name+" text. Reassess version risk.")
            hashes[name]=sha256(raw).hexdigest()
        text=keyed(table(z,"CN Table 2.txt"))
    original={c:r for c,r in tables["FR"].items() if c.isdigit()}
    revised={c:r for c,r in tables["CN"].items() if c.isdigit()}
    need(len(text)==len(original)==3178 and text.keys()==original.keys() and
         revised.keys()-original.keys()==late.keys()-early.keys()=={"250078"} and
         original.keys()<=revised.keys() and early.keys()<=late.keys(),"Table 2 identity")
    def rate(r):
        return index(r["G"] or r["F"])
    for c,(_,r) in text.items():
        need(index(r[6] or r[5])==rate(original[c]) and index(r[5])==index(original[c]["F"]),
             "Text cell mismatch")
    for t,model in ((original,early),(revised,late)):
        need(model.keys()<=t.keys() and all(rate(t[c])==index(v[11]) for c,(_,v) in model.items()),
             "Impact and published indexes differ")
    changed=[c for c in original if rate(original[c])!=rate(revised[c])]
    f_changed=sum(index(r["F"])!=index(revised[c]["F"]) for c,r in original.items())
    need((len(changed),f_changed,len(set(changed)&early.keys()))==(2671,2707,2589),"Rate difference count")
    large=[dict(ccn=c,prior=rate(original[c]),corrected=rate(revised[c]),
                original_row=original[c]["row"],corrected_row=revised[c]["row"])
           for c in changed if abs(rate(original[c])-rate(revised[c]))>=10]
    need(len(large)==64 and sum(r["ccn"].startswith("36") for r in large)==62,"Review large changes")
    examples=[]
    for c in ("360068","250078","360180"):
        before=original.get(c)
        after=revised[c]
        examples.append(dict(ccn=c,prior_row=before["row"] if before else None,
                             prior=rate(before) if before else None,row=after["row"],rate=rate(after),
                             impact_row=late[c][0],impact=late[c][1][11]))
    return dict(hashes=hashes,numeric=len(original),added="250078",changed=len(changed),at_least_001=len(large),large=large,capped=f_changed,
                transitions=sum(bool(r["G"]) for r in original.values()),impact_changed=2589,
                examples=examples)


def ohio(paths, tables, floor, early, late, base):
    notice=" ".join(paths["c27"].read_text("utf8").split())
    expect(notice,"one urban hospital (CCN 360068)","timely requested to cancel",
           "250078","had converted to REH status","Ohio rural wage index and rural floor")
    pool={}
    for key in ("FR","CN"):
        t=tables[key]
        wages,_,_=wage_floor._puf(paths["w27"],key)
        members={c for c in wages if "36" in (t[c]["L"],t[c]["P"]) and not(t[c]["N"] or t[c]["O"])}
        state=next(x for x in floor[key.lower()]["states"] if x["code"]=="36")
        need(state["winners"]==[1] and len(members)==state["n"],"Ohio winning calculation")
        pool[key]=members
    need(pool["FR"]-pool["CN"]=={"360068"} and pool["CN"]<pool["FR"],"Ohio membership")
    # Reinsert only Toledo in the corrected data. Keep the corrected national factors fixed.
    cn=floor["cn"]
    compare=wage_floor._variant(wages,pool["FR"],D(str(cn["national"])),D(str(cn["factor"])))
    need(index(str(compare["floor"]))==8813 and state["published"]==0.8888 and
         tables["FR"]["360068"]["P"]=="36" and not t["360068"]["P"],"Ohio isolation")
    local=[c for c,r in t.items() if c.startswith("36") and c.isdigit() and
           index(r["G"] or r["F"])==8888 and index(tables["FR"][c]["G"] or tables["FR"][c]["F"])==8812]
    need(len(local)==59 and set(local)&early.keys()==set(local)&late.keys() and
         all((index(early[c][1][11]),index(late[c][1][11]))==(8812,8888) for c in local if c in early),
         "Ohio table and volume coverage")
    active=price_file(paths)
    retired={c:active[c] for c in local if c in early and active[c]["end"] and active[c]["end"]<"2026-10-01"}
    need(set(retired)=={"360055","360080"} and len(set(local)&early.keys())==53 and
         all(active[c]["effective"]=="2026-10-01" for c in local if c in early and c not in retired),"Review active population")
    result=apply_rate([(c,8812,8888) for c in local],late,base["2027"][0],"360068",retired)
    # Illustrative fixed rate substitution only, not a full reclassification or budget neutrality rerun.
    isolated=apply_rate([(c,8813,8888) for c in local if c!="360068"],late,base["2027"][0],"360068",retired)
    peers={r["ccn"]:r["effect"] for r in isolated["records"] if "effect" in r}
    need(isolated["all"]["count"]==len(peers)==50,"Ohio peer count")
    need(max(peers,key=peers.get)=="360180" and peers["360180"]==121102131
         and late["360180"][1][1]=="Cleveland Clinic","Check largest peer")
    for row in result["records"]:
        if row["ccn"] in peers:
            row["isolated_cents"]=peers[row["ccn"]]
    return dict(members=sorted(pool["CN"]),compare=compare,retired=retired,impact=result,
                routes={c:active[c] for c in ("360068","250078")},
                peers=isolated["all"],peers_no_hsp=isolated["no_hsp"],
                active_wages_cents=int(sum(wages[c][0] for c in pool["CN"])*100),
                active_hours=sum(wages[c][1] for c in pool["CN"]),
                toledo_wages_cents=int(wages["360068"][0]*100),toledo_hours=wages["360068"][1],
                numeric=sum(c.startswith("36") and c.isdigit() for c in t),
                exact=len(local))


def connecticut(paths, tables):
    """Distinguish an input revision already in the proposal from later eligibility changes."""
    initial,proposed,final="pre27","p27","w27"
    capture=[]
    for source in (initial,proposed,final):
        with ZipFile(paths[source]) as z:
            if source==initial:
                r=table(z,"S-3 Data PUF.txt")
            else:
                name,=[n for n in z.namelist() if n.endswith("Text Files.zip" if source==proposed else "Correction Notice Wage Index PUFs.zip")]
                with ZipFile(BytesIO(z.read(name))) as w:
                    r=table(w,"S3 Data PUF.txt" if source==proposed else "S-3 Data PUF.txt")
        n,values=keyed(r)["070036"]
        need(values[2:4]==["20230701","20240630"],"Dempsey reporting dates")
        capture.append(dict(source=source,row=n,filing=values[4],benefits=int(values[r[0].index("IIIWG5")])))
    with ZipFile(paths["tp27"]) as z:
        pre=keyed(table(z,"P Tables 2.txt"))
    actual=tables["CN"]
    ids=[c for c in actual if c.startswith("07") and c.isdigit()]
    need([r["benefits"] for r in capture]==[91915407,129214371,129215573] and len(ids)==27 and
         pre["070036"][1][14]=="35980" and actual["070036"]["O"]=="" and
         all(index(actual[c]["F"])==12980 for c in ids),"CT versions")
    return dict(history=capture,proposal=pre["070036"][1][5],proposal_row=pre["070036"][0],
                up=sum(index(pre[c][1][5])<12980 for c in ids),
                down=sum(index(pre[c][1][5])>12980 for c in ids))


def verify():
    locks=[f"config/{s}.lock.json" for s in LOCKS]
    sources=[s for k in locks for s in load(k)["editions"]]
    paths={s["id"]:checked(s) for s in sources}
    need(len(paths)==len(sources),"Duplicate evidence ID")
    floor=wage_floor.verify()
    tables={k:t for k,t,_ in wage_floor._tables(paths["t27"])}
    case=wage_case.verify()
    early,late=[impact(paths,2027,b) for b in (False,True)]
    doses=rates(paths)
    for r in floor["singles"]:
        need(index(doses["pricer"][r["code"]]["geo"])==index(str(r["floor"])),"Pricer floor")
    out=dict(parent=PAYMENT_EDITION,sources=sources,
             files={k:digest(k) for k in (*FILES,*locks)},floor=floor,case=case,
             precedents=wage_precedents.verify(),rates=doses,nc=nc_amount(paths,case,doses["base"]),
             versions=files(paths,tables,early,late),oh=ohio(paths,tables,floor,early,late,doses["base"]),
             ct=connecticut(paths,tables))
    out["id"]=sha256(serialize(out)).hexdigest()[:16]
    return out


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify",action="store_true")
    mode.add_argument("--build",action="store_true")
    args=parser.parse_args()
    data=verify()
    blob=b"window.POA_WAGE = "+serialize(data)+b";\n"
    if args.build:
        OUT.write_bytes(blob)
    need(OUT.read_bytes()==blob,"Wage evidence changed")
    print(data["id"],len(data["sources"]),len(blob),data["oh"]["peers"],data["nc"]["all"])
