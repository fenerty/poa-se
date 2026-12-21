"""Trace specified financial records into public research files and ranking tables."""
import argparse
import csv
from datetime import date, datetime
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


def published_entries(text):
    """Read only the reviewed Figure 1 layout. A changed capture needs a new review."""
    need("Published Jun 10th, 2024" in text and "Data is accurate as of April 2024" in text,
         "Ranking edition changed")
    headers = re.findall(r"<thead>(.*?)</thead>", text, re.S)
    bodies = re.findall(r"<tbody>(.*?)</tbody>", text, re.S)
    need(len(headers)==len(bodies)==1, "Expected one ranking table")
    def cells(row, tag):
        fields = re.findall(r"<"+tag+r"\b[^>]*>(.*?)</"+tag+">", row, re.S)
        return [html.unescape(re.sub(r"<[^>]*>", "", cell)).strip().lstrip("\ufeff") for cell in fields]
    need(cells(headers[0],"th")==["Rank","ME hospital name","City","Definitive ID",
         "Net patient revenue","# of discharges","# of staffed beds","Explore dataset"], "Ranking fields changed")
    rows = []
    for ix,row in enumerate(re.findall(r"<tr>(.*?)</tr>",bodies[0],re.S),1):
        rank,name,city,publisher_id,net,discharges,beds,_ = cells(row,"td")
        need(rank==str(ix) and name and city and publisher_id.isdecimal(), "Unexpected ranking identity")
        need(net.startswith("$") and all(re.fullmatch(r"[1-9]\d{0,2}(,\d{3})*",s)
             for s in (net[1:],discharges,beds)), "Unexpected ranking value")
        rows.append(dict(rank=ix, publisher_id=publisher_id, city=city, net=int(net[1:].replace(",","")),
                         discharges=int(discharges.replace(",","")), beds=int(beds.replace(",",""))))
    need(len(rows)==len({r["publisher_id"] for r in rows})==10 and
         all(a["net"]>b["net"] for a,b in zip(rows,rows[1:])), "Unexpected ranking or tied revenue")
    return rows


def match_ranking(rows, reviewed, csv_text, count, profiles):
    """Find each revenue nationally before checking geography, counts or reviewed identities."""
    need({r["publisher_id"] for r in rows}==set(reviewed), "Unreviewed publisher ID")
    hits = {r["net"]:[] for r in rows}
    reader = csv.DictReader(io.StringIO(csv_text,newline=""))
    need(len(set(reader.fieldnames))==len(reader.fieldnames), "Duplicate summary header")
    seen = set()
    for line,r in enumerate(reader,2):
        report = r["rpt_rec_num"]
        need(report and report not in seen and None not in r and None not in r.values(), "Invalid summary row")
        seen.add(report)
        if r["Net Patient Revenue"]:
            amount = int(r["Net Patient Revenue"])
            if amount in hits:
                hits[amount].append((line,r))
    need(len(seen)==count, "CMS summary row count changed")
    results = []
    for row in rows:
        matches = hits[row["net"]]
        need(len(matches)==1, "Missing or ambiguous revenue match at rank "+str(row["rank"]))
        line,r = matches[0]
        review = reviewed[row["publisher_id"]]
        ccn,report = r["Provider CCN"],r["rpt_rec_num"]
        need(ccn==review["ccn"] and r["State Code"]=="ME" and r["City"]==row["city"].upper(),
             "Hospital identity changed")
        need(int(r["Total Discharges (V + XVIII + XIX + Unknown)"])==row["discharges"]
             and int(r["Number of Beds"])==row["beds"], "Discharge or bed count mismatch")
        begin,end = [datetime.strptime(r["Fiscal Year "+key+" Date"],"%m/%d/%Y").date().isoformat()
                     for key in ("Begin","End")]
        candidates = [w for w in profiles[ccn] if w["begin"]==begin and w["end"]==end]
        need(len(candidates)==1 and candidates[0]["net"]==row["net"] and candidates[0]["beds"]==row["beds"],
             "Missing, ambiguous or conflicting worksheet period")
        results.append(dict(row,ccn=ccn,label=review["label"],report=report,line=line,begin=begin,end=end,
                            worksheet_report=candidates[0]["report"]))
    need(len(results)==len({r["ccn"] for r in results})==len({r["report"] for r in results})==10,
         "Repeated hospital or report")
    return results


def state_value(lines, label, years):
    """Require the exact hospital or measure label and read FY2022 by column name."""
    header = " ".join(f"FY {year}" for year in years)
    need(sum(line.endswith(header) for line in lines)==1, "Maine fiscal columns changed")
    rows = [line[len(label)+1:].split() for line in lines if line.startswith(label+" ")]
    need(len(rows)==1 and len(rows[0])==len(years) and
         all(re.fullmatch(r"[1-9]\d{0,2}(,\d{3})*",v) for v in rows[0]), "Unexpected Maine row "+label)
    return int(rows[0][years.index(2022)].replace(",",""))


def state_pair(maine, first, second):
    """Compare two published leads. Keep the separate one-row substitution unchanged."""
    from pypdf import PdfReader

    need((first["ccn"],second["ccn"])==("200033","200009") and
         (first["begin"],first["end"])==(second["begin"],second["end"])==("2021-10-01","2022-09-30"),
         "Revisit Maine leaders and FY2022 period")
    sources = []
    measure = "Net Patient Service Revenue"

    def read(meta, report, pages, overview, locator):
        doc = PdfReader(io.BytesIO(check((ROOT/meta["path"]).read_bytes(),meta)))
        def lines(n):
            return [" ".join(s.split()) for s in doc.pages[n-1].extract_text().splitlines()]
        cover = " ".join(lines(1))
        produced = date.fromisoformat(meta["published"]).strftime("%m/%d/%y")
        need(f"Financial Data Report ({report})" in cover and "(Unconsolidated)" in cover
             and cover.endswith(produced) and "unconsolidated data obtained from audited financial statements"
             in " ".join(lines(overview)), "Maine edition or accounting scope changed")
        source_info = {k:meta[k] for k in ("title","publisher","published","captured_at","path","bytes","sha256")}
        sources.append(dict(source_info, report=report, pages=pages, locator=locator,
                            url=meta["url"].split("#")[0]))
        return [lines(page) for page in pages]

    # The earlier report uses one table per hospital. Its FY2022 column is last.
    eastern, portland = read(maine["sources"][0],"B",[87,47],5,
        "FY2022 net patient service revenue. Eastern Maine PDF p. 87 and Maine Medical Center p. 47.")
    need(eastern[0]=="Northern Light Eastern Maine Medical Center (continued)" and
         portland[0]=="Maine Medical Center (continued)", "Maine hospital heading changed")
    values = [state_value(lines,measure,range(2018,2023)) for lines in (eastern,portland)]

    # The later report puts both hospitals on a single page. FY2022 is now second.
    table, = read(maine["sources"][1],"A",[39],3,
        "FY2022 net patient service revenue. Both hospitals in Peer Group A, PDF p. 39.")
    need(table[0]==measure and table[3].startswith("Peer Group A Median ") and
         table[8].startswith("Peer Group B Median "), "Maine peer table changed")
    labels = ("NLH Eastern Maine Medical Center","MaineHealth Maine Medical Center")
    need(values==[state_value(table[:8],label,range(2021,2026)) for label in labels] and
         values[0]==maine["figures"]["patient"], "Maine revenue differs across reports")
    gap = values[0]-values[1]
    published = first["net"]-second["net"]
    need(gap<0<published, "Revisit the two published orders")
    return dict(year=2022, first=values[0], second=values[1], gap=gap, swing=published-gap, sources=sources)


def ranking(cfg, article, national, profiles, maine, fiscal):
    rows = published_entries(source(article).decode("utf-8"))
    published = next(r for r in cfg["sources"] if r["id"]=="definitive")
    need(published["published"]=="2024-06-10" and published["url"]==article["url"], "Ranking citation drift")
    lock = cfg["ranking"]
    editions = json.loads((ROOT/"config/cms.lock.json").read_bytes())["editions"]
    summary, = [e for e in editions if e["year"]==lock["summary_year"]]
    need(summary["path"]=="data/raw/cms/"+summary["sha256"]+".csv", "Unexpected summary path")
    data = check((ROOT/summary["path"]).read_bytes(),summary)
    entries = match_ranking(rows,lock["reviewed_hospitals"],data.decode(summary["encoding"]),summary["rows"],profiles)
    first,second = entries[:2]
    need(first["report"]==fiscal["report"] and first["net"]==fiscal["net"] and
         (first["begin"],first["end"])==(second["begin"],second["end"])==(maine["begin"],maine["end"]),
         "Leading periods changed")
    worksheet, = [r for r in profiles[first["ccn"]] if r["report"]==first["report"]]
    signal, = [s for s in worksheet["flags"] if s["id"]=="subtotal"]
    repeated = signal["cells"][0][1]
    alternative = maine["figures"]["patient"]
    need(repeated==signal["cells"][1][1] and fiscal["gross"]-repeated==maine["figures"]["gross"]
         and fiscal["net"]-repeated+1==alternative, "Maine reconciliation changed")
    need(all(r["net"]!=alternative for r in entries), "Handle tie explicitly")
    return dict(source="definitive",as_of="April 2024",first=first["net"],second=second["net"],
                alternative=alternative,before=1,after=1+sum(r["net"]>alternative for r in entries[1:]),
                repeated=repeated,reference=maine["sources"][0]["url"],entries=entries,
                summary=summary,atlas=national["inputs"]["atlas"],state_pair=state_pair(maine,first,second))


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
    inputs = {p:sha256((ROOT/p).read_bytes()).hexdigest() for p in
              ("pipeline/research_trace.py","config/cms.lock.json","config/eastern-maine.json")}
    for path in ("config/cms.lock.json","config/eastern-maine.json"):
        need(inputs[path]==national["inputs"]["files"][path],"National input drift "+path)
    rows = []
    profiles = {}
    for item in cfg["targets"]:
        ccn = item["ccn"]
        if ccn not in profiles:
            path = f"site/national/{nid}/{ccn[:2]}.js"
            profiles.update(json.loads(check((ROOT/path).read_bytes(),national["files"][path]).split(b" = ",1)[1][:-2]))
        cms, = [r for r in profiles[ccn] if r["report"]==item["report"]]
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
    rank = ranking(cfg,files["definitive"],national,profiles,maine,me)
    meta = dict(reports=len(rows),ccns=len(ccns),exact=len(rows),
                same_id=sum(r["report"]==r["external_report"] for r in rows),
                years=sum(len(r["annual"]) for r in rows),profiles=sum(bool(r["directory"]) for r in rows))
    data = dict(national=nid,inputs=dict(files=inputs),checked=cfg["checked"],stats=meta,rows=rows,ranking=rank,files=cfg["files"],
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
