"""Reconcile John Dempsey Hospital's Connecticut-filed PDFs with dated HCRIS records."""
from datetime import datetime
import re

from pypdf import PdfReader

from pipeline.investigations import expect, need


CCN = "070036"
FIELDS = ("line1", "line4", "subtotal", "benefits", "wages")


def _page(doc, number):
    return " ".join(doc.pages[number-1].extract_text().split())


def _dollars(value):
    return int(value.replace(",", ""))


def _reclassification(doc, year):
    """A-6 Q redistributes in-kind costs across cost centers. It is not a plan split."""
    label = "Q - RECL IN-KIND RETIREMENT COST TO A&G"
    increases = (_page(doc, 28) + " " + _page(doc, 29)).split(label)[1]
    decreases = (_page(doc, 31) + " " + _page(doc, 32)).split(label)[1]
    state, = re.findall(r"4\.09 5\.06OTHER ADMINISTRATIVE AND GEN STATE OF CONNECTICUT-RETIREM "
                        r"([\d,]+) 0 4\.09", _page(doc, 38))
    value = "93,291,538" if year == 2024 else "85,392,614"
    amounts = increases.split(" 0 0 "+value)[0]
    entries = re.findall(r" 0 ([0-9,]+) (\d+)\.00(?= |$)", amounts)
    count = 45 if year == 2024 else 47
    need([int(n) for _, n in entries] == list(range(1, count + 1)) and
         sum(_dollars(v) for v, _ in entries) == _dollars(value), "A-6 Q cost centers")
    expect(increases, " 0 0 "+value)
    expect(decreases, "OTHER ADMINISTRATIVE AND GENERAL 5.06 0 "+value+" 0 1.00", " 0 0 "+value)
    return _dollars(state), dict(total=_dollars(value), centers=count, pages=[28, 29, 31, 32])


def _read(doc, year, ledger):
    iv = 20 if year < 2024 else 19
    three, four = (_page(doc, n) for n in [iv-1, iv])
    start, end = f"07/01/{year-1}", f"06/30/{year}"
    prepared, = re.findall(r"Worksheet S-3 Part IV (\d\d/\d\d/\d{4})", four)
    for s, part in [(three, "III"), (four, "IV")]:
        expect(s, "JOHN DEMPSEY HOSPITAL", "Worksheet S-3 Part "+part+" "+prepared,
               f"From {start} {end} Provider CCN:07-0036")
    expect(four, "1.00 401K Employer Contributions", "4.00 Qualified Defined Benefit Plan Cost",
           "16.00 Retirement Health Care Cost", "24.00 Total Wage Related cost")
    # The rows on this form repeat the line number after the amount, including printed zeros.
    rows = re.findall(r"(\d+\.\d\d) .*? ([\d,]+) \1(?= |$)", four.split("RETIREMENT COST ")[1])
    cells = {k:_dollars(v) for k, v in rows}
    need(len(rows) == len(cells) == 27 and sum(cells.values()) == 2*cells["24.00"],
         "Printed Part IV subtotal")
    need(all(cells[f"{i}.00"] == 0 for i in [2, 3, 5, 6, 16]), "Other retirement or fee lines")
    amounts = re.findall(r"([0-9,]+) (-?[0-9,]+) ([0-9,]+) [0-9,]+\.\d+ [0-9,.]+ ([3-6])\.00", three)
    need([n for a, b, c, n in amounts] == list("3456") and
         all(_dollars(a)+_dollars(b) == _dollars(c) for a, b, c, _ in amounts), "Part III columns")
    salary, other, benefits, wages = [_dollars(c) for _, _, c, _ in amounts]
    need(salary + other + benefits == wages, "Part III wage total")
    filed = dict(line1=cells["1.00"], line4=cells["4.00"], subtotal=cells["24.00"],
                 benefits=benefits, wages=wages)
    state, allocation = _reclassification(doc, year) if year >= 2024 else (None, None)
    matched = [r for r in ledger.values() if r["ccn"] == CCN and
               r["start"] == f"{year-1}-07-01" and r["finish"] == f"{year}-06-30"]
    current, = [r for r in matched if r["vintage"] == "current"]
    latest = dict(report=current["report"], status=current["status"], processed=current["processed"],
                  line1=current["dc"], line4=current["pension"], subtotal=current["subtotal"],
                  benefits=current["benefits"], wages=current["wages"])
    change = {field:latest[field] - filed[field] for field in FIELDS}
    need(change["line1"]+change["line4"] == change["subtotal"], "Part IV revisions")
    if year == 2024:
        earlier, = [r for r in matched if r["vintage"] == "early"]
        need(earlier["report"] == "793196" and earlier["dc"] is None and filed["line1"] == 0
             and earlier["pension"] == filed["line4"] and state == 98153779 and
             all(earlier[k] == filed[k] for k in ["subtotal", "benefits", "wages"]), "Early CMS edition")
    if year == 2025:
        need(state == filed["line1"] == 88538653 and not any(change.values()), "FY25 agency totals")
    return dict(fy=year, prepared=datetime.strptime(prepared,"%m/%d/%Y").date().isoformat(),
                pages=[iv-1, iv], **filed, state=state, state_page=38 if state else None,
                allocation=allocation, latest=latest, change=change)


def _variances(paths):
    a, b = PdfReader(paths["var24"]), PdfReader(paths["var25"])
    expect(_page(a, 4), "Fringe Benefits $121,088,633 $196,168,993 $75,080,360", "GASB 68 & 75")
    expect(_page(a, 5), "In-Kind Fringe Retirement Costs were moved to offset Fringe Benefits")
    expect(_page(b, 3), "Fringe Benefits $196,306,253 $78,640,577 ($117,665,676)",
           "measurement period for FY24 still reflected prior allocations",
           "no longer recognize pension and OPEB liabilities")
    for doc, n, first, second in [(a,6,121088633,196168993),(b,5,196306253,78640577)]:
        text = _page(doc, n)
        expect(text, f"Total Fringe Benefits ${first:,} ${second:,}")
        parts = re.findall(r"(?:Nursing|Physician|Other Medical Personnel|Non Medical Personnel) Fringe Benefits "
                           r"\$([\d,]+) \$([\d,]+)", text)
        need(len(parts) == 4 and [sum(_dollars(v) for v in col) for col in zip(*parts)] == [first, second],
             "Reported fringe benefits by employee group")
    return dict(fy23=121088633, fy24=196168993, restated_fy24=196306253, fy25=78640577,
                pages={"var24":[4, 5, 6], "var25":[3, 5]})


def verify(paths, ledger):
    """Read state copies of the as-filed cost reports, then compare same-period CMS data."""
    reports = [_read(PdfReader(paths[f"mcr{y}"]), 2000+y, ledger) for y in (22, 23, 24, 25)]
    a, b, c = reports[1:]
    filed = b["line4"] - a["line4"] - c["line4"]
    latest = b["latest"]["line4"] - a["latest"]["line4"] - c["latest"]["line4"]
    need([r["change"]["line4"] for r in reports] == [1061326, 4930403, 29630474, 0] and
         (filed, latest) == (-16231553, 8468518), "Different pension vintages")
    return dict(reports=reports, as_filed_gap=filed, latest_gap=latest, variances=_variances(paths))
