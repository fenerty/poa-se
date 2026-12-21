"""Check one other field in the captured profiles. No network or release selection."""
import csv
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile
from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from pipeline.investigations import checked,load
from pipeline.research_trace import need


def profiles():
    files = {v["id"]:v for v in load(HERE/"sources.json")["files"]}
    brief = checked(files["prism"]).read_text("utf8")
    need("$298M in FY2024 vs. $237M in FY2022" in brief, "Brief text")
    inputs = [r for r in load(HERE/"replay.json")["geisinger"]["records"] if r["year"] in (2022,2024)]
    city, = [m for m in load(HERE/"atlanticare/sources.json")["files"] if m["id"]=="prism"]
    files["city"] = city
    inputs.append(dict(source="city",ccn="310064",year=2021,begin="2021-01-01",end="2021-12-31",
                       report="820980",file_year=2021,net=789082951))
    rows = {}
    for r in inputs:
        src = files[r["source"]]
        raw = checked(src).read_text("utf8").replace(chr(92)+'"', '"')
        records = re.findall(r'\{"hospital_id":\d+,"fiscal_year":\d+,"provider_number":"\d+"[^{}]+\}',raw)
        item, = [v for v in map(json.loads,records) if v["fiscal_year"]==r["year"] and v["provider_number"]==r["ccn"]]
        need((item["fiscal_year_begin"],item["fiscal_year_end"],item["net_patient_revenue"]) ==
             (r["begin"],r["end"],r["net"]), "Profile matched to wrong period")
        rows[r["report"]] = dict(ccn=r["ccn"],year=r["year"],begin=r["begin"],end=r["end"],
            file_year=r["file_year"],source=src["url"],prism=item["total_contract_labor"])
    need(len(rows)==18,"Missing or repeated report")
    return rows


def lookup(meta, group):
    with ZipFile(checked(meta)) as z:
        rpt, = [m for m in z.namelist() if m.lower().endswith("rpt.csv")]
        nmrc, = [m for m in z.namelist() if m.lower().endswith("nmrc.csv")]
        for line, rec in enumerate(csv.reader(z.read(rpt).decode("latin1").splitlines()),1):
            if rec[0] not in group:
                continue
            r=group[rec[0]]
            def iso(dt):
                m,d,y=dt.split("/")
                return y+"-"+m+"-"+d
            need("rpt" not in r and (rec[2],iso(rec[5]),iso(rec[6])) == (r["ccn"],r["begin"],r["end"]), "RPT match")
            r.update(rpt=line,benefits=None,contract=None)
        need(all("rpt" in r for r in group.values()),"RPT coverage")
        # Preserve physical NMRC row numbers and missing cells.
        fields = {b"S300004,02400,00100":"benefits",b"S300005,00100,00100":"contract"}
        with z.open(nmrc) as stream:
            for i, raw in enumerate(stream,1):
                if b",S300004,02400,00100," not in raw and b",S300005,00100,00100," not in raw:
                    continue
                ident, rest = raw.rstrip().split(b",",1)
                if ident.decode() in group:
                    r = group[ident.decode()]
                    k, amount = rest.rsplit(b",",1)
                    field=fields[k]
                    need(r[field] is None,"Repeated labor cell")
                    r[field]=int(amount)
                    r[field+"_row"]=i


def verify():
    manual, = [m for m in load(HERE/"atlanticare/bed-sources.json")["files"] if m["id"]=="instructions"]
    s=" ".join(PdfReader(checked(manual)).pages[92].extract_text().split())
    need("core wage -related costs" in s and "Part IV, line 24" in s and "aggregate total reported on line 1" in s, "CMS labels")
    rows=profiles()
    lookup_files = load("config/worksheet.lock.json")["editions"]
    for year in sorted({v["file_year"] for v in rows.values()}):
        src, = [m for m in lookup_files if m["year"]==year]
        lookup(src,{k:v for k,v in rows.items() if v["file_year"]==year})
    need(all(v["prism"]==v["benefits"] for v in rows.values()), "Review provider match")
    need((rows["820980"]["benefits"],rows["820980"]["contract"])==(104524341,13170502),"City")
    common = set.intersection(*({r["ccn"] for r in rows.values() if r["year"]==year
                                and r["contract"] is not None and r["benefits"] is not None
                                and r["begin"]==str(year-1)+"-07-01"} for year in (2022,2024)))
    need(len(common)==6,"Common reporters")
    for y,expected in [(2022,(236900499,163447798,234946061,163358564)),(2024,(298324203,39184866,293031840,39184866))]:
        group = [r for r in rows.values() if r["year"]==y]
        totals = tuple(sum(r[k] for r in group if (not same or r["ccn"] in common) and r[k] is not None)
                       for same in (False,True) for k in ("benefits","contract"))
        need(totals==expected, "Totals changed "+repr(totals))
        print(y, len(group), [sum(r[k] is not None for r in group) for k in ("benefits","contract")], totals)
    return (json.dumps({"common":sorted(common),"reports":rows},indent=2)+"\n").encode()


if __name__=="__main__":
    result=verify()
    out=HERE/"labor-check.json"
    if sys.argv[1:]==["--save"]:
        with out.open("xb") as f:f.write(result)
    else:
        need(out.read_bytes()==result,"Replay differs")
