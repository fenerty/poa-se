"""Trace two cost reports to the CMS FY 2025 uncompensated care allocation."""
import csv
from decimal import Decimal, ROUND_HALF_UP, localcontext
from io import BufferedReader, StringIO
from itertools import islice
from zipfile import ZipFile

from pipeline.investigations import checked, expect, load, need

# FY 2025 IPPS final rule, CMS-1808-F, public inspection PDF p. 845.
# https://public-inspection.federalregister.gov/2024-17021.pdf#page=845
POOL = 5_705_743_275
# CCN, report, Worksheet C inpatient line, one-digit test, CMS table row
CASES = (("050324", "760320", 6500, 132547998, 342),
         ("050775", "799640", 7400, 10540481, 477))
LINES = (5, 7, 9)


def rounded(x):
    return int(x.to_integral_value(rounding=ROUND_HALF_UP))


def amount(text):
    need(text.startswith("$"), "Missing dollar amount")
    return Decimal(text[1:].replace(",", ""))


def allocation(years):
    """Rebuild denominators, average positive-year shares and scale to a fixed pool.

    Only projected recipients enter. A zero earns no weight, even when days are present.
    This reproduces the published allocation for this edition, including zero allocations.
    """
    need(years and all(len(v) == 3 and min(v) >= 0 for v in years.values()), "UCC columns")
    totals = [sum(group) for group in zip(*years.values())]
    need(min(totals) > 0, "Empty national year")
    blended = {}
    for ccn, amounts in years.items():
        shares = [Decimal(v)/total for v,total in zip(amounts,totals) if v > 0]
        blended[ccn] = sum(shares)/len(shares) if shares else Decimal(0)
    scale = 1/sum(blended.values())
    weights = {ccn: v*scale for ccn,v in blended.items()}
    need(abs(sum(weights.values()) - 1) < Decimal("1e-18"), "Unbalanced allocation")
    cents = {ccn: rounded(v*POOL*100) for ccn,v in weights.items()}
    return weights, cents, dict(denominators=[str(v) for v in totals], scale=float(scale),
                                rounded_cents=sum(cents.values()),
                                residual_cents=sum(cents.values())-POOL*100)


def _table(path):
    with ZipFile(path) as archive:
        def read(key):
            name, = [s for s in archive.namelist() if key in s]
            return archive.read(name).decode("cp1252")
        layout = read("(File Layout)")
        expect(layout, "Worksheet S-10", "April 2024", "0.99875387",
               "$34,823,351,998", "$33,710,911,037", "$33,644,542,784")
        changes = read("(Merger Information)")
        need(all(case[0] not in changes for case in CASES), "Check hospital mergers")
        corrected = list(csv.reader(StringIO(read("(Correction Notice) (Data)")), delimiter="\t"))
        original = list(csv.reader(StringIO(read("(FR) (Data)")), delimiter="\t"))
    need(corrected[1] == original[1] and corrected[1][0] == "Medicare CCN" and
         corrected[1][9:13] == ["2021 UCC (Annualized)", "Length of 2021 Reporting Period",
                                 "Factor 3", "Total Uncompensated Care Payment"], "CMS table labels")
    entries = corrected[3:]
    need(len(entries) == len({r[0] for r in entries}) == 3155, "CMS row identity")
    eligible = {r[0]:r for r in entries if r[1] == "YES"}
    need(len(eligible) == 2400 and all((r[1] == "YES") == r[12].startswith("$") for r in entries),
         "Projected recipient population")
    years = {ccn:[amount(r[i]) if r[i] else Decimal(0) for i in LINES] for ccn,r in eligible.items()}
    factors, cents, summary = allocation(years)
    need([rounded(Decimal(v)) for v in summary["denominators"]] ==
         [34823351998,33710911037,33644542784] and round(summary["scale"],8) == 0.99875387,
         "National UCC totals")
    for ccn,row in eligible.items():
        need(factors[ccn].quantize(Decimal(".000000001")) == Decimal(row[11]) and
             cents[ccn] == amount(row[12])*100, "CMS allocation mismatch " + ccn)
    need(summary["residual_cents"] == -13, "Published rounding allowance")
    return corrected, original, years, cents, summary


def _worksheets():
    """Retain 1-based physical NMRC rows for both FY2021 reports in one archive pass."""
    entry, = [r for r in load("config/worksheet.lock.json")["editions"] if r["year"] == 2021]
    # Include C cost / charge totals and the entire S-10 block through line 31.
    bounds = [(3595642,3596572),(12216366,12217517)]
    results = {}
    with ZipFile(checked(entry)) as archive:
        name, = [n for n in archive.namelist() if n.lower().endswith("_nmrc.csv")]
        with BufferedReader(archive.open(name),buffer_size=1024*1024) as stream:
            previous = 0
            for (_,report,target,_,_), (first,last) in zip(CASES,bounds,strict=True):
                cells = {}
                for pos,raw in enumerate(islice(stream,first-1-previous,last-previous),first):
                    rid,sheet,line,col,value = raw.strip().decode("ascii").split(",")
                    need(rid == report, "Report boundary")
                    if sheet == "C000001" and int(line) in (target,20000,20200) and col in ("00300","00600","00800"):
                        key = "C0/"+line+"/"+col[:3]
                    elif sheet == "S100000":
                        key = "S10/"+line+"/"+col[:3]
                    else:
                        continue
                    need(key not in cells, "Duplicate cell "+key)
                    cells[key] = [value if key == "S10/00100/001" else int(value),pos]
                previous = last
                results[report] = cells
    return results


def s10(cells, charges):
    """Recompute only the two hospitals' 2021 S-10 costs with charges varied."""
    def v(key):
        return cells[key][0]
    need(charges > 0, "Invalid charge denominator")
    ratio = (Decimal(v("C0/20200/003"))/charges).quantize(Decimal(".000001"), rounding=ROUND_HALF_UP)
    uninsured = rounded(v("S10/02000/001")*ratio)
    # Both reports carry insured amounts through unchanged. Temecula has no line 22 payment.
    charity = uninsured + v("S10/02000/002") - cells.get("S10/02200/003", [0])[0]
    bad_debt = rounded(v("S10/02800/001")*ratio) + v("S10/02701/001") - v("S10/02700/001")
    return dict(charges=charges, ccr=str(ratio), charity=charity, bad_debt=bad_debt, ucc=charity+bad_debt)


def _verify(paths, db):
    current, first, years, cents, published = _table(paths["dsh25"])
    sheets = _worksheets()
    records = []
    for ccn,report,line,replacement,n in CASES:
        cells = sheets[report]
        (begin,end,processed,gross,charges,ip,nmrc), = db.execute("""
            SELECT r.begin,r.end,r.processed,r.gross,r.charges,c.amount,c.nmrc
            FROM reports r JOIN worksheet_c c USING(report)
            WHERE r.year=2021 AND r.report=? AND r.ccn=? AND c.line=? AND c.col=6
        """, [report,ccn,line]).fetchall()
        row = current[n-1]
        prior = first[n-1]
        need(row[:11] == prior[:11] and row[:5] == [ccn,"YES","NO","NO","NO"] and
             int(row[10]) == (end-begin).days+1 == 365 and end.year == 2021, "FY2021 coverage")
        need([ip,nmrc] == cells[f"C0/{line:05}/006"] and
             charges == cells["C0/20000/008"][0] == cells["C0/20200/008"][0],
             "Charge inputs")
        text = str(ip)
        need(str(replacement) in {text[:i]+text[i+1:] for i in range(len(text))}, "Digit hypothesis")
        filed = s10(cells,charges)
        need(Decimal(filed["ccr"]) == Decimal(cells["S10/00100/001"][0]) and
             cells["S10/02000/002"][0] == cells["S10/02100/002"][0] and
             cells["S10/02800/001"][0] == cells["S10/02600/001"][0]-cells["S10/02701/001"][0] and
             filed["charity"] == cells["S10/02300/003"][0] and
             filed["bad_debt"] == cells["S10/02900/001"][0] and
             filed["ucc"] == cells["S10/03000/001"][0] == years[ccn][2],
             "Recheck S-10 to CMS match")
        records.append(dict(ccn=ccn, report=report, row=n, begin=str(begin), end=str(end),
                            processed=str(processed), cells=cells, filed=filed, gross=s10(cells,gross),
                            digit=s10(cells,charges-ip+replacement), years=[int(x) for x in years[ccn]],
                            original_cents=int(amount(prior[12])*100), published_cents=cents[ccn]))

    def scenario(choices, field):
        changes = {r["ccn"]:years[r["ccn"]][:2]+[Decimal(r[field]["ucc"])] for r in choices}
        _, new, summary = allocation(years | changes)
        diff = {key:new[key]-v for key,v in cents.items()}
        summary["delta_cents"] = sum(diff[key] for key in changes)
        summary["others_cents"] = sum(v for key,v in diff.items() if key not in changes)
        need(summary["delta_cents"] + summary["others_cents"] ==
             summary["residual_cents"] - published["residual_cents"], "Scenario balance")
        return new, summary

    joint, totals = scenario(records,"gross")
    digits, alternate = scenario(records,"digit")
    solo = {}
    for r in records:
        ccn = r["ccn"]
        one, solo[ccn] = scenario([r],"gross")
        r.update(solo_cents=one[ccn], joint_cents=joint[ccn], digit_cents=digits[ccn],
                 delta_cents=joint[ccn]-cents[ccn])
    need(totals["delta_cents"] == 7577110 and digits == joint, "Recheck allocation sensitivity")
    return dict(pool=POOL, recipients=len(cents), rows=len(current)-3, records=records,
                published=published, joint=totals, digits=alternate, solo=solo)


def verify(paths,db):
    with localcontext() as context:
        context.prec = 36
        return _verify(paths,db)
