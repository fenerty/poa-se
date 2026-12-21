"""Track every numeric corrected FY2027 provider still reporting dollars on S-3 II.15."""
from collections import Counter

from pipeline import provider_wage as pw
from pipeline.investigations import need
from pipeline.medicare import records


def population(path):
    _, reader = pw._read(path, "Correction Notice Wage Index PUFs.zip", "S-3 Data PUF.txt")
    header = next(reader)
    controls = {}
    for n, values in enumerate(reader, 2):
        if not values or not values[0].isdigit():
            continue
        r = dict(zip(header, values, strict=True))
        pay = pw._hundredths(r["IIWG15"])
        if pay:
            ccn = r["PROV"]
            need(ccn not in controls and all(pw._hundredths(r[k]) == 0
                for k in ("IIWG15_01", "IIWG15_02", "IIHR15_01", "IIHR15_02")), "Mixed legacy lines")
            controls[ccn] = dict(ccn=ccn, name=r["NAME"], start=pw._iso(r["FYB"]), finish=pw._iso(r["FYE"]),
                                 puf_row=n, pay=pay, hours=pw._hundredths(r["IIHR15"]))
    return controls


def classify(early, late):
    if late["line"] is None:
        need(late["pay"] is None and late["hours"] is None, "Unlocated wage amount")
        return "absent"
    if late["pay"] != early["pay"]:
        return "changed"
    return "kept" if late["line"] == 1500 else "moved"


def compare(db, controls, rows):
    """Compare all 54, including the 25 outside the dollar-discrepancy population."""
    db.execute("""CREATE TABLE wage_line15 AS
        SELECT l.ccn,r.edition,r.report,r.rpt_row,l.puf_row,
               max(c.line) AS line, count(DISTINCT c.line) AS lines,
               CAST(max(c.value) FILTER (c.col=4)*100 AS BIGINT) AS pay,
               CAST(max(c.value) FILTER (c.col=5)*100 AS BIGINT) AS hours,
               max(c.nmrc) FILTER (c.col=4) AS pay_row, max(c.nmrc) FILTER (c.col=5) AS hours_row
        FROM wage_lineage l JOIN wage_reports r USING(ccn,first_day,last_day)
        LEFT JOIN wage_cells c ON r.edition=c.edition AND r.report=c.report
            AND c.part=2 AND c.line BETWEEN 1500 AND 1502
        WHERE r.edition IN ('ctearly','hcris-2023') AND l.ccn IN (SELECT unnest(?))
        GROUP BY ALL""", [list(controls)])
    pairs = {}
    for row in records(db, """SELECT t.*,l.first_day,l.last_day FROM wage_line15 t
            JOIN wage_lineage l USING(ccn,puf_row) ORDER BY ccn,edition"""):
        base = controls[row["ccn"]]
        need(row["lines"] <= 1 and (row["line"] is None or row["pay_row"] and row["hours_row"]),
             "Review multiple or partial line 15 entries")
        need((str(row.pop("first_day")),str(row.pop("last_day")),row["puf_row"]) ==
             (base["start"],base["finish"],base["puf_row"]), "Control period or row drift")
        pairs.setdefault(row["ccn"], {})[row["edition"]] = row
    results = []
    for ccn, item in sorted(controls.items()):
        a, b = pairs[ccn]["ctearly"], pairs[ccn]["hcris-2023"]
        need((a["line"], a["pay"], a["hours"]) == (1500, item["pay"], item["hours"]),
             "Earlier wage line differs from corrected file")
        results.append(dict(**item, early=a, latest=b, outcome=classify(a,b)))
    need(Counter(x["outcome"] for x in results) == dict(absent=26, moved=25, kept=2, changed=1),
         "Changed line 15 transition counts")
    need({x["ccn"] for x in results if x["outcome"] == "absent"} ==
         {r["ccn"] for r in rows if r["legacy_only"]}, "Line 15 comparison population drift")
    need([x["ccn"] for x in results if x["outcome"]=="moved" and x["hours"]!=x["latest"]["hours"]]
         == ["240036"], "Review hours after transfer")
    return results
