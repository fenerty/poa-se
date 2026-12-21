"""Check both statements of the general fund on the same hospital cost report."""
from collections import Counter
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline.holy_family import normalized
from pipeline.investigations import load, checked, expect, need
from pipeline.portable import assignment


LOCK = "config/aspirus-proof.lock.json"
MN = ("240047", "241308")


def _sources():
    entries = load(LOCK)["editions"]
    paths = {m["id"]: checked(m) for m in entries}
    need(len(paths) == len(entries) == 5, "Aspirus captures")
    expect(normalized(paths["aspRelease"]),
           "New Cost Report Data Available (updated 9/30/2026, released 10/06/2026)")
    with ZipFile(paths["aspStatus"]) as z:
        readme, dictionary = (" ".join(z.read(p).decode("cp1252").split())
                              for p in ("HOSP2010_README.txt", "HCRIS_DataDictionary.csv"))
        expect(readme, "data files contain the highest level of Medicare cost report status")
        expect(dictionary, "RPT_STUS_CD,RPT,ALL,NOT NULL,Report Status Code", "1 = As Submitted",
               "2 = Settled w/o Audit", "3 = Settled with Audit", "4 = Reopened", "5 = Amended")
    guide = PdfReader(paths["aspGuide"])
    expect(" ".join(guide.pages[351].extract_text().split()),
           "complete the general fund column only", "must be consistent with financial statements")
    expect(" ".join(guide.pages[356].extract_text().split()),
           "4040.2 Worksheet G-1", "comes from the prior year cost report Worksheet G-1, line 19",
           "Transfer to column 2, the amount from Worksheet G-3, line 29",
           "line 19, column 2 must agree with Worksheet G, line 52, column 1")
    return paths


def _tax(paths):
    tax = {}
    for ccn, key, name, ein, revenue, expenses, assets, rent in (
        ("240047", "aspDuluth", "Aspirus St Luke's Hospital", "41-0714079",
         595826841, 621101733, 493355396, 434718),
        ("241308", "aspLake", "Aspirus Lake View Hospital", "41-0786046",
         26715699, 23260509, 55128971, 34395),
    ):
        expect(normalized(paths[key]), f"EIN {ein} {name}",
               f"Form 990s for {name} Fiscal year ending Date received by IRS Form PDF link "
               "2025-06 2026-05-14 990 View PDF",
               f"Total revenues ${revenue:,} 2025 Total expenses ${expenses:,} 2025 Total assets ${assets:,} 2025",
               f"Net rental income ${rent:,}")
        tax[ccn] = dict(source=key, ein=ein, revenue=revenue, expenses=expenses, income=revenue-expenses,
                        assets=assets, rent=rent)
    return tax


def _cells(z, records):
    """Retain original NMRC line numbers. Scan by blocks without loading the full member."""
    with z.open("HOSP10_2024_nmrc.csv") as source:
        offset = 0
        while chunk := source.read(4 << 20):
            if not chunk.endswith(b"\n"):
                chunk += source.readline()
            index = 0
            while (pos := chunk.find(b",G", index)) != -1:
                offset += chunk.count(b"\n", index, pos)
                index = chunk.index(b"\n", pos)+1
                offset += 1
                if chunk[pos+1:pos+8] not in (b"G000000", b"G100000", b"G300000"):
                    continue
                start = chunk.rfind(b"\n", 0, pos)+1
                rid, ws, line, col, amount = chunk[start:index].decode("ascii").split(",")
                key = (ws[:2], int(line), int(col))
                cells = records[rid]["cells"]
                need(key not in cells, "Duplicate G cell")
                cells[key] = (int(amount), offset)
            offset += chunk.count(b"\n", index)


def _archive():
    m, = [v for v in load("config/worksheet.lock.json")["editions"] if v["year"] == 2024]
    records = {}
    with ZipFile(checked(m)) as z:
        with z.open("HOSP10_2024_rpt.csv") as f:
            for n, raw in enumerate(f, 1):
                fields = raw.decode("ascii").split(",")
                rid, ccn, status, begin, end = (fields[i] for i in (0, 2, 4, 5, 6))
                need(rid not in records, "Duplicate cost report")
                records[rid] = dict(report=rid, ccn=ccn, status=status, begin=begin, end=end,
                                    rpt_row=n, cells={})
        need(len(records) == m["rows"], "Incomplete report universe")
        _cells(z, records)
    return records


def _value(r, sheet, line, col):
    return r["cells"].get((sheet, line*100, col*100), (None, None))[0]


def national(records):
    # Both endpoints must actually be present. Other fund columns are distinct comparisons.
    pairs = []
    for r in records.values():
        g = _value(r, "G0", 52, 1)
        g1 = _value(r, "G1", 19, 2)
        if g is not None and g1 is not None:
            pairs.append((abs(g-g1), r["report"], r["ccn"]))
    big = sorted((p for p in pairs if p[0] >= 1_000_000), reverse=True)
    statuses = Counter(records[rid]["status"] for _,rid,_ in big)
    missing_opening = sum(_value(records[rid],"G1",1,2) is None for _,rid,_ in big)
    audited, = [records[rid] for _,rid,_ in big if records[rid]["status"]=="3"]
    example = {k:v for k,v in audited.items() if k!="cells"}
    example.update(balance=_value(audited,"G0",52,1), closing=_value(audited,"G1",19,2),
                   balance_row=audited["cells"][("G0",5200,100)][1],
                   closing_row=audited["cells"][("G1",1900,200)][1])
    return dict(total=len(records), comparable=len(pairs), missing=len(records)-len(pairs),
                exact=sum(d == 0 for d, _, _ in pairs), within_one=sum(d <= 1 for d, _, _ in pairs),
                million=len(big), providers=len({p[2] for p in big}),
                by_status=dict(sorted(statuses.items())), no_opening=missing_opening, audited=example,
                duluth_rank=next((n for n, p in enumerate(big, 1) if p[1]=="837284"), None))


def _report(r, member):
    # Use general fund only. Line 51 is total liabilities, not the closing balance.
    mapping = dict(assets=("G0",36,1), liabilities=("G0",51,1), balance=("G0",52,1),
                   funds=("G0",59,1), total=("G0",60,1), opening=("G1",1,2), income=("G1",2,2),
                   subtotal=("G1",3,2), additions=("G1",10,2), subtotal2=("G1",11,2),
                   deductions=("G1",18,2), closing=("G1",19,2), g3=("G3",29,1))
    a = {k:_value(r,*key) for k,key in mapping.items()}
    locators = {k:r["cells"][(s,l*100,c*100)][1] for k,(s,l,c) in mapping.items() if a[k] is not None}
    need((r["report"],r["rpt_row"],a["income"]) == (member["report"],member["rpt_row"],member["income"])
         and a["income"] == a["g3"] and a["assets"] == a["total"] == a["liabilities"] + a["funds"]
         and a["funds"] == a["balance"], "Separate G and G-3 amounts")
    # An absent opening amount contributes nothing to this reported rollup.
    # Do not infer that the hospital really began with no net assets.
    need((a["opening"] or 0) + a["income"] == a["subtotal"]
         and a["subtotal"] + (a["additions"] or 0) == a["subtotal2"]
         and a["subtotal2"] - (a["deductions"] or 0) == a["closing"], "G-1 arithmetic")
    for line, key in ((4, "additions"), (12, "deductions")):
        detail = sum(v for (s,l,c),(v,_) in r["cells"].items()
                     if s=="G1" and line*100 <= l < (line+6)*100 and c==100)
        need(detail == (a[key] or 0), "Unreconciled general fund changes")
    return dict(ccn=r["ccn"], report=r["report"], rpt_row=r["rpt_row"], status=r["status"],
                **a, gap=a["balance"]-a["closing"], locators=locators)


def verify():
    tax = _tax(_sources())
    system = assignment("ancillary-data.js")["system"]
    records = _archive()
    cohort = {r["ccn"]:r for r in system["members"]}
    reports = [_report(r,cohort[r["ccn"]]) for r in records.values() if r["ccn"] in cohort and
               r["begin"]=="07/01/2024" and r["end"]=="06/30/2025"]
    reports.sort(key=lambda r:r["ccn"])
    by_id = {r["ccn"]:r for r in reports}
    need(len(reports)==len(cohort)==len(by_id)==17 and set(by_id)==set(cohort)
         and sum(r["income"] for r in reports)==system["reported"]["income"]==-1748028948,
         "Same Aspirus roster")
    for ccn in MN:
        r = by_id[ccn]
        prior, = [v for v in records.values() if v["ccn"]==ccn and v["begin"]=="01/01/2024"
                  and v["end"]=="06/30/2024"]
        r.update(prior_report=prior["report"], prior_closing=_value(prior,"G1",19,2),
                 prior_balance=_value(prior,"G0",52,1))
        need(r["status"]=="1" and r["additions"] is None and r["deductions"] is None
             and _value(records[r["report"]],"G3",22,1) == -tax[ccn]["rent"], "Minnesota tie")
    d,l = [by_id[c] for c in MN]
    need(d["prior_balance"]==d["prior_closing"]==d["opening"]==202234327 and l["opening"] is None
         and d["gap"]==1750933620 and l["gap"]==85767547, "Minnesota balance changes")
    rest = sum(r["income"] for r in reports if r["ccn"] not in MN)
    tax_income = rest + sum(t["income"] for t in tax.values())
    duluth_tie_income = rest + d["balance"] - d["opening"] + l["income"]
    need(rest==system["omit_both"]["income"] and tax_income==49806390 and duluth_tie_income==2904672,
         "Alternative Aspirus calculations")
    return dict(reports=reports, national=national(records), tax=tax, tax_income=tax_income,
                duluth_tie_income=duluth_tie_income, amended=sum(by_id[c]["status"]=="5" for c in MN))
