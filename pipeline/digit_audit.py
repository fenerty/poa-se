"""Test a single zero deletion on G-2 without overwriting reported dollars."""
from collections import Counter
import json

from pipeline.investigations import need, zero_options


def components(cells, gross):
    """Return one leaf per side and line, or None when the G-2 rollups fail."""
    detail = {k:v[0] for k,v in cells.items() if k.startswith("G2/") and
              k[-3:] in ("001","002","003") and 1700 <= int(k[3:8]) < 2800}
    for line in {k[:8] for k in detail}:
        if sum(detail.get(line+s,0) for s in ("/001","/002")) != detail.get(line+"/003"):
            return None
    for side in ("001","002","003"):
        total = sum(v for k,v in detail.items() if k.endswith(side))
        if total != cells.get("G2/02800/"+side, [None])[0]:
            return None
    if cells["G2/02800/003"][0] != gross:
        return None
    return {k:v for k,v in detail.items() if not k.endswith("/003")}


def options(leaves, gap):
    """One input digit can change, with duplicate results from adjacent zeroes collapsed."""
    return sorted((abs(gap-v+x),k,v,x) for k,v in leaves.items() if v>0 for x in zero_options(v))


def selected(residual, gap, value, charges):
    # Keep the narrow dollar test and an explicitly separate scale-sensitive check.
    # Require both a 99% reduction in the discrepancy and <=0.25% of charges.
    close = 100*residual <= gap and 400*residual <= charges
    return residual == 0 or (gap >= 1_000_000 and
                             (residual <= 500 or (value > charges and close)))


def check_examples(db, hits):
    """Revisit individual worksheet rows after selection. No diagnoses from a score."""
    by_report = {r["report"]:r for r in hits}
    need(set(by_report) == {"694546","681734","822528","836384","839482","754674"}
         and all(r["matches"] == 1 for r in hits), "Review new zero candidates")
    for rid, line, col, expected in (("694546",3000,6,1042734),
                                    ("836384",8803,7,2102083),
                                    ("681734",8801,7,279808)):
        charge, = db.execute("""SELECT amount,nmrc FROM worksheet_c
                              WHERE report=? AND line=? AND col=?""", [rid,line,col]).fetchall()
        need(charge[0] == expected, "Charge comparator for "+rid)
        by_report[rid]["comparator"] = dict(line=line,col=col,amount=charge[0],nmrc=charge[1])
    tx = by_report["694546"]
    need(tx["replacement"] == tx["comparator"]["amount"] and
         tx["ip_residual"] == tx["op_residual"] == 0, "Cleveland exact reconciliation")
    for rid, key, label, amount in (
            ("694546","G3/02400","PHYSICIAN REVENUE",114432619),
            ("681734","G2/02701","ER PROFESSIONAL FEES",251820),
            ("822528","G2/02700","ROUNDING",10)):
        raw, = db.execute("SELECT cells FROM reports WHERE report=?", [rid]).fetchone()
        cells = json.loads(raw)
        measure = key + ("/001" if key.startswith("G3") else "/003")
        need(cells[key+"/000"][0] == label and cells[measure][0] == amount,
             "Alternative explanation for "+rid)
        by_report[rid]["context"] = dict(key=measure, amount=amount, nmrc=cells[measure][1],
                                         label=label, alpha=cells[key+"/000"][1])


def screen(db):
    """Use pinned reports and worksheet_c views. Only test gross above positive charges."""
    counts, annual, hits = Counter(), {}, []
    before = db.execute("SELECT count(*),count(distinct report),sum(gross),sum(charges) FROM reports").fetchone()
    gross_sum = charge_sum = 0
    records = db.execute("""
        WITH charge_totals AS (
          SELECT report, max(amount) FILTER (col=6) AS ip, max(amount) FILTER (col=7) AS op,
                 max(amount) FILTER (col=8) AS tot, max(nmrc) FILTER (col=6) AS ip_row,
                 max(nmrc) FILTER (col=7) AS op_row, max(nmrc) FILTER (col=8) AS total_row,
                 count(*)=count(distinct col) AS unique_cols
          FROM worksheet_c WHERE line=20000 GROUP BY report
        )
        SELECT year,r.report,ccn,name,begin,"end",rpt_row,gross,charges,net,allowances,
               expenses,service,other_income,other_expense,income,cells,
               ip,op,tot,ip_row,op_row,total_row,unique_cols
        FROM reports r LEFT JOIN charge_totals t USING(report) ORDER BY year,rpt_row
    """)
    while batch := records.fetchmany(1000):
        for (yr,rid,ccn,name,begin,end,rpt_row,gross,charges,net,allowances,expenses,service,
             other_in,other_out,income,raw,ip,op,tot,ip_row,op_row,total_row,unique) in batch:
            need(tot == charges and unique is not False, "Charge linkage for "+rid)
            gross_sum += gross or 0
            charge_sum += charges or 0
            y = annual.setdefault(yr, Counter())
            counts["reports"] += 1
            y["reports"] += 1
            if not (charges and charges>0 and gross and gross>0):
                y["outside"] += 1
                continue
            gap = gross - charges
            if gap <= 0:
                y["no_excess"] += 1
                continue
            if ip is None or op is None or ip+op != charges:
                y["charge_split"] += 1
                continue
            cells = json.loads(raw)
            need(cells["C0/20000/008"] == [tot,total_row], "Charge locator for "+rid)
            leaves = components(cells, gross)
            if leaves is None:
                y["g2_unreconciled"] += 1
                continue
            if (None in (net,allowances,expenses,service,income) or gross-allowances != net
                    or net-expenses != service or service+(other_in or 0)-(other_out or 0) != income):
                y["g3_unreconciled"] += 1
                continue
            choices = options(leaves, gap)
            if not choices:
                y["no_zero"] += 1
                continue
            y["tested"] += 1
            counts["tested"] += 1
            counts["material"] += int(gap>=1_000_000)
            if gap >= 1_000_000 and 100*choices[0][0] <= gap and 400*choices[0][0] <= charges:
                counts["broad"] += 1
            matches = [p for p in choices if selected(p[0],gap,p[2],charges)]
            if not matches:
                continue
            residual,key,value,replacement = matches[0]
            delta = value-replacement
            post_ip = cells["G2/02800/001"][0] - delta*key.endswith("/001")
            post_op = cells["G2/02800/002"][0] - delta*key.endswith("/002")
            need(post_ip+post_op == gross-delta and abs(gap-delta) == residual, "Zero test")
            counts["exact"] += int(residual == 0)
            counts["exact_split"] += int((post_ip,post_op)==(ip,op))
            counts["within_500_material"] += int(residual<=500 and gap>=1_000_000)
            counts["oversized_material"] += int(value>charges and gap>=1_000_000 and
                                                100*residual<=gap and 400*residual<=charges)
            hits.append(dict(year=yr, report=rid, ccn=ccn, name=name, begin=str(begin), end=str(end),
                             rpt_row=rpt_row, gap=gap, gross=gross, charges=charges, net=net, income=income,
                             key=key, nmrc=cells[key][1], original=value, replacement=replacement,
                             matches=len(matches), delta=delta, residual=residual, test_net=net-delta,
                             test_income=income-delta, ip_residual=post_ip-ip, op_residual=post_op-op,
                             charge_rows=[ip_row,op_row,total_row], ip=ip, op=op))
    need(before == (counts["reports"],counts["reports"],gross_sum,charge_sum), "Digit audit join")
    for y in annual.values():
        need(sum(n for key,n in y.items() if key!="reports")==y["reports"], "Digit audit exclusions")
    check_examples(db, hits)
    return dict(counts=dict(counts), annual=[dict(year=k, **y) for k,y in sorted(annual.items())],
                hits=sorted(hits,key=lambda h:(-h["gap"], h["report"])))
