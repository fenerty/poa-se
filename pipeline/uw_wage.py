"""Replay Seattle's two legacy line 15 records through the corrected FY2027 wage calculation."""
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from hashlib import sha256
from itertools import islice
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline import provider_wage, wage_floor
from pipeline.investigations import expect, load, need


SOURCES = {"labor": "manual24", "wage": "t27", "wage-floor": "floor27pdf",
           "retirement": "w28", "worksheet": "hcris-2024"}
FILES = ["pipeline/uw_wage.py", "pipeline/provider_wage.py", "pipeline/wage_floor.py",
         "pipeline/investigations.py", *(f"config/{key}.lock.json" for key in SOURCES)]
CCNS = {"uw": "500008", "harborview": "500064"}
ISSUED = date(2024, 12, 20)
NOTICE = "Correction Notice Wage Index PUFs.zip"


def extra_sources():
    result = []
    for group, key in SOURCES.items():
        item, = [r for r in load(f"config/{group}.lock.json")["editions"] if r["id"] == key]
        result.append(dict(item, publisher="CMS", title=item.get("title","FY2024 Medicare hospital cost reports"),
            locator={"manual24":"Transmittal 23, PDF pages 1–2 and 88–89",
                     "floor27pdf":"91 FR 49797, PDF page 228, wage midpoint adjustment table",
                     "w28":"Preliminary S-3 rows 2842 and 2868",
                     "hcris-2024":"NMRC Part II line 15.01, reports 825067 and 824207",
                     "t27":"Table 2 CN Excel cells J2983 and J3009"}[key]))
    return result


def _policy(paths):
    manual = PdfReader(paths["manual24"])
    def text(page):
        return " ".join(manual.pages[page-1].extract_text().split())
    expect(text(1), "Transmittal 23 Date:December 20,2024")
    expect(text(2), "Added lines 15.01 and 15.02", "sunset line 15")
    expect(text(88), "October 1, 2022", "instead, use lines 15.01 and/or 15.02")
    expect(text(89), "Line 15.01", "salaries for physician Part A administrative services",
           "Line 15.02", "under contract from the home office")
    rule = " ".join(paths["dshPools27"].read_text("utf8").split())
    transition = rule.split("[[Page 49796]]")[1].split("[[Page 49797]]")[0]
    expect(transition, "approximately 61 hospitals", "finalizing as proposed for FY 2027 to use Line 15",
           "Line 15 + Line 15.01 + Line 15.02", "include Lines 15, 15.01 and Line 15.02 in this calculation",
           "use Lines 15.01 and 15.02 instead of Line 15 for future fiscal years")
    # The two July–June periods have the same midpoint as the Dempsey replay.
    chart, = PdfReader(paths["floor27pdf"]).pages[227]["/Resources"]["/XObject"].values()
    need(sha256(chart.get_object()._data).hexdigest() ==
         "8ddd8212b2e8b043251e9cefe9709c23c0d1b5a3439052e58fbbc0c5e4b71de2", "Midpoint table")


def _rows(path, suffix, nested=NOTICE):
    member, reader = provider_wage._read(path, nested, suffix)
    header = [" ".join(k.split()) for k in next(reader)]
    selected = {}
    for n, fields in enumerate(reader, 2):
        if fields and fields[0] in CCNS.values():
            need(fields[0] not in selected, "Duplicate Seattle provider")
            selected[fields[0]] = (n, dict(zip(header,fields,strict=True)))
    need(set(selected) == set(CCNS.values()), "Missing provider in "+member)
    return selected


def _rounded(value, places):
    return value.quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _replay(v, survey, factor, include):
    """91 FR 49795–97. Carry precision between steps, round ratios to five places and outputs on display."""
    def total(tag, lines):
        return sum(D(v["II"+tag+k]) for k in lines.split())

    other = "11 12 13 14_01 14_02 15_01 15_02" + (" 15" if include else "")
    gross = {}
    for tag in ("WG","HR"):
        net = total(tag,"1 28 33 35") - total(tag,"2 3 4_01 5 6 7 7_01 8 9 10")
        related = total(tag,"17 22 25_50 25_51 25_52") if tag == "WG" else D(0)
        gross[tag] = net + total(tag,other) + related
        need(net == D(v["III"+tag+"3"]) and related == D(v["III"+tag+"5"]), "Part III inputs")
        if include:
            # Harborview's displayed total hours have one decimal. Part II retains two.
            shown = D(v["III"+tag+"6"])
            need(gross[tag].quantize(shown, rounding=ROUND_HALF_UP) == shown, "Part III subtotal")
    hours = D(v["IIIHR7"])
    contract = total("HR","28 33 35")
    excluded = _rounded(D(v["IIIHR2"])/(D(v["IIIHR1"])-hours), 5)
    overhead = _rounded((hours-contract)/(D(v["IIIHR3"])-contract), 5)
    pay = gross["WG"] - excluded*(D(v["IIIWG7"]) + overhead*D(v["IIIWG5"]))
    timed = pay * D("1.00721")
    nurse, rest, all_pay = [D(survey[k].replace(",","")) for k in ("nursesal","allothersal","totalsal")]
    # The survey displays rounded whole dollars. Use the reported total as the denominator.
    need(all_pay-nurse-rest == 1, "Review occupational mix survey totals")
    share = _rounded(nurse/all_pay, 5)
    adjusted = timed * (1 + share*(D(factor)-1))
    return dict(gross=int(gross["WG"]), hours=int(_rounded(gross["HR"]-excluded*hours, 0)),
                before_mix=int(_rounded(timed,2)*100), cents=int(_rounded(adjusted,2)*100),
                ratio=str(excluded), overhead=str(overhead), share=str(share))


def _trace(db, ccn, v):
    rows = db.execute("""SELECT r.edition,r.report,r.created,r.processed,r.receipt,r.wages,
        max(c.value) FILTER(c.line=1500 AND c.col=4), max(c.value) FILTER(c.line=1500 AND c.col=5),
        count(c.value) FILTER(c.line BETWEEN 1500 AND 1502)
        FROM wage_reports r JOIN wage_cells c USING(edition,report)
        WHERE r.ccn=? AND r.first_day=DATE '2023-07-01' AND r.last_day=DATE '2024-06-30' AND c.part=2
        GROUP BY ALL ORDER BY r.edition""", [ccn]).fetchall()
    early, late = rows
    need(early[0] == "ctearly" and late[0] == "hcris-2023" and early[4] == late[4]
         and early[2].strftime("%Y%m%d") == v["FC_DATE"] and early[3] < ISSUED < late[2]
         and (v["FYB"],v["FYE"]) == ("20230701","20240630"), "Release timeline")
    need(early[6] == D(v["IIWG15"]) == early[5]-late[5] and early[7] == D(v["IIHR15"])
         and early[5] == D(v["IIIWG6"]) and late[-1] == 0, "Legacy line 15 reconciliation")
    return dict(early=early[1], latest=late[1], processed=early[3].isoformat(), issued=ISSUED.isoformat())


def _control(db, paths, preliminary):
    # Limited windows around the two following-period line 15.01 inputs. Check every coordinate.
    targets = {"500008":7498949, "500064":6352490}
    values = {}
    with ZipFile(paths["hcris-2024"]) as z:
        member, = [m for m in z.namelist() if m.lower().endswith("_nmrc.csv")]
        with z.open(member) as stream:
            consumed = 0
            for ccn, line in sorted(targets.items(),key=lambda p:p[1]):
                (report, created, total), = db.execute("""SELECT report,created,wages FROM wage_reports
                    WHERE ccn=? AND edition='hcris-2024' AND first_day=DATE '2024-07-01'
                    AND last_day=DATE '2025-06-30'""", [ccn]).fetchall()
                row, v = preliminary[ccn]
                need((v["FYB"],v["FYE"],v["FC_DATE"],int(v["IIIWG6"])) ==
                     ("20240701","20250630",created.strftime("%Y%m%d"),total), "Next-period wage match")
                need(all(D(v[k]) == 0 for k in ("IIWG15","IIHR15","IIWG15_02","IIHR15_02")),
                     "Review next-period split")
                skip = line - 1 - consumed
                cells = list(islice(stream, skip, skip+2))
                consumed = line+1
                need(len(cells)==2, "Missing salary or hours")
                for i,(raw,key) in enumerate(zip(cells,("IIWG15_01","IIHR15_01"))):
                    *where, value = raw.decode("ascii").strip().split(",")
                    need(where == [report,"S300002","01501",f"00{i+4}00"]
                         and D(value) == D(v[key]) > 0, "FY28 salary or hours")
                values[ccn] = dict(report=report,row=row,nmrc=line,line1501=int(v["IIWG15_01"]),
                                   hours=v["IIHR15_01"],line1502=int(v["IIWG15_02"]),total=total)
    return values


def build(db, paths):
    _policy(paths)
    s3, om, outputs = [_rows(paths["w27"], suffix)
                       for suffix in ("S-3 Data PUF.txt","OccMix Data PUF.txt","provoccmix.txt")]
    table, = [t for version,t,_ in wage_floor._tables(paths["t27"]) if version == "CN"]
    controls = _control(db, paths, _rows(paths["w28"],"S-3 Data PUF.txt",""))
    result = {}
    for key, ccn in CCNS.items():
        n,v = s3[ccn]
        i, survey = om[ccn]
        j, out = outputs[ccn]
        timeline = _trace(db,ccn,v)
        need((survey["FROM"],survey["TO"],out["FROM"],out["TO"]) ==
             ("1/1/2022","12/31/2022","20220101","20221231"), "Occupational mix year")
        factor = out["prov nurse occmix factor"]
        actual, omitted = [_replay(v,survey,factor,include) for include in (True,False)]
        cents = lambda k: int(wage_floor._amount(out[k])*100)
        need((actual["before_mix"],actual["cents"],actual["hours"]) ==
             (cents("prov unadjusted wages"),cents("prov occ mix wages"),int(out["prov hours"].replace(",",""))),
             "Reconstructed wage inputs differ from Medicare")
        hourly = D(actual["cents"])/100/actual["hours"]
        need(_rounded(hourly,2) == wage_floor._amount(out["prov occmix adjusted ahw"])
             and _rounded(hourly,4) == _rounded(D(table[ccn]["J"]),4)
             and out["CBSAGEO"] == table[ccn]["L"] == "42644", "Table 2 CN average hourly wage")
        result[key] = dict(ccn=ccn,name=v["NAME"],legacy=int(v["IIWG15"]),legacy_hours=int(v["IIHR15"]),
            gross=actual["gross"],corrected_row=n,survey_row=i,adjusted_cents=cents("prov occ mix wages"),
            adjusted_hours=actual["hours"],replay_cents=actual["cents"],without_cents=omitted["cents"],
            without_hours=omitted["hours"],adjusted_row=j,hourly_cents=cents("prov occmix adjusted ahw"),
            table_row=table[ccn]["row"],table_hourly=str(_rounded(hourly,4)),control=controls[ccn],
            factors=dict(midpoint="1.00721",nurse_share=actual["share"],mix=factor,
                         excluded=actual["ratio"],overhead=actual["overhead"]),**timeline)
    return result
