"""Reconcile the Duluth cost report with Minnesota's institution and hospital filings."""
from datetime import date, timedelta
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import duckdb

from pipeline.holy_family import normalized
from pipeline.investigations import NS, PROJECTION, ROOT, expect, need


def _rows(path, sheet, columns):
    """Read only selected values from a checked workbook. Never follow links or execute formulas."""
    with ZipFile(path) as archive:
        book = ET.fromstring(archive.read("xl/workbook.xml"))
        tab, = [s for s in book.iter(NS+"sheet") if s.get("name") == sheet]
        rel = tab.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        links = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        member, = [s.get("Target") for s in links if s.get("Id") == rel]
        need(member in {"worksheets/sheet2.xml", "worksheets/sheet3.xml",
                        "worksheets/sheet12.xml"}, "Duluth source tab")
        strings = ["".join(t.text or "" for t in s.iter(NS+"t"))
                   for s in ET.fromstring(archive.read("xl/sharedStrings.xml"))]
        with archive.open("xl/"+member) as stream:
            for _, row in ET.iterparse(stream):
                if row.tag != NS+"row":
                    continue
                values = {}
                for cell in row.iter(NS+"c"):
                    col = cell.get("r").rstrip("0123456789")
                    raw = cell.findtext(NS+"v")
                    if col not in columns or raw is None:
                        continue
                    need(col not in values, "Duplicate Minnesota cell")
                    values[col] = strings[int(raw)] if cell.get("t") == "s" else raw
                yield int(row.get("r")), values
                row.clear()


def _institution(paths, end, hccis="143"):
    form = paths["mnDic"]
    identity_row, npi, name, city, street, data_row, margin_row = {
        "143": (94, "1801835970", "Aspirus St. Luke's Hospital", "DULUTH", "915 E First Street", 81713, 39),
        "72": (51, "1023067642", "Aspirus Lake View Hospital", "TWO HARBORS", "325 11th Avenue", 42153, 124),
    }[hccis]
    identity, = [(i,r) for i,r in _rows(form, "HCCIS_ID", set("ABCDEI"))
                 if r.get("A") == hccis or r.get("B") == npi]
    need(identity == (identity_row, dict(A=hccis, B=npi, C=name, D=city,
                                         E=street, I="MN")), "Minnesota facility or NPI")
    labels = dict(_rows(form, "2025 HAR", {"A","B"}))
    need("INSTITUTIONAL LEVEL" in labels[67]["A"] and "Hospital Only" in labels[95]["A"],
         "Minnesota reporting boundary")
    definitions = {}
    for n in (77,78,79,80,81,82,83,84,85,87,90):
        d = labels[n]
        definitions[d["A"]] = d["B"]
    need(definitions["219"].startswith("Net Revenue from Patient Care")
         and definitions["220"] == "Total Adjustments and Uncollectibles"
         and definitions["300"] == "Revenue in Excess of Expenses", "Minnesota measures")
    fields, locators = {}, {}
    for i,r in _rows(paths["mn25"], "hccis2025", set("ABCDE")):
        if i == 2:
            need(r == dict(A="hccis_id", B="rpt_year", C="code", D="value", E="owner_hccis_id"),
                 "Minnesota data header")
        code = r.get("C")
        if r.get("A") != hccis or code not in definitions:
            continue
        need(r["B"] == "2025" and r["E"] == hccis and code not in fields, "Minnesota period/owner")
        fields[code], locators[code] = int(r["D"]), i
    need(fields.keys() == definitions.keys() and locators["219"] == data_row, "Minnesota row coverage")
    gross, adjustments, patient, other, operating, expenses, service, income = (
        fields[c] for c in ("210","220","219","240","250","260","200","300"))
    need(adjustments == fields["215"] + fields["216"] and gross + adjustments == patient
         and patient + other == operating and operating - expenses == service
         and service + fields["320"] == income, "Minnesota institution arithmetic")
    # Both Minnesota tables give the year end. The state extract does not print a start date.
    for year, offset in (("2024",365),("2025",0)):
        n,line = _single_facility(paths["mnMargins"], year, hccis)
        need(n == margin_row and line["B"] == name and line["D"] == city and line["C"] == "Aspirus"
             and date(1899,12,30) + timedelta(days=int(line["F"])+offset) == end, "Minnesota year end")
    need([int(line[k]) for k in "KLM"] == [service,operating,expenses]
         and abs(float(line["N"]) - service/operating) < 1e-10
         and int(line["R"]) == int(line["S"])-int(line["T"])
         and abs(float(line["U"]) - int(line["R"])/int(line["S"])) < 1e-10, "State margin checks")
    return dict(hccis=hccis, npi=npi, end=str(end), gross=gross, adjustments=adjustments,
                net=patient, other=other, operating_revenue=operating, expenses=expenses,
                operating_income=service, nonoperating=fields["320"], income=income,
                patient_margin=round(100*(patient-expenses)/patient,2),
                operating_margin=round(100*float(line["N"]),2),
                hospital_operating_margin=round(100*float(line["U"]),2),
                state_rows=locators, margin_row=n, identity_row=identity[0])


def _single_facility(path, year, hccis):
    match, = [(i,r) for i,r in _rows(path, year, set("ABCDFKLMNRSTU")) if r.get("A") == hccis]
    return match


def verify(paths, row):
    """Compare one Medicare period to the corresponding state fiscal year and public profiles."""
    need((row["ccn"],row["report"],row["begin"],row["end"]) ==
         ("240047","837284","2024-07-01","2025-06-30"), "Duluth identity and period")
    state = _institution(paths, date.fromisoformat(row["end"]))
    need(row["gross"] == 3775158 and row["allowances"] == -state["adjustments"] == 1137646121
         and row["gross"]-row["allowances"] == row["net"] == -1133870963
         and row["net"]-row["expenses"] == row["service"] == -1743944021
         and row["service"]+row["other_income"]-row["other_expense"] == row["income"] == -1773609765,
         "Duluth G-3 arithmetic")
    expect(normalized(paths["mnStats"]), "CCN 240047", "FYE 06/30/25 As submitted",
           "patient-care margin moved from -6.7% to 153.8%")
    expect(normalized(paths["mnPayer"]), "CCN 240047 NPI 1801835970", "Jul 1, 2024 to Jun 30, 2025",
           "report 837284", "153.8% Operating margin Operating income from patient care / net patient revenue",
           "151.3% Total margin Net income / net patient revenue plus other income")
    expect(normalized(paths["mnVel"]), "CCN 240047", "fiscal year ended June 30, 2025",
           "−$1,133,870,963 · G-3 line 3", "−$1,743,944,021 · G-3 line 5", "net patient revenue fell 550.1%")
    # The preceding report lasted six months. Reproduce the published percentage, never annualize it.
    with duckdb.connect() as db:
        db.read_parquet(str(ROOT / PROJECTION)).create_view("filings")
        prior, = db.sql("""SELECT net FROM filings WHERE report='795529' AND ccn='240047'
                        AND begin='2024-01-01' AND "end"='2024-06-30'""").fetchone()
    patient_margin = round(100*row["service"]/row["net"],1)
    total_margin = round(100*row["income"]/(row["net"]+row["other_income"]),1)
    change = round(100*(row["net"]/prior-1),1)
    need((patient_margin,total_margin,change) == (153.8,151.3,-550.1)
         and state["income"] == -16494839 and state["net"] == 547353590, "Duluth comparison")
    return dict(state=state, patient_margin=patient_margin, total_margin=total_margin,
                prior_report="795529", prior_net=prior, published_change=change)
