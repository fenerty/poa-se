"""Reconcile one MaineHealth pension plan across PBGC, Form 5500 and the audit.

The caller pins the input hashes. Fiscal years below end on September 30.
The plan covers more than a provider number. None of its totals is an allocation
to the hospital or a proposed correction to a Medicare cost report.
"""
import csv
from datetime import date
from decimal import Decimal
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline.investigations import expect, need


def _identity(path):
    """Check the actual plan name and sponsor behind the Schedule SB join key."""
    with ZipFile(path) as data:
        labels = ["".join(item.itertext()) for item in ET.fromstring(data.read("xl/sharedStrings.xml"))]
        sheet = ET.fromstring(data.read("xl/workbook.xml")).find(".//{*}sheet").get("name")
        need(sheet == "SE Plans Paying Premiums_110126", "PBGC sheet changed")
        matches = []
        with data.open("xl/worksheets/sheet1.xml") as stream:
            for _, row in ET.iterparse(stream):
                if not row.tag.endswith("}row"):
                    continue
                cells = {}
                for cell in row:
                    column = cell.get("r").rstrip("0123456789")
                    if column in {"A", "D", "G", "H", "I"}:
                        value = cell.findtext("{*}v")
                        cells[column] = labels[int(value)] if cell.get("t") == "s" else value
                if row.get("r") == "1":
                    need(cells == {"A": "PLAN NAME", "D": "PLAN SPONSOR NAME", "G": "PLAN ID",
                                   "H": "EIN", "I": "PN"}, "PBGC plan identifiers moved")
                if cells.get("H") == "010238552" and cells.get("I") == "001":
                    matches.append((int(row.get("r")), cells))
                row.clear()
    need(len(matches) == 1, "PBGC pension plan not uniquely identified")
    number, cells = matches[0]
    need(number == 11409 and cells["A"] == "MAINE MEDICAL CENTER PENSION PLAN"
         and cells["D"] == "MaineHealth" and cells["G"] == "6349", "PBGC plan or sponsor changed")
    return dict(sheet=sheet, row=number, plan=cells["A"], sponsor=cells["D"],
                plan_id=cells["G"], ein=cells["H"], pn=cells["I"])


def _audit(path):
    report = PdfReader(path)

    def page(number, *anchors):
        text = " ".join(report.pages[number - 1].extract_text().split())
        expect(text, "MAINEHEALTH SYSTEM", "September 30, 2024 and 2023", *anchors)

    page(32, "The eight Maine hospitals of MaineHealth merged into the Maine Medical Center EIN",
         "the surviving entity then renamed MaineHealth")
    page(38, "13. Retirement Benefits", "The System sponsors a defined benefit pension plan",
         "previously sponsored by Maine Medical Center", "transfer to another qualified plan")
    page(39, "consists of the following (in thousands)",
         "Pension Plan Medical Plan 2024 2023 2024 2023", "Net periodic benefit cost $ 25,687 $ 19,195")
    page(40, "Pension Plan Medical Plan 2024 2023 2024 2023", "Change in plan assets:",
         "Employer contribution 40,000 39,600 277 296")
    page(42, "The System sponsors the MaineHealth 403(b) Retirement Plan",
         "Amounts expensed under these plans were $76,612,000 and $61,120,000 in 2024 and 2023",
         "457(b) nonqualified deferred compensation plan",
         "The plan is funded solely by employee contributions")
    return dict(pdf_pages=[32, 38, 39, 40, 42], note=13,
                employer_cash={"2023": 39600000, "2024": 40000000},
                periodic_cost={"2023": 19195000, "2024": 25687000},
                expense_403b={"2023": 61120000, "2024": 76612000},
                employee_only_457b=True,
                scope="Consolidated MaineHealth System. Several hospitals share an EIN. "
                      "The funding statement applies to the disclosed 457(b) plan.")


def _rows(path, member, key):
    """Read the DOL flat files with leading zeros and physical row locators."""
    with ZipFile(path) as data, data.open(member) as stream:
        columns = next(csv.reader([next(stream).decode("latin1")]))
        token = key.encode("ascii")
        for line, raw in enumerate(stream, 2):
            if token in raw:
                values = next(csv.reader([raw.decode("latin1")]))
                yield line, dict(zip(columns, values, strict=True))


def _plan_year(paths, year, plan):
    rows = _rows(paths[f"me_sb_{year}"], f"F_SCH_SB_{year}_latest.csv", plan["ein"])
    matches = [(i, row) for i, row in rows
               if row["SB_EIN"] == plan["ein"] and row["SB_PN"] == plan["pn"]]
    need(len(matches) == 1, f"Schedule SB identity or duplicate filing in {year}")
    number, sb = matches[0]
    ack = sb["ACK_ID"]
    need(ack and sb["SB_PLAN_YEAR_BEGIN_DATE"] == f"{year}-01-01"
         and sb["SB_PLAN_TYPE_CODE"] == "1", "Schedule SB type or period changed")
    payments = []
    rows = _rows(paths[f"me_sb_part1_{year}"], f"F_SCH_SB_PART1_{year}_latest.csv", ack)
    for line, row in rows:
        if row["ACK_ID"] != ack:
            continue
        paid = date.fromisoformat(row["SB_CONTRIB_DATE"])
        amount = int(row["SB_CONTRIB_EMPLR_AMT"])
        need(int(row["ROW_ORDER"]) == len(payments) + 1 and amount > 0
             and int(row["SB_CONTRIB_EMPLEE_AMT"]) == 0, f"Unexpected contribution in {year}")
        payments.append(dict(row=line, date=paid.isoformat(), employer=amount,
                             fiscal_year=str(paid.year + (paid.month >= 10))))
    total = sum(p["employer"] for p in payments)
    need(payments and total == int(sb["SB_TOT_EMPLR_CONTRIB_AMT"])
         and int(sb["SB_TOT_EMPLEE_CONTRIB_AMT"]) == 0, f"Schedule SB tie-out failed in {year}")
    return dict(plan_year=year, row=number, ack_id=ack, employer=total, payments=payments)


def verify(paths):
    """Group dated plan deposits by hospital fiscal year and check overlapping audit years."""
    plan = _identity(paths["me_pbgc"])
    audit = _audit(paths["me_audit_2024"])
    filings = [_plan_year(paths, year, plan) for year in range(2020, 2025)]
    need(len({row["ack_id"] for row in filings}) == len(filings), "Schedule SB duplicate ACK_ID")
    payments = [p for row in filings for p in row["payments"]]
    fiscal = {str(year): 0 for year in range(2021, 2025)}
    outside = 0
    for payment in payments:
        fy = payment["fiscal_year"]
        if fy in fiscal:
            fiscal[fy] += payment["employer"]
        else:
            outside += payment["employer"]
    need(sum(fiscal.values()) + outside == sum(row["employer"] for row in filings),
         "Fiscal grouping lost or duplicated a contribution")
    need(fiscal == {"2021": 61170000, "2022": 40000000, "2023": 39600000, "2024": 40000000},
         "MaineHealth dated deposits changed")
    need(all(fiscal[y] == cash for y, cash in audit["employer_cash"].items()),
         "Form 5500 deposits do not reconcile to the audit")
    rolling = {}
    for year in (2023, 2024):
        total = sum(fiscal[str(y)] for y in range(year - 2, year + 1))
        rolling[str(year)] = {"sum": total, "mean": format(Decimal(total) / 3, ".2f")}
    return dict(plan=plan, audit=audit, plan_years=filings, fiscal_cash=fiscal,
                outside_window=outside, rolling=rolling,
                scope="Plan-wide deposits by payment date, October 2020 through September 2024. "
                      "The three-year means do not establish a hospital allocation or eligibility.")
