"""Replay the 17-provider Aspirus profile and test two Minnesota submissions."""
from datetime import date
from html import unescape
import json
import re

from pipeline.duluth import _institution
from pipeline.holy_family import normalized
from pipeline.investigations import expect, need
from pipeline.publication import records


def _roster(path):
    raw = path.read_text("utf8")
    visible = normalized(path)
    expect(visible, "17 hospitals in MI, MN, WI", "Net patient revenue $679.7M FY 2025, hospitals only",
           "Net income -$1.75B Patient care margin -282.0%",
           "Its hospitals lost $1.7 billion in fiscal year 2025 on $679.7 million of net patient revenue.")
    roster = {}
    for tr in re.findall(r"<tr(?: [^>]*)?>(.*?)</tr>", raw, re.S):
        links = re.findall(r'href="/healthcare/hospitals/(\d{6})-', tr)
        if not links:
            continue
        ccn, = links
        fields = [unescape(re.sub(r"<[^>]+>", "", td)).strip()
                  for td in re.findall(r"<td.*?>(.*?)</td>", tr, re.S)]
        need(ccn not in roster and len(fields) == 7, "Aspirus member row")
        roster[ccn] = (int(fields[2]), fields[4], fields[5])
    need(len(roster) == 17, "Aspirus roster changed")
    return roster


def _sum(rows):
    values = {k:sum(r[k] for r in rows) for k in ("net","expenses","income")}
    service = values["net"] - values["expenses"]
    return dict(n=len(rows), **values, service=service, patient_margin=round(100*service/values["net"],3))


def _bridge(row, state):
    # The two sites put nonoperating income in different places. Compare the closest
    # state line combinations and document residuals. Magnitude alone cannot prove a mapping.
    duluth = row["ccn"] == "240047"
    other = state["other"] + (0 if duluth else state["nonoperating"])
    need(row["allowances"] == -state["adjustments"]
         and row["net"] == (row["gross"] or 0) - row["allowances"]
         and row["other_income"] < 0 and row["net"] < 0 and row["service"] < 0
         and row["service"] + row["other_income"] - (row["other_expense"] or 0) == row["income"],
         "Minnesota bridge inputs")
    delta = state["net"] - row["net"]
    patient_only = row["income"] + delta
    reverse_other = patient_only - 2*row["other_income"]
    gap = other + row["other_income"]
    need(gap == (-380 if duluth else 127), "Review magnitude evidence")
    return dict(ccn=row["ccn"], report=row["report"], patient_delta=delta, patient_only=patient_only,
                state_other_basis="operating" if duluth else "operating plus nonoperating",
                state_other=other, other_gap=gap, expense_gap=state["expenses"]-row["expenses"],
                reverse_other=reverse_other, residual=reverse_other-state["income"])


def verify(paths, db):
    roster = _roster(paths["mnAspirus"])
    placeholders = ",".join("?" for _ in roster)
    members = records(db, f"""SELECT ccn, report, year, rpt_row, name, city, state, beds, charges, gross,
        allowances, net, expenses, service, other_income, other_expense, income, cells
        FROM reports WHERE ccn IN ({placeholders})
        AND begin='2024-07-01' AND "end"='2025-06-30' ORDER BY ccn""", list(roster))
    need(len(members) == len(roster) and {r["ccn"] for r in members} == set(roster)
         and sum(r["beds"] for r in members) == 997, "Provider-period cardinality")
    mismatches = []
    for row in members:
        ccn = row["ccn"]
        beds, displayed, margin = roster[ccn]
        revenue = row["net"]
        shown = ("-" if revenue < 0 else "") + "$" + (
            f"{abs(revenue)/1e9:.2f}B" if abs(revenue) >= 1e9 else f"{abs(revenue)/1e6:.1f}M")
        need((beds,displayed) == (row["beds"],shown) and row["service"] == revenue - row["expenses"],
             "Aspirus member revenue or expenses "+ccn)
        computed = f'{100*row["service"]/revenue:.1f}%'
        if computed != margin:
            mismatches.append(dict(ccn=ccn, displayed=margin, computed=computed))
        row.update(displayed_net=displayed, displayed_margin=margin)
        cells = json.loads(row.pop("cells"))
        if ccn in ("240047","241308"):
            row["lines"] = {k:v for k,v in cells.items() if k.startswith(("G2/","G3/","C0/"))}
    need(mismatches == [dict(ccn="231319", displayed="-59.8%", computed="-59.7%")],
         "Review displayed margins")
    by_id = {r["ccn"]:r for r in members}
    d, l = by_id["240047"], by_id["241308"]
    need((d["report"],l["report"],d["city"],l["city"]) ==
         ("837284","825577","DULUTH","TWO HARBORS") and l["gross"] is None
         and d["gross"] == 3775158 and l["income"] == -46045275, "Minnesota providers")
    end = date(2025,6,30)
    duluth, lake = (_institution(paths,end,k) for k in ("143","72"))
    states = {d["ccn"]:duluth, l["ccn"]:lake}
    bridges = {k:_bridge(by_id[k],v) for k,v in states.items()}
    rest = [r for r in members if r["ccn"] not in states]
    reported = _sum(members)
    need((reported["net"],reported["income"],reported["patient_margin"]) ==
         (679657674,-1748028948,-281.986) and round(reported["income"]/1e9,2) == -1.75
         and round(reported["net"]/1e6,1) == 679.7 and round(reported["patient_margin"],1) == -282,
         "Aspirus group display")
    # Identical providers and dates in all substitution tests. Omission separately changes the roster.
    def replace(field):
        return _sum(rest + [dict(by_id[k],net=v["net"],income=bridges[k][field]) for k,v in states.items()])
    results = dict(reported=reported, omit_duluth=_sum(rest+[l]), omit_both=_sum(rest),
                   replace_duluth=_sum(rest+[l,duluth]), replace_lake=_sum(rest+[d,lake]),
                   replace_both=_sum(rest+[duluth,lake]), replace_patient_only=replace("patient_only"),
                   replace_patient_reverse_other=replace("reverse_other"))
    need(results["replace_both"]["income"] == 59312578 and results["omit_duluth"]["income"] == 25580817
         and results["replace_patient_only"]["income"] == -19874265, "Aspirus checks")
    prior = records(db, f"""SELECT ccn, report, net, CAST(begin AS VARCHAR) AS start_date FROM reports
        WHERE ccn IN ({placeholders}) AND "end"='2024-06-30' ORDER BY ccn""", list(roster))
    missing = [r["ccn"] for r in prior if r["net"] is None]
    short = [r["ccn"] for r in prior if r["start_date"] == "2024-01-01"]
    need(len(prior) == 17 and {r["ccn"] for r in prior} == set(roster)
         and len(missing) == 6 and short == ["240047","241308"], "Prior-period comparability")
    return dict(members=members, begin="2024-07-01", end=str(end), duluth=duluth, lake=lake,
                bridges=bridges, mismatches=mismatches, prior_missing=missing, prior_short=short, **results)
