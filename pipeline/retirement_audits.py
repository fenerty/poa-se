"""Check OIG retirement findings and the FY 2019 Arizona wage-index publication.

Inputs are hash-checked by the caller. Page numbers count from each PDF's first page.
The audit supplies the counterfactual. Use CMS MedPAR volumes to check the magnitude.
"""
import csv
from decimal import Decimal
from io import StringIO
from pathlib import Path
import re
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline.investigations import expect, need


def _page(pdf, number, *anchors):
    text = " ".join(pdf.pages[number - 1].extract_text().split())
    expect(text, *anchors)
    return text


def _table(archive, version, number):
    member = f"CMS_1694_{version}_Table_{number}.txt"
    data = StringIO(archive.read(member).decode("cp1252"))
    return list(csv.reader(data, delimiter="\t"))


def _arizona_tables(archive, version):
    hospitals = _table(archive, version, 2)
    areas = _table(archive, version, 3)
    need(hospitals[1][0] == "1CCN" and hospitals[1][7:9] ==
         ["Geographic CBSA", "Reclassified/Redesignated CBSA"] and
         "Wage Index" in hospitals[1][2] and "Average Hourly Wage" in hospitals[1][5]
         and "412.103" in hospitals[1][12], "FY 2019 Table 2 columns changed")
    need(areas[1][0] == "CBSA" and areas[1][6] == "Wage Index"
         and "Rural Floor" in areas[1][11], "FY 2019 Table 3 columns changed")
    az = {}
    for line, row in enumerate(hospitals, 1):
        if row and re.fullmatch(r"03[0-9]{4}", row[0]):
            need(row[0] not in az, "Duplicate Arizona CCN in Table 2")
            az[row[0]] = (line, row)
    rural = [(i, r) for i, r in enumerate(areas, 1) if r[:3] == ["03", "ARIZONA", "AZ"]]
    need(len(az) == 66 and len(rural) == 1, "Arizona hospital or area count changed")
    rural_line, rural_row = rural[0]
    rate = rural_row[6]
    at_rate = {k for k, (_, row) in az.items() if row[2] == rate}
    return az, areas, at_rate, {"rural_row": rural_line, "index": rate, "at_index": len(at_rate),
                                "ccns": len(az), "st_joseph_ahw": az["030024"][1][5]}


def _publication(paths):
    with ZipFile(paths["t19"]) as archive:
        fr, _, initial, first = _arizona_tables(archive, "FR")
        cn, areas, corrected, final = _arizona_tables(archive, "CN")
    need(fr.keys() == cn.keys() and first["index"] == "1.0520" and final["index"] == "1.0528",
         "FY 2019 Arizona rate editions")
    need(len(corrected) == 54 and corrected < initial
         and initial - corrected == {"030118", "030126", "030135"}, "Arizona rate cohort changed")

    # Count the corrected Table 2 designations and confirm the urban areas' floor flags.
    # Using only geographic location would miss six rural redesignations.
    urban_areas = {row[0] for row in areas if row and row[2:4] == ["AZ", "03"]
                   and row[6] == final["index"] and row[11] == "Y"}
    rural, redesignated, urban = [], [], []
    for ccn in sorted(corrected):
        _, row = cn[ccn]
        area = row[8] or row[7]
        if area == "03":
            if row[7] == "03":
                rural.append(ccn)
            else:
                need(row[12] == "Y", "Missing rural redesignation for " + ccn)
                redesignated.append(ccn)
        else:
            need(area in urban_areas, "Missing Table 3 floor designation for " + ccn)
            urban.append(ccn)
    need((len(rural), len(redesignated), len(urban)) == (3, 6, 45), "OIG floor counts disagree")
    line, hospital = cn["030024"]
    need("030024" in redesignated and hospital[7:9] == ["38060", "03"]
         and hospital[5] == "46.8457" and round(Decimal(hospital[5]), 2) == Decimal("46.85"),
         "St. Joseph's corrected wage or status disagrees with OIG")

    # Impact is the initial vintage. Its paylma field cannot stand in for Table 2
    # reclassification. Join only by CCN and compare rates within the same edition.
    impact = {}
    with Path(paths["n19"]).open(encoding="latin1", newline="") as stream:
        for number, row in enumerate(csv.DictReader(stream), 2):
            ccn = row["provider"].strip().zfill(6)
            if ccn.startswith("03"):
                need(ccn not in impact, "Duplicate Arizona CCN in Impact")
                impact[ccn] = (number, row)
    need(set(impact) == corrected | (set(fr) - initial), "Unexpected unmatched Arizona CCNs")
    need(all(Decimal(row["wageindex"]) == Decimal(fr[k][1][2]) for k, (_, row) in impact.items()),
         "Initial Table 2 index does not match Impact")
    impact_line, identity = impact["030024"]
    need(identity["provname"].lower() == "st. joseph's hospital and medical center"
         and identity["geolma"] == "38060" and identity["postreclma"].strip() == "03"
         and identity["paylma"].strip() == "03", "St. Joseph's identity or designation changed")
    published = {
        "initial": first, "corrected": final, "ccn": "030024", "table2_row": line,
        "geographic_cbsa": hospital[7], "redesignated_cbsa": hospital[8],
        "geographic_rural_ccns": rural, "redesignated_rural_ccns": redesignated,
        "urban_floor_ccns": urban, "impact_row": impact_line,
        "impact_initial_rate_matches": len(impact), "impact_unmatched": sorted(set(fr) - set(impact)),
        "initial_impact_paylma_03_in_corrected_cohort":
            sum(impact[k][1]["paylma"].strip() == "03" for k in corrected),
    }
    return published, cn, impact, corrected, set(urban)


def _rates(path):
    with ZipFile(path) as archive:
        data = archive.read("CMS-1694-CN Tables 1A - 1E.txt").decode("cp1252")
    rows = list(csv.reader(StringIO(data), delimiter="\t"))
    expect(rows[1][0], "TABLE 1A.", "WAGE INDEX GREATER THAN 1")
    expect(rows[2][0], "Hospital Submitted Quality Data and is a Meaningful EHR User")
    expect(rows[17][0], "TABLE 1D.", "CAPITAL STANDARD FEDERAL PAYMENT RATE")
    need(rows[3][0] == "Labor-related" and rows[19][0] == "National", "FY 2019 rate labels")
    labor, capital = (Decimal(x.strip().replace("$", "").replace(",", ""))
                      for x in [rows[4][0], rows[19][1]])
    need((labor, capital) == (Decimal("3856.27"), Decimal("459.41")), "FY 2019 standardized rates")
    return labor, capital


def _replay(paths, cn, initial_impact, cohort, urban, actual, hypothetical):
    """Hold rates, cases and case mix fixed. Vary only the wage index and derived GAF."""
    labor_rate, capital_rate = _rates(paths["rates"])
    need(hypothetical > actual > 1, "Table 1A requires an index above one")
    # Nonlabor operating payment cancels. Compute GAF without intermediate rounding.
    operating = labor_rate * (hypothetical - actual)
    power = Decimal(".6848")
    capital = capital_rate * (hypothetical ** power - actual ** power)
    prefix = "FY 2019 IPPS FR and CN Impact File"
    with ZipFile(paths["impact"]) as archive:
        descriptions = archive.read(prefix + " (Variable Descriptions).txt").decode("cp1252")
        data = archive.read(prefix + " (CN data).txt").decode("cp1252")
    expect(descriptions, "other than wage index", "FY 2017 MedPAR, March 2018 update",
           "Transfer adjusted Case Mix Index under Grouper V36")
    rows = list(csv.reader(StringIO(data), delimiter="\t"))
    expect(rows[0][0], "Correction Notice")
    need([rows[1][i] for i in (0, 4, 12, 37, 45)] ==
         ["Provider Number", "Post Reclass Labor Market Area", "FY 2019 Wage Index", "Bills", "TACMIV36"],
         "Corrected Impact columns")
    az = {}
    for line, row in enumerate(rows, 1):
        if row and re.fullmatch(r"03[0-9]{4}", row[0]):
            need(row[0] not in az and row[0] in cn and row[12] == cn[row[0]][1][2],
                 "Corrected Impact rate or duplicate CCN " + row[0])
            az[row[0]] = (line, row)
    need(az.keys() == initial_impact.keys() and
         {k for k, (_, r) in az.items() if Decimal(r[12]) == actual} == cohort,
         "Corrected Impact cohort differs from Table 2")
    need(not any(actual < Decimal(row[2]) < hypothetical for _, row in cn.values()),
         "Check other hospitals between the two Arizona indexes")
    inputs = {}
    for k in sorted(cohort):
        line, row = az[k]
        table_row, table = cn[k]
        _, initial = initial_impact[k]
        cases, cmi = int(row[37]), Decimal(row[45])
        need(row[4].zfill(2) == (table[8] or table[7]) == initial["postreclma"].strip(),
             "Cross-edition post-reclassification area " + k)
        need(Decimal(initial["bills"]) == cases > 0 and cmi > 0 and
             abs(Decimal(initial["tacmiv36"]) - cmi) <= Decimal(".00005"),
             "Impact case count or case mix disagrees with NBER " + k)
        inputs[k] = {"table2_row": table_row, "impact_row": line,
                     "cases": cases, "tacmiv36": str(cmi)}

    def subtotal(members):
        values = [inputs[k] for k in sorted(members)]
        weighted = sum(v["cases"] * Decimal(v["tacmiv36"]) for v in values)
        return {"hospitals": len(values), "cases": sum(v["cases"] for v in values),
                "weighted_cases": str(weighted), "operating": round(weighted * operating),
                "capital": round(weighted * capital), "base": round(weighted * (operating + capital))}

    total, rural_group, urban_group = subtotal(cohort), subtotal(cohort - urban), subtotal(urban)
    st_joseph, elsewhere = subtotal({"030024"}), subtotal(cohort - {"030024"})
    for a, b in [(rural_group, urban_group), (st_joseph, elsewhere)]:
        need(all(Decimal(a[k]) + Decimal(b[k]) == Decimal(total[k])
                 for k in ["hospitals", "cases", "weighted_cases"]), "Arizona group reconciliation")
    need(total["cases"] == 146607 and total["base"] == 11519986, "Arizona volume sensitivity")
    return {
        "labor_rate": str(labor_rate), "capital_rate": str(capital_rate), "gaf_exponent": str(power),
        "total": total, "st_joseph": st_joseph, "elsewhere": elsewhere,
        "urban": urban_group, "rural": rural_group,
        "elsewhere_pct": f"{100 * Decimal(elsewhere['weighted_cases']) / Decimal(total['weighted_cases']):.1f}",
        "inputs": inputs,
        "scope": "Hold all 54 corrected providers fixed. Use FY 2017 MedPAR cases and version 36 "
                 "transfer-adjusted case mix from the corrected CMS Impact file. Apply OIG’s two "
                 "indexes to full-update operating labor and capital base rates. Round only each "
                 "displayed subtotal. This is a volume sensitivity estimate of avoided payments.",
    }


def _arizona(paths):
    pdf = PdfReader(paths["az"])
    _page(pdf, 4, "St. Joseph’s Hospital and Medical Center", "Phoenix, Arizona",
          "contributed to the Arizona rural wage index (RWI) for FFY 2019",
          "overstated its wages and wage-related costs by $12,338,804 and overstated its hours by 31,827",
          "The MAC, with CMS approval, made the corrections", "Hospital concurred with our findings")
    _page(pdf, 13, "corporate officers", "Dignity Health included unallowable general ledger pension expense",
          "allocated allowable home office pension costs",
          "hospital employees rather than to the line for home office personnel")
    _page(pdf, 14, "Combined Effect of Home Office Errors", "Part A wages by $2,356,524",
          "average hourly wage by $0.32")
    _page(pdf, 15, "$46.85 to $48.31", "overstatement of $1.46", "from 1.0528 to 1.0627",
          "$11.6 million", "54 Arizona hospitals (9 rural hospitals and 45 urban hospitals receiving the benefit of the rural floor)",
          "four findings")
    _page(pdf, 23, "APPENDIX C: ESTIMATION METHODOLOGY", "11 hospitals with later-starting fiscal years",
          "FFY 2017", "FFY 2016", "excluded any hospitals which had closed",
          "case mix index (Version 36)", "power of .6848", "only the operating and capital base payments",
          "$11.6 million is our estimate of overpayments to Arizona hospitals prevented")
    published, cn, impact, cohort, urban = _publication(paths)
    actual, hypothetical = Decimal(published["corrected"]["index"]), Decimal("1.0627")
    replay = _replay(paths, cn, impact, cohort, urban, actual, hypothetical)
    return {
        "report": "A-01-17-00510", "pdf_pages": [4, 13, 14, 15, 23], "fy": 2019,
        "hospital": "St. Joseph’s Hospital and Medical Center", "published": published,
        "home_office_adjusted_wages_over": 2356524, "home_office_ahw_over": "0.32",
        "all_wages_and_related_over": 12338804, "all_hours_over": 31827,
        "corrected_ahw": "46.85", "counterfactual_ahw": "48.31",
        "counterfactual_index": str(hypothetical), "index_difference": str(hypothetical - actual),
        "replay": replay,
        "oig_estimated_avoided_base_payments": 11600000, "pension_only_payment_effect": None,
        "scope": "OIG found both ledger pension expense and wrong-line allocations. The home-office "
                 "subtotal also includes officer costs. All four findings drive OIG’s rounded estimate "
                 "of excess inpatient base payments prevented by correction.",
        "limit": "Appendix C uses FY 2017 discharges with 11 unnamed FY 2016 substitutions, a closure "
                 "exclusion and version 36 case mix. OIG supplies the counterfactual index and "
                 "the $11.6 million estimate. Our calculation substitutes a different volume source.",
    }


def _historic(path):
    pdf = PdfReader(path)
    _page(pdf, 6, "21 hospitals reviewed")
    _page(pdf, 14, "21 hospitals reviewed, 9 overstated their wage data", "Seven of the nine hospitals",
          "unliquidated pension and/or other postretirement benefit costs")
    text = _page(pdf, 15, "Unliquidated Pension Costs", "Other Unliquidated Postretirement Benefit Costs",
                 "Total $168,504,763 $157,927,373 $326,432,136")
    rows = []
    for hospital, year, pension, other, total, reduction in re.findall(
            r"\b([1-9]) (200[457]) \$?([\d,]+|—) \$?([\d,]+|—) \$?([\d,]+) (\d+)%", text):
        p, o, t = (int(s.replace(",", "").replace("—", "0")) for s in [pension, other, total])
        need(t == p + o and int(hospital) == len(rows) + 1, "Historical OIG row failed to reconcile")
        rows.append({"hospital": int(hospital), "wage_index_fy": int(year), "pension": p, "other": o,
                     "total": t, "ahw_reduction_pct": int(reduction)})
    totals = {k: sum(r[k] for r in rows) for k in ("pension", "other", "total")}
    need(len(rows) == 9 and totals == {"pension": 168504763, "other": 157927373, "total": 326432136},
         "Historical OIG totals failed to reconcile")
    return {"report": "A-01-05-00504", "pdf_pages": [6, 14, 15], "reviewed": 21,
            "affected": len(rows), "pension_cases": sum(r["pension"] > 0 for r in rows),
            "both_cases": sum(min(r["pension"], r["other"]) > 0 for r in rows),
            "wage_overstatements": totals, "rows": rows,
            "scope": "OIG’s selected historical audits. These are wage inputs. The reviews provide "
                     "neither a nationwide error rate nor a payment estimate."}


def verify(paths):
    """Return distinct, nonadditive audit findings and publication cross-checks."""
    ri = PdfReader(paths["ri"])
    _page(ri, 4, "Rhode Island Hospital", "expected immaterial effect on payments",
          "net effect of the errors did not cause a material change", "FFY 2019 wage-index cycle")
    _page(ri, 17, "its general ledger instead", "36-month averaging period", "part IV, line 4",
          "overstated pension costs of $1,924,021", "understatement of $23,563",
          "overstated wage-related costs by $1,900,458", "not yet made all of the necessary corrections")
    net = 1924021 - 23563
    need(net == 1900458, "Rhode Island net pension costs")
    broward = PdfReader(paths["broward"])
    _page(broward, 1, "Broward General Medical Center", "FY 2009 wage index")
    _page(broward, 14, "overstated core wage-related costs by $2,132,961",
          "misclassified thrift planning costs of $1,981,685 under pension costs",
          "did not consider the reporting error an overstatement")
    return {
        "az": _arizona(paths), "nine": _historic(paths["nine"]),
        "ri": {"report": "A-01-17-00509", "pdf_pages": [4, 17], "fy": 2019,
               "hospital": "Rhode Island Hospital", "ledger_over": 1924021, "averaging_under": 23563,
               "net_pension_over": net,
               "scope": "OIG found the combined errors in both directions had an immaterial net "
                        "effect on the wage index. Some pension corrections were still outstanding."},
        "broward": {"report": "A-04-07-06034", "pdf_pages": [1, 14], "fy": 2009,
                    "hospital": "Broward General Medical Center", "thrift_misclassified": 1981685,
                    "thrift_overstatement": 0, "separate_unrelated_costs_over": 2132961,
                    "scope": "OIG moved thrift costs within retirement. A separate finding concerned "
                             "non-retirement costs reported under pensions."},
    }
