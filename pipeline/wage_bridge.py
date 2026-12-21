"""Reconcile FY2027 wage file totals to both vintages of the same cost-report period."""
from collections import defaultdict

from pipeline import provider_wage as pw, wage_floor
from pipeline.investigations import need
from pipeline.medicare import records

# Part II -> Part III lines 3, 4 and 5. Line 6 already includes line 5.
SALARY = {100: "Total salaries", 2800: "Administrative and general contracts",
          3300: "Housekeeping contracts", 3500: "Dietary contracts"}
EXCLUDED = {200: "Anesthetist Part A", 300: "Anesthetist Part B", 401: "Physician teaching",
            500: "Part B services", 600: "Clinic Part B services", 700: "Interns and residents",
            701: "Contract interns and residents", 800: "Home office personnel",
            900: "Skilled nursing facility", 1000: "Excluded areas"}
OTHER = {1100: "Direct patient care contracts", 1200: "Management contracts",
         1300: "Physician administration contracts", 1401: "Home office salaries",
         1402: "Related organization salaries", 1500: "Physician administration (legacy)",
         1501: "Physician administration (employee)", 1502: "Physician administration (contract)"}
BENEFITS = {1700: "Core wage-related costs", 2200: "Physician administration benefits",
            2550: "Home office benefits", 2551: "Related organization benefits",
            2552: "Home office physician administration benefits"}
LINES = dict(sorted((SALARY | EXCLUDED | OTHER | BENEFITS).items()))
FIELDS = ("wages", "benefits", "hours")
LIMIT = 100_000_000  # cents


def line_text(line):
    return str(line//100) if line % 100 == 0 else f"{line//100}.{line%100:02}"


def parse_puf(r, prefix):
    def amount(line):
        field = prefix + line_text(line).replace(".", "_")
        if field not in r and line in (1501, 1502):
            return None  # Preliminary export predates the split.
        return pw._hundredths(r[field])
    return {line: amount(line) for line in LINES if prefix == "IIWG" or line not in BENEFITS}


def subtotal(parts, keys=LINES):
    return sum((-1 if line in EXCLUDED else 1) * (parts.get(line) or 0) for line in keys)


def stages(paths, targets):
    history = {key: [] for key in targets}
    summaries, corrected = [], {}
    for source, stage, nested in pw.STAGES:
        suffix = "S3 Data PUF.txt" if stage in ("Proposed", "Final") else "S-3 Data PUF.txt"
        member, reader = pw._read(paths[source], nested, suffix)
        header = next(reader)
        need(header[:4] == ["PROV", "NAME", "FYB", "FYE"] and
             all((k in header) == (stage != "Preliminary")
                 for k in ("IIWG15_01", "IIWG15_02", "IIHR15_01", "IIHR15_02")), "PUF schema")
        seen, matched = set(), {}
        legacy = split = agree = 0
        for row, fields in enumerate(reader, 2):
            if not fields or not fields[0].isdigit():
                continue
            r = dict(zip(header, fields, strict=True))
            period = (r["PROV"], pw._iso(r["FYB"]), pw._iso(r["FYE"]))
            need(period not in seen, "Duplicate wage period")
            seen.add(period)
            legacy += pw._hundredths(r["IIWG15"]) != 0
            split += any(pw._hundredths(r.get(k, "0")) for k in ("IIWG15_01", "IIWG15_02"))
            if period not in targets and stage != "Correction":
                continue
            total = pw._hundredths(r["IIIWG6"])
            benefits = pw._hundredths(r["IIIWG5"])
            hours = pw._hundredths(r["IIIHR6"])
            wages, time = parse_puf(r, "IIWG"), parse_puf(r, "IIHR")
            if stage == "Correction":
                need(subtotal(wages) == total and subtotal(wages, BENEFITS) == benefits and
                     sum(pw._hundredths(r[k]) for k in ("IIIWG3", "IIIWG4")) + benefits == total,
                     f"Correction row {row} wage formula")
            if period not in targets:
                continue
            t = targets[period]
            agree += total == t["wages_cents"]
            matched[period] = dict(stage=stage, source=source, row=row, created=pw._iso(r["FC_DATE"]),
                wages=total, benefits=benefits, hours=hours, legacy=wages[1500], legacy_hours=time[1500],
                employee=wages[1501], contract=wages[1502])
            if stage == "Correction":
                need((row, total, benefits) == (t["puf_row"], t["wages_cents"], t["benefits_cents"]),
                     "Corrected row disagrees with wage lineage")
                corrected[period] = (r["NAME"], wages, time)
        for period in targets:
            history[period].append(matched.get(period))
        summaries.append(dict(stage=stage, source=source, member=member, nested=nested, reports=len(seen),
                              legacy=legacy, split=split if stage != "Preliminary" else None,
                              matched=len(matched), agreement=agree))
    need(corrected.keys() == targets.keys(), "Missing corrected period")
    return history, corrected, summaries


def filings(db):
    cells = defaultdict(dict)
    for ed, report, part, line, col, amount, row in db.execute("""
            SELECT edition,report,part,line,col,value,nmrc FROM wage_cells
            WHERE part IN (2,3) AND col IN (4,5)""").fetchall():
        cells[ed, report][part, line, col] = (pw._hundredths(amount), row)
    result = defaultdict(dict)
    for r in records(db, """SELECT * FROM wage_reports JOIN
            (SELECT DISTINCT edition,report FROM wage_cells) USING (edition,report)"""):
        period = r["ccn"], str(r["first_day"]), str(r["last_day"])
        ed = r["edition"]
        c = cells[ed, r["report"]]
        need(ed not in result[period], "Ambiguous report")
        for line, key, row in ((600, "wages", "row6"), (500, "benefits", "row5")):
            need(c[3, line, 4] == (r[key]*100, r[row]), "Part III value or source row")
        filing = dict(report=r["report"], created=str(r["created"]), rpt_row=r["rpt_row"],
                      processed=str(r["processed"]), receipt=str(r["receipt"]), status=r["status"],
                      row6=r["row6"], row5=r["row5"], wages=r["wages"]*100, benefits=r["benefits"]*100,
                      hours=c[3, 600, 5][0], hours_row=c[3, 600, 5][1])
        filing["physician_benefits"], filing["physician_benefits_row"] = c.get((2, 2552, 4), (None, None))
        result[period][ed] = (filing, c)
    return result


def components(early, latest, wages, time):
    """Expose offsetting movements, missing cells and hours-only changes."""
    reference = "latest" if latest is not None else "early"
    for line, label in LINES.items():
        sign = -1 if line in EXCLUDED else 1
        item = dict(line=line_text(line), label=label, sign=sign, corrected=wages[line],
                    corrected_hours=time.get(line))
        for name, cells in (("early", early), ("latest", latest)):
            for suffix, col in (("", 4), ("_hours", 5)):
                key = name + suffix
                item[key], item[key+"_row"] = (cells or {}).get((2, line, col), (None, None))
        for key in ("early", reference):
            if any((item[key+s] or 0) != (item["corrected"+s] or 0) for s in ("", "_hours")):
                item["effect"] = sign * ((wages[line] or 0) - (item[reference] or 0))
                yield item
                break


def disposition(early, latest, final):
    def pair(row):
        return row["wages"], row["benefits"]
    if pair(early) == pair(final):
        return "archive"
    if not latest or pair(early) == pair(latest):
        return "wage"
    return "both"


def verify_effects(changes, key, filing, final):
    """Prove line 5 separately so a compensating difference cannot hide behind line 6."""
    benefit_lines = {line_text(k) for k in BENEFITS}
    for field in ("wages", "benefits"):
        delta = sum(c["sign"] * ((c["corrected"] or 0) - (c[key] or 0)) for c in changes
                    if field == "wages" or c["line"] in benefit_lines)
        need(delta == final[field] - filing[field], f"Unexplained {field} on {filing['report']}")


def legacy_loss(early, latest, cells, changes, trail):
    """Strict subset. A transfer to a split line or another changed input disqualifies a row."""
    if not latest or len(changes) != 1 or changes[0]["line"] != "15":
        return False
    c = changes[0]
    if any(part == 2 and line in (1500, 1501, 1502) for part, line, col in cells):
        return False
    w = trail[-1]
    return bool(c["early"] and c["early_hours"] and w["wages"] == early["wages"]
                and w["benefits"] == early["benefits"] == latest["benefits"]
                and w["legacy"] == early["wages"] - latest["wages"] == c["early"]
                and w["legacy_hours"] == early["hours"] - latest["hours"] == c["early_hours"])


# Reviewed explanations apply only to the pinned source rows. Verify the amounts before selection.
CONTRACT = ("The later filing reduces direct patient care contract labor on line 11. "
            "All six wage releases keep the earlier total.")
NOTES = {
    "500008": "Line 15 accounts for the full difference. The later report omits both $34,505,484 and "
              "221,660 hours, with no entry on either replacement line. Wage-related costs stay the same.",
    "050308": "In January the wage file dropped $26,396,642 of administrative contracts and $8,117 of "
              "dietary contracts. Both cost reports retain those amounts.",
    "500064": "The later report drops $20,840,428 and 112,320 hours on line 15. Both filings retain "
              "an equal dollar adjustment for School of Medicine administration on Worksheet A-8-1.",
    "250040": "In January two smaller Part B exclusions add $9,695,240 to included wages. The remaining "
              "$2,147,951 comes from higher wage-related costs, already included in the total.",
    "220036": "The later report omits $6,393,483 on the old physician administration line. "
              "The wage file keeps the earlier amount across all six releases.",
    "340171": CONTRACT, "340085": CONTRACT, "340183": CONTRACT,
    "500088": "The later report subtracts $3,459,623 less for excluded areas on line 10. "
              "That increases its total, leaving the wage file lower.",
    "190317": "The earlier report has $2,980,357 and 21,006 hours once. The later one lists both figures "
              "on each replacement line. The corrected wage file includes them once on the contract line. "
              "Payroll records could establish whether the two entries cover distinct work.",
    "230089": "In January the wage file removes administrative contracts on line 28. Moving physician "
              "administration to the employee line leaves the total unchanged for that category.",
    "520087": "The wage file and later report agree on the higher housekeeping and dietary costs. "
              "Only the cost reports also include $2,227,147 in administrative contracts.",
    "100259": "The later report lowers home office salaries by $1,441,380 and associated costs by "
              "$89,357. The wage file retains both earlier entries.",
    "050778": "January adds $5,929,471 of housekeeping contracts. The later report also includes that "
              "amount, plus $1,512,113 more in total salaries than the wage file.",
    "310084": "Both the later filing and the corrected wage file raise administrative contracts by "
              "$607,430. Only the wage file removes the $1,167,531 Part B exclusion.",
    "390081": "The earlier report matches the preliminary release. January adds dietary contracts. "
              "There is no exact match in the later archive."
}


def reconcile(db, paths):
    raw = records(db, """SELECT * FROM wage_lineage WHERE
        benefit_delta_cents<>0 OR wage_delta_cents<>0 ORDER BY puf_row""")
    targets = {(r["ccn"], str(r["first_day"]), str(r["last_day"])): r for r in raw}
    booked = filings(db)
    need(len(raw) == len(targets) and targets.keys() <= booked.keys(), "Unbalanced discrepancy population")
    history, corrected, summaries = stages(paths, targets)
    adjusted, _, _ = wage_floor._puf(paths["w27"], "CN")
    rows = []
    for period, target in targets.items():
        ccn, start, finish = period
        early, a = booked[period]["ctearly"]
        latest, b = booked[period].get("hcris-2023", (None, None))
        ref = latest or early
        name, wages, time = corrected[period]
        trail = history[period]
        final = trail[-1]
        kind = disposition(early, latest, final)
        gap = final["wages"] - ref["wages"]
        benefit_gap = final["benefits"] - ref["benefits"]
        need((ref["report"], gap, benefit_gap) == (target["report"], target["wage_delta_cents"],
              target["benefit_delta_cents"]), "Selected filing changed")
        changes = list(components(a, b, wages, time))
        totals = dict(early_gap=final["wages"]-early["wages"],
                      archive_delta=latest["wages"]-early["wages"] if latest else None,
                      residual=gap-sum(c["effect"] for c in changes))
        for key, filing in (("early", early), ("latest", latest)):
            if filing:
                verify_effects(changes, key, filing, final)
        legacy_only = legacy_loss(early, latest, b, changes, trail)
        adj, hrs, area, row = adjusted[ccn]
        rows.append(dict(ccn=ccn, name=name, start=start, finish=finish, gap=gap, benefit_gap=benefit_gap,
            large=abs(gap) >= LIMIT, kind=kind, earlier_match=kind=="archive",
            legacy_only=legacy_only, note=NOTES.get(ccn),
            unchanged=all(s and all(s[k]==final[k] for k in FIELDS) for s in trail),
            early=early, latest=latest, history=trail, components=changes, totals=totals,
            adjusted=dict(wages=pw._hundredths(adj), hours=hrs*100, area=area, row=row)))
    rows.sort(key=lambda r: (-abs(r["gap"]), r["ccn"]))
    counts = dict(total=len(rows), large=sum(r["large"] for r in rows))
    for k in ("earlier_match", "unchanged"):
        counts[k] = sum(r[k] for r in rows)
        counts["large_"+k] = sum(r[k] for r in rows if r["large"])
    pattern = [r for r in rows if r["legacy_only"]]
    counts.update(legacy_only=len(pattern), legacy_cents=sum(r["gap"] for r in pattern),
                  legacy_hours=sum(r["history"][-1]["legacy_hours"] for r in pattern),
                  retained_benefits=sum(bool(r["early"]["physician_benefits"]) and
                                        r["early"]["physician_benefits"] == r["latest"]["physician_benefits"]
                                        for r in pattern),
                  same_receipt=sum(r["early"]["receipt"] == r["latest"]["receipt"] for r in pattern),
                  same_status=sum(r["early"]["status"] == r["latest"]["status"] for r in pattern))
    return dict(counts=counts, stages=summaries, rows=rows)
