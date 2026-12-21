"""Trace Holy Family into specific national benchmarks. Published rates are rounded."""
from decimal import Decimal
import html
import json
import re
from statistics import median
from urllib.parse import urlsplit

from pypdf import PdfReader

from pipeline.research_trace import need


def numeric(value):
    return isinstance(value, Decimal)


def total(rows, field):
    return int(sum(row[field] for row in rows if numeric(row[field])))


def rate_set(rows):
    """Separate sums deliberately reproduce spreadsheet treatment of text markers."""
    revenue, expense, income = [total(rows, f) for f in ("R","S","U")]
    need(revenue > 0, "Missing revenue denominator")
    return dict(n=len(rows), revenue=revenue, expense=expense, income=income,
                net=100*income/revenue, operating=100*(revenue-expense)/revenue)


def compare_downloads(paths, reader):
    rows, lines = {}, []
    for key, sheet in (("hct","Downloadable_2024"), ("five","Downloadable_2020-24"), ("all","Downloadable")):
        stream = reader(paths[key],sheet)
        _, header = next(stream)
        need([header[f] for f in ("A","C","U","BA","BQ","DQ")] ==
             ["CCN#","Year","Net Income (Loss)","Adjusted Patient Discharges","Operating Profit (Loss)","Multiple MCRs"],
             "Recheck HCT headers")
        data = {}
        for line, row in stream:
            if row["C"] != 2024:
                continue
            ccn = row["A"]
            need(ccn not in data and re.fullmatch(r"\d{6}",ccn), "HCT identity")
            data[ccn] = row
            if ccn == "520107":
                lines.append(line)
        if key == "hct":
            rows = data
        else:
            need(data == rows, "Different FY2024 observations in "+sheet)
    need(len(rows)==4468 and lines == [4289,21654,62105], "Unexpected FY2024 coverage")
    return rows, lines


def normalized(path):
    source = path.read_text(encoding="utf8")
    markup = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", source)
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", markup)).split())


def indiana(paths, rows):
    report = PdfReader(paths["efi"])
    claim = report.pages[0].extract_text()
    need("43% above" in claim and "January 27, 2026" in claim, "EFI publication")
    rates = " ".join(report.pages[1].extract_text().split())
    need("Indiana -4.8% 12.9% National -3.9% 9.0%" in rates, "EFI margins")
    for key in ("incap","ipm"):
        news = normalized(paths[key])
        need("43% above the national average" in news and "12.9% versus 9%" in news, "EFI coverage")
    state = {k:r for k,r in rows.items() if r["K"] == "IN"}
    matched = set()
    groups = []
    for page in (3,4,5,7,8):
        group = []
        for line in report.pages[page-1].extract_text().splitlines():
            if "$" not in line:
                continue
            dollars = tuple(int(v.replace(",","").replace("(","-").replace(")",""))
                            for v in re.findall(r"(\(?[\d,]+\)?)\s*\$", line))
            ccns = [k for k,r in state.items() if tuple(r[f] for f in ("R","S","T","U")) == dollars]
            need(len(ccns) == 1 and ccns[0] not in matched, "Nonunique appendix record")
            matched.add(ccns[0])
            group.append(state[ccns[0]])
        n, revenue, income = len(group), total(group,"R"), total(group,"U")
        income_text = f"({-income:,})" if income < 0 else f"{income:,}"
        need(f"{n} ${revenue:,} ${income_text}" in rates, "Appendix subtotal")
        groups.append([page,n,revenue,income])
    need(len(matched)==114 and state.keys()-matched=={"150173"}, "EFI coverage")
    listed = rate_set([state[k] for k in matched])
    all_state = rate_set(list(state.values()))
    need(state["150173"]["R"] == state["150173"]["U"] == "." and
         listed["income"] == all_state["income"] == 4041554244 and
         listed["revenue"] == all_state["revenue"] == 31425238110, "Indiana totals")
    return dict(appendix=listed, state=all_state, groups=groups)


def paired_omissions(years):
    """Remove the same provider from both years without editing either filing."""
    need([y["year"] for y in years] == [2023, 2024], "Prism period order")
    providers = {r["ccn"] for r in years[0]["records"]}
    for group in years:
        records = group["records"]
        need(len(records) == len(providers) == 6 and
             providers == {r["ccn"] for r in records}, "Prism paired membership")
        need(sum(r["service"] for r in records) == group["service"], "Prism full sum")
    tests = []
    for ccn in sorted(providers):
        pair = [sum(r["service"] for r in y["records"] if r["ccn"] != ccn) for y in years]
        tests.append(dict(omitted=ccn, prior=pair[0], latest=pair[1], change=pair[1]-pair[0]))
    # Each amount must appear in exactly five of the six remaining groups.
    for year, field in zip(years, ("prior", "latest")):
        need(sum(r[field] for r in tests) == 5*year["service"], "Prism omission reconciliation")
    return tests


def prism(db, paths, sources, delta):
    """Keep the six HCRIS disclosures distinct from the five-hospital HCT group."""
    summary = paths["Prism"].read_text(encoding="utf8")
    need(all(x in summary for x in ("AI-composed","$1.16B","$297M","$3.55B","$4.53B","HCRIS",
                                     "operating performance is exceptionally strong")),
         "Check strategic summary")
    ccns = dict(froe="520177",menomonee="520103",west="520063",holy="520107",pleasant="520021",berlin="520213")
    links = {urlsplit(m["url"]).path for m in sources if m["id"] in ccns}
    need(links == set(re.findall('href="(/hospitals/[^"]+)"',summary)) and len(links)==6, "Prism set")
    groups = []
    for year in (2023,2024):
        records = []
        for key,ccn in ccns.items():
            # Read only literal financial records. Publisher scripts are never evaluated.
            text = paths[key].read_text("utf8").replace(chr(92)+'"', '"')
            pattern = r'\{"hospital_id":\d+,"fiscal_year":\d+,"provider_number":"'+ccn+r'"[^{}]+\}'
            (item,) = [r for r in map(json.loads,re.findall(pattern,text)) if r["fiscal_year"] == year]
            start, end = item["fiscal_year_begin"], item["fiscal_year_end"]
            need((start,end)==(f"{year-1}-07-01", f"{year}-06-30"), "Prism dates")
            (row,) = db.execute('SELECT report, net, expenses, service, income FROM reports '
                                'WHERE ccn=? AND begin=? AND "end"=?',[ccn,start,end]).fetchall()
            need(row[1:] == tuple(item[k] for k in ("net_patient_revenue","total_operating_expenses",
                                                     "operating_income","net_income"))
                 and row[1]-row[2]==row[3], "Prism amounts")
            records.append(dict(ccn=ccn,report=row[0],revenue=row[1],service=row[3]))
        groups.append(dict(year=year,records=records,revenue=sum(r["revenue"] for r in records),
                           service=sum(r["service"] for r in records)))
    prior, latest = groups
    need((round(prior["revenue"]/1e9,2),round(latest["revenue"]/1e9,2),
          round(prior["service"]/1e6),round(latest["service"]/1e9,2)) == (3.55,4.53,297,1.16),
         "Prism headline")
    omissions = paired_omissions(groups)
    need([t["omitted"] for t in omissions if t["change"] <= 0] == ["520107"],
         "Recheck the recovery claim")
    return dict(years=groups, scenario=latest["service"]-delta, omissions=omissions)


def replay(db, config, paths, reader, delta):
    rows, lines = compare_downloads(paths,reader)
    all_rows = list(rows.values())
    h = rows["520107"]
    need(h["U"]==2224170590 and h["R"]==h["V"]==h["BQ"]=="NA", "Holy Family flags")
    paired = [r for r in all_rows if numeric(r["U"]) and numeric(r["R"])]
    need(len(paired)==4360 and [r["A"] for r in all_rows if numeric(r["U"]) and not numeric(r["R"])] == ["520107"],
         "Investigate unmatched income")
    original = rate_set(all_rows)
    omitted = rate_set([r for r in all_rows if r["A"] != "520107"])
    complete = rate_set(paired)
    need(complete["net"] == omitted["net"] and original["income"]-omitted["income"]==h["U"],
         "Margin numerator")
    discharges = [int(r["BA"]) for r in all_rows if numeric(r["BA"])]
    need("74 million adjusted patient" in normalized(paths["home"]), "National text")
    tool = paths["capture-discharges-ax.txt"].read_text("utf8")
    need(all(v in tool for v in ("2024","National","9,609","4,391","Median:")), "Discharge view")
    margins = paths["capture-margin-ax.txt"].read_text("utf8")
    need(all(v in margins for v in ("2024","National","6%","4,391","Median:")), "Margin view")
    single = [r for r in all_rows if r["DQ"]==0]
    filtered = [int(r["BA"]) for r in single if numeric(r["BA"])]
    need(len(single)==4391 and median(filtered) != 9609, "Revisit dashboard population")
    newspaper = normalized(paths["houston"])
    need(all(v in newspaper for v in ("NASHP Hospital Cost Tool","$246.8 billion","4,468")), "Column BQ")
    study = normalized(paths["medstudy"])
    need("3447 hospitals" in study and "Hospital Cost Tool" in study, "Research screen")
    return dict(lines=lines, original=original, omitted=omitted, paired=complete,
                single=rate_set(single), single_median=median(filtered),
                discharges=[len(discharges),sum(discharges),median(discharges)],
                operating=[sum(numeric(r["BQ"]) for r in all_rows),total(all_rows,"BQ")],
                indiana=indiana(paths,rows), prism=prism(db,paths,config["editions"],delta))
