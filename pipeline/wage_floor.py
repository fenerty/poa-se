"""Reconstruct FY2027 rural wage index variants from provider wages and hours."""
import csv
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from io import BytesIO, StringIO
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline.investigations import NS, checked, expect, load, need


LOCK = "config/wage-floor.lock.json"
FOUR = Decimal(".0001")
CENT = Decimal(".01")
ID = re.compile("[0-9A-Z]{6}")


def _round(value, precision=FOUR):
    return value.quantize(precision, rounding=ROUND_HALF_UP)


def _evidence():
    items = [m for lock in (LOCK, "config/wage.lock.json", "config/dsh-years.lock.json")
             for m in load(lock)["editions"] if m["id"] in
             {"w27", "t27", "floor27pdf", "c27pdf", "dshPools27"}]
    paths = {m["id"]:checked(m) for m in items}
    need(len(paths)==len(items)==5, "Rural floor inputs")
    # The original table is an image. Pin the manually read factor to its compressed stream.
    page = PdfReader(paths["floor27pdf"]).pages[804]
    graphic, = page["/Resources"]["/XObject"].values()
    need(sha256(graphic.get_object()._data).hexdigest() ==
         "ade28c9fa061fcd58882e4b5d8fc9b73fc8980463e9140d6c2d93de201a5f928",
         "Recheck FY2027 factor in 91 FR 50374")
    rule = " ".join(paths["dshPools27"].read_text("utf8").split())
    expect(rule, "[[Page 50374]]", "TR04AU26.262", "we round the dollar amounts to 2 decimals",
           "rounding the actual unadjusted and adjusted wage indexes to 4 decimals",
           "in all rural wage index calculations", "hold harmless provision")
    cn = PdfReader(paths["c27pdf"])
    expect(" ".join(cn.pages[16].extract_text().split()), "$58.83", "$58.82")
    expect(" ".join(cn.pages[17].extract_text().split()), "Rural Floor Budget Neutrality Factor 0.973452")
    return paths


def _tables(path):
    """The text versions labeled CN carry earlier values. Read the named Excel tabs."""
    with ZipFile(path) as outer:
        member, = [s for s in outer.namelist() if s.endswith(".xlsx")]
        contents = outer.read(member)
    with ZipFile(BytesIO(contents)) as book:
        strings = ["".join(t.text or "" for t in item.iter(NS+"t"))
                   for item in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        tabs = ET.fromstring(book.read("xl/workbook.xml"))
        links = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
        for edition in ("FR","CN"):
            tables = []
            for number, fields in ((2,"AEFGJLMNOP"),(3,"ACDGKLO")):
                tab, = [t for t in tabs.iter(NS+"sheet") if t.get("name")==f"Table {number} {edition}"]
                rel = tab.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                target, = [s.get("Target") for s in links if s.get("Id")==rel]
                index = number-1 + (3 if edition=="CN" else 0)
                need(target==f"worksheets/sheet{index}.xml", "Table relationship")
                rows = {}
                for row in ET.fromstring(book.read("xl/"+target)).iter(NS+"row"):
                    n = int(row.get("r"))
                    if n < 3:
                        continue
                    values = dict.fromkeys(fields,"")
                    for cell in row.iter(NS+"c"):
                        col = cell.get("r").rstrip("0123456789")
                        v = cell.findtext(NS+"v")
                        if col in values and v:
                            values[col] = strings[int(v)] if cell.get("t")=="s" else v
                    code = values["A"]
                    if number==2 and not ID.fullmatch(code):
                        continue
                    if number==3 and not (len(code)==2 and code==values["D"]):
                        continue
                    need(code not in rows, "Duplicate wage identity")
                    rows[code] = dict(row=n, **values)
                tables.append(rows)
            yield edition, *tables


def _amount(text):
    return Decimal(text.replace(",","").replace("$",""))


def _puf(path, edition):
    with ZipFile(path) as outer:
        member, = [s for s in outer.namelist() if ("Final Rule" if edition=="FR" else "Correction") in s]
        contents = outer.read(member)
    with ZipFile(BytesIO(contents)) as z:
        def read(suffix):
            name, = [s for s in z.namelist() if s.endswith(suffix)]
            text = z.read(name).decode("cp1252").replace("\r","")
            reader = csv.reader(StringIO(text), delimiter="\t")
            need(next(reader)[0]=="PROV","Provider column")
            out = {}
            for n,r in enumerate(reader,2):
                if not r or not any(r):
                    continue
                need(ID.fullmatch(r[0]) and r[0] not in out,"Invalid PUF key")
                out[r[0]] = (n,r)
            return out
        prov = read("provoccmix.txt")
        areas = read("ahw.txt")
        moves = read("reclasscbsageo.txt")
        # Occupation-survey dates can differ from S-3 dates. Use S-3 for report periods.
        s3 = read("S-3 Data PUF.txt" if edition=="CN" else "S3 Data PUF.txt")
    need(prov.keys()==areas.keys() and moves.keys()<=prov.keys() and
         set(s3)=={k for k in prov if k.isdigit()}, "PUF identity coverage")
    wages = {}
    inbound = {}
    for k,(n,r) in prov.items():
        need((r[3],r[7],r[5])==(areas[k][1][1],areas[k][1][3],areas[k][1][4]), "Area listing")
        wage,hours = _amount(r[7]), int(r[5].replace(",",""))
        need(hours>0 and _round(wage/hours,CENT)==_amount(r[10]), "Provider AHW")
        wages[k] = (wage,hours,r[3],n)
    for k,(_,r) in moves.items():
        if len(r[1])==2:
            need((r[4],r[5])==(prov[k][1][7],prov[k][1][5]), "Reclassified wage or hours")
            inbound.setdefault(r[1],set()).add(k)
    return wages, inbound, s3


def _average(wages, ids):
    if not ids:
        return None
    pay = sum(wages[k][0] for k in sorted(ids))
    hours = sum(wages[k][1] for k in ids)
    return _round(pay / hours,CENT)


def _variant(wages, ids, national, factor):
    avg = _average(wages,ids)
    if avg is None:
        return dict(n=0,ahw=None,index=None,floor=None)
    idx = _round(avg/national)
    return dict(n=len(ids), ahw=float(avg), index=float(idx), floor=float(_round(idx*factor)))


def _edition(path, edition, hospitals, table):
    wages, inbound, s3 = _puf(path,edition)
    national = _average(wages,set(wages))
    fr = edition=="FR"
    factor = Decimal(".973492" if fr else ".973452")
    need((len(wages),len(hospitals),len(table),national)==
         ((3033,3210,52,Decimal("58.83")) if fr else (3034,3211,52,Decimal("58.82"))),
         "Review table denominators")
    need(wages.keys()<=hospitals.keys() and all(w[2]==hospitals[k]["L"] for k,w in wages.items()),
         "Rural join or geography")
    states, imputed, singles = [], [], []
    for code,r in sorted(table.items()):
        if code in ("09","31","41"):
            need(r["K"]==r["G"],"Expected imputed floor")
            imputed.append(r["C"])
            continue
        # 88 FR 58971–77. Include each provider once even if it is in two groups.
        rural = {k for k in wages if code in (hospitals[k]["L"],hospitals[k]["P"])}
        stay = {k for k in rural if not (hospitals[k]["N"] or hospitals[k]["O"])}
        groups = (rural,stay,rural | inbound.get(code,set()))
        variants = [_variant(wages,g,national,factor) for g in groups]
        best = max(v["ahw"] for v in variants if v["n"])
        winning = [j for j,v in enumerate(variants) if v["ahw"]==best]
        ids = groups[winning[0]]
        result = variants[winning[0]]
        # ND, SD and WY are raised to 1.0000. Check their reported pre-frontier series.
        reference = _round(Decimal(r["O"] if r["L"]=="Y" else r["G"]))
        need(float(reference)==result["floor"],"Recheck "+edition+" rural index "+code)
        row = dict(state=r["C"], code=code, area_row=r["row"], variants=variants, winners=winning,
                   frontier=r["L"]=="Y", published=float(_round(Decimal(r["G"]))), **result)
        states.append(row)
        if len(ids)!=1 or code=="40":
            continue
        ccn, = ids
        s3_row, report = s3[ccn]
        wage,hours,geo,puf_row = wages[ccn]
        source = hospitals[ccn]
        need(_round(Decimal(source["J"]),CENT)==_round(wage/hours,CENT), "Provider wage check")
        # Table 2 contains alphanumeric facility records. Report both definitions explicitly.
        local = [k for k in hospitals if k.startswith(code)]
        matching = [k for k in local if _round(Decimal(hospitals[k]["F"]))==reference]
        singles.append(dict(**row,ccn=ccn,name=report[1],begin=report[2],end=report[3],geo=geo,
                            hours=hours,wages_cents=int(wage*100),puf_row=puf_row,s3_row=s3_row,
                            table_row=source["row"],rows=len(local),matching=len(matching),
                            numeric=sum(k.isdigit() for k in local),
                            numeric_matching=sum(k.isdigit() for k in matching),
                            members=sorted(rural),outbound=sorted(rural-stay),
                            inbound=sorted(groups[2]-rural)))
    need(len(states)==49 and [r["ccn"] for r in singles]==["070036","220177","300003"],
         "Reassess single-hospital cohorts")
    return dict(national=float(national),factor=float(factor),providers=len(wages),table_rows=len(hospitals),
                imputed=imputed,states=states),singles


def verify():
    paths = _evidence()
    results = {}
    for key, hospitals, table in _tables(paths["t27"]):
        results[key.lower()], singles = _edition(paths["w27"],key,hospitals,table)
        if key=="CN":
            results["singles"] = singles
    return results
