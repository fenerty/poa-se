"""Offline check of one provider's reporting scope and a separate ratio sensitivity."""
from fractions import Fraction
import json
import logging
from xml.etree import ElementTree
from zipfile import ZipFile

from check import CCN, HERE, checked, directory, load, need, ranking
from pypdf import PdfReader


def cost_report(lock, report, row, net_row):
    source, = [v for v in load("config/"+lock+".lock.json")["editions"] if v["year"] == 2021]
    with ZipFile(checked(source)) as archive:
        def lines(kind):
            member, = [name for name in archive.namelist() if name.lower().endswith("_"+kind+".csv")]
            with archive.open(member) as f:
                for i, raw in enumerate(f, 1):
                    if raw.startswith((report+",").encode()):
                        yield i, raw.rstrip().decode("cp1252").split(",", 4)
        (n, header), = lines("rpt")
        need(n == row and header[2] == CCN and header[4].split(",")[1:3] ==
             ["01/01/2021","12/31/2021"], "Report period")
        cells = {}
        for member in ("alpha", "nmrc"):
            for i, (_, sheet, line, col, value) in lines(member):
                if sheet not in {"S200001","S300001","G000000","A000000","C000001","G200000","G300000"}:
                    continue
                key = sheet, line, col
                need(key not in cells, "Duplicate "+str(key))
                cells[key] = (i, value)

    def get(sheet, line, col=1):
        return cells[sheet, f"{line:05d}", f"{col*100:05d}"][1]

    def amount(sheet, line, col=1):
        return int(get(sheet, line, col))

    need(get("S200001",300,2) == CCN and get("S200001",200) == "POMONA", "S-2")
    need("NEONATAL INTENSIVE CARE" in get("A000000",3101,0), "Cost center label")
    need(get("S300001",801) == "31.01" and amount("S300001",801,2) == 22, "NICU beds")
    need([amount("S300001",1400,k) for k in (2,3,8)] == [540,197100,127462], "Facility census")
    need(sum(amount("S300001",line,2) for line in (700,800,801,900)) == 540, "Bed components")

    def g2(line):
        return amount("G200000",line,3)

    need(amount("C000001",3101,8) == g2(1101) == 23442007, "Neonatal gross charges")
    need(g2(1100)+g2(1101)+g2(1200) == g2(1600) == 130486081, "Special care")
    need(g2(1000)+g2(1600) == g2(1700) == 679119008, "Routine and special care")
    need(sum(g2(n) for n in (1700,1800,1900,2300,2410)) == g2(2800) == 3646442603,
         "Total revenue with each component once")
    need(cells["G300000","00300","00100"] == (net_row,"789082951"), "G-3 locator")
    need(g2(2800) == amount("G300000",100) and g2(2800)-amount("G300000",200) ==
         amount("G300000",300) == 789082951, "Gross to net")
    need(get("G200000",3100,0) == "BAD DEBT", "G-2 addition")
    bad = amount("G200000",3100)
    need(bad == amount("G200000",3600,2) == 30613177 and
         amount("G200000",2900,2)+bad == amount("G200000",4300,2) ==
         amount("G300000",400) == 779980101, "Bad debt counted once in the expense bridge")
    net_assets = sum(amount("G000000",5900,k) for k in (1,2,3))
    need(net_assets == 1098529304 and amount("G000000",100) == 36071149, "Financial controls")
    return amount("G300000",300), bad, net_assets


def corroborate(files, cms):
    def page(key, n):
        return " ".join(PdfReader(files[key]).pages[n-1].extract_text().split())

    revenue, bad, assets = cms
    survey = page("survey21",1)
    need(all(t in survey for t in (CCN,"CITY CAMPUS","Mainland on October 12, 2021")), "Survey")
    need("NICU moves from City Campus" in files["history"].read_text("utf8"), "NICU history")
    need("entire hospital on a single cost report" in
         " ".join(files["rule"].read_text("utf8").split()), "CMS scope")
    need("entire facility" in page("instructions",319), "CMS instructions")
    root = ElementTree.parse(files["taxxml"]).getroot()
    need(root.findtext(".//{*}EIN") == "900779828" and
         root.findtext(".//{*}TaxPeriodEndDt") == "2021-12-31", "Group return")
    groups = root.findall(".//{*}HospitalFacilitiesGrp")
    need([(g.findtext(".//{*}BusinessNameLine1Txt"),g.findtext("{*}FacilityReportingGroupCd"))
          for g in groups] == [("ARMC - MAINLAND CAMPUS","1"),("ARMC - CITY CAMPUS","1")], "Schedule H facilities")
    need(int(root.findtext(".//{*}BadDebtExpenseAmt")) == bad, "Schedule H part III")
    need("Mainland Campus" in page("a2021",10) and "City Campus" in page("a2021",10), "Audit scope")
    balance = page("a2021",48)
    need("Cash and cash equivalents $ 36,071" in balance and
         f"Total net assets {round(assets/1000):,}" in balance, "Medical Center column")
    statement = page("a2021",49)
    need("Net patient service revenue $ 758,468" in statement and
         revenue-bad-758468000 == 1774, "Classification sensitivity")
    city, mainland = [load(files[k]) for k in ("cityjson","mainjson")]
    need([v["hospital"]["provider_number"] for v in (city,mainland)] == [CCN,CCN+"*"], "Prism labels")
    need([v["operations"]["staffed_beds"] for v in (city,mainland)] == [180,266], "Profile dates unverified")
    item, = [x for x in city["financials_history"] if x["fiscal_year"] == 2021]
    need(item["net_patient_revenue"] == revenue and item["staffed_beds"] == 540 and
         not mainland["financials_history"], "Prism financial history")
    need("2756 hospital observations" in page("paper",4) and
         "net patient revenue (NPR) per bed" in page("paper",5) and
         all("Net Patient Revenue per Bed" in page("paper",n) for n in (6,8)), "Study scope")


if __name__ == "__main__":
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    previous = {m["id"]:checked(m) for m in load(HERE/"sources.json")["files"]}
    panel = ranking(directory(previous))
    _, revenue, listed, reported, *_ = panel[8]
    need(panel[8][0] == CCN and (listed,reported) == (180,540), "Rank 9")
    for beds, rank in ((listed,1),(reported,15)):
        ratio = Fraction(revenue,beds)
        others = [Fraction(r[1],r[2]) for r in panel if r[0]!=CCN]
        need(ratio not in others and 1+sum(x>ratio for x in others)==rank, "Single change test")
        print(f"Recalculated, other 19 bed counts fixed: {beds} beds, {float(ratio):,.2f} per bed, rank {rank}")
    sources = {m["id"]:checked(m) for m in load(HERE/"bed-sources.json")["files"]}
    audit, = [m for m in load(HERE.parent/"sources.json")["files"] if m["id"]=="a2021"]
    sources["a2021"] = checked(audit)
    cms = cost_report("worksheet","820980",5342,16342231)
    need(cms == cost_report("revisions","721138",2665,8590363), "Two releases")
    corroborate(sources,cms)
    print("Both filings, campus sources, account checks, study measures and rank sensitivities verified.")
