"""FY 2024 inpatient wage correction and three linked Medicare notices."""
import csv
from collections import Counter
from decimal import Decimal
from io import BytesIO, StringIO
from itertools import islice
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline.investigations import checked, expect, load, need


LOCK = "config/wage-case.lock.json"
CCN = "340064"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
STEP = Decimal("0.0001")


def member(z, suffix):
    name, = [k for k in z.namelist() if k.endswith(suffix)]
    return z.read(name)


def rows(z, suffix):
    return list(csv.reader(StringIO(member(z, suffix).decode("cp1252")), delimiter="\t"))


def check_excel(workbook, sheet, expected):
    """Check the native workbook against its parallel accessible text, at published precision."""
    pending = dict(expected)
    with ZipFile(BytesIO(workbook)) as z:
        strings = ["".join(i.itertext()) for i in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        with z.open(f"xl/worksheets/sheet{sheet}.xml") as stream:
            for _,r in ET.iterparse(stream):
                if r.tag != NS+"row":
                    continue
                for cell in r:
                    key = cell.get("r")
                    if key not in pending:
                        continue
                    want = pending.pop(key)
                    raw = cell.findtext(NS+"v")
                    got = strings[int(raw)] if cell.get("t")=="s" else raw
                    if key.startswith("A"):
                        need(got==want, "CCN drift "+key)
                    else:
                        need(Decimal(got).quantize(STEP)==Decimal(want), "Numeric drift "+key)
                r.clear()
                if not pending:
                    break
    need(not pending, "Missing XLSX checks")


def history_item(key, rows_s3):
    header = [h.upper() for h in rows_s3[0]]
    (i,r), = [(n,r) for n,r in enumerate(rows_s3,1) if r and r[0]==CCN]
    need(r[1:4]==["WRMC HOSPITAL OPERATING CORPORATION","20200701","20210630"],
         "Wilkes period or provider")
    f = dict(zip(header,r,strict=True))
    return dict(id=key,row=i,hours=f["IIHR1"],related=f["IIHR14_02"],file_date=f["FC_DATE"],
                total_hours=f["IIIHR6"])


def dataset(z, ix):
    with ZipFile(BytesIO(member(z,".zip"))) as sub:
        return wage_files(sub, z, ix)


def wage_files(z, books, ix):
    day = ["20230706","20230906"][ix]
    s3 = rows(z, day+".S-3 Data PUF.txt")
    all_rows = {r[0]:r for r in s3[1:]}
    need(len(all_rows)==len(s3)-1==3129 and len(set(s3[0]))==153, "S-3 coverage")
    h = history_item("w24",s3)
    check_excel(member(books, day+".S3andOccMixPUF.xlsx"),3,
                {"A1968":CCN,"CP1968":h["hours"],"DG1968":h["related"]})
    rates = member(z,day+".provcbsaahw.txt").decode("cp1252").replace(",","").replace("$","")
    geographic = [line.split() for line in rates.splitlines()[1:]]
    need(len(geographic)==len({r[0] for r in geographic})==3156,"Provider rate roster")
    rural = {r[0]:r for r in geographic if r[1]=="34"}
    p = rural[CCN]
    need(geographic[1979]==p and len(rural)==int(p[2])==24 and
         sum(Decimal(r[3]) for r in rural.values())==Decimal(p[6]) and
         sum(int(r[4]) for r in rural.values())==int(p[7]), "Rural provider sums")
    area = member(z,day+".cbsaoccmix_nooccmix.txt").decode("cp1252").replace(",","").replace("$","")
    data = area.splitlines()[31].split()
    need(data[:2]==["34","24"] and data[3]==p[7] and data[6:9]==[p[6],p[8],p[9]],
         "Rural area wage series")
    return (s3[0], all_rows, rural, h,
            dict(provider_wages=p[3],provider_hours=int(p[4]),rural_wages=p[6],rural_hours=int(p[7]),
                 rural_providers=24,unadjusted=data[5],adjusted=p[9],vintage=day))


def payroll(paths):
    history=[]
    for k,tail in [("pre24","S3 wage tab_20220523.txt"),("jan24","S-3 Data PUF.txt"),
                   ("pr24","S-3 Data PUF.txt"),("apr24","S-3 Data PUF.txt")]:
        with ZipFile(paths[k]) as z:
            if k=="pr24":
                with ZipFile(BytesIO(member(z,"Proposed Rule Wage Index PUFs.zip"))) as p:
                    history.append(history_item(k,rows(p,tail)))
            else:
                history.append(history_item(k,rows(z,tail)))
    with ZipFile(paths["w24"]) as z:
        with ZipFile(BytesIO(member(z,"Final Rule Wage Index PUFs.zip"))) as fr:
            head,before,r1,h1,first = dataset(fr,0)
        with ZipFile(BytesIO(member(z,"CN Wage Index PUFs.zip"))) as cn:
            head2,after,r2,h2,second = dataset(cn,1)
            with ZipFile(BytesIO(member(cn,".zip"))) as sub:
                layout = member(sub,"S-3 Variable Layout.txt").decode("cp1252")
            expect(layout,"Paid Hours for Total salaries, line 1, Col. 5",
                   "Paid Hours for Related Organization salaries, line 14.02, Col. 5")
    history.extend([h1,h2])
    need([r["hours"] for r in history]==["1056780.55"]+["1027471"]*4+["881261"]
         and h1["related"]==h2["related"]=="146208", "Release sequence")
    need(head==head2 and before.keys()==after.keys() and
         [c for c in before if before[c]!=after[c]]==[CCN],"Other S-3 changes")
    need(r1.keys()==r2.keys() and [c for c in r1 if r1[c][3:5]!=r2[c][3:5]]==[CCN],
         "Other rural providers changed")
    diffs={k:[v,w] for k,v,w in zip(head,before[CCN],after[CCN],strict=True) if v!=w}
    need(len(diffs)==18 and first["provider_hours"]-second["provider_hours"]==137112,
         "Wage changes")
    return history, diffs, first, second


def later(diffs):
    """Verify every changed S-3 dollar and hour against the subsequent settled version."""
    archive, = [k for k in load("config/worksheet.lock.json")["editions"] if k["year"]==2020]
    with ZipFile(checked(archive)) as z:
        (num,entry), = [(i,r) for i,r in enumerate(z.read("HOSP10_2020_rpt.csv").decode("ascii").splitlines(),1)
                        if r.startswith("767497,")]
        r=entry.split(",")
        need(r[2]==CCN and r[4:8]==["2","07/01/2020","06/30/2021","03/27/2024"],"Settled report")
        with z.open("HOSP10_2020_nmrc.csv") as raw:
            cells={}
            for n,b in enumerate(islice(raw,9481544,9481670),9481545):
                rid,s,l,c,v=b.decode("ascii").strip().split(",")
                need(rid=="767497" and s in ("S300002","S300003"),"S-3 bounds")
                if c not in ("00400","00500"):
                    continue
                key = ("II" if s=="S300002" else "III")+("HR" if c=="00500" else "WG")
                key += str(int(l[:3]))+("_"+l[3:] if l[3:]!="00" else "")
                need(key not in cells, "Duplicate S-3 line")
                cells[key]=[v,n]
    keys=sorted((set(diffs)-{"FC_date"})|{"IIHR14_02"})
    need(all(cells[k][0]==diffs[k][1] for k in diffs if k!="FC_date")
         and cells["IIHR14_02"][0]=="146208", "Settled version mismatch")
    return dict(report="767497",processed="2024-03-27",rpt_row=num,status=r[4],
                cells={k:cells[k] for k in keys},archive_sha256=archive["sha256"])


def published(z,version,account):
    r = rows(z,version+" Table 2.txt")
    entries=[(i,row) for i,row in enumerate(r,1) if re.fullmatch(r"\d\d[B0-9]\d{3}",row[0])]
    need("With Quartile and Cap" in r[1][6] and len(entries)==3372
         and all(re.fullmatch(r"[01]\.\d{4}",v[6]) for _,v in entries),"Table 2 scope")
    mapping={v[0]:(n,v) for n,v in entries}
    need(len(mapping)==len(entries) and mapping[CCN][0]==2101,"Repeated or missing rate key")
    index=mapping[CCN][1]
    expected={key+str(n):v[j] for n,v in entries for key,j in [("A",0),("G",6)]}
    expected["J2101"]=index[9]
    check_excel(member(z,".xlsx"),1 if version=="F" else 5,expected)
    areas=rows(z,version+" Table 3.txt")
    nc=areas[57]
    charlotte=areas[170]
    need(nc[:4]==["34","NORTH CAROLINA","NC","34"] and charlotte[0]=="16740"
         and index[11:13]==["34","16740"] and index[6]==charlotte[8],"Payment CBSA")
    need((Decimal(account["provider_wages"])/account["provider_hours"]).quantize(STEP)==Decimal(index[9])
         and (Decimal(account["rural_wages"])/account["rural_hours"]).quantize(STEP)==Decimal(nc[4]),
         "Occupational-mix adjusted wage")
    account.update(ahw=index[9],rural_ahw=nc[4],rural_index=nc[6],charlotte_reclass=charlotte[8])
    return mapping


def changes(path,first,second):
    with ZipFile(path) as z:
        a,b = published(z,"F",first),published(z,"CN",second)
    need(a.keys()==b.keys() and [k for k in a if a[k][1][9]!=b[k][1][9]]==[CCN],
         "Other providers' average hourly wages changed")
    out=[]
    for ccn,(n,old) in a.items():
        m,new=b[ccn]
        if old[6]==new[6]:
            continue
        need(old[11:16]==new[11:16] and old[17:19]==new[17:19] and Decimal(new[6])>Decimal(old[6])
             and ccn.isdigit(),"Payment geography, direction or campus changed")
        out.append(dict(ccn=ccn,geo=old[11],pay=old[12],county=old[17],fips=old[18],
                        before=old[6],after=new[6],old_row=n,new_row=m))
    counts=Counter(r["ccn"][:2] for r in out)
    numeric=[k for k in a if k.isdigit()]
    need(counts=={"34":41,"41":10,"09":7,"08":6,"42":4,"44":1}
         and len(numeric)==3343 and sum(k.startswith("34") for k in numeric)==85,"Rate counts")
    return out


def per_diems(text):
    expect(text, "PT OT SLP Nursing NTA Non-case-mix")
    lines=re.findall(r"Per Diem Amount\.+ ([\d. $]+)", text)
    urban,rural=[[int(Decimal(v)*100) for v in re.findall(r"\d+\.\d\d",l)] for l in lines]
    need(len(urban)==len(rural)==6,"SNF table width")
    return dict(urban=urban,rural=rural)


def snf_indexes(paths):
    """Compare the same March 2024 file revision, including the separate Monmouth fix."""
    def extract(key):
        with ZipFile(paths[key]) as z:
            expect(member(z,"FILENOTE.txt").decode("cp1252"),"Monmouth County","duplicate listing")
            def table(letter,width):
                data=member(z,"table"+letter+"_508.csv").decode("cp437")
                return [r[:width] for r in csv.reader(StringIO(data))]
            urban,rural=table("A",4),table("B",3)
            need(len(urban)==1676 and len(rural)==62 and
                 rural[33][:2]==["34","North Carolina "], "SNF wage area roster")
            check_excel(member(z,".xlsx"),2,{"A34":"34","C34":rural[33][2]})
            return urban,rural
    u1,r1=extract("snfTableF")
    u2,r2=extract("snfTableCN")
    need(u1==u2 and [i for i,(a,b) in enumerate(zip(r1,r2,strict=True),1) if a!=b]==[34],
         "Additional SNF wage index changes")
    return r1[33][2],r2[33][2]


def notices(paths):
    def norm(key):
        return " ".join(paths[key].read_text("utf8").split())
    expect(norm("cn24"),"effective October 1, 2023","inadvertently double counted for CCN 340064",
           "recalculated the rural floor for North Carolina", "imputed floor in Delaware",
           "currently no LTCHs located in CBSA 34")
    for k in ("snf","ipf","irf"):
        expect(norm(k+"24"),"340064", "final FY 2024 "+k.upper()+" PPS wage indexes")
    expect(norm("snf24fr"),"neutrality factor for FY 2024 is 0.9997",
           "we are finalizing the FY 2024 labor-related share of 71.1 percent")
    expect(norm("snf24"),"0.9997'' is corrected to read ","0.9996","Federal per diem rates")
    expect(norm("irf24"),"with no subsequent changes noted")
    expect(norm("ipf24"),"within the margin of error for rounding")
    before,after = per_diems(norm("snf24fr")),per_diems(norm("snf24"))
    need(sum(x>y for k in before for x,y in zip(before[k],after[k],strict=True))==9
         and all(x>=y for k in before for x,y in zip(before[k],after[k],strict=True)), "SNF changes")
    before_index,after_index=snf_indexes(paths)
    return dict(labels=["PT","OT","SLP","Nursing","NTA","Non-case-mix"],before=before,after=after,
                before_index=before_index,after_index=after_index,labor_share="0.711",
                before_factor="0.9997",after_factor="0.9996")


def verify():
    paths={m["id"]:checked(m) for m in load(LOCK)["editions"]}
    expect(" ".join(PdfReader(paths["ncLicense"]).pages[40].extract_text().split()),
           "Wilkes Medical Center","North Wilkesboro","Licensee: WRMC Hospital Operating Corporation",
           "H0153 Provider: 340064")
    snf=notices(paths)
    history,diffs,first,second=payroll(paths)
    changed=changes(paths["t24"],first,second)
    return dict(ccn=CCN,providers=3343,campuses=29,nc=85,changes=changed,history=history,
                payroll_rows=3129,diffs=diffs,before=first,after=second,snf=snf,settled=later(diffs))
