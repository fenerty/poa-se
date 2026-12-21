"""Replay the national department search, alternate digit tests and publication traces."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import re
from tempfile import TemporaryDirectory
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import duckdb
from pypdf import PdfReader

from pipeline import aspirus, digit_audit, duluth, dsh_charge
from pipeline.ancillary_screen import analyze, FLOOR, SQL
from pipeline.holy_family import normalized
from pipeline.investigations import PROJECTION, ROOT, checked, digest, expect, load, need
from pipeline.portable import assignment
from pipeline.publication import records


CONFIG = "config/ancillary.lock.json"
OUTPUT = ROOT/"site/ancillary-data.js"
FILES = (CONFIG, "config/worksheet.lock.json", SQL, "pipeline/ancillary.py",
         "pipeline/ancillary_extract.py", "pipeline/ancillary_screen.py", "pipeline/statements.py",
         "pipeline/aspirus.py", "pipeline/dsh_charge.py", "pipeline/duluth.py", "pipeline/digit_audit.py",
         "pipeline/holy_family.py", "pipeline/investigations.py", "pipeline/publication.py",
         "site/retained-data.js", "site/publication-data.js")


def flags(r):
    b = r["blocks"]
    eligible = r["status"] == "tested"
    mat = eligible and r["anc"] >= FLOOR
    return dict(tested=eligible, short=mat,
                offset=mat and abs(r["gap"])<=1,
                similar=mat and abs(r["gap"]-r["anc"])<=1,
                fixed=mat and any(v["start"]==50 and v["stop"] in (51,52) and abs(v["residual"])<=1 for v in b),
                block=mat and any(abs(v["residual"])<=1 for v in b),
                near=mat and any(v["core_error"]<=1 for v in b),
                exact=mat and any(v["core_error"]==0 for v in b),
                small=eligible and not mat and any(v["core_error"]==0 for v in b),
                digit=bool(r["digits"]))


def summarize(rows):
    by_flag = Counter()
    providers = {}
    annual = {}
    for row in rows:
        y = annual.setdefault(row["year"], Counter())
        y["reports"] += 1
        if row["status"] != "tested":
            y[row["status"]] += 1
        row["flags"] = flags(row)
        for key, match in row["flags"].items():
            y[key] += int(match)
            by_flag[key] += int(match)
            if match:
                providers.setdefault(key, set()).add(row["ccn"])
    counts = {k:dict(reports=v, providers=len(providers.get(k,()))) for k,v in by_flag.items()}
    exclusions = Counter(r["status"] for r in rows if r["status"]!="tested")
    need(sum(exclusions.values()) + by_flag["tested"] == len(rows) == 86216 and len(annual)==14,
         "National status coverage")
    need([r["report"] for r in rows if r["flags"]["exact"]] == ["765141"]
         and {r["report"] for r in rows if r["flags"]["near"]} == {"765141","841342"}
         and (by_flag["similar"],by_flag["digit"],by_flag["fixed"]) == (180,7,7),
         "Review new candidate counts")
    selected = [r for r in rows if any(r["flags"][k] for k in ("fixed","near","digit")) or
                r["report"] in ("838794","838419","837284","825577","829258")]
    return dict(reports=len(rows), providers=len({r["ccn"] for r in rows}), counts=counts,
                excluded=dict(exclusions), annual=[dict(year=k,**v) for k,v in sorted(annual.items())],
                examples=selected)


def california(paths, row):
    spec = {"760320":("ca21",348,106370771,6500), "832075":("ca19",259,106410852,7200),
            "799640":("ca21",413,106334564,7400)}
    key, idx, facility, line = spec[row["report"]]
    result = load(paths[key])["result"]
    need(len(result["records"])==result["total"]==(449 if key=="ca19" else 443), "Incomplete HCAI response")
    state, = [r for r in result["records"] if (r["MCAR_PRO#"] or "").replace("-","")==row["ccn"]
              and r["BEG_DATE"][:10]==row["begin"] and r["END_DATE"][:10]==row["end"]]
    need(state["_id"]==idx and int(state["FAC_NO"])==facility and state["DATA_IND"]=="Audited",
         "California facility or dates")
    gross,deductions,cap,patient,income = [int(state[k]) for k in
                        ("GR_PT_REV","DED_FR_REV","TOT_CAP_REV","NET_PT_REV","NET_INCOME")]
    need(gross-deductions+cap==patient and abs(gross-row["gross"]) < abs(gross-row["charges"])
         and abs(income-row["income"]) < abs(income-row["income"]-row["gap"]), "State direction")
    # Do not resolve competing digit explanations automatically. Check the neighboring fiscal periods.
    hit, = [h for h in row["digits"] if h["line"]==line]
    return dict(source=key, record=idx, facility=facility, name=state["FAC_NAME"], gross=gross,
                deductions=deductions, capitation=cap, patient=patient, income=income,
                cost_center=hit["line"], projected_income=row["income"]+row["gap"])


def arizona(paths, row):
    pdf = PdfReader(paths["azMedicare"])
    for n, anchors in ((1,("11/28/2023","10/01/2022 06/30/2023","03-0010")),
                       (66,(str(row["charges"]),)),(152,(str(row["gross"]),)),(153,(str(row["net"]),))):
        expect(" ".join(pdf.pages[n-1].extract_text().replace(",","").split()), *anchors)
    with ZipFile(paths["azUar"]) as z:
        strings = ["".join(s.itertext()) for s in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        book = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
        cells = {}
        for cell in book.iterfind(".//{*}c"):
            if cell.get("r") in ("B7","B29","B33","B34","B138","B148","B164"):
                v = cell.findtext("{*}v")
                cells[cell.get("r")] = strings[int(v)] if cell.get("t")=="s" else int(v)
        need(cells==dict(B7="MED-0254",B29=row["ccn"],B33=44927,B34=45291,B138=1846177765,
                         B148=180276630,B164=-2500000), "Arizona calendar-year control")
    return dict(calendar_year=2023, facility=cells["B7"], gross=cells["B138"], net=cells["B148"],
                operating_income=cells["B164"], comparable=False)


def enrich(db, summary, paths):
    for r in summary["examples"]:
        rid = r["report"]
        meta, = records(db, """SELECT name,state,CAST(begin AS VARCHAR) AS begin,CAST("end" AS VARCHAR) AS "end",
                       allowances,expenses,other_income FROM reports WHERE report=?""",[rid])
        r.update(meta)
        if rid in ("760320","832075","799640","838794","765141","763441","841342"):
            publication, = records(db, """SELECT sheet_row,charges,revenue,income FROM pub WHERE report=?
                        AND ccn=? AND period_start=? AND period_end=?""",[rid,r["ccn"],r["begin"],r["end"]])
            need(publication["charges"] == r["charges"] and publication["income"] == r["income"],
                 "Workbook amount or period")
            r["published"] = publication
        if rid in ("760320","832075","799640"):
            r["state_accounts"] = california(paths,r)
        elif rid=="838794":
            r["state_accounts"] = arizona(paths,r)
        for h in r["digits"]:
            need(h["side"] in ("ip","op"), "Charge column")
            h["neighbors"] = records(db, """SELECT c.report,r.year,cast(r.begin AS VARCHAR) AS begin,
                    cast(r."end" AS VARCHAR) AS "end", c.amount,c.nmrc FROM worksheet_c c
                    JOIN reports r USING(report) WHERE r.ccn=? AND r.year IN (?,?) AND c.line=? AND c.col=?
                    ORDER BY r.year,r.rpt_row""",[r["ccn"],r["year"]-1,r["year"]+1,h["line"],
                                                  6 if h["side"]=="ip" else 7])
    system = aspirus.verify(paths,db)
    raw = paths["mnHs"].read_text("utf8")
    members = set(re.findall(r'href="/hospital/[^"]+-(\d{6})/',raw))
    need(members == {m["ccn"] for m in system["members"]}, "Second system roster")
    original = system["reported"]
    expect(normalized(paths["mnHs"]), 'Net patient revenue $' + format(original["net"],","),
           "Total operating expenses $" + format(original["expenses"],","),
           "Net income or (loss) -$" + format(-original["income"],","), "Operating margin -282.0%")
    d, = [m for m in system["members"] if m["ccn"]=="240047"]
    detail = duluth.verify(paths,dict(d,begin=system["begin"],end=system["end"]))
    need(detail.pop("state")==system["duluth"],"State bridge disagrees with facility profile")
    system["profile"]=detail
    return system


def cohort(db):
    """Count reports in which the preselected departments actually have positive charges."""
    two, three, either = db.sql("""WITH amounts AS (
        SELECT report, sum(both_amt) FILTER (line<5100) a,
             sum(both_amt) FILTER (line>=5100 AND line<5200) b,
             sum(both_amt) FILTER (line>=5200) c
        FROM c_line JOIN ledger USING(report)
        WHERE line>=5000 AND line<5300 AND status='tested' GROUP BY report
        ), eligible AS (
        SELECT a+b>=1000000 AS two, c>0 AND a+b+c>=1000000 AS three
        FROM amounts WHERE a>0 AND b>0)
        SELECT count(*) FILTER (two), count(*) FILTER (three), count(*) FILTER (two OR three)
        FROM eligible""").fetchone()
    need((two,three,either)==(27862,20300,27872),"Revisit department exposure")
    return dict(two=two,three=three,either=either)


def serialize(x):
    return json.dumps(x, separators=(",",":"), allow_nan=False).replace("<",r"\u003c").encode()


def warehouse(db, tmp, rows):
    raw = tmp/"screen.jsonl"
    with raw.open("wb") as f:
        for row in rows:
            f.write(serialize(row)+b"\n")
    # Preserve zero-padded identifiers, signed whole dollars and nested source locations.
    columns = dict(year="INTEGER", rpt_row="INTEGER", report="VARCHAR", ccn="VARCHAR")
    columns.update({k:"BIGINT" for k in ("gross","charges","net","income","ip_gap","op_gap","gap",
                                         "ip_anc","op_anc","anc")})
    columns.update(status="VARCHAR",
                   blocks='STRUCT("start" INTEGER, stop INTEGER, ip BIGINT, op BIGINT, amount BIGINT, '
                          'residual BIGINT, "error" BIGINT, core_error BIGINT)[]',
                   digits='STRUCT(line INTEGER, side VARCHAR, nmrc INTEGER, amount BIGINT, '
                          'replacement BIGINT, delta BIGINT, "error" BIGINT)[]',
                   flags="STRUCT("+",".join(f'"{k}" BOOLEAN' for k in rows[0]["flags"])+")")
    db.read_json(str(raw),format="newline_delimited",columns=columns).create_view("ledger")
    need(db.sql("SELECT count(*),count(distinct report),min(length(ccn)),max(length(ccn)) FROM ledger")
         .fetchone() == (86216,86216,6,6), "Ledger identity")
    need(not db.sql("""SELECT report,ccn,gross,charges,net,income FROM reports
                       EXCEPT ALL SELECT report,ccn,gross,charges,net,income FROM ledger LIMIT 1""")
         .fetchall(), "Ledger amounts or identifiers changed")
    out=tmp/"ancillary.parquet"
    db.sql("SELECT * FROM ledger ORDER BY year,rpt_row").to_parquet(str(out),compression="zstd")
    db.read_parquet(str(out)).create_view("copy_ledger")
    for left,right in (("ledger","copy_ledger"),("copy_ledger","ledger")):
        need(not db.sql(f"FROM {left} EXCEPT ALL FROM {right} LIMIT 1").fetchall(),"Screen round trip")
    return out


def run(build=False):
    config = load(CONFIG)
    publication, retained = (assignment(name+"-data.js") for name in ("publication","retained"))
    need(config["publication"]==publication["id"] and config["retained"]==retained["id"]
         and digest(PROJECTION)==publication["projection"]==config["projection"], "Unverified parent")
    archive = f'data/publication/{publication["id"]}/publication.parquet'
    need(digest(archive)==publication["outputs"]["publication.parquet"]["sha256"],"Join edition changed")
    sources = config["editions"] + [dict(m,locator="Downloadable / X3695, X5672 and X7692")
                                   for m in retained["sources"] if m["id"]=="all"]
    paths={s["id"]:checked(s) for s in sources}
    need(len(paths)==len(sources),"Repeated input ID")
    with TemporaryDirectory() as folder, duckdb.connect(config={"threads":2}) as db:
        db.read_parquet(str(ROOT/PROJECTION)).create_view("reports")
        db.read_parquet(str(ROOT/archive)).create_view("pub")
        parts=[]
        for m,c in zip(load("config/worksheet.lock.json")["editions"],config["worksheets"],strict=True):
            need(c["year"]==m["year"] and m["sha256"]==c["archive_sha256"],"Archive year")
            checked(m)
            part = checked(c)
            parts.append(str(part))
            need(db.read_parquet(str(part)).count("*").fetchone()[0]==c["rows"],"Annual C count")
        db.read_parquet(parts).create_view("worksheet_c")
        rows=analyze(db)
        summary=summarize(rows)
        out=warehouse(db,Path(folder),rows)
        summary["exposure"]=cohort(db)
        system=enrich(db,summary,paths)
        zeros=digit_audit.screen(db)
        guide=PdfReader(paths["s10guide"])
        expect(" ".join(guide.pages[127].extract_text().split()),
               "line 202, column 3, divided by Worksheet C, Part I, line 202, column 8.")
        expect(" ".join(guide.pages[131].extract_text().split()), "Line 21--Calculate the cost for charity care")
        expect(" ".join(guide.pages[133].extract_text().split()), "line 28 multiplied by the CCR on line 1",
               "sum of line 23, column 3, and line 29")
        payment=dsh_charge.verify(paths, db)
        expect(" ".join(PdfReader(paths["fy25rule"]).pages[844].extract_text().split()),
               "Final FY 2025 Uncompensated Care Amount", "$"+format(payment["pool"],","))
        for target in payment["records"]:
            ex, = [r for r in summary["examples"] if r["report"]==target["report"]]
            need(target["gross"]["charges"] == target["filed"]["charges"]-ex["gap"] and
                 all(target["digit"]["charges"] == target["filed"]["charges"]-hit["delta"]
                     for hit in ex["digits"]), "Reconcile the charge sensitivities")
        data=dict(publication=publication["id"], retained=retained["id"], files={p:digest(p) for p in FILES},
                  sources=sources, worksheets=config["worksheets"], projection=config["projection"],
                  duckdb=duckdb.__version__, output=dict(bytes=out.stat().st_size,sha256=digest(out)),
                  summary=summary, zeros=zeros, system=system, payment=payment)
        key = sha256(serialize(data)).hexdigest()[:16]
        data["id"]=key
        file = ROOT/"data/ancillary"/key/out.name
        blob=b"window.POA_ANCILLARY = "+serialize(data)+b";\n"
        if build:
            file.parent.mkdir(parents=True,exist_ok=True)
            if not file.exists():
                with file.open("xb") as target:
                    target.write(out.read_bytes())
            OUTPUT.write_bytes(blob)
        need(OUTPUT.read_bytes()==blob and digest(file)==digest(out),"Ancillary edition differs")
        print(key,summary["counts"],zeros["counts"],system["reported"],system["replace_both"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build",action="store_true")
    mode.add_argument("--verify",action="store_true")
    run(parser.parse_args().build)
