"""AtlantiCare source checks, offline. Run from the full project's root."""
import csv
from datetime import date, datetime, timedelta
from hashlib import sha256
import html
import json
from pathlib import Path
import re
import sys

from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline.investigations import checked, load, workbook_rows
from pipeline.research_trace import annual, check, need, read_rows

CCN = "310064"


def medicare():
    rows = []
    for m in load("config/cms.lock.json")["editions"]:
        if m["year"] not in (2019, 2020, 2021):
            continue
        with checked(m).open(encoding=m["encoding"], newline="") as stream:
            (line, r), = [(n, r) for n, r in enumerate(csv.DictReader(stream), 2) if r["Provider CCN"] == CCN]
        start, end = (datetime.strptime(r["Fiscal Year "+k+" Date"], "%m/%d/%Y").date()
                      for k in ("Begin", "End"))
        rows.append((line, r["rpt_rec_num"], start.isoformat(), end.isoformat(),
                     (end-start).days+1, int(r["Net Patient Revenue"])))
    need(rows == [(6061,"837776","2019-07-01","2020-06-30",366,705196791),
                  (4973,"785252","2020-07-01","2020-12-31",184,377897562),
                  (5601,"820980","2021-01-01","2021-12-31",365,789082951)], "CMS changed")
    return rows


def research(rows):
    files = {m["id"]:m for m in load("config/research-trace.json")["files"]}
    fiscal = list(read_rows(files["reports"], {CCN}))
    yearly = list(read_rows(files["years"], {CCN}))
    for row, rid, line in zip(rows, ["796101","785252","760233"], [99504,99505,99506], strict=True):
        r, = [f for f in fiscal if (f["fy_bgn_dt"],f["fy_end_dt"]) == row[2:4]]
        need((r["rpt_rec_num"],r["line"],int(r["netpatrev"])) == (rid,line,row[-1]), "Fiscal match")
    values = []
    for y, rid, line in [(2020,"785252",94803),(2021,"760233",94804)]:
        entry, = [r for r in yearly if int(r["ayear"]) == y]
        v = annual(y, fiscal, rid, entry)
        need(v["line"] == line, "Calendar row")
        values.append(v["net"])
    need(abs(values[0]-(rows[0][-1]*182/366+rows[1][-1])) < .005 and
         values[1] == rows[2][-1], "Calendar values")
    return values


def policy(rows):
    files = {m["id"]:m for m in load("config/investigations.lock.json")["editions"]}
    for key, sheet, first in [("five","Downloadable_2020-24",13212), ("all","Downloadable",37618)]:
        stream = workbook_rows(checked(files[key]), sheet)
        _, header = next(stream)
        need(header["DQ"] == "Multiple MCRs" and header["R"] == "Net Patient Revenue", "Column labels")
        found = []
        for line, r in stream:
            if r["A"] == CCN and r["C"] in (2020,2021):
                dates = [(date(1899,12,30)+timedelta(days=int(r[k]))).isoformat() for k in ("D","E")]
                found.append((line,int(r["C"]),*dates,int(r["R"]),int(r["DQ"])))
        need(found == [(first,2020,*rows[0][2:4],rows[0][-1],1),
                       (first+1,2021,*rows[2][2:4],rows[2][-1],0)], "Policy dates or revenue")


def directory(files):
    # Read only text and literal fields from the original captures.
    def body(key):
        return files[key].read_text("utf8").replace(chr(92)+'"', '"')

    def words(raw):
        return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", raw)).split())

    atlas = body("atlas")
    need(all(s in atlas for s in ['title="$377,897,562"', 'title="$789,082,951"',
                                   "short year, 184 days", "2020-07-01 to 2020-12-31"]), "Atlas dates")
    need("Reports shorter than ten months are left out" in words(body("payerprice")), "Exclusion")
    for key in ("prism", "velarion", "payerprice"):
        raw = body(key)
        need("705196791" in raw and "789082951" in raw and "377897562" not in raw, key)
    for year, start, end, amount in [(2020,"2019-07-01","2020-06-30",705196791),
                                      (2021,"2021-01-01","2021-12-31",789082951)]:
        need(f'"fiscal_year":{year},"provider_number":"310064","fiscal_year_begin":"{start}",'
             f'"fiscal_year_end":"{end}","net_patient_revenue":{amount}' in body("prism"), "Prism dates")
    almanac = " ".join(PdfReader(files["halmanac"]).pages[2].extract_text().split())
    section = almanac.split("310064 ATLANTICARE")[1].split("313030 BACHARACH")[0]
    need(all(v in section for v in ("06/30/2020 12/31/2021", "366 365", "705,196,791 789,082,951")),
         "Almanac values")
    attachment = " ".join(PdfReader(files["medicaid"]).pages[1].extract_text().split())
    for label in ("Mainland", "City"):
        need("310064 ATLANTICARE REG'L MED CTR - "+label+" Div." in attachment, "Campus scope")
    return body("definitive")


def ranking(raw):
    # Use the provider numbers reviewed against the printed order. Dollar equality alone
    # cannot establish a campus allocation or identify the publisher's input vintage.
    release = "4646dd7c92d5eb2a"
    key = f"site/national/{release}/31.js"
    meta = load(f"data/national/{release}/manifest.json")["files"][key]
    nj = json.loads(check((ROOT/key).read_bytes(),meta).split(b" = ",1)[1][:-2])
    table, = re.findall(r"(?is)<table.*?</table>",raw)
    expected = "001 038 014 073 076 022 045 012 064 019 086 119 044 002 108 010 032 070 008 052".split()
    result = []
    for index, row in enumerate(re.findall(r"(?is)<tr\b.*?</tr>",table)[1:],1):
        cells = [" ".join(html.unescape(re.sub(r"<[^>]+>"," ",v)).split())
                 for v in re.findall(r"(?is)<td\b[^>]*>(.*?)</td>",row)]
        pos, name, city, did, beds, value, _ = cells
        net = int(value[1:].replace(",",""))
        match, = [r for reports in nj.values() for r in reports if r["state"]=="NJ"
                  and (r.get("revision") or {}).get("net")==net]
        old = match["revision"]
        need(int(pos)==index and match["ccn"]=="310"+expected[index-1], "NJ identity")
        if index == 9:
            need("Atlantic City Campus" in name and (did,beds,net,old["beds"],old["report"]) ==
                 ("2641","180",789082951,540,"721138"), "AtlantiCare attribution")
        result.append((match["ccn"],net,int(beds),old["beds"],match["begin"],match["end"]))
    need(len(result)==len(set(r[0] for r in result))==20 and
         sum(r[1] for r in result)==16093046725 and len(set(r[4:] for r in result))==4, "NJ totals")
    need(sum(r[2]==r[3] for r in result)==16, "Bed counts")
    need([1+sorted(result,key=lambda r:-r[1]/r[k]).index(result[8]) for k in (2,3)]==[1,15],
         "Illustrative revenue per bed")
    return result


if __name__ == "__main__":
    sources = load(HERE/"sources.json")["files"]
    originals = {m["id"]:checked(m) for m in sources}
    need(len(originals)==len(sources)==14,"Profile inventory")
    rows = medicare()
    ranking(directory(originals))
    cy20, cy21 = research(rows)
    prior, short, full = [r[-1] for r in rows]
    changes = [round(100*(v-1),2) for v in (full/short,full/365/(short/184),cy21/cy20,full/prior)]
    need(changes==[108.81,5.26,8.31,11.90],"Revisit comparisons")
    print("Raw, daily, synthetic calendar, nonadjacent fiscal changes (%)",changes,flush=True)
    policy(rows)
    print("Verified 14 captures, 3 CMS periods, 2 calendar years, 2 NASHP workbooks and 20 NJ matches.")
