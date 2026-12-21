"""Rebuild three publication checks from immutable local editions. No network calls."""
import argparse
from bisect import bisect_left, bisect_right
from itertools import combinations
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from hashlib import file_digest, sha256
import json
import logging
from pathlib import Path
import re
from statistics import median
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import duckdb
from pypdf import PdfReader

from pipeline.research_trace import need, read_rows
from pipeline import holy_family as followup

ROOT = Path(__file__).resolve().parents[1]
LOCK = "config/investigations.lock.json"
OUTPUT = ROOT / "site/investigations-data.js"
PROJECTION = "data/raw/national/reports.parquet"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def digest(path):
    with (ROOT / path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def checked(m):
    path = ROOT / m["path"]
    need(path.resolve() == path and path.is_relative_to(ROOT / "data/raw")
         and path.stat().st_size == m["bytes"] and digest(path) == m["sha256"], "Changed " + m["path"])
    return path


def load(path):
    return json.loads((ROOT / path).read_bytes())


def expect(text, *items):
    for item in items:
        need(item in text, "Missing source anchor " + item)


def one(db, ccn, year):
    result = db.execute("SELECT * FROM reports WHERE ccn=? AND year=?", [ccn, year])
    (row,) = result.fetchall()
    r = dict(zip([col[0] for col in result.description], row, strict=True))
    r["cells"] = json.loads(r["cells"])
    need(r["net"] - r["expenses"] == r["service"], "G-3 arithmetic")
    return r


def atlas_rows(c, year):
    base = ROOT / "site/data" / c["atlas"]
    file = f"{year}.js"
    data = (base / file).read_bytes()
    meta = load(base / "manifest.json")["site"][file]
    need(len(data) == meta["bytes"] and sha256(data).hexdigest() == meta["sha256"], "Atlas drift")
    return json.loads(data.split(b" = ", 1)[1].strip()[:-1])


def zero_options(amount):
    digits = str(amount)
    return {int(digits[:i] + digits[i+1:]) for i, digit in enumerate(digits) if digit == "0"}


def zero_screen(db):
    counts, scores = Counter(), []
    for report, gross, charges, amount in db.execute("""
        SELECT report, gross, charges, CAST(json_extract_string(cells, '$."G2/01900/002"[0]') AS BIGINT)
        FROM reports""").fetchall():
        counts["all"] += 1
        if any(v is None or v <= 0 for v in (gross, charges, amount)):
            continue
        counts["positive"] += 1
        if gross - charges < 100_000_000:
            continue
        counts["gap"] += 1
        choices = zero_options(amount)
        if choices:
            counts["tested"] += 1
            scores.append(min((abs(gross - amount + x - charges), report, x) for x in choices))
    scores.sort()
    need(scores[0][1] == "839482" and scores[0][0] < scores[1][0], "Revisit zero screen")
    return dict(counts=counts, replacement=scores[0][2], gap=scores[0][0], runner_up=scores[1][:2])


def workbook_rows(path, sheet="Downloadable_2024"):
    """Read the locked XLSX as typed literals. Keep missing and invalid markers distinct."""
    columns = "A C D E F K L M R S T U V X Y AB AE AU BA BL BM BN BO BP BQ DQ".split()
    with ZipFile(path) as z:
        book = ET.fromstring(z.read("xl/workbook.xml"))
        need([s.get("name") for s in book.iter(NS+"sheet")] == ["Cover Page",sheet],
             "Workbook layout")
        strings = ["".join(t.text or "" for t in si.iter(NS+"t"))
                   for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        cover = " ".join(strings[int(cell.findtext(NS+"v"))]
                         for cell in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(NS+"c")
                         if cell.get("t") == "s")
        expect(cover, '"NA" denotes invalid', '"." denotes missing', "December 30, 2025")
        with z.open("xl/worksheets/sheet2.xml") as stream:
            for _, row in ET.iterparse(stream):
                if row.tag != NS+"row":
                    continue
                values = {}
                for cell in row.iter(NS+"c"):
                    col = cell.get("r").rstrip("0123456789")
                    if col not in columns:
                        continue
                    kind, raw = cell.get("t","n"), cell.findtext(NS+"v")
                    need(cell.find(NS+"f") is None and kind in ("n","s") and raw is not None,
                         "Unexpected formula or missing value " + cell.get("r"))
                    values[col] = strings[int(raw)] if kind == "s" else Decimal(raw)
                yield int(row.get("r")), values
                row.clear()


def policy(path, hospital):
    stream = workbook_rows(path)
    line, labels = next(stream)
    need(line == 1 and labels["R"] == "Net Patient Revenue" and labels["U"] == "Net Income (Loss)"
         and labels["BP"] == "Commercial Hospital Operating Profit (Loss)"
         and labels["AU"] == "Commercial Operating Profit Margin", "Workbook columns")
    rows, positions = {}, {}
    for i, r in stream:
        need(r["A"] not in rows and i == len(rows)+2, "Duplicate or skipped workbook row")
        rows[r["A"]] = r
        positions[r["A"]] = i
        if r["A"] == hospital["ccn"]:
            need(i == 4289, "Unexpected Holy Family row")
    h = rows[hospital["ccn"]]
    for col, field in (("D","begin"),("E","end")):
        need(date(1899,12,30) + timedelta(days=int(h[col])) == hospital[field], "Wrong fiscal period")
    need(h["F"] == "HOLY FAMILY MEMORIAL INC" and h["R"] == h["V"] == "NA"
         and h["U"] == hospital["income"] and h["S"] == hospital["expenses"]
         and h["X"] == hospital["charges"], "Workbook matching")
    for r in rows.values():
        need(all(isinstance(r[k], Decimal) or r[k] in ("NA",".") for k in ("U","BP","R")), "Unknown marker")
    numeric = [r for r in rows.values() if isinstance(r["U"], Decimal)]
    need([r["A"] for r in numeric if not isinstance(r["R"], Decimal)] == [hospital["ccn"]], "Flag pattern")
    need(sum(r["U"] >= h["U"] for r in numeric) == 1, "Income rank")
    complete = [r for r in numeric if all(isinstance(r[k], Decimal) for k in ("R","S","T"))]
    need(all(abs(r["U"] + r["S"] - r["T"] - r["R"]) < Decimal(".01") for r in complete), "Income formula")
    implied = h["U"] + h["S"] - h["T"]
    need(implied == hospital["net"] and h["BM"] == ".", "Investigate implied revenue")
    diagnostic = sum(h[k] for k in ("BL","BN","BO","BP","Y")) - h["AB"] - h["AE"]
    need(abs(implied - diagnostic) < Decimal(".01"), "Payer reconciliation")
    commercial = [r["BP"] for r in rows.values() if isinstance(r["BP"], Decimal)]
    result = dict(rows=len(rows), numeric=len(numeric), complete=len(complete), implied=int(implied),
                  bp=float(h["BP"]), au=float(h["AU"]), bp_n=len(commercial),
                  bp_rank=1+sum(v > h["BP"] for v in commercial),
                  cells={k:str(h[k]) for k in ("Y","AB","AE","BL","BM","BN","BO","BP")})
    for key, field in (("national",None), ("wisconsin","K"), ("system","L")):
        values = [r["U"] for r in numeric if not field or r[field] == h[field]]
        result[key] = [len(values), int(sum(values)), int(sum(values)-h["U"])]
    result["members"] = [dict(ccn=r["A"], row=positions[r["A"]], name=r["F"], income=int(r["U"]),
                              begin=str(date(1899,12,30)+timedelta(days=int(r["D"]))),
                              end=str(date(1899,12,30)+timedelta(days=int(r["E"]))))
                         for r in numeric if r["L"] == h["L"]]
    need(result["system"] == [5,1188645446,-1035525144] and h["L"] == "HSI00000386"
         and sum(r["L"] == h["L"] for r in rows.values()) == 5, "Dashboard membership")
    groups = defaultdict(list)
    for r in rows.values():
        if r["K"] == "WI":
            groups[r["L"]].append(r)
    bars = []
    for identity, members in groups.items():
        valid = [m["U"] for m in members if isinstance(m["U"], Decimal)]
        if valid:
            bars.append(dict(name=members[0]["M"], code=identity, n=len(valid), rows=len(members), total=int(sum(valid))))
    bars.sort(key=lambda b:b["total"], reverse=True)
    need(len(groups) == 24 and len(bars) == 23 and bars[0]["code"] == h["L"]
         and sum(b["total"] for b in bars) == result["wisconsin"][1], "WI reconciliation")
    result["bars"] = bars
    return result


def dashboard(paths, p):
    chart = load(paths["comparison"])
    need(chart["filters"] == {"Metric":"Total Net Income (Loss)", "Year":"2024", "State":"Wisconsin",
                              "Health System":"(All)", "Bed Size":"All", "Hospital Ownership":"All"},
         "Recheck comparison filters")
    for b, observed in zip(reversed(p["bars"]), chart["rows"], strict=True):
        amount = f'${abs(b["total"]):,}'
        if b["total"] < 0:
            amount = "("+amount+")"
        need(observed == [b["name"],amount,b["rows"]], "Dashboard mismatch " + b["name"])
    for tag, position in (("froedtert",0), ("wisconsin",0), ("advocate",1), ("gundersen",-1)):
        bar = p["bars"][position]
        amount = f'${abs(bar["total"]):,}'
        if bar["total"] < 0:
            amount = "("+amount+")"
        text = paths["capture-"+tag+"-ax.txt"].read_text(encoding="utf8")
        expect(text, bar["name"], "Total Net Income (Loss)", "2024", amount, "Hospital Count")
        need(re.search(r"Hospital Count:.*?\btext "+str(bar["n"])+r"\b", text, re.S), "Wrong dashboard count")
    return p


def chart_rows(paths):
    # The PDF repeats names outside each page's visible region. Keep only dollar rows.
    data = []
    for page, pg in enumerate(PdfReader(paths["chart"]).pages[:6], 1):
        t = pg.extract_text(extraction_mode="layout")
        t = re.sub(r"(in Bloomer)( +CAH.*)\n \(521314\)", r"\1 (521314)\2", t)
        before = len(data)
        for line in t.splitlines():
            if "$" not in line or not re.search(r"\(52\d{4}\)", line):
                continue
            m = re.search(r"\((52\d{4})\)\s+(RPPS|CAH)\s+(?:(-?\d+\.\d+)%\s+)?\$", line)
            need(m, "Chartis row layout")
            ccn, _, rate = m.groups()
            # For both Sequestration and Bad Debt, fields are revenue, jobs, GDP.
            digits = [int(x) for x in re.findall(r"\d+", line[line.index("$"):].replace(",", ""))]
            need(len(digits) == 6, "Check Chartis layout")
            data.append((ccn, digits[0], digits[2], digits[3], digits[5],
                         float(rate) if rate else None, page, len(data) - before + 1))
        need(len(data) - before == [14, 14, 14, 14, 14, 7][page - 1], "Check Chartis layout")
    need(len({r[0] for r in data}) == len(data) == 77, "Check Chartis layout")
    need(data[31] == ("520107", 566886, 1389997, 89368, 219129, 95.3, 3, 4), "Check Chartis layout")
    return data


def sums(rows):
    return tuple(sum(r[i] for r in rows) for i in range(1, 5))


def matching_exclusions(rows, target):
    # Search 77 choose 7 sets exactly. Each sorted seven is partitioned into its
    # first three and last four. Bisect the first dollar column to prune possibilities.
    # With 70 rounded inputs and one rounded total, max deviation is $35.50,
    # hence $35 for differences of integers.
    total = sums(rows)
    delta = tuple(a-b for a,b in zip(total,target))
    triples = sorted((sum(rows[j][1] for j in k), k) for k in combinations(range(77), 3))
    first = [v[0] for v in triples]
    matches = []
    for a,b,c,d in combinations(range(3, 77), 4):
        ra, rb, rc, rd = rows[a], rows[b], rows[c], rows[d]
        need = delta[0] - ra[1] - rb[1] - rc[1] - rd[1]
        if need < first[0]-35 or need > first[-1]+35:
            continue
        for index in range(bisect_left(first, need-35), bisect_right(first, need+35)):
            i,j,k = triples[index][1]
            if k >= a:
                continue
            removed = (rows[i], rows[j], rows[k], ra, rb, rc, rd)
            if all(abs(s-t) <= 35 for s,t in zip(sums(removed),delta)):
                matches.append(sorted(v[0] for v in removed))
    return matches


def chartis(paths):
    rows = chart_rows(paths)
    nat = PdfReader(paths["nat"]).pages[0].extract_text(extraction_mode="layout")
    line, = [" ".join(l.split()) for l in nat.splitlines() if l.strip().startswith("WI ")]
    expect(nat, "Outliers are excluded")
    expect(line, "WI N 77 1 11 14% 7.5% 15.7% $ 19,935,905 280 $ 42,087,965 $ 8,951,151 123 $ 18,473,860")
    target = (19935905, 42087965, 8951151, 18473860)
    fractions = [(a,b) for b in range(1,78) for a in range(b+1) if round(100*a/b,1) == 15.7]
    need(fractions == [(8,51),(11,70)] and sum(sorted((r[1] for r in rows), reverse=True)[:51]) < target[0]-26,
         "Reassess denominator")
    numeric = [r for r in rows if r[5] is not None]
    exclusions = matching_exclusions(rows, target)
    need(exclusions == [sorted(r[0] for r in rows if r[5] is None or r[0] == "520107")], "Chartis subset")
    kept = [r for r in rows if r[0] not in exclusions[0]]
    def summary(values):
        return dict(n=len(values), losses=sum(v[5]<0 for v in values), median=round(median(v[5] for v in values),1),
                    totals=sums(values))
    return dict(numeric=summary(numeric), kept=summary(kept), target=target, excluded=exclusions[0])


def holy_family(db, c, paths):
    h, later = (one(db,"520107",y) for y in (2023,2024))
    need(h["end"] + timedelta(days=1) == later["begin"] and h["report"] == "839482", "Filing dates")
    ids = []
    for hospital in (h,later):
        (t,) = [r for r in atlas_rows(c,hospital["year"]) if r[0] == "520107"]
        need(t[5:11] == [str(hospital[k]) for k in ("begin","end")] +
             [hospital[k] for k in ("net","expenses","service","income")], "YieldGuard period")
        ids.append(t[11])
    scenario = zero_screen(db)
    cells = h["cells"]
    outpatient = cells["G2/01900/002"][0]
    need(outpatient == cells["G2/01900/003"][0] and cells["G2/02800/003"][0] == h["gross"]
         and h["gross"] - h["allowances"] == h["net"]
         and h["service"] + h["other_income"] == h["income"], "Reconcile G-2 and G-3")
    delta = outpatient - scenario["replacement"]
    original = {k:h[k] for k in ("gross","net","service","income")}
    test = {k:v-delta for k,v in original.items()}
    need(abs(test["gross"]-h["charges"]) == scenario["gap"], "Scenario gap")
    wha = dict(gross=320782922, allowances=237730922, net=83052000, income=-23276000)
    survey = PdfReader(paths["wha"])
    expect(survey.pages[0].extract_text(), "178 Froedtert Holy Family Memorial", "07/01 to 06/30", "FY 2024")
    expect(survey.pages[3].extract_text(), *(f"${abs(v):,}" for v in wha.values()), "-$23,276,000")
    need(wha["gross"] - wha["allowances"] == wha["net"], "WHA arithmetic")
    expect(PdfReader(paths["ha24"]).pages[73].extract_text(), "520107", "95.3%", "2,224,170,590",
           "2,330,494,373", "11/6/2026")
    drop = 100*(later["net"]/h["net"]-1)
    change = 100*(later["service"]/later["net"] - h["service"]/h["net"])
    expect(paths["yield"].read_text("utf8"), "520107", *("CMS report "+i for i in ids),
           f'${h["net"]:,}', f'${later["net"]:,}', f'${h["income"]:,}', f"fell {-drop:.1f}%")
    expect(paths["hfa"].read_text("utf8"), "520107", "2023-07-01 to 2024-06-30", "2024-07-01 to 2025-06-30",
           f'${h["net"]:,}', f'${later["net"]:,}', f"{-drop:.1f}%", f"{-change:.1f} percentage points")
    expect(paths["home"].read_text("utf8"), "120 billion")
    with ZipFile(paths["definitions"]) as doc:
        expect(" ".join(ET.fromstring(doc.read("word/document.xml")).itertext()),
               "Commercial Hospital Operating Profit", "Commercial Operating Profit Margin")
    return dict(publications=followup.replay(db, c, paths, workbook_rows, delta),
                screen=scenario, original=original, test=test, wha=wha, outpatient=outpatient,
                charges=h["charges"], allowances=h["allowances"], expenses=h["expenses"],
                other=h["other_income"], later={k:later[k] for k in ("net","service","expenses","report")},
                ids=ids, policy=dashboard(paths,policy(paths["hct"], h)), chartis=chartis(paths))


def historical(path, targets):
    """Stream the ten FY2013 records. Member rows are one-based, without headers."""
    with ZipFile(path) as z:
        rpt, = [s for s in z.namelist() if s.upper().endswith("_RPT.CSV")]
        nmrc, = [s for s in z.namelist() if s.upper().endswith("_NMRC.CSV")]
        records = {}
        lines = z.read(rpt).decode("latin-1").splitlines()
        for n, line in enumerate(lines, 1):
            a = line.split(",")
            if a[2] in targets:
                need(a[0].isdigit() and a[0] not in records, "Duplicate RPT sequence")
                records[a[0]] = dict(ccn=a[2], report=a[0], rpt=n, status=a[4],
                                     begin=a[5], end=a[6], processed=a[7], cells={})
        need(len(records) == len(targets) and {v["ccn"] for v in records.values()} == set(targets),
             "Missing or ambiguous provider")
        pattern = re.compile(b"^(" + b"|".join(k.encode() for k in records) +
                             rb"),(?:G300000,(00[12345]00|02300),00100|S300001,01400,00200),([^\r\n]+)", re.M)
        offset = 0
        with z.open(nmrc) as stream:
            while block := stream.read(8*1024*1024):
                if not block.endswith(b"\n"):
                    block += stream.readline()
                for hit in pattern.finditer(block):
                    cells = records[hit[1].decode()]["cells"]
                    key = str(int(hit[2])//100) if hit[2] else "beds"
                    need(key not in cells, "Duplicate worksheet cell")
                    cells[key] = [int(hit[3]), offset+block.count(b"\n", 0, hit.start())+1]
                offset += block.count(b"\n")
        return dict(reports=len(lines), member=nmrc, records={v["ccn"]:v for v in records.values()})


def profit(cells):
    gross, deductions, net, expense, service = (cells[str(n)][0] for n in range(1,6))
    need(gross - deductions == net and net - expense == service, "G-3 profit identity")
    return service + cells.get("23", [0])[0]


def study(db, c, paths):
    paper = PdfReader(paths["study"])
    expect(paper.pages[1].extract_text(), "2,993", "government appropriations")
    exhibit = paper.pages[4].extract_text()
    expect(exhibit, "Exhibit 3", "Gundersen Lutheran", "Norton Hospital", "Swedish Medical")
    expect(PdfReader(paths["ha13"]).pages[163].extract_text(), "520087", "Amended", "302,474,941")
    targets = {r[0] for r in c["exhibit"]}
    need(len(targets) == len(c["exhibit"]) == 10, "Article crosswalk")
    sources = [historical(paths[key], targets) for key in ("nber-2015-7","nber-2015-11","nber-2013")]
    rows = []
    for ccn, name, state, beds, amount in c["exhibit"]:
        expect(exhibit, f"${amount:.1f}m")
        w = one(db, ccn, 2013)
        need(w["state"] == state and w["beds"] == beds and date(2012,10,1) <= w["begin"] < date(2013,10,1),
             "Verify study identity")
        versions = [s["records"][ccn] for s in sources]
        period = [d.strftime("%m/%d/%Y") for d in (w["begin"],w["end"])]
        for record in versions:
            need([record["begin"],record["end"]] == period and record["cells"]["beds"][0] == beds,
                 "Historical period or bed count")
        cells = {str(i):w["cells"][f"G3/{i:03}00/001"] for i in (1,2,3,4,5,23)
                 if f"G3/{i:03}00/001" in w["cells"]}
        versions.append(dict(ccn=ccn, report=w["report"], rpt=w["rpt_row"], status=w["status"],
                             begin=period[0], end=period[1], processed=w["processed"].strftime("%m/%d/%Y"), cells=cells))
        for v in versions:
            v["profit"] = profit(v["cells"])
            v["match"] = round(v["profit"]/1e6,1) == amount
        rows.append(dict(ccn=ccn, name=name, state=state, beds=beds, amount=amount, versions=versions))
    matches = [sum(r["versions"][i]["match"] for r in rows) for i in range(4)]
    need(matches == [10,9,7,7], "Recheck study editions")
    return dict(rows=rows, matches=matches, files=[{k:s[k] for k in ("member","reports")} for s in sources])


def group_summary(pairs):
    totals = Counter()
    items = []
    for t, record in pairs:
        rid, n, e, s, income, line = record
        need(t[7] > 0 and n > 0 and t[7]-t[8] == t[9] and n-e == s, "Unusable pair")
        totals.update(dict(size=1, ids=int(t[11] != rid), old_n=t[7], old_s=t[9], new_n=n, new_s=s))
        if t[7:10] != [n,e,s]:
            items.append(dict(ccn=t[0], name=t[1], begin=t[5], end=t[6], summary=t[11], worksheet=rid,
                              csv=t[12]+1, rpt=line, old=t[7:11], new=[n,e,s,income]))
    return dict(totals, changes=items)


def california(db, c, paths):
    index = defaultdict(list)
    for year, ccn, a, b, *values in db.execute("""
        SELECT year, ccn, begin, "end", report, net, expenses, service, income, rpt_row FROM reports
    """).fetchall():
        index[year,ccn,str(a),str(b)].append(values)
    groups = defaultdict(list)
    seen = set()
    for year in range(2011,2025):
        for t in atlas_rows(c,year):
            if t[13] != "Included":
                continue
            key = year,t[0],t[5],t[6]
            need(key not in seen and len(index[key]) == 1, "Ambiguous or missing matched period")
            seen.add(key)
            groups[year,t[3],t[4]].append((t,index[key][0]))
    counts = Counter()
    changed = []
    for (year,state,kind), pairs in sorted(groups.items()):
        row = group_summary(pairs)
        counts.update(dict(groups=1, rows=row["size"], ids=row["ids"], changed=len(row["changes"])))
        if row["changes"]:
            changed.append(dict(row,year=year,state=state,kind=kind))
    need(counts["rows"] == len(seen) == 61603 and counts["groups"] == 1344, "Revisit fixed cohort")
    (flip,) = [r for r in changed if r["old_s"] * r["new_s"] < 0]
    (la,) = flip["changes"]
    need((flip["year"],flip["state"],flip["kind"],la["ccn"]) == (2018,"CA","STH","050373")
         and flip["old_s"]-la["old"][2] == flip["new_s"]-la["new"][2]
         and flip["old_n"]-la["old"][0] == flip["new_n"]-la["new"][0], "Attribution")
    expect(paths["la"].read_text("utf8"), "050373", "2018-07-01 to 2019-06-30 (CMS report 683947)", "$2,920,824,261")
    expect(PdfReader(paths["ha19"]).pages[90].extract_text(), "050373", "1,483,845,000", "(389,060,954)")
    county = PdfReader(paths["lacounty"]).pages[69].extract_text()
    expect(county,"LAC+USC","(in thousands)","527,859 1,483,845 275,116","1,683,815","189,543",
           "(10,427)", "(389,060)", "369,607", "199,426")
    h = one(db,"050373",2018)
    need([h[k] for k in ("net","expenses","service","income")] == la["new"]
         and h["net"] == 1483845*1000 and h["income"] + 389060000 == -954, "County bridge")
    individual = [m["ccn"] for r in changed for m in r["changes"] if m["old"][2]*m["new"][2]<0]
    need(individual == ["050373","111305","011304"], "Check individual reversals")
    return dict(counts=counts, groups=changed, individual=individual)


def research_links():
    config = load("config/research-trace.json")
    (meta,) = [m for m in config["files"] if m["id"] == "reports"]
    anchors = {"520107":("2023-07-01","2024-06-30",2330494373,110462417),
               "050373":("2018-07-01","2019-06-30",2920824261,1701923832)}
    matches = []
    for r in read_rows(meta,set(anchors)):
        start, end, net, expense = anchors[r["pn"]]
        if (r["fy_bgn_dt"],r["fy_end_dt"]) != (start,end):
            continue
        need((int(r["netpatrev"]),int(r["opexp"])) == (net,expense), "Academic source amounts")
        if r["pn"] == "520107":
            need(r["opoprev"] == "2497200622", "Outpatient entry")
        matches.append([r["line"],r["rpt_rec_num"]])
    need(sorted(matches) == [[15051,"683947"],[169288,"788475"]], "Research report links")
    return dict(meta, publisher="Adam Sacarny", title="Hospital cost reports", locator="hcris_rpt.csv / rows 15,051 and 169,288")


def build():
    c = load(LOCK)
    base = ROOT / "site/data" / c["atlas"]
    manifest = load(base / "manifest.json")
    national = load("data/national/"+c["national"]+"/manifest.json")
    need(manifest["id"] == national["inputs"]["atlas"] == c["atlas"]
         and national["id"] == c["national"] and digest(PROJECTION) == c["projection_sha256"], "Parent release")
    deps = [LOCK, "pipeline/investigations.py", "pipeline/holy_family.py", "pipeline/research_trace.py", "config/cms.lock.json",
            "config/research-trace.json", "config/worksheet.lock.json", "config/revisions.lock.json",
            "site/data/"+c["atlas"]+"/manifest.json", "data/national/"+c["national"]+"/manifest.json"]
    sources = c["editions"].copy()
    paths = {m["id"]:checked(m) for m in sources}
    need(len(paths) == len(sources), "Duplicate publication ID")
    (archive,) = [m for m in load("config/revisions.lock.json")["editions"] if m["year"]==2013]
    paths["nber-2013"] = checked(archive)
    sources.append(dict(archive, id="nber-2013", title="FY2013 mirror", locator="RPT and NMRC / February 2023",
                        modified=archive["last_modified"]))
    for m in load("config/worksheet.lock.json")["editions"]:
        if m["year"] in (2013,2018,2022,2023,2024):
            sources.append(dict(m, publisher="CMS", title="FY"+str(m["year"])+" detailed worksheets",
                                modified=m["last_modified"], locator="Provider reports and numeric cells"))
    for m in load("config/cms.lock.json")["editions"]:
        if m["year"] in (2018,2023,2024):
            sources.append(dict(m, id="summary-"+str(m["year"]), publisher="CMS", title="FY"+str(m["year"])+" summary",
                                locator="Original provider rows and fiscal periods"))
    with duckdb.connect() as db:
        db.read_parquet(str(ROOT / PROJECTION)).create_view("reports")
        result = dict(atlas=c["atlas"],national=c["national"],files={p:digest(p) for p in deps},
                      family=holy_family(db,c,paths), paper=study(db,c,paths), california=california(db,c,paths))
        sources.append(research_links())
    result["sources"] = [{k:m[k] for k in ("id","title","publisher","url","locator","captured_at","bytes","sha256",
                          "modified","published","page","member","csv_bytes","csv_sha256") if k in m} for m in sources]
    need(len({s["id"] for s in sources}) == len(sources) and all(s["url"].startswith("https://") for s in sources),
         "Invalid source register")
    return result


def encode(obj):
    return json.dumps(obj, separators=(",",":"), allow_nan=False).replace("<", r"\u003c")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = build()
    result["id"] = sha256(encode(result).encode()).hexdigest()[:16]
    out = ("window.MOC_INVESTIGATIONS = "+encode(result)+";\n").encode()
    if args.verify:
        need(OUTPUT.read_bytes() == out, "Selected investigation evidence differs")
    else:
        OUTPUT.write_bytes(out)
    print(result["id"], len(out), result["family"]["policy"]["system"], result["paper"]["matches"],
          dict(result["california"]["counts"]))


if __name__ == "__main__":
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    main()
