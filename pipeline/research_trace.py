"""Trace specified financial records into public research files and ranking tables."""
import argparse
import csv
from datetime import date
from hashlib import sha256
import html
import io
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
import zlib

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT/"config/research-trace.json"
OUTPUT = ROOT/"site/research-trace-data.js"


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def check(b, meta):
    need(len(b)==meta["bytes"] and sha256(b).hexdigest()==meta["sha256"], "Changed input "+meta.get("id",""))
    return b


def source(m, fetch=False):
    path = ROOT/m["path"]
    need(path.resolve().is_relative_to(ROOT/"data/raw/research-trace"), "Unexpected path")
    if fetch and not path.exists():
        headers = {}
        if "offset" in m:
            start = m["offset"]
            headers["Range"] = f"bytes={start}-{start+m['bytes']-1}"
        with urlopen(Request(m["url"], headers=headers), timeout=90) as response:
            if headers:
                need(response.status==206, "Publisher did not honor range")
            data = check(response.read(m["bytes"]+1), m)
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    return check(path.read_bytes(),m)


def read_rows(meta, ccns):
    raw = source(meta)
    if "member" in meta:
        raw = zlib.decompress(raw,-15)
        need(len(raw)==meta["csv_bytes"] and sha256(raw).hexdigest()==meta["csv_sha256"],"Changed CSV")
    reader = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig"))
    fields = next(reader)
    if meta["id"]=="zenodo":
        need(not any("rev" in key.lower() for key in fields),"Reassess panel variables")
    ix = fields.index("pn" if "pn" in fields else "ccn")
    for line,row in enumerate(reader,2):
        if row[ix] in ccns:
            yield dict(zip(fields,row,strict=True),line=line)


def dates(row):
    return date.fromisoformat(row["fy_bgn_dt"]),date.fromisoformat(row["fy_end_dt"])


def annual(year, fiscal, target, calendar):
    """Rebuild the entire year, including any adjacent fiscal periods."""
    first,last = date(year,1,1),date(year,12,31)
    cursor = first.toordinal()
    parts = []
    for r in sorted(fiscal,key=dates):
        start,end = dates(r)
        if start>last or end<first:
            continue
        a,b = max(start,first),min(end,last)
        need(a.toordinal()==cursor,"Gap or overlap in calendar year")
        cursor = b.toordinal()+1
        days, length = (b-a).days+1,(end-start).days+1
        parts.append(dict(report=r["rpt_rec_num"],line=r["line"],days=days,period_days=length,
                          net=int(r["netpatrev"]),contribution=int(r["netpatrev"])*days/length))
    need(cursor==last.toordinal()+1 and len(parts)==int(calendar["nreports"]), "Incomplete year")
    total = sum(p["contribution"] for p in parts)
    need(abs(total-float(calendar["netpatrev"])) < 0.005,"Synthetic total mismatch")
    main, = [p for p in parts if p["report"]==target]
    return dict(year=year,line=calendar["line"],net=float(calendar["netpatrev"]),parts=parts,
                days=main["days"],period_days=main["period_days"],contribution=main["contribution"])


def visible(meta):
    return " ".join(html.unescape(re.sub(r"<[^>]*>"," ",source(meta).decode("utf-8"))).split())


def ranking(text, net, alternative):
    need("Data is accurate as of April 2024" in text, "Edition changed")
    rows = text.split("Explore dataset 1 Northern Light Eastern Maine Medical Center Bangor 1862 ",1)[1].split("Fig. 1",1)[0]
    amounts = [int(n.replace(",","")) for n in re.findall(r"\$([\d,]+)",rows)]
    need(len(amounts)==10 and amounts[0]==net and sorted(amounts,reverse=True)==amounts,
         "Unexpected ranking")
    need("2 Maine Medical Center" in rows and amounts[0]>amounts[1], "Comparator changed")
    need(alternative not in amounts[1:], "Handle tie explicitly")
    return dict(source="definitive",as_of="April 2024",first=net,second=amounts[1],
                alternative=alternative,before=1,after=1+sum(a>alternative for a in amounts[1:]))


def directory(row, meta):
    txt = visible(meta)
    yr = row["directory"]["year"]
    val = f'${row["net"]:,}'
    if meta["id"]=="almanac":
        need(f'Maine Hospital Selection List - {yr}' in txt and
             f'{row["ccn"]} NORTHERN LIGHT EASTERN MAINE MEDICAL CENTER BANGOR ME 2 1 {val}' in txt,
             "Unexpected directory")
    else:
        need("CMS CCN "+row["ccn"] in txt and f"{yr} {val} " in
             txt.split("Fiscal year Net patient revenue Adult and pediatric beds",1)[1].split("Patient-care operating margin")[0],
             "Directory match missing")


def build():
    cfg = json.loads(LOCK.read_bytes())
    files = {m["id"]:m for m in cfg["files"]}
    for entry in files.values():
        source(entry)
    ccns = {r["ccn"] for r in cfg["targets"]}
    fiscal = list(read_rows(files["reports"],ccns))
    cal = list(read_rows(files["years"],ccns))
    panel = list(read_rows(files["zenodo"],ccns))
    nid = cfg["national"]
    national = json.loads((ROOT/f"data/national/{nid}/manifest.json").read_bytes())
    need(national["id"]==nid and json.loads((ROOT/"site/national-data.js").read_bytes()
         .split(b"window.MOC_NATIONAL = ",1)[1][:-2])["id"]==nid, "National release mismatch")
    rows = []
    for item in cfg["targets"]:
        ccn = item["ccn"]
        path = f"site/national/{nid}/{ccn[:2]}.js"
        records = json.loads(check((ROOT/path).read_bytes(),national["files"][path]).split(b" = ",1)[1][:-2])
        cms, = [r for r in records[ccn] if r["report"]==item["report"]]
        current = {k:cms[k] for k in ("year","begin","end","gross","net","expenses")}
        own = [r for r in fiscal if r["pn"]==ccn]
        period = (cms["begin"],cms["end"])
        ext, = [r for r in own if (r["fy_bgn_dt"],r["fy_end_dt"])==period]
        control, = [r for r in panel if r["ccn"]==ccn and (r["first_begin"],r["last_end"])==period]
        need(tuple(int(ext[k]) for k in ("netpatrev","opexp","tottotrev"))==
             (cms["net"],cms["expenses"],cms["gross"]), "Report values differ")
        row = dict(item,**current,external_report=ext["rpt_rec_num"],line=ext["line"],panel_line=control["line"],annual=[])
        start,end = dates(ext)
        for year in range(start.year,end.year+1):
            record, = [r for r in cal if r["pn"]==ccn and int(r["ayear"])==year]
            row["annual"].append(annual(year,own,ext["rpt_rec_num"],record))
        if row["directory"]:
            directory(row,files[row["directory"]["source"]])
        rows.append(row)
    maine = json.loads((ROOT/"config/eastern-maine.json").read_bytes())
    me, = [r for r in rows if r["report"]==maine["report"]]
    check((ROOT/maine["sources"][0]["path"]).read_bytes(),maine["sources"][0])
    rank = ranking(visible(files["definitive"]),me["net"],maine["figures"]["patient"])
    rank["reference"] = maine["sources"][0]["url"]
    meta = dict(reports=len(rows),ccns=len(ccns),exact=len(rows),
                same_id=sum(r["report"]==r["external_report"] for r in rows),
                years=sum(len(r["annual"]) for r in rows),profiles=sum(bool(r["directory"]) for r in rows))
    data = dict(national=nid,checked=cfg["checked"],stats=meta,rows=rows,ranking=rank,files=cfg["files"],
                sources=cfg["sources"],queries=cfg["queries"],config_sha256=sha256(LOCK.read_bytes()).hexdigest())
    compact = lambda obj: json.dumps(obj,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    data["id"] = sha256(compact(data).encode()).hexdigest()[:16]
    return data, ("window.MOC_TRACE = "+compact(data)+";\n").encode()


def run(verify=True,fetch=False):
    if fetch:
        for m in json.loads(LOCK.read_bytes())["files"]:
            source(m,True)
    data,js = build()
    if not verify:
        OUTPUT.write_bytes(js)
    need(js==OUTPUT.read_bytes(),"Trace payload changed")
    return data


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    g = parser.add_mutually_exclusive_group()
    for name in ("verify","build","fetch"):
        g.add_argument("--"+name, action="store_true")
    args = parser.parse_args()
    d = run(verify=not args.build,fetch=args.fetch)
    print(d["id"],d["stats"])
