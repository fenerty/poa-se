"""Compare selected PHC4 Volume One rows with period- and entity-specific sources."""
import argparse
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import urllib.request
import xml.etree.ElementTree as ET

import duckdb

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/phc4.lock.json")
OUTPUT = Path("site/phc4-data.js")


def require(ok, label):
    if not ok:
        raise ValueError(label)


def encode(value):
    return json.dumps(value, separators=(",",":"), allow_nan=False, ensure_ascii=False).replace("<", r"\u003c")


def source(e, fetch=False):
    p = ROOT/e["path"]
    if fetch and not p.exists():
        require(e["url"].startswith(("https://www.phc4.org/wp-content/uploads/",
                "https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/",
                "https://app.fac.gov/dissemination/report/pdf/")), "Unexpected publisher")
        req = urllib.request.Request(e["url"], headers={"User-Agent":"Mozilla/5.0 (compatible; MarginOfCare research; hospital financial records)"})
        with urllib.request.urlopen(req, timeout=45) as response:
            content = response.read(e["bytes"]+1)
        require(sha256(content).hexdigest()==e["sha256"],"Publisher file changed")
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("xb") as out:
            out.write(content)
    data = p.read_bytes()
    require(len(data)==e["bytes"] and sha256(data).hexdigest()==e["sha256"],"Digest mismatch "+e["path"])
    return data


def pdf_reader(content):
    from pypdf import PdfReader
    return PdfReader(io.BytesIO(content))


def extract_table(content, edition):
    doc = pdf_reader(content)
    pages = {}
    def page(n):
        if n not in pages:
            pages[n] = doc.pages[n-1].extract_text()
        return pages[n]
    fy = "FY"+str(edition["year"])[2:]
    notes = " ".join(page(edition["footnote_page"]).split())
    require("fiscal year that ended prior to June 30" in notes, "Fiscal convention changed")
    definitions = " ".join(page(edition["definitions_page"]).split())
    require("Net Patient Revenue (NPR): Net patient revenue (net of bad debt)" in definitions and
            "Operating Margin: The ratio of operating income to total operating revenue" in definitions,
            "PHC4 definitions changed")
    for f in edition["facilities"]:
        start = f["name"]+" "+", ".join(str(n) for n in f["footnotes"])+" "
        def tokens(key, financial):
            text = page(f[key])
            require(fy in text and "Individual Hospital Data" in text, "Expected PHC4 table")
            lines = [" ".join(line.split()) for line in text.splitlines()]
            found = [line[len(start):] for line in lines if line.startswith(start)
                     and ("$" in line)==financial]
            require(len(found)==1, "Ambiguous hospital on page "+str(f[key]))
            return found[0].split()
        first, second = tokens("source_page",True),tokens("margin_page",False)
        require(len(first)==10 and len(second)==6, "Unexpected columns")
        require(first[0].startswith("$") and first[5].startswith("$") and
                all(v.endswith("%") for v in second[:2]), "Unexpected units")
        amounts = [int(first[i][1:].replace(",","")) for i in (0,5)]
        require(amounts+[float(s[:-1]) for s in second[:2]]==f["figures"], "Published numbers changed")


def verify_audit(data, year, a):
    text = " ".join(pdf_reader(data).pages[a["audit_page"]-1].extract_text().split())
    require("Combining Schedule" in text and f"December 31, {year}" in text and "Foundation" in text,
            "Unexpected reporting scope")
    labels = dict(net="Net patient service revenues",contributions="used for operations",other="Other revenues",
                  operating_revenue="other support",expenses="Total expenses",
                  operating_income=r"Operating (?:income \(loss\)|\(loss\) income)",
                  investment="Investment income",surplus=r"\(less than\) (?:in excess of )?expenses")
    for key, label in labels.items():
        values = re.findall(label + r" (\(?[\d,]+\)?)",text)
        expect = a[key]
        require(values==[f"({-expect:,})" if expect<0 else f"{expect:,}"], "Audit column mismatch "+key)


def filing_xml(data):
    doc = ET.fromstring(data)
    for tag in doc.iter():
        tag.tag = tag.tag.split("}")[-1]
    return doc


def geisinger(meta, data):
    doc = filing_xml(data)
    require(doc.findtext(".//Filer/EIN")==meta["ein"] and doc.findtext(".//ReturnTs")==meta["submitted"],
            "Wrong return")
    facilities = doc.findall(".//IRS990ScheduleH/HospitalFacilitiesGrp")
    names = [f.findtext(".//BusinessNameLine1Txt") for f in facilities]
    require(names==["GEISINGER MEDICAL CENTER","GEISINGER ENCOMPASS HEALTH LLC"] and
            all(f.findtext("FacilityReportingGroupCd")=="A" and f.findtext(".//CityNm")=="DANVILLE"
                for f in facilities), "Danville reporting group")
    main = doc.find(".//IRS990")
    health, = [int(g.findtext("TotalRevenueColumnAmt")) for g in main.findall("ProgramServiceRevenueGrp")
               if g.findtext("Desc")=="HEALTHCARE"]
    total = doc.find(".//IRS990ScheduleH/TotalCommunityBenefitsGrp")
    cost = int(total.findtext("TotalCommunityBenefitExpnsAmt"))
    offset = int(total.findtext("DirectOffsettingRevenueAmt"))
    net = int(total.findtext("NetCommunityBenefitExpnsAmt"))
    assist = int(doc.findtext(".//IRS990ScheduleH/FinancialAssistanceAtCostTyp/NetCommunityBenefitExpnsAmt"))
    pct = Decimal(total.findtext("TotalExpensePct")) * 100
    expenses = int(main.findtext("CYTotalExpensesAmt"))
    require(cost-offset==net and 0<=assist<=net and abs(Decimal(net)*100/expenses-pct)<Decimal(".005"),
            "Schedule H amount or share changed")
    begin,end = doc.findtext(".//TaxPeriodBeginDt"),doc.findtext(".//TaxPeriodEndDt")
    require((begin,end)==("2024-01-01","2024-12-31"),"Wrong filing dates")
    return dict(oid=meta["oid"],ein=meta["ein"],url=meta["url"],begin=begin,end=end,
                facilities=names,group="A",program=int(main.findtext("CYProgramServiceRevenueAmt")),
                healthcare=health,expenses=expenses,cost=cost,offset=offset,benefit=net,percent=float(pct),assistance=assist)


def margin(revenue,expenses):
    require(revenue>0, "Missing positive denominator")
    return float(Decimal(revenue-expenses)*100/Decimal(revenue))


def build(check=False, deep=False, fetch=False):
    require(not (check and fetch),"Check is offline")
    raw = (ROOT/LOCK).read_bytes()
    lock = json.loads(raw)
    links = {}
    for path, sig in lock["reused"].items():
        b = (ROOT/path).read_bytes()
        require(sha256(b).hexdigest()==sig, "Upstream edition changed")
        links[path] = json.loads(b)
    audits = links["config/proof-pa.lock.json"]["editions"]
    xml = links["config/proof-bridges.lock.json"]["editions"]
    current = links["config/revisions.lock.json"]["current"]
    source(current)
    filing = geisinger(lock["filing"], source(lock["filing"],fetch))
    rows, unmatched, editions = [], [], []
    with duckdb.connect(config={"threads":1}) as db:
        db.read_parquet(str(ROOT/current["path"])).create_view("cms")
        for ed in lock["editions"]:
            binary = source(ed,fetch)
            if deep or not check:
                extract_table(binary,ed)
            editions.append({k:v for k,v in ed.items() if k!="facilities"})
            y = ed["year"]-1
            for f in ed["facilities"]:
                (report,ccn,city,begin,end,net,exp,service,record), = db.execute("""
                    SELECT report, ccn, city, "begin", "end", net, expenses, service, rpt_row
                    FROM cms WHERE report=? AND year=? AND state='PA'""",[f["report"],y]).fetchall()
                require((ccn,city)==(f["ccn"],f["city"]) and service==net-exp and 1 in f["footnotes"],
                        "CMS identity or fiscal footnote")
                n,e,op,total = f["figures"]
                item = dict(ccn=ccn, name=f["name"], year=y, report=report, begin=begin.isoformat(),
                    end=end.isoformat(),rpt_row=record, phc4_year=ed["year"],phc4_net_m=n,phc4_expenses_m=e,
                    phc4_operating=op,phc4_total=total,source_page=f["source_page"],margin_page=f["margin_page"],
                    footnotes=f["footnotes"],url=ed["url"])
                if ccn!="391306":
                    require(item["end"]==str(y+1)+"-06-30", "Review newly comparable period")
                    unmatched.append(dict(**item,reason="PHC4 footnote 1 excludes June 30. These CMS dates fail the period check."))
                    continue
                audit, = [d for d in audits if d["year"]==y]
                form, = [d for d in xml if d["ein"]=="232720289" and int(d["year"])==y]
                formdoc = filing_xml(source(form,fetch))
                facility, = formdoc.findall(".//IRS990ScheduleH/HospitalFacilitiesGrp")
                require(formdoc.findtext(".//Filer/EIN")==form["ein"] and
                        facility.findtext(".//BusinessNameLine1Txt")=="ENDLESS MOUNTAINS HEALTH SYSTEMS INC"
                        and facility.findtext(".//CityNm")==city and item["begin"]==f"{y}-01-01"
                        and item["end"]==f"{y}-12-31" and item["begin"]==formdoc.findtext(".//TaxPeriodBeginDt")
                        and item["end"]==formdoc.findtext(".//TaxPeriodEndDt"), "Audit or filer period mismatch")
                a = f["audit"]
                pdf = source(audit,fetch)
                if deep or not check:
                    verify_audit(pdf,y,a)
                require(a["net"]+a["contributions"]+a["other"]==a["operating_revenue"]
                        and a["operating_revenue"]-a["expenses"]==a["operating_income"]
                        and a["operating_income"]+a["investment"]==a["surplus"]
                        and int(formdoc.findtext(".//TotExpnsEtcAuditedFinclStmtAmt"))==a["expenses"],"Audit arithmetic")
                patient = margin(a["net"],a["expenses"])
                require(Decimal(str(patient)).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)==Decimal(str(op)),
                        "Published percentage no longer reproduced")
                rows.append(dict(**item,net=net,expenses=exp,cms_margin=margin(net,exp),audit_net=a["net"],
                      audit_expenses=a["expenses"],audit_operating_revenue=a["operating_revenue"],
                      audit_operating_margin=margin(a["operating_revenue"],a["expenses"]),audit_patient_margin=patient,
                      audit_total_margin=margin(a["operating_revenue"]+a["investment"],a["expenses"]),
                      audit_page=a["audit_page"],audit_url=audit["url"],oid=form["oid"],filing_url=form["url"]))
    require(len({r["report"] for r in rows+unmatched})==len(rows+unmatched)==10 and len(rows)==2, "Coverage drift")
    inputs = {"pipeline/phc4.py":sha256(Path(__file__).read_bytes()).hexdigest(),
              LOCK.as_posix():sha256(raw).hexdigest(),**lock["reused"]}
    result = dict(id=sha256(encode(inputs).encode()).hexdigest()[:16],inputs=inputs,
                  editions=editions,rows=rows,unmatched=unmatched,filing=filing)
    js = ("window.MOC_PHC4 = "+encode(result)+";\n").encode()
    if not check:
        (ROOT/OUTPUT).write_bytes(js)
    require((ROOT/OUTPUT).read_bytes()==js, "Selected PHC4 release changed")
    print(result["id"],"PHC4",len(rows),"comparisons,",len(unmatched),"period exclusions")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true",help="Verify locally without changing outputs")
    parser.add_argument("--deep",action="store_true",help="Also re-read PDF cells in check mode")
    parser.add_argument("--fetch",action="store_true",help="Restore missing public documents before building")
    build(**vars(parser.parse_args()))
