"""Reconcile John Dempsey's FY2024 S-3 across six wage releases and check FY2025."""
import csv
from datetime import datetime
from decimal import Decimal as D, ROUND_HALF_UP
from hashlib import sha256
from io import BytesIO, StringIO
from itertools import islice
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline.investigations import checked, expect, load, need


CCN = "070036"
CENT = D(".01")
FIVE = D(".00001")
FOUR = D(".0001")


def rounded(value, places=CENT):
    return D(value).quantize(places, rounding=ROUND_HALF_UP)


def _member(z, suffix):
    name, = (n for n in z.namelist() if n.lower().endswith(suffix.lower()))
    return name


def _provider(z, suffix):
    data = StringIO(z.read(_member(z, suffix)).decode("cp1252"))
    rows = csv.reader(data, delimiter="\t")
    header = next(rows)
    (n, r), = ((i, row) for i, row in enumerate(rows, 2) if row and row[0] == CCN)
    need(len(r) == len(header) and header[0] == "PROV", "Dempsey input columns")
    keys = [k for k in header if k]
    need(len(keys) == len(set(keys)), "Duplicate Dempsey field")
    return n, {k: v for k, v in zip(header, r) if k}


def _read(paths):
    """Read the six public use files, including original final and corrected vintages."""
    history, values = [], []
    releases = (("pre27", None), ("ctjan", None), ("p27", "Text Files.zip"), ("ctapr", None),
                ("w27", "Final Rule Wage Index PUFs.zip"), ("w27", "Correction Notice Wage Index PUFs.zip"))
    for idx, (key, nested) in enumerate(releases):
        with ZipFile(paths[key]) as outer:
            data = BytesIO(outer.read(_member(outer, nested))) if nested else paths[key]
        with ZipFile(data) as z:
            n, v = _provider(z, "S3 Data PUF.txt" if idx in (2, 4) else "S-3 Data PUF.txt")
            if idx == 5:
                survey = _provider(z, "OccMix Data PUF.txt")
                output = _provider(z, "provoccmix.txt")
        need((v["NAME"], v["FYB"], v["FYE"], v["MAC"]) ==
             ("JOHN DEMPSEY HOSPITAL", "20230701", "20240630", "13001"), "Dempsey period")
        need(all(D(v[k]) == 0 for k in ("IIWG20", "IIWG21", "IIWG22_01", "IIWG24", "IIWG25_50",
                                       "IIWG25_51", "IIWG25_52", "IIWG25_53")), "Other benefit lines")
        core, physician, benefits = (int(v[k]) for k in ("IIWG17", "IIWG22", "IIIWG5"))
        excluded = sum(int(v[k]) for k in ("IIWG19", "IIWG23", "IIWG25"))
        need(core + physician == benefits and int(v["IIIWG3"]) + int(v["IIIWG4"]) + benefits ==
             int(v["IIIWG6"]), "S-3 subtotal")
        history.append(dict(id=key, stage=("preliminary", "january", "proposal", "april", "final", "correction")[idx],
                            row=n, filing=v["FC_DATE"], core=core, physician=physician, excluded=excluded,
                            benefits=benefits, part4=benefits + excluded))
        values.append(v)
    need(values[1] == values[2] and values[3] == values[4] == values[5], "S-3 edition dates")
    need([r["benefits"] for r in history] == [91915407, 129214371, 129214371, 129215573, 129215573, 129215573]
         and {k for k in values[2] if values[2][k] != values[3][k]} == {"FC_DATE", "IIWG17", "IIIWG5", "IIIWG6"},
         "Other changes after proposal")
    return history, values[0], values[-1], survey, output


def _date(s):
    return datetime.strptime(s, "%m/%d/%Y").date()


def _report(path, v, rpt, alpha_row, retirement_row, first, last):
    """Read A-8-1 and S-3 in a single pass through each pinned numeric member."""
    year = 2023 if v else 2024
    prefix = f"HOSP10_{year}_"
    with ZipFile(path) as z:
        reports = z.read(_member(z, prefix+"rpt.csv")).decode("ascii").splitlines()
        (n, row), = ((i, s.split(",")) for i, s in enumerate(reports, 1) if s.split(",")[2] == CCN)
        need(row[0] == rpt and row[4:7] == ["1", f"07/01/{year}", f"06/30/{year+1}"] and
             row[11] == "13001", "Dempsey HCRIS identity")
        if v:
            need(_date(row[13]).strftime("%Y%m%d") == v["FC_DATE"] and row[17] == "11/25/2024",
                 "Dempsey wage edition")
        else:
            need((n, row[7], row[13], row[17]) == (5309, "09/15/2026", "09/10/2026", "11/26/2025"),
                 "FY2025 report dates")
        with z.open(_member(z, prefix+"alpha.csv")) as stream:
            label = next(islice(stream, alpha_row-1, alpha_row)).decode("ascii").strip()
            need(label == rpt+",A810000,00409,00300,STATE OF CONNECTICUT-RETIREMENT", "Retirement label")
        with z.open(_member(z, prefix+"nmrc.csv")) as stream:
            window = list(islice(stream, retirement_row-1, last+1))
            state, = [(int(raw.strip().split(b",")[4]), i) for i, raw in enumerate(window, retirement_row)
                      if raw.startswith((rpt+",A810000,00409,00400,").encode("ascii"))]
            need(state == (98153779 if v else 88538653, retirement_row), "A-8-1 retirement amount")
            rows = [line.decode("ascii").strip().split(",") for line in window[first-retirement_row-1:]]
    need(len(rows) == last-first+3 and rows[0][1] != "S300002" and rows[-1][0] != rpt, "S-3 span")
    salaries, = [[int(r[4]), i] for i, r in enumerate(rows[1:-1], first)
                 if r[:4] == [rpt, "S300002", "00100", "00200"]]
    need(salaries[0] == (264042862 if v else 295034051), "Original salaries")
    cells = {}
    for i, (report, sheet, line, col, value) in enumerate(rows[1:-1], first):
        need(report == rpt and sheet in ("S300002", "S300003", "S300004", "S300005"), "S-3 report key")
        part = {2: "II", 3: "III", 4: "IV", 5: "V"}[int(sheet[-1])]
        if (part in ("II", "III") and col not in ("00400", "00500")) or (part == "V" and col != "00200"):
            continue
        need(part != "IV" or col == "00100", "Review Part IV column")
        key = part + ("HR" if col == "00500" else "WG") + str(int(line[:3]))
        if line[3:] != "00":
            key += "_" + line[3:]
        need(key not in cells, "Duplicate cost report cell")
        cells[key] = [value, i]
    # Retain the difference between a missing numeric cell and an explicit zero.
    for k, value in (v or {}).items():
        if k.startswith(("II", "IV")):
            need(D(value) == D(cells.get(k, ["0"])[0]), "S-3 PUF and cost report disagree on " + k)
    amounts = {k: [int(v), i] for k, (v, i) in cells.items() if "WG" in k}
    need(sum(r[0] for k, r in amounts.items() if k.startswith("IVWG") and k != "IVWG24") ==
         amounts["IVWG24"][0], "Part IV detail")
    return dict(report=rpt, row=n, status=row[4], processed=_date(row[7]).isoformat(),
                alpha_row=alpha_row, state_retirement=list(state), salaries=salaries,
                created=_date(row[13]).isoformat(), received=_date(row[17]).isoformat(), cells=amounts)


def _check_filing(raw, filing):
    """Verify period, exact source rows and dollar values before pricing from the warehouse."""
    need((filing["ccn"], filing["first_day"], filing["last_day"]) ==
         (CCN, "2023-07-01", "2024-06-30"), "Wrong warehouse provider or reporting period")
    need((filing["report"], filing["status"], filing["receipt"], filing["rpt_row"]) ==
         (raw["report"], raw["status"], raw["received"], raw["row"]), "Wrong warehouse report")
    for field, row, key in (("benefits", "row5", "IIIWG5"), ("wages", "row6", "IIIWG6"),
                            ("pension", "row4", "IVWG4")):
        need([filing[field], filing[row]] == raw["cells"][key], "Warehouse disagrees on " + key)


def _bridge(reports, history):
    early, late = (r["cells"] for r in reports)
    for cells, edition in ((early, history[0]), (late, history[-1])):
        need(cells["IVWG24"][0] == edition["part4"] and cells["IIIWG5"][0] == edition["benefits"],
             "Core costs and exclusions")
    changes = {k for k in set(early) | set(late) if k.startswith("IVWG") and
               early.get(k, [None])[0] != late.get(k, [None])[0]}
    need(changes == {"IVWG1", "IVWG4", "IVWG24"} and "IVWG1" not in early, "Part IV change scope")
    retirement = late["IVWG1"][0]
    pension = late["IVWG4"][0] - early["IVWG4"][0]
    gross = late["IVWG24"][0] - early["IVWG24"][0]
    offsets = {k: late[k][0] - early[k][0] for k in ("IIWG19", "IIWG23", "IIWG25")}
    exclusions = sum(offsets.values())
    net = late["IIIWG5"][0] - early["IIIWG5"][0]
    need(gross == retirement + pension == 38949189 and gross - exclusions == net == 37300166,
         "Reconcile Part IV to the wage files")
    # Scenario only. The sources do not identify each year's eligible cash contributions.
    return dict(retirement=retirement, pension=pension, gross=gross, offsets=offsets,
                exclusions=exclusions, net=net, implied=retirement + 3*pension)

def _factors(paths, survey, output):
    """Check the published midpoint adjustment and read the survey weight and mix factor."""
    # 91 FR 49797, p. 228. The Dec 31 midpoint lies between Dec 14 and Jan 15.
    chart, = PdfReader(paths["floor27pdf"]).pages[227]["/Resources"]["/XObject"].values()
    need(sha256(chart.get_object()._data).hexdigest() ==
         "8ddd8212b2e8b043251e9cefe9709c23c0d1b5a3439052e58fbbc0c5e4b71de2", "Midpoint table")
    source, = (r for r in load("config/dsh-years.lock.json")["editions"] if r["id"] == "dshPools27")
    expect(" ".join(checked(source).read_text("utf8").split()),
           "[[Page 49796]]", "The formula for the Overhead Rate", "TR04AU26.136",
           "we round the dollar amounts to 2 decimals", "we round such numbers to 5 decimals")
    s, o = survey[1], output[1]
    need((s["FROM"], s["TO"], o["FROM"], o["TO"]) == ("1/1/2022", "12/31/2022", "20220101", "20221231"),
         "Survey year")
    nurse = int(s["nursesal"].replace(",", ""))
    total = int(s["totalsal"].replace(",", ""))
    mix = o["prov\nnurse\noccmix\nfactor"]
    need(nurse + int(s["allothersal"].replace(",", "")) == total and mix == "1.00502", "Occupational mix")
    return dict(midpoint="1.00721", survey_row=survey[0], output_row=output[0], nurse=nurse, total=total,
                share=str(rounded(D(nurse) / total, FIVE)), mix=mix, national="58.82", multiplier="0.973452")


def _price(v, benefits, factors):
    """Replace only Part III line 5 within the corrected provider calculation."""
    h = lambda k: D(v[k])
    overhead_hours = rounded(h("IIIHR7"), 1)
    contractor = sum(h(k) for k in ("IIHR28", "IIHR33", "IIHR35"))
    need(h("IIIHR1") - h("IIIHR2") == h("IIIHR3") and
         h("IIIHR6") == h("IIIHR3") + h("IIIHR4"), "Reported hours")
    excluded = rounded(h("IIIHR2") / (h("IIIHR1") - overhead_hours), FIVE)
    overhead = rounded((overhead_hours - contractor) / (h("IIIHR3") - contractor), FIVE)
    hours = int(h("IIIHR6") - rounded(excluded * overhead_hours, 1))
    # 91 FR 49796-97, steps 2-5. Round subtotals, never the raw inputs.
    gross = h("IIIWG3") + h("IIIWG4") + benefits
    pay = gross - rounded(h("IIIWG7") * excluded) - rounded(rounded(benefits * overhead) * excluded)
    wages = rounded(pay * D(factors["midpoint"]))
    nurse = rounded(wages * D(factors["share"]))
    adjusted = rounded(nurse * D(factors["mix"])) + (wages - nurse)
    ahw = rounded(adjusted / hours)
    relative = rounded(ahw / D(factors["national"]), FOUR)
    floor = rounded(relative * D(factors["multiplier"]), FOUR)
    return dict(benefits=benefits, gross=int(gross), excluded_ratio=str(excluded), overhead_ratio=str(overhead),
                hours=hours, unadjusted_cents=int(wages*100), adjusted_cents=int(adjusted*100),
                ahw=str(ahw), relative=str(relative), floor=str(floor))


def verify(paths):
    from pipeline import medicare

    history, first, last, survey, output = _read(paths)
    current = {s["year"]: s for s in load("config/worksheet.lock.json")["editions"]}
    reports = [_report(paths["ctearly"], first, "793196", 2734634, 14377789, 14382463, 14382607),
               _report(checked(current[2023]), last, "830234", 2429718, 12468373, 12473047, 12473205)]
    filings = [medicare.filing(edition, raw["report"])
               for edition, raw in zip(("ctearly", "hcris-2023"), reports, strict=True)]
    for raw, filing in zip(reports, filings, strict=True):
        _check_filing(raw, filing)
    next_year = _report(checked(current[2024]), None, "843452", 3138011, 15992383, 15997250, 15997395)
    need([next_year["cells"][k][0] for k in ("IVWG1", "IVWG4", "IIIWG5")] ==
         [next_year["state_retirement"][0], 13581567, 175200311], "FY2025 benefit comparison")
    bridge = _bridge(reports, history)
    factors = _factors(paths, survey, output)
    revised = _price(last, filings[1]["benefits"], factors)
    scenario = _price(last, filings[0]["benefits"], factors)
    o = output[1]
    def numeric(field):
        return D(o[field].replace("$", "").replace(",", ""))
    need(revised["adjusted_cents"] == 100*numeric("prov occ mix wages") and
         revised["unadjusted_cents"] == 100*numeric("prov unadjusted\nwages") and
         revised["hours"] == numeric("prov hours") and
         D(revised["ahw"]) == numeric("prov\noccmix\nadjusted\nahw") and
         revised["floor"] == "1.2980", "Reconcile adjusted wage and single-hospital floor")
    need(scenario["floor"] == "1.1755" and revised["adjusted_cents"] - scenario["adjusted_cents"] ==
         3720512947, "Fixed-factor alternative")
    return dict(ccn=CCN, history=history, reports=reports, next_year=next_year, bridge=bridge, factors=factors,
                revised=revised, scenario=scenario)
