"""Follow the exact NASHP rows with invalid patient revenue and numeric income."""
import argparse
from hashlib import sha256
import json
import re
from xml.etree import ElementTree as ET

import duckdb
from pypdf import PdfReader

from pipeline import hendrick
from pipeline.holy_family import normalized
from pipeline.investigations import ROOT, LOCK, PROJECTION, checked, digest, expect, load, need
from pipeline.portable import assignment
from pipeline.publication import records

CONFIG = "config/retained.lock.json"
OUTPUT = ROOT / "site/retained-data.js"


def cases(db, parent):
    artifact = f"data/publication/{parent['id']}/publication.parquet"
    need(digest(artifact) == parent["outputs"]["publication.parquet"]["sha256"]
         and digest(PROJECTION) == parent["projection"], "Changed parent materialization")
    db.read_parquet(str(ROOT / artifact)).create_view("pub")
    db.read_parquet(str(ROOT / PROJECTION)).create_view("cms")
    db.sql("""CREATE VIEW cohort AS SELECT * FROM pub
              WHERE revenue_marker='invalid' AND income IS NOT NULL""")
    rows = records(db, """SELECT p.sheet_row, p.ccn, p.report, p.file_year, p.rpt_row, p.state,
         p.period_start, p.period_end, p.fiscal_year, p.income, p.expenses, p.charges, p.cms_revenue,
         p.cms_income, p.cms_expenses, c.gross, c.allowances, c.other_income, c.other_expense, c.cells
         FROM cohort p LEFT JOIN cms c ON p.report=c.report AND c.ccn=p.ccn AND c.year=p.file_year
           AND p.period_start=c.begin AND p.period_end=c.end AND p.rpt_row=c.rpt_row
           AND p.cms_income=c.income AND p.cms_revenue=c.net AND p.charges=c.charges
         ORDER BY p.sheet_row""")
    before = db.sql("SELECT count(*),sum(income),sum(expenses),sum(charges) FROM cohort").fetchone()
    need(before == (len(rows), *(sum(r[k] for r in rows) for k in ("income","expenses","charges")))
         and len({r["sheet_row"] for r in rows}) == 16 and len({r["ccn"] for r in rows}) == 15,
         "Retained cohort grain or totals")
    for r in rows:
        need(r["cells"] and r["income"] - r["cms_income"] == r["cms_expenses"] - r["expenses"]
             == (-3663396 if r["ccn"] == "670321" else 0), "Link or version discrepancy")
        r["cells"] = json.loads(r["cells"])
        need(r["cms_revenue"] == r["gross"] - (r["allowances"] or 0)
             and r["cms_income"] == r["cms_revenue"] - r["cms_expenses"]
             + (r["other_income"] or 0) - (r["other_expense"] or 0), "G-3 reconciliation")
        for field in ("period_start", "period_end"):
            r[field] = str(r[field])
    return {r["sheet_row"]: r for r in rows}


def filing(path, ein, begin, end, count=None):
    root = ET.fromstring(path.read_bytes())
    for el in root.iter():
        el.tag = el.tag.split("}")[-1]
    head = root.find("ReturnHeader")
    need(head.findtext("Filer/EIN") == ein and
         (head.findtext("TaxPeriodBeginDt") or head.findtext("TaxPeriodBeginDate")) == begin and
         (head.findtext("TaxPeriodEndDt") or head.findtext("TaxPeriodEndDate")) == end, "Filer or dates")
    if count is not None:
        need(len(root.findall(".//HospitalFacilitiesGrp")) == count, "Schedule H scope")
    return root


def accounts(path, r, tx=True):
    root = filing(path, "750827446" if tx else "820896436", r["period_start"],
                  r["period_end"] if tx else "2019-06-30", 1)
    facility = " ".join(" ".join(root.find(".//HospitalFacilitiesGrp").itertext()).split())
    if tx:
        expect(facility, "HENDRICK MEDICAL CENTER 1900 PINE STREET ABILENE TX", "000500")
    else:
        expect(facility, "UPMC PINNACLE LANCASTER 250 COLLEGE AVE LANCASTER PA")
        expect(" ".join(root.itertext()), "CLOSED ON FEB. 28, 2019", "LANCASTER REGIONAL MEDICAL CENTER")
    desc = "NET PATIENT REVENUE" if tx else "PATIENT REVENUE, NET"
    line, = root.findall(f".//IRS990/*[Desc='{desc}']/TotalRevenueColumnAmt")
    income = int(root.findtext(".//CYRevenuesLessExpensesAmt"))
    need(income == int(root.findtext(".//CYTotalRevenueAmt")) - int(root.findtext(".//CYTotalExpensesAmt")),
         "Part I crossfoot")
    answer = dict(patient=int(line.text), income=income)
    if tx:
        d = root.find(".//IRS990ScheduleD")
        rev = int(d.findtext("TotalRevEtcAuditedFinclStmtAmt"))
        exp = int(d.findtext("TotExpnsEtcAuditedFinclStmtAmt"))
        answer.update(audited_revenue=rev, audited_expenses=exp, audited_difference=rev-exp)
    return answer


def wisconsin(db, paths, row):
    def entity(key, begin, end):
        t = filing(paths[key], "392014409", begin, end)
        e, = t.findall(".//IRS990ScheduleR/IdDisregardedEntitiesGrp[EIN='843381796']")
        expect(" ".join(e.itertext()), "FROEDTERT HEALTH NEIGHBORHOOD HOSPITAL")
        return int(e.findtext("TotalIncomeAmt"))
    income = entity("wi990", row["period_start"], row["period_end"])
    control = entity("wi990b", "2022-07-01", "2023-06-30")
    later = records(db, """SELECT report, net, other_income, income FROM cms WHERE ccn='520213'
                     AND begin >= '2022-07-01' AND "end" <= '2025-06-30' AND date_diff('year',begin,"end")=1
                     AND strftime(begin,'%m-%d')='07-01' AND strftime("end",'%m-%d')='06-30' ORDER BY begin""")
    need([r["report"] for r in later] == ["799625","837513","844597"]
         and control - later[0]["net"] - later[0]["other_income"] == -1, "Next-year control")
    out = row["cells"]["G2/01900/002"][0]
    need(out == row["cells"]["G2/02800/002"][0] == 575927100 and out % 10 == 0, "Outpatient entry")
    delta = out - out // 10
    net = row["cms_revenue"] - delta
    residual = income - net - row["other_income"]
    need(residual == 1169 and row["charges"] - (row["gross"] - delta) == 114894, "Charge / tax gaps")
    expect(normalized(paths["wiPayer"]), "Net patient revenue $538.1M $34.1M",
           "Operating margin 96.1% 18.3%", "Net income $517.2M $6.2M")
    profile = normalized(paths["yield520213"])
    expect(profile, "CMS Net patient revenue moved from $538.1M (FY2022) to $44.0M (FY2025)",
           "down 92% over 3 years", *(f'{2023+i} $' + format(r["net"], ",") for i,r in enumerate(later)))
    expect(normalized(paths["yield030138"]), "The most recent year fell 83.6%")
    expect(normalized(paths["yield520107"]), "The most recent year fell 96.5%")
    end = later[-1]["net"]
    return dict(outpatient=out, delta=delta, test=row["income"]-delta, patient=net,
                schedule_r=income, residual=residual, control=control, later=later,
                reported_pct=round(100*(end/row["cms_revenue"]-1),2), test_pct=round(100*(end/net-1),2))


def page_text(reader, n):
    return " ".join(reader.pages[n-1].extract_text().split())


def other_evidence(db, paths, rows):
    pa = PdfReader(paths["pa19"])
    expect(page_text(pa,17), "UPMC Pinnacle Lancaster 2, 5, 11 $57 $110 $117 $115 NA $77 $125")
    expect(page_text(pa,18), "UPMC Pinnacle Lancaster 2, 5, 11 -34.25% -34.75%")
    expect(page_text(pa,28), "FY19 data is less than 12 months", "specialty units")
    expect(normalized(paths["paProfile"]), "July 1, 2018 to February 28, 2019 (243 days)",
           "Net patient revenue $258.4M ▲ +135.3% from 2017", "Operating margin 71.0%")
    lancaster = rows[48149]
    prior, = db.sql("SELECT net FROM cms WHERE report='690231' AND ccn='390061'").fetchone()
    need(round(100*(lancaster["cms_revenue"]/prior-1), 1) == 135.3, "Prior revenue")
    lancaster["tax"] = accounts(paths["pa990"], lancaster, False)
    lancaster["charge_test"] = lancaster["income"] + lancaster["charges"] - lancaster["gross"]

    fl = page_text(PdfReader(paths["fl17"]), 11)
    expect(fl, "100181LARKIN COMMUNITY HOSPITAL Jan-17 Dec-17MIAMI-DADEInvestor-Owned "
           "200,981,810 184,447,115 385,428,925 322,192,074 63,236,851 36,326,550 99,563,401 "
           "20,746,965 20,164,988 24,075,818 32,425,661 97,413,432 2,149,969 359,100 154,505 "
           "204,595 2,354,564 0 0 0 0 2,354,564 2.36%")
    need(rows[11328]["allowances"] is None and 385428925 - 322192074 == 63236851
         and 63236851 + 36326550 - 97413432 + 204595 == 2354564, "Florida accounts")
    rows[11328]["florida"] = dict(gross=385428925, deductions=322192074, patient=63236851, income=2354564)

    # Falsification checks. A reporting boundary or an offset keeps these open.
    filing(paths["mn990"], "411404075", "2013-01-01", "2013-12-31", 2)
    filing(paths["co990"], "840405257", "2021-07-01", "2022-06-30", 9)
    mercy = filing(paths["mercy990"], "730579285", "2012-07-01", "2013-06-30")
    need(mercy.findtext(".//IRS990/*[Description='PATIENT SERVICE REVENUE NET']/TotalRevenueColumn") == "371926962"
         and mercy.findtext(".//TotalRevenueCurrentYear") == "391833931"
         and mercy.findtext(".//RevenuesLessExpensesCY") == "51824310", "Mercy classification")
    expect(page_text(PdfReader(paths["il23"]), 409), "CY 2023 Gateway Regional Medical Center",
           "24,471,836$", "52,619,471$")
    first, = db.sql("""SELECT net FROM cms WHERE report='810786' AND ccn='140125'
                      AND begin='2023-01-01' AND "end"='2023-02-28'""").fetchone()
    need(rows[16008]["period_start"] == "2023-03-01" and first == 14257554, "Split period")
    rows[16008]["first_period"] = first


def almanac(path, case, test):
    # Each financial page has one provider-period. Four pages continue a cost table.
    pages = PdfReader(path).pages
    rows, skipped = [], []
    for n, page in enumerate(pages, 1):
        raw = page.extract_text().strip()
        if re.match(r"19\s+Non Physician Anesthetists", raw):
            skipped.append(n)
            continue
        provider = raw.split()[0]
        block = re.search(r"Fixed Assets\s+((?:[\d,()-]+\s+){6})Other Assets", raw)
        match = re.search(r"\n([\d,]+)\s*\n17\s+Social", raw)
        need(block and match and re.fullmatch(r"\d{6}", provider), f"Almanac page {n}")
        revenue, expense, operating, other, costs, income = [
            int(x.replace(",", "").replace("(", "-").replace(")", "")) for x in block[1].split()]
        rows.append((provider, int(match[1].replace(",", "")), revenue, income, n))
    need(skipped == [94,103,156,166] and len(rows) == 251, "Continuation pages")
    peer = {}
    for ccn, rank, revenue, _, _ in rows:
        peer[ccn] = max(revenue, peer.get(ccn, 0))
    need(len(peer) == 250 and sum(c == "340091" for c,*_ in rows) == 2, "Provider grain")
    subject, = [r for r in rows if r[0] == case["ccn"]]
    need(subject[1:] == (74, case["cms_revenue"], case["income"], 74), "Holy Family profile")
    del peer[subject[0]]
    need(sum(v > subject[2] for v in peer.values()) == 73, "Revenue order")
    floor = min(peer.values())
    smallest = min(r[2] for r in rows if r[0] in peer)
    need(floor == 1171801658 and smallest == 433417252 and test < smallest, "Published peers")
    return dict(rank=subject[1], periods=len(rows), peers=len(peer), smallest=smallest, floor=floor)


def reuse(paths, r):
    key = "txyield" if r["ccn"] == "450229" else "yield" + r["ccn"]
    if key not in paths:
        return None
    path = paths[key]
    expect(normalized(path), "NASHP Hospital Cost Tool", "dataset released December 30, 2025")
    year = str(r["fiscal_year"])
    if r["ccn"] in ("670321", "140125"):
        year += f' ({r["period_start"]} to {r["period_end"]})'
    income = ("-" if r["income"] < 0 else "") + "$" + format(abs(r["income"]), ",")
    # Require the named columns, empty revenue, year and signed income within the same row.
    snippet = (f'<td data-label="Fiscal year">{year}</td><td data-label="Net patient revenue"></td>'
               f'<td data-label="Net income (loss)">{income}</td><td data-label="Net margin"></td>')
    need(path.read_text("utf8").count(snippet) == 1, "Directory row " + year)
    return key


def run(build=False):
    config = load(CONFIG)
    pub = assignment("publication-data.js")
    investigations = assignment("investigations-data.js")
    need((pub["id"], investigations["id"]) == (config["publication"], config["investigations"]),
         "Reassess parent editions")
    sources = config["editions"] + [m for m in load(LOCK)["editions"]
                if m["id"] in ("ha24","wha","all","comparison","efi")] + load("config/publication.lock.json")["editions"]
    sources = [dict(m, locator="Downloadable / R, S, U, X / 16 retained rows") if m["id"] == "all"
               else dict(m, locator="PDF p. 74 and all 251 financial profiles", page=74) if m["id"] == "ha24"
               else m for m in sources]
    paths = {m["id"]:checked(m) for m in sources}
    need(len(paths) == len(sources), "Source identity")
    with duckdb.connect(config={"threads":1}) as db:
        rows = cases(db, pub)
        for r in rows.values():
            r["reuse"] = reuse(paths,r)
        other_evidence(db, paths, rows)
        wi = wisconsin(db, paths, rows[62387])

    tx = [rows[n] for n in (54301,54302)]
    for r, state_net in zip(tx, hendrick.dsh(paths, tx), strict=True):
        r["state_net"] = state_net
        r["tax"] = accounts(paths["txirs"+str(r["fiscal_year"])[-2:]], r)
    for r, sensitivity in zip(tx, hendrick.reconcile(tx), strict=True):
        need(r["rpt_row"] == sensitivity["rpt_row"] and r["tax"]["income"] > 0
             and r["tax"]["audited_difference"] > 0, "Hendrick control")
        r["sensitivity"] = sensitivity

    az = pub["case"]
    need(rows[2384]["income"] == az["years"][0]["income"] and az["delta"] == 804839000, "Arizona")
    rows[2384].update(tax=az["years"][0]["tax"], test=rows[2384]["income"]-az["delta"])
    family = investigations["family"]
    need(family["original"]["income"] == rows[62105]["income"], "Holy Family")
    ranking = almanac(paths["ha24"], rows[62105], family["test"]["net"])
    bars = family["policy"]["bars"]
    after = bars[0]["total"] - rows[62105]["income"] + family["test"]["income"]
    need(len(bars) == 23 and after < bars[-1]["total"] < bars[0]["total"]
         and bars[0]["total"] - rows[62105]["income"] < bars[-1]["total"], "Wisconsin positions")
    ranking.update(before=bars[0]["total"], after=after, bars=len(bars), patient=family["test"]["net"],
                   income=family["test"]["income"], wha=family["wha"])

    # Evidence grades are reviewed judgments. Never upgrade a record just because a profile repeats it.
    supported = {2384,11328,48149,54301,54302,62105,62387}
    for n,r in rows.items():
        r["supported"] = n in supported
    counts = dict(periods=len(rows), providers=len({r["ccn"] for r in rows.values()}),
                  exact=sum(r["income"] == r["cms_income"] for r in rows.values()),
                  supported=len(supported), reused=sum(bool(r["reuse"]) for r in rows.values()),
                  both=sum(bool(rows[n]["reuse"]) for n in supported))
    need(counts["reused"] == 10 and counts["both"] == 5, "Review directory matches")
    files = {p:digest(p) for p in (CONFIG, LOCK, "config/publication.lock.json","config/worksheet.lock.json",
             "pipeline/retained.py","pipeline/hendrick.py","pipeline/holy_family.py",
             "site/investigations-data.js","site/publication-data.js")}
    data = dict(publication=pub["id"], investigations=investigations["id"], files=files,
                projection=pub["projection"], warehouse=pub["outputs"]["publication.parquet"]["sha256"],
                sources=sources, counts=counts, rows=list(rows.values()), ranking=ranking, wisconsin=wi)
    def encode():
        return json.dumps(data, separators=(",",":"), allow_nan=False).replace("<",r"\u003c").encode()
    data["id"] = sha256(encode()).hexdigest()[:16]
    blob = b"window.POA_RETAINED = " + encode() + b";\n"
    if build:
        OUTPUT.write_bytes(blob)
    need(OUTPUT.read_bytes() == blob, "Retained audit differs from selected edition")
    print(data["id"], counts, ranking, wi["test_pct"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--verify", action="store_true")
    run(parser.parse_args().build)
