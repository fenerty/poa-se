"""Reconcile ancillary charges with reported revenue, without changing income."""
import json

from pipeline.investigations import ROOT, need

FLOOR = 1_000_000
SQL = "warehouse/ancillary.sql"


def compare(r):
    """Require rollups in both directions, leaving unsupported comparisons in the denominator ledger."""
    if r["ct"] is None or r["charges"] is None or r["gross"] is None:
        return "missing_total"
    if min(r["ct"], r["gross"]) <= 0:
        return "nonpositive_total"
    if r["atotal"] is None or r["atotal"] <= 0:
        return "no_ancillary_charges"
    if not r["split"] or (r["ci"],r["co"],r["ct"]) != (r["sumi"],r["sumo"],r["sumt"]):
        return "c_rollup"
    if not r["ci"] or not r["co"] or min(r["ci"],r["co"]) < 0:
        return "no_split"
    g = {key[3:]:v[0] for key,v in json.loads(r["cells"]).items()
         if key.startswith("G2/") and "01700" <= key[3:8] <= "02800" and key[-3:] in ("001","002","003")}
    if not g.get("01800/003") or g["01800/003"] < 0:
        return "no_ancillary_revenue"
    if any(k not in g for k in ("02800/001","02800/002","02800/003")):
        return "no_split"
    if any(g.get(line+"/001",0)+g.get(line+"/002",0) != g.get(line+"/003",0)
           for line in {k[:5] for k in g}):
        return "g_rollup"
    gi,go,gt = [g["02800/"+col] for col in ("001","002","003")]
    if gt != r["gross"] or any(sum(v for k,v in g.items() if k[:5] < "02800" and k.endswith(col))
                              != g["02800/"+col] for col in ("001","002","003")):
        return "g_rollup"
    if min(gi,go) <= 0:
        return "no_split"
    r["ip_gap"] = r["ci"]-gi
    r["op_gap"] = r["co"]-go
    r["gap"] = r["ct"]-gt
    r["ip_anc"] = (r["ai"] or 0)-g.get("01800/001",0)
    r["op_anc"] = (r["ao"] or 0)-g.get("01800/002",0)
    r["anc"] = r["atotal"]-g["01800/003"]
    need(r["ip_gap"]+r["op_gap"] == r["gap"] and r["ip_anc"]+r["op_anc"] == r["anc"], "Split mismatch")
    return "tested"


def distance(r, i, o):
    return max(abs(r[prefix+suffix]-value) for prefix,value in (("ip_",i),("op_",o),("",i+o))
               for suffix in ("anc","gap"))


def search(r, rows):
    """Look for pre-specified departments and contiguous groups. Preserve competing explanations."""
    blocks, digits = [], []
    parts = {}
    for line,ip,op,ip_row,op_row in rows:
        k = line//100
        p = parts.setdefault(k,[0,0])
        p[0] += ip
        p[1] += op
        if min(r["gap"],r["anc"]) < FLOOR or abs(r["anc"]-r["gap"])>10:
            continue
        for side,amount,locator in (("ip",ip,ip_row),("op",op,op_row)):
            if amount < FLOOR:
                continue
            raw = str(amount)
            for replacement in sorted({int(raw[:j]+raw[j+1:]) for j in range(len(raw))}):
                delta = amount-replacement
                if delta < FLOOR or replacement <= 0:
                    continue
                error = distance(r, delta if side=="ip" else 0, delta if side=="op" else 0)
                if error <= 5:
                    digits.append(dict(line=line,side=side,nmrc=locator,amount=amount,
                                       replacement=replacement,delta=delta,error=error))
    for start in sorted(parts):
        i = o = 0
        for stop in range(start,start+3):
            if stop not in parts or sum(parts[stop]) <= 0:
                break
            i += parts[stop][0]
            o += parts[stop][1]
            if abs(i+o-r["anc"]) > 5:
                continue
            blocks.append(dict(start=start,stop=stop,ip=i,op=o,amount=i+o,
                               residual=r["anc"]-i-o,error=distance(r,i,o),
                               core_error=max(abs(r["ip_anc"]-i),abs(r["op_anc"]-o),
                                              abs(r["anc"]-i-o),abs(r["gap"]-i-o))))
    return blocks,digits


def analyze(db):
    db.execute((ROOT/SQL).read_text("utf8"))
    totals = "count(*), count(distinct report), sum(charges), sum(gross), sum(net), sum(income)"
    before,after = [db.sql("SELECT "+totals+" FROM "+v).fetchone() for v in ("reports","paired")]
    need(before == after and before[0] == before[1] == 86216,"Report cardinality or financial totals changed")
    need(db.sql("SELECT count(*) FROM c_check ANTI JOIN reports USING(report)").fetchone()[0]==0,
         "Orphan Worksheet C rows")
    need(db.sql("SELECT count(*) FROM paired WHERE charges IS DISTINCT FROM ct").fetchone()[0]==0,
         "Charge total disagrees with source projection")
    result = db.execute("SELECT * FROM paired ORDER BY year,rpt_row")
    fields = [c[0] for c in result.description]
    ledger, candidates = [], {}
    while chunk := result.fetchmany(2048):
        for record in chunk:
            r = dict(zip(fields,record,strict=True))
            status = compare(r)
            keep = {k:r.get(k) for k in ("year","rpt_row","report","ccn","gross","charges","net","income",
                                         "ip_gap","op_gap","gap","ip_anc","op_anc","anc")}
            keep.update(status=status, blocks=[],digits=[])
            ledger.append(keep)
            if status=="tested" and r["anc"]>0:
                candidates[r["report"]] = keep
    db.execute("CREATE TEMP TABLE candidates AS SELECT unnest(?::VARCHAR[]) AS report", [list(candidates)])
    found = db.execute("""SELECT report,list([line,coalesce(ip,0),coalesce(op,0),irow,orow] ORDER BY line)
                          FROM c_line SEMI JOIN candidates USING(report)
                          WHERE line>=5000 AND line<8800 GROUP BY report""")
    n = 0
    while batch := found.fetchmany(1000):
        for rid, rows in batch:
            r = candidates[rid]
            r["blocks"],r["digits"] = search(r, rows)
            n += 1
    need(n == len(candidates), "Component coverage")
    return ledger
