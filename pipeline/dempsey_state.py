"""Reconcile aggregate state payroll against agency and hospital boundaries."""
import csv
from decimal import Decimal
import json

from pypdf import PdfReader

from pipeline.investigations import expect, need


YEARS = ("2022", "2023", "2024", "2025")
MONEY = ("gross", "sers", "arp", "nonret", "allfringe", "teachers", "judges", "salary", "ot", "other")


def _rows(path):
    with path.open("r", encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def _annual(path):
    rows = _rows(path)
    keys = [r["pyrl_fiscal_yr"] for r in rows]
    need(len(keys) == len(set(keys)), "Duplicate aggregate year")
    return dict(zip(keys, rows))


def _cents(x):
    value = Decimal(x)*100
    need(value == int(value), "Payroll cents")
    return int(value)


def _figures(r):
    v = {k: _cents(r[k]) for k in MONEY}
    need(v["allfringe"] == sum(v[k] for k in ("nonret", "sers", "arp", "teachers", "judges")),
         "Payroll fringe components")
    return dict(v, checks=int(r["checks"]))


def _evidence(paths):
    def page(pdf, n):
        return " ".join(pdf.pages[n-1].extract_text().split())

    rates = {"2024": ("59.57", "12.23"), "2025": ("47.48", "11.51")}
    for year, source in [("2024", "ctosc"), ("2025", "ctosc25")]:
        pdf = PdfReader(paths[source])
        expect(page(pdf, 1), "OPEB are already built into", "SERS Tier 4 defined contribution")
        expect(page(pdf, 2), "spreadsheet journal transfers", "not reflected in the HRMS system")
        expect(page(pdf, 3), "spreadsheet journals", "CO-826 forms")
        sers, arp = rates[year]
        expect(page(pdf, 4), "50471 Employer SERS Retirement Regular Employee "+sers+"%",
               "50472 Employer Alternative Retirement Program "+arp+"%")
    packet = PdfReader(paths["jdh25"])
    expect(page(packet, 54), "JOHN DEMPSEY HOSPITAL (21002 FUND)", "295,034,052")
    expect(page(packet, 371), "John Dempsey Hospital", "UConn Health")
    expect(page(packet, 372), "Health Center Hospital Fund (Fund 21002)")
    expect(page(packet, 397), "the State funded $195.5 million", "other post-employment benefit costs",
           "unfunded pension and OPEB liabilities", "administrative expenses")
    return rates


def verify(paths):
    """Caller checks original bytes. Only grouped payroll queries are used."""
    meta = json.loads(paths["ctpayref"].read_bytes())
    need(meta["id"] == "9m78-yc88" and "Open Payroll" in meta["description"], "OpenPayroll edition")
    rates = _evidence(paths)
    main, positive, arps, sers = [_annual(paths[k]) for k in ("ctpay", "ctpaypos", "ctpayarp", "ctpaysers")]
    details = _rows(paths["ctpayby"])
    need(tuple(main) == tuple(positive) == YEARS and tuple(arps) == tuple(sers) == tuple(rates),
         "UConn Health payroll years")
    need(all(r["deptid"] == "UHC72000" and r["agency"] == "UConn Health Center"
             for r in list(main.values())+details), "Agency identifiers")
    keys = {(r["pyrl_fiscal_yr"], r["department"], r["chk_status"]) for r in details}
    need(len(keys) == len(details) == 8 and all(y in YEARS and d in ("", "UCHC") and s in ("F", "R")
                                                 for y,d,s in keys), "Payroll status labels")
    out = {}
    for year in YEARS:
        total = _figures(main[year])
        split = [r for r in details if r["pyrl_fiscal_yr"] == year]
        check = [_figures(r) for r in split]
        need(all(total[k] == sum(r[k] for r in check) for k in total), "Check-status regrouping")
        pos = _figures(positive[year])
        need(pos["arp"] >= total["arp"] > 0 and pos["checks"] <= total["checks"], "Positive ARP subset")
        # The status split is a coverage control. A reversed record can itself be positive.
        # Count even these amounts in the generous ARP comparison, without any negative offsets.
        row = dict(checks=total["checks"], gross_cents=total["gross"], sers_cents=total["sers"],
                   arp_cents=total["arp"], other_cents=total["teachers"]+total["judges"],
                   retirement_cents=total["allfringe"]-total["nonret"],
                   blank_department=sum(int(r["checks"]) for r in split if not r["department"]),
                   reversed_rows=sum(int(r["checks"]) for r in split if r["chk_status"] == "R"),
                   arp_positive_cents=pos["arp"], arp_positive_rows=pos["checks"],
                   gross_less_components_cents=total["gross"]-sum(total[k] for k in ("salary","ot","other")))
        if year in rates:
            for k, group, rate in [("arp",arps,rates[year][1]), ("sers",sers,rates[year][0])]:
                a = group[year]
                count = int(a["checks"])
                # Each source query admits at most two cents of rounding per positive payroll row.
                gap = _cents(a[k]) - _cents(a["gross"])*Decimal(rate)/100
                need(abs(gap) <= 2*count and 0 < count <= (pos["checks"] if k=="arp" else total["checks"]),
                     "Recovery rate match")
                row[k+"_rate_pct"] = rate
                row[k+"_at_rate_rows"] = count
        out[year] = row
    need(out["2024"]["blank_department"] == 73868 and out["2024"]["arp_positive_cents"] == 2758821559
         and out["2025"]["retirement_cents"] == 19565961000
         and out["2025"]["arp_positive_cents"] == 2774813996, "Review agency payroll totals")

    fund = _rows(paths["ctfund"])
    need([(r["fiscal_year"],r["program"],r["account"],r["expense_category"],int(r["count"]))
          for r in fund] == [(y,"UConn Health Center","54810","Higher Educ Operating Expenses",16)
                             for y in YEARS[1:]], "Open Checkbook Fund 21002 account coverage")
    return dict(deptid="UHC72000", fund="21002", years=out, payroll_updated=meta["dataUpdatedAt"],
                fund_account="54810", fund_totals_cents={r["fiscal_year"]:_cents(r["sum_amount"]) for r in fund},
                audit_2025_rounded=195500000, packet_pages=[54,371,372,397],
                scope="UConn Health Center payroll fringe for the whole agency, including all check statuses. "
                      "The public payroll has no hospital fund field. Recovery rates include other benefits "
                      "and accounting journal corrections may never appear in payroll. These are not pension deposits.")
