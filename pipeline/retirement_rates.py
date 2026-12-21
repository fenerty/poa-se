"""Conditional FY27 Connecticut standard operating amounts at fixed FY25 volume.

Read the *corrected* CMS workbook, including area rates before the floor.
Keep the national wage, budget-neutrality factors, assignments and case mix
fixed. The scenarios change one input in the revised Dempsey calculation.
No claim re-pricing, HSP election, add-ons, offsets or payment-error inference.
"""
import csv
from collections import Counter
from decimal import Decimal as D
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import duckdb

from pipeline import dempsey
from pipeline.investigations import NS, checked, expect, load, need
from pipeline.wage_inputs import ipsf27
from pipeline.wage import cents, impact, index, table


def _tables(path):
    with ZipFile(path) as z:
        member, = [n for n in z.namelist() if n.endswith(".xlsx")]
        blob = z.read(member)
    with ZipFile(BytesIO(blob)) as book:
        strings = ["".join(t.text or "" for t in item.iter(NS+"t"))
                   for item in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        tabs = ET.fromstring(book.read("xl/workbook.xml"))
        links = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))

        def rows(number):
            tab, = [t for t in tabs.iter(NS+"sheet") if t.get("name") == f"Table {number} CN"]
            rel = tab.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            target, = [s.get("Target") for s in links if s.get("Id") == rel]
            data = {}
            for row in ET.fromstring(book.read("xl/"+target)).iter(NS+"row"):
                r = {}
                for cell in row.iter(NS+"c"):
                    v = cell.findtext(NS+"v")
                    if v is not None:
                        r[cell.get("r").rstrip("0123456789")] = strings[int(v)] if cell.get("t") == "s" else v
                data[int(row.get("r"))] = r
            return data

        two, three = rows(2), rows(3)
    expect(two[3219]["A"], "cannot receive the out-migration adjustment")
    expect(two[3220]["A"], "5 percent cap")
    expect(two[3221]["A"], "paid the reclassified wage index")
    expect(three[2]["O"], "Pre-Rural Floor")
    expect(three[2]["S"], "Reclassified Wage Index Pre-Frontier")
    providers = {r["A"]: (i, r) for i, r in two.items() if r.get("A", "").startswith("07")}
    areas = {r["A"]: (i, r) for i, r in three.items() if r.get("D") == "07"}
    need(len(providers) == sum(r.get("A", "").startswith("07") for r in two.values()) == 29
         and len(areas) == sum(r.get("D") == "07" for r in three.values()) == 8, "CT workbook keys")
    return providers, areas


def _rates(paths):
    with ZipFile(paths["pay27"]) as z:
        data = table(z, "CN Tables 1A - 1E.txt")
    expect(data[1][0], "TABLE 1A.", "66.0 PERCENT LABOR", "GREATER THAN 1")
    expect(data[2][0], "Submitted Quality Data", "Meaningful EHR User")
    labor, nonlabor = (D(s.strip().replace("$", "").replace(",", "")) for s in data[4][:2])
    need((labor, nonlabor) == (D("4519.68"), D("2328.32")), "High-index federal operating rate")
    with ZipFile(paths["i27"]) as z:
        descriptions = table(z, "Variable Descriptions.txt")
    expect(descriptions[1][0], "MARCH 2026 UPDATE OF FY 2025 MEDPAR")
    for i, key in ((76, "CASETA44"), (78, "TACMIV44")):
        need(descriptions[i][0] == key, "Impact definition")
        expect(descriptions[i][1], "Grouper V44", "FY 2027 Post-Acute Transfer Policy")
    # Read CSV resources only. No downloaded code runs.
    with ZipFile(paths["java"]) as outer:
        with ZipFile(BytesIO(outer.read("ipps-pricer-application-2.14.1-sources.zip"))) as z:
            rows = csv.DictReader(StringIO(z.read("cbsa-wage-index-2027.csv").decode("cp1252")))
            rates = {r["cbsa"]: (i, r) for i, r in enumerate(rows, 2) if r["effectiveDate"] == "20261001"}
    return labor, rates


def _psf(path):
    with TemporaryDirectory() as tmp, duckdb.connect() as db:
        f = Path(tmp)/"psf.parquet"
        f.write_bytes(ipsf27(path))
        db.read_parquet(str(f)).create_view("psf")
        rows = db.sql("""
            SELECT providerCcn, CAST(effectiveDate AS VARCHAR), CAST(terminationDate AS VARCHAR),
                   cbsaActualGeographicLocation, cbsaWageIndexLocation, cbsaStandardizedAmountLocation,
                   specialPaymentIndicator, specialWageIndex, supplementalWageIndex,
                   supplementalWageIndexIndicator
              FROM psf WHERE providerCcn LIKE '07%' AND effectiveDate <= '2026-10-01'
           QUALIFY rank() OVER (PARTITION BY providerCcn ORDER BY effectiveDate DESC) = 1
        """).fetchall()
    need(len(rows) == len(set(r[0] for r in rows)), "Ambiguous PSF row")
    return {c: values for c, *values in rows}


def _cohort(paths, published):
    providers, areas = _tables(paths["t27"])
    labor, rates = _rates(paths)
    profiles = _psf(paths["ipsf27"])
    volumes = {c: r for c, r in impact(paths, 2027, True).items() if c.startswith("07")}
    # Never add full-provider volume a second time for a separately listed campus.
    campuses = {c for c in providers if not c.isdigit()}
    need(campuses == {"07B010", "07B022"} and set(providers)-campuses == set(volumes) | {"070012"}
         and len(volumes) == 26 and profiles["070012"][1] == "2025-10-01", "CT volume exclusions")
    for c in campuses:
        need(providers[c][1]["M"] == providers[c.replace("B", "0")][1]["M"], "Different campus rate")
    need(index(rates["07"][1]["geographicWageIndex"]) == index(areas["07"][1]["G"]) == published,
         "Rural floor in Pricer and Table 3")

    def route(area, reclass):
        # The rural geographic rate itself varies with the scenario, never
        # impose its published 1.2980 as a second, fixed minimum.
        if area == "07":
            return 0
        _, r = areas[area]
        _, p = rates[area]
        value = index(r["S" if reclass else "O"])
        need(index(r["I" if reclass else "G"]) == published and value < published
             and index(p["reclassifiedWageIndex" if reclass else "geographicWageIndex"]) == value,
             "Reconcile pre-floor rate in Pricer and Table 3")
        return value

    records = []
    for c, (n, v) in sorted(volumes.items()):
        row, t = providers[c]
        prior = index(t["C"])
        cap = index(D(prior)/10000 * D(".95"))
        need(prior == 12890 and cap == 12246 and not t["G"] and
             index(t["E"]) == index(t["F"]) == index(v[11]) == published, "CT protected wage")
        # Table 2 notes 5–7. All CT out-migration entries are reclassified.
        need(not t["Q"] or (t["O"] and t["P"]), "Review out-migration eligibility")
        area = t["M"] or t["L"]
        effective, term, geo, wage, standard, special, override, previous, flag = profiles[c]
        need(effective == "2026-10-01" and not term and not override and flag == "1"
             and index(str(previous)) == prior and special in ("Y", "D", None), "CT FY27 profile")
        # PSF as of October 1 is a separate routing sensitivity. See Pricer
        # SelectCbsaLocation and UpdateCbsaReference (dual selects geographic).
        alternate = wage if special in ("Y", "D") else standard or geo
        need(v[0] == c and D(v[42]) > 0 and D(v[44]) > 0, "Missing volume")
        records.append(dict(ccn=c, name=v[1], table_row=row, area=area, area_row=areas[area][0],
                            pricer_row=rates[area][0], pre_floor=route(area, bool(t["M"])),
                            psf_area=alternate, psf_pre_floor=route(alternate, special == "Y"),
                            prior=prior, cap=cap, impact_row=n, cases=v[42], case_mix=v[44],
                            hospital_specific=bool(v[35]), hsp_rate=v[35]))
    need([r["ccn"] for r in records if r["hospital_specific"]] == ["070003", "070004", "070021"],
         "HSP entries including zero")
    need([r["ccn"] for r in records if r["area"] != r["psf_area"]] == ["070005", "070021"],
         "Review Table 2 and October PSF routing")
    need(sum(D(r["cases"])*D(r["case_mix"]) for r in records) ==
         sum(D(v[42])*D(v[44]) for _, v in volumes.values()) == D("132346.981872"), "CT weighted cases")
    return records, labor


def exposure(records, labor, source, published, price, decrease):
    """For a verified high-index cohort, compare fixed-volume standard amounts in cents."""
    floor = index(price["floor"])
    need(10000 < floor < published, "Both scenarios require Table 1A")
    rows = []
    for r in records:
        before = max(floor, r["cap"], r["pre_floor"])
        alternate = max(floor, r["cap"], r["psf_pre_floor"])
        need(max(before, alternate) <= published, "Review local index")
        amount = D(r["cases"])*D(r["case_mix"])*labor*(published-before)/10000
        rows.append(dict(r, before=before, after=published, psf_before=alternate, effect=cents(amount)))

    def total(group, key="before"):
        amount = sum(D(r["cases"])*D(r["case_mix"])*labor*
                     (published-(r[key] if key else floor))/10000 for r in group)
        return dict(count=len(group), cents=cents(amount))

    peers = [r for r in rows if r["ccn"] != source]
    counts = Counter(r["before"] for r in rows)
    return dict(price=price, decrease=decrease, floor=floor, published=published, labor_cents=cents(labor),
                outcomes=[dict(index=i, count=k) for i, k in sorted(counts.items())],
                all=total(rows), peers=total(peers), no_hsp=total([r for r in rows if not r["hospital_specific"]]),
                peers_no_hsp=total([r for r in peers if not r["hospital_specific"]]),
                unprotected=total(rows, None), psf=total(rows, "psf_before"), records=rows)


def verify(case, singles, threshold=8_468_518):
    ids = {"pre27", "ctjan", "p27", "ctapr", "w27", "i27", "pay27", "t27", "java", "ipsf27"}
    paths = {s["id"]: checked(s) for name in ("wage", "connecticut", "payments")
             for s in load(f"config/{name}.lock.json")["editions"] if s["id"] in ids}
    need(set(paths) == ids, "CT rate sources")
    history, _, v, _, _ = dempsey._read(paths)
    benefits = history[-1]["benefits"]
    current = dempsey._price(v, benefits, case["factors"])
    published = index(current["floor"])
    ct, = [s for s in singles if s["code"] == "07"]
    # Rival CT variants include Dempsey. Reducing its wages cannot lift either above 1.0626.
    need(case["revised"] == current and published == 12980 and ct["ccn"] == dempsey.CCN
         and [index(str(q["floor"])) for q in ct["variants"]] == [10626, published, 10626],
         "Check FY27 CT winner")
    records, labor = _cohort(paths, published)

    def simulate(decrease):
        price = dempsey._price(v, benefits-decrease, case["factors"])
        need(index(price["floor"]) > 10626, "Recompute competing variants")
        return exposure(records, labor, dempsey.CCN, published, price, decrease)

    full = simulate(benefits-history[0]["benefits"])
    need(full["price"] == case["scenario"] and full["all"]["cents"] == 3548733336,
         "Full preliminary benefit substitution")
    # Separate stress test. This assumes IV.4 alone falls by the amount above
    # both adjacent years combined, with no change to other lines or exclusions.
    need(case["reports"][-1]["cells"]["IVWG4"][0] - case["next_year"]["cells"]["IVWG4"][0]
         - 29_794_225 == threshold, "CT adjacent-year pension threshold")
    narrow = simulate(threshold)
    need(narrow["floor"] == 12702 and narrow["all"]["cents"] == 1621057804, "CT threshold scenario")
    return dict(full, threshold=narrow, excluded=[dict(ccn="070012", termination="2025-10-01",
                                                      reason="no_impact")], campuses=["07B010", "07B022"])
