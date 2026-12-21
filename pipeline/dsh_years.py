"""Follow three California reports across CMS DSH snapshots and replay FY 2025–27.

Use the latest allocation sheet in each locked workbook. The FY 2025 ZIP's
plain-text tables stop at the correction notice, before the IFC worksheet.
"""
from decimal import Decimal, localcontext
from io import BufferedReader, BytesIO
from itertools import islice
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pipeline.dsh_charge import allocation, rounded, s10
from pipeline.investigations import NS, checked, digest, expect, load, need
from pipeline.portable import assignment


CONFIG = "config/dsh-years.lock.json"
# Filing data snapshot from the UCC field description, separate from payment year.
SHEETS = {
    2023: ("CN FY 2023", "CN FY2023 Mergers", "March 2022"),
    2024: ("CN FY2024", "FR FY2024 Mergers", "March 2023"),
    2025: ("IFC FY2025", "Mergers", "April 2024"),
    2026: ("Data", "FR FY2026 Mergers", "March 2025"),
    2027: ("CN FY 2027", "CN FY2027 Mergers", "March 2026"),
}
POOLS = {2025: 5705743275, 2026: 7713127500, 2027: 7939472850}
PAIR = ("050324", "050775")
MILLS = "050007"


def _sheets(path, year):
    """Read literal or cached workbook values. Never evaluate formulas or follow links."""
    with ZipFile(path) as archive:
        name, = [n for n in archive.namelist() if n.endswith(".xlsx")]
        data = archive.read(name)
    with ZipFile(BytesIO(data)) as book:
        tabs = ET.fromstring(book.read("xl/workbook.xml"))
        links = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
        strings = ["".join(t.text or "" for t in s.iter(NS+"t"))
                   for s in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        for tab in ("File Layout", *SHEETS[year][:2]):
            sheet, = [s for s in tabs.iter(NS+"sheet") if s.get("name") == tab]
            rel = sheet.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            key, = [s.get("Target") for s in links if s.get("Id") == rel]
            need(key in {f"worksheets/sheet{i}.xml" for i in range(1, 7)}, "DSH workbook relationship")
            rows = {}
            with book.open("xl/"+key) as stream:
                for _, row in ET.iterparse(stream):
                    if row.tag != NS+"row":
                        continue
                    n = int(row.get("r"))
                    need(n not in rows, "Duplicate DSH row")
                    rows[n] = {}
                    for cell in row.iter(NS+"c"):
                        col = cell.get("r").rstrip("0123456789")
                        value = cell.findtext(NS+"v")
                        if value is None:
                            continue
                        need(col not in rows[n], "Duplicate DSH cell")
                        rows[n][col] = strings[int(value)] if cell.get("t") == "s" else value
                    row.clear()
            yield rows


def _table(path, year):
    layout, rows, mergers = _sheets(path, year)
    labels = {r.get("A"):r.get("B","") for r in layout.values()}
    base = 2019 if year < 2025 else 2021
    expect(labels[f"{base} UCC"], SHEETS[year][2], "Worksheet S-10")
    expect(labels["Estimated Per Claim Amount"], "cost report settlement", "per discharge basis")
    need(rows[2]["A"] == "Medicare CCN" and rows[2]["B"] == f"Projected to Receive DSH in FY {year}",
         "DSH column labels")
    if year >= 2025:
        need([rows[2][k] for k in "FHJLMO"] ==
             [f"{fy} UCC (Annualized)" for fy in range(year-6,year-3)] +
             ["Factor 3","Total Uncompensated Care Payment","Estimated Per Claim Amount"], "DSH fields")
        need(not any(set(PAIR).intersection(r.values()) for r in mergers.values()), "New merger")
    table = {}
    for n,r in rows.items():
        if n < 4:
            continue
        if not r.get("B"):
            need(r in ({},{"A":"0"}), "Nonempty DSH row without eligibility")
            continue
        ccn = r["A"]
        need(len(ccn) == 6 and ccn not in table and r["B"] in ("YES","NO","SCH"), "DSH identity")
        table[ccn] = dict(r, row=n)
    return labels, table, mergers


def _mills(parent):
    """Extract the 2019 charge and S-10 rows using one-based NMRC file positions."""
    report, = [r for r in parent["summary"]["examples"] if r["report"] == "832075"]
    hit, = report["digits"]
    need(report["ccn"] == MILLS and (report["begin"],report["end"]) == ("2019-01-01","2019-12-31")
         and hit["line"] == 7200 and hit["side"] == "ip", "Mills case")
    entry, = [r for r in load("config/worksheet.lock.json")["editions"] if r["year"] == 2019]
    cells = {}
    with ZipFile(checked(entry)) as archive:
        name, = [n for n in archive.namelist() if n.lower().endswith("_nmrc.csv")]
        with BufferedReader(archive.open(name),buffer_size=1024*1024) as stream:
            first = hit["nmrc"]
            for pos,raw in enumerate(islice(stream,first-1,16641379),first):
                rid,sheet,line,col,value = raw.strip().decode("ascii").split(",")
                need(rid == report["report"], "Mills report boundary")
                if sheet == "C000001" and (line,col) in (("07200","00600"),("20000","00800"),
                                                         ("20200","00300"),("20200","00800")):
                    key = "C0/"+line+"/"+col[:3]
                elif sheet == "S100000":
                    key = "S10/"+line+"/"+col[:3]
                else:
                    continue
                need(key not in cells, "Duplicate Mills cell")
                cells[key] = [value if key == "S10/00100/001" else int(value),pos]
    charges = report["charges"]
    need(cells["C0/07200/006"] == [hit["amount"],first] and
         cells["C0/20000/008"][0] == charges == cells["C0/20200/008"][0] and
         hit["amount"] - hit["replacement"] == hit["delta"], "Mills charges")
    filed, gross, digit = [s10(cells,a) for a in (charges,report["gross"],charges-hit["delta"])]
    need(Decimal(filed["ccr"]) == Decimal(cells["S10/00100/001"][0]) and
         filed["charity"] == cells["S10/02300/003"][0] and filed["bad_debt"] == cells["S10/02900/001"][0]
         and filed["ucc"] == cells["S10/03000/001"][0] == 7700647 and
         digit["ucc"] == gross["ucc"] == 9309375, "Mills S-10 reconciliation")
    return dict(ccn=MILLS,report=report["report"],filed=filed,gross=gross,digit=digit,cells=cells,editions=[])


def _merger(year, table, mergers, mills):
    """Keep the acquired provider's partial year unchanged in every comparison."""
    component, acquired, combined, column, begin, end = {
        2023: ("M","S","U","H","J","K"),
        2024: ("Q","X","AC","H","L","M"),
        2025: ("P","U","AB","F","J","K"),
    }[year]
    n, = [n for n,r in mergers.items() if r.get("A") == MILLS]
    r = mergers[n]
    header = mergers[6]
    need(n == 8 and r["B"] == "050754" and r[begin] == "43466" and r[end] == "43830"
         and r["C"] == "43678" and header[component] == "2019 UCC (Annualized)" and
         header[acquired] == "2019 UCC (Adjusted)" and header[combined] == "2019 UCC", "Merger scope")
    own, partial, total = (int(r[k]) for k in (component,acquired,combined))
    need(own+partial == total == int(table[MILLS][column]) and partial == 17251 and
         (own == mills["filed"]["ucc"]) == (year == 2025), "Merger to allocation")
    return dict(year=year,edition=SHEETS[year][0],sheet=SHEETS[year][1],row=n,table_row=table[MILLS]["row"],
                own=own,acquired=r["B"],partial=partial,total=total,match=own==mills["filed"]["ucc"])


def _weights(years, pool):
    """Reuse the FY 2025 weighting formula, then apply the payment year's fixed pool."""
    weights, _, summary = allocation(years)
    cents = {c:rounded(w*pool*100) for c,w in weights.items()}
    summary.update(rounded_cents=sum(cents.values()), residual_cents=sum(cents.values())-pool*100)
    return weights, cents, summary


def _replay(year, labels, table, changes):
    pool = POOLS[year]
    recipients = {c:r for c,r in table.items() if r["B"] == "YES"}
    need(all((c in recipients) == (r["M"] != "N/A") for c,r in table.items()), "Projected recipients")
    # Normalize Excel serializations of decimal amounts to their reported cents.
    years = {c:[Decimal(r.get(k,"0")).quantize(Decimal(".01")) for k in "FHJ"] for c,r in recipients.items()}
    weights, cents, original = _weights(years,pool)
    expect(labels["Factor 3"], *(f"${rounded(Decimal(x)):,}" for x in original["denominators"]))
    for c,r in recipients.items():
        if r["L"] == "N/A":
            need(r["E"] == "YES" and not any(years[c]) and cents[c] == 0, "Missing Factor 3")
        else:
            need(rounded(weights[c]*10**9) == rounded(Decimal(r["L"])*10**9), "Factor 3 "+c)
        need(cents[c] == rounded(Decimal(r["M"])*100), "Payment "+c)
    tested = {c:v[:] for c,v in years.items()}
    for c,(fy,old,new) in changes.items():
        idx = fy-(year-6)
        need(0 <= idx < 3 and int(recipients[c]["GIK"[idx]]) == 365 and years[c][idx] == old
             and recipients[c]["N"] == "N/A", "Cost-year linkage")
        tested[c][idx] = Decimal(new)
    _, joint, alternate = _weights(tested,pool)
    delta = {c:joint[c]-cents[c] for c in cents}
    others = [d for c,d in delta.items() if c not in changes]
    effect = sum(delta[c] for c in changes)
    need(effect+sum(others) == alternate["residual_cents"]-original["residual_cents"], "Pool imbalance")
    records = []
    for c,(fy,old,new) in changes.items():
        r = recipients[c]
        history = [int(r[k]) for k in ("PQ" if year==2025 else "PQR")]
        count = int(r["R" if year==2025 else "S"])
        claim = rounded(Decimal(cents[c])/count)
        need(count == rounded(Decimal(sum(history))/len(history)) and claim == rounded(Decimal(r["O"])*100),
             "Discharge average or per-claim amount")
        records.append(dict(ccn=c,row=r["row"],cost_year=fy,ucc=old,joint_ucc=new,years=[int(x) for x in years[c]],
                            published_cents=cents[c],joint_cents=joint[c],delta_cents=delta[c],claims=count,
                            claim_cents=claim,joint_claim_cents=rounded(Decimal(joint[c])/count)))
    return dict(year=year,edition=SHEETS[year][0],snapshot=SHEETS[year][2],source=f"dsh{year%100}",
                rows=len(table),recipients=len(recipients),pool=pool,records=records,delta_cents=effect,
                others_cents=sum(others),lower=sum(d<0 for d in others),higher=sum(d>0 for d in others),
                same=others.count(0),published=original,joint=alternate)


def verify():
    config = load(CONFIG)
    parent = assignment("ancillary-data.js")
    need(parent["id"] == config["ancillary"] and digest("site/ancillary-data.js") == config["ancillary_sha256"]
         and parent["payment"]["pool"] == POOLS[2025], "Ancillary edition")
    paths = {e["id"]:checked(e) for e in config["editions"]}
    paths["dsh25"], = [checked(e) for e in parent["sources"] if e["id"] == "dsh25"]
    rule = " ".join(paths["dshPools27"].read_text("utf8").split())
    expect(rule, "hospitals for FY 2027, which is $7,939,472,850",
           "for uncompensated care was $7,713,127,500", "3 standard deviations above the national geometric mean",
           "if the amended report and/or reopened report is not available for the March HCRIS extract")
    changes = {}
    for r in parent["payment"]["records"]:
        need(r["digit"]["ucc"] == r["gross"]["ucc"] and r["filed"]["ucc"] == r["cells"]["S10/03000/001"][0],
             "Paired S-10 sensitivity")
        changes[r["ccn"]] = (2021,r["filed"]["ucc"],r["digit"]["ucc"])
    need(tuple(changes) == PAIR, "Paired facility identity")
    with localcontext() as context:
        context.prec = 36
        mills = _mills(parent)
        years = []
        for year in SHEETS:
            labels,table,mergers = _table(paths[f"dsh{year%100}"],year)
            if year <= 2025:
                mills["editions"].append(_merger(year,table,mergers,mills))
            if year < 2025:
                continue
            annual = _replay(year,labels,table,changes)
            if year == 2025:
                merged = mills["editions"][-1]
                new = mills["digit"]["ucc"]+merged["partial"]
                all_three = _replay(year,labels,table,changes | {MILLS:(2019,merged["total"],new)})
            if year == 2027:
                annual["ny"] = [dict(ccn=c,row=table[c]["row"],eligible=table[c]["B"]=="YES",ucc=int(table[c]["J"]))
                                for c in ("330182","330286")]
            years.append(annual)
    total = sum(r["delta_cents"] for r in years)
    combined = total-years[0]["delta_cents"]+all_three["delta_cents"]
    need(total == 28502995 and combined == 37274103, "Annual replay drift")
    return dict(years=years,recipients=sum(r["recipients"] for r in years),delta_cents=total,
                all_three=all_three,combined_cents=combined,mills=mills)
