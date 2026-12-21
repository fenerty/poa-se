"""Reconcile Hendrick's ancillary charges with the two filed income statements."""
from io import BufferedReader
from itertools import islice
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pipeline.investigations import NS, checked, load, need


# HCRIS file year, report, first ALPHA label row, last line in the tested block.
# These are case-specific hypotheses, selected after reviewing the reports.
CASES = ((2017, "765141", 2918348, 52), (2018, "763441", 2690452, 51))
LABELS = ("OPERATING ROOM", "RECOVERY ROOM", "DELIVERY ROOM & LABOR ROOM")
SIDES = ("inpatient", "outpatient", "total")


def _lines(archive, kind, start, stop):
    member, = [n for n in archive.namelist() if n.lower().endswith("_"+kind+".csv")]
    with BufferedReader(archive.open(member), buffer_size=1024*1024) as stream:
        yield from enumerate(islice(stream, start-1, stop), start)


def _read(archive, row, first_label):
    year, rid = row["file_year"], row["report"]
    prefix = (rid+",").encode()
    (rpt_row, record), = [(i,b.decode("ascii").split(","))
                          for i,b in _lines(archive, "rpt", 1, None) if b.startswith(prefix)]
    need(record[2] == row["ccn"] and record[5:7] == [f"09/01/{year}", f"08/31/{year+1}"],
         "Hendrick provider or fiscal period changed")
    labels = {}
    for i,b in _lines(archive, "alpha", first_label, first_label+2):
        line = 50+i-first_label
        name = LABELS[line-50]
        need(b.strip().decode("ascii") == f"{rid},A000000,{line:03}00,00000,{line:03}00{name}",
             "Hendrick cost center changed")
        labels[f"{line:03}00"] = [name, i]
    need(len(labels) == 3, "Hendrick missing ALPHA labels")

    # The pinned line 18 locator brackets C part I through G-3. Exclude C variants.
    anchor = row["cells"]["G2/01800/003"][1]
    cells = {}
    for i,b in _lines(archive, "nmrc", anchor-4000, anchor+100):
        if not b.startswith(prefix):
            continue
        _,sheet,line,col,amount = b.strip().decode("ascii").split(",")
        if not ((sheet == "C000001" and col in ("00600","00700","00800") and line <= "20000")
                or (sheet == "G200000" and "01700" <= line <= "02800")
                or (sheet == "G300000" and line in ("00100","00200","00300","00400",
                                                     "00500","02500","02900"))):
            continue
        key = f"{sheet[:2]}/{line}/{col[:3]}"
        need(key not in cells, "Duplicate Hendrick cell "+key)
        cells[key] = [int(amount),i]
        if key in row["cells"]:
            need(cells[key] == row["cells"][key], "Hendrick projection changed "+key)
    need("G2/01800/003" in cells, "Hendrick ancillary subtotal absent")
    return rpt_row, labels, cells


def _check(row, rpt_row, labels, cells, last):
    # For each side, sum only reported dollars. Never add a subtotal to its parts.
    def column(sheet, number):
        return {k[3:8]:v[0] for k,v in cells.items()
                if k.startswith(sheet+"/") and k.endswith(f"/{number:03}")}

    data = {}
    for offset,side in enumerate(SIDES):
        c, g = column("C0", 6+offset), column("G2", 1+offset)
        charges, gross = c.pop("20000"), g.pop("02800")
        need(charges == sum(c.values()) and gross == sum(g.values()),
             "Hendrick charge subtotals changed "+side)
        ancillary = {k:v for k,v in c.items() if "05000" <= k < "09000"}
        need(len(ancillary) == 24, "Hendrick ancillary detail changed")
        delta = sum(ancillary[f"{line:03}00"] for line in range(50,last+1))
        gap = sum(ancillary.values())-g["01800"]
        data[side] = dict(charges=sum(ancillary.values()), revenue=g["01800"], gap=gap,
                          delta=delta, residual=gap-delta)
    for field,amount in data["total"].items():
        need(amount == data["inpatient"][field]+data["outpatient"][field],
             "Hendrick inpatient/outpatient split "+field)
    residuals = tuple(data[side]["residual"] for side in SIDES)
    need(residuals == ((0,0,0) if last == 52 else (-58274959,58274960,1)),
         "Reassess Hendrick ancillary hypothesis")

    gross = row["gross"]
    need(cells["C0/20000/008"][0] == row["charges"] and
         cells["G2/02800/003"][0] == cells["G3/00100/001"][0] == gross,
         "Hendrick charges or gross changed")
    allowance, net, expense, service, other, income = (
        cells[f"G3/{line:03}00/001"][0] for line in (2,3,4,5,25,29))
    need(gross-allowance == net and net-expense == service and
         service+other == income == row["income"], "Hendrick income statement changed")
    delta = data["total"]["delta"]
    gap = row["charges"]-gross
    test = gross+delta-allowance-expense+other
    need(test == income+delta and income < 0 < test and gap-delta == (0 if last == 52 else 6593163),
         "Reassess Hendrick income sensitivity")
    return dict(report=row["report"], rpt_row=rpt_row, labels=labels, last_line=last,
                delta=delta, test=test, gap=gap, remaining=gap-delta, test_net=net+delta,
                ancillary=data, cells=cells)


def reconcile(rows):
    """Read the two HCRIS archives and test a fixed-allowance scenario, in FY-end order."""
    need([(r["ccn"],r["file_year"],r["report"]) for r in rows] ==
         [("450229",year,rid) for year,rid,_,_ in CASES], "Expected both Hendrick reports in order")
    editions = load("config/worksheet.lock.json")["editions"]
    results = []
    for row,(year,_,first_label,last) in zip(rows, CASES, strict=True):
        meta, = [m for m in editions if m["year"] == year]
        with ZipFile(checked(meta)) as archive:
            results.append(_check(row, *_read(archive, row, first_label), last))
    return results


def _state_table(archive, sheet, strings, columns):
    """Read only literal fields from the specified Texas workbook tab."""
    book = ET.fromstring(archive.read("xl/workbook.xml"))
    tabs = [s for s in book.iter(NS+"sheet") if s.get("name") == sheet]
    need(len(tabs) == 1, "Expected one Texas tab "+sheet)
    rel = tabs[0].get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
    links = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    member, = [link.get("Target") for link in links if link.get("Id") == rel]
    need(member in ("worksheets/sheet6.xml", "worksheets/sheet11.xml"), "Unexpected Texas tab")
    rows = {}
    for cell in ET.fromstring(archive.read("xl/"+member)).iter(NS+"c"):
        address = cell.get("r")
        col = address.rstrip("0123456789")
        raw = cell.findtext(NS+"v")
        if col not in columns or not raw:
            continue
        i = int(address[len(col):])
        kind = cell.get("t", "n")
        values = rows.setdefault(i, {})
        need(kind in ("s","n") and cell.find(NS+"f") is None and col not in values,
             "Expected a single Texas literal "+address)
        value = strings[int(raw)] if kind == "s" else raw
        values[col] = " ".join(value.split())
    return rows


def dsh(paths, tx):
    """Texas annual report labels corroborate scale. They do not specify exact fiscal dates."""
    need([(r["ccn"],r["file_year"],r["report"]) for r in tx] ==
         [("450229",year,rid) for year,rid,_,_ in CASES], "Texas cross-check provider or year")
    result = []
    name = "Hendrick Medical Center"
    for row,number,index in zip(tx, (98,96), (102,97), strict=True):
        year = str(row["file_year"]+1)
        tab = "NP"+year[-2:]+"-"
        # Both public downloads contain OOXML, including the file with an .xls suffix.
        with ZipFile(paths["tx"+year[-2:]]) as archive:
            strings = ["".join(t.text or "" for t in si.iter(NS+"t"))
                       for si in ET.fromstring(archive.read("xl/sharedStrings.xml"))]
            table = _state_table(archive, tab+"DSH (I2)", strings, {"A","B","C","D","N"})
            roster = _state_table(archive, tab+"REQUIRED", strings, {"A","B","C","D"})
        need(table[1]["A"].endswith(year) and table[3]["A"].startswith("Table 4.") and
             table[6] == dict(A="Hospital",B="City",C="County",D="Lic'd Beds",N="Net Patient Revenue")
             and roster[3]["A"].endswith(year) and
             roster[5] == dict(A="FID",B="FACILITY",C="CITY",D="COUNTY"), "Texas table headers")
        # Exclude the distinct ContinueCARE facility whose name also contains Hendrick.
        need([i for i,v in table.items() if v.get("A") == name] == [number] and
             [i for i,v in roster.items() if v.get("B") == name or v.get("A") == "4410020"] == [index]
             and roster[index] == dict(A="4410020",B=name,C="Abilene",D="TAYLOR")
             and [table[number][k] for k in ("B","C","D")] == ["Abilene","Taylor","540"],
             "Texas hospital identity")
        result.append(int(table[number]["N"]))
    need(result == [377661754,435389493], "Recheck Hendrick state revenue")
    return result
