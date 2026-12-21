"""Resolve the two unpaired FY2027 wage rows without relaxing a reporting-period join."""
import csv
import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from io import BytesIO, StringIO
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline import ownership, wage_floor, wage_inputs
from pipeline.investigations import checked, expect, load, need


INPUTS = {"wage": ("pre27", "p27", "w27"), "connecticut": ("ctjan", "ctapr", "ctearly", "form", "rule"),
          "ownership": ("ownership",), "payments": ("ipsf27",), "worksheet": ("hcris-2022", "hcris-2023"),
          "dsh-years": ("dshPools27",), "qies": ("qies",)}
FILES = ["pipeline/provider_wage.py", "pipeline/wage_floor.py", "pipeline/wage_inputs.py",
         "pipeline/ownership.py", "pipeline/investigations.py", *(f"config/{k}.lock.json" for k in INPUTS)]
STAGES = (("pre27", "Preliminary", ""), ("ctjan", "January", ""),
          ("p27", "Proposed", "Text Files.zip"), ("ctapr", "April", ""),
          ("w27", "Final", "Final Rule Wage Index PUFs.zip"),
          ("w27", "Correction", "Correction Notice Wage Index PUFs.zip"))
CCNS = ("050757", "390081")


def sources():
    result = []
    for group, ids in INPUTS.items():
        entries = load(f"config/{group}.lock.json")["editions"]
        for key in ids:
            item, = [r for r in entries if r["id"] == key]
            entry = dict(item)
            entry.setdefault("title", entry.get("name", f"CMS cost reports FY{entry.get('year')}"))
            entry.setdefault("publisher", "CMS")
            entry["locator"] = {
                "ownership": "Hospital change of ownership, record 47",
                "ipsf27": wage_inputs.IPSF_MEMBER + " · providerCcn, effectiveDate, terminationDate",
                "form": "PDF page 11 · Worksheet S-3 Part II line 35",
                "rule": "PDF page 93 · dietary services under contract",
                "dshPools27": "91 FR 49791 · terminated providers and wage data",
                "qies": "Dec 2, 2024 hospital responses · raw records 1345 and 9376, before active filtering",
            }.get(key, "RPT and NMRC records" if key in ("ctearly", "hcris-2022", "hcris-2023")
                  else "S-3 PUF rows by provider number and both fiscal dates")
            result.append(entry)
    return result


def _hundredths(value):
    amount = Decimal(value) * 100
    need(amount.is_finite() and amount == amount.to_integral_value(), "Fractional cent or hour precision")
    return int(amount)


def _iso(value):
    return datetime.strptime(value, "%Y%m%d").date().isoformat()


def _read(path, nested, suffix):
    with ZipFile(path) as archive:
        if nested:
            parent, = [m for m in archive.namelist() if m.endswith(nested)]
            return _read(BytesIO(archive.read(parent)), "", suffix)
        member, = [m for m in archive.namelist() if m.endswith(suffix)]
        data = archive.read(member).decode("cp1252").replace("\r", "")
    return member, csv.reader(StringIO(data), delimiter="\t")


def _history(paths):
    result = {ccn: [] for ccn in CCNS}
    for source, stage, nested in STAGES:
        suffix = "S3 Data PUF.txt" if stage in ("Proposed", "Final") else "S-3 Data PUF.txt"
        member, reader = _read(paths[source], nested, suffix)
        header = next(reader)
        need(header[:4] == ["PROV", "NAME", "FYB", "FYE"], "Unexpected wage columns")
        seen = set()
        for row, fields in enumerate(reader, 2):
            if not fields or fields[0] not in result:
                continue
            r = dict(zip(header, fields, strict=True))
            ccn = r["PROV"]
            need(ccn not in seen, "Multiple wage rows for this provider")
            seen.add(ccn)
            wages = _hundredths(r["IIIWG6"])
            need(sum(_hundredths(r[f"IIIWG{k}"]) for k in (3, 4, 5)) == wages, "Wage subtotal")
            result[ccn].append(dict(source=source, stage=stage, row=row, member=member, nested=nested,
                name=r["NAME"], mac=r["MAC"], first_day=_iso(r["FYB"]), last_day=_iso(r["FYE"]),
                created=_iso(r["FC_DATE"]), benefits_cents=_hundredths(r["IIIWG5"]), wages_cents=wages,
                dietary_cents=_hundredths(r["IIWG35"]), dietary_hours=f'{Decimal(r["IIHR35"]):.2f}',
                hours_hundredths=_hundredths(r["IIIHR6"]), salary_cents=_hundredths(r["IIIWG3"]),
                other_cents=_hundredths(r["IIIWG4"])))
            need(_hundredths(result[ccn][-1]["dietary_hours"]) == _hundredths(r["IIHR35"]), "Hours precision")
        need(seen == set(CCNS), "Missing wage record")
    return result


def _revision(history):
    """Trace the amount to the changed component. Do not add Part III line 5 to its own total."""
    first, final = history[0], history[-1]
    for item in history[1:]:
        for key in ("first_day", "last_day", "created", "mac", "name", "benefits_cents", "other_cents"):
            need(item[key] == first[key], f"Wage revision changed {key}")
        for key in ("wages_cents", "dietary_cents", "dietary_hours", "salary_cents", "hours_hundredths"):
            need(item[key] == final[key], f"Review post-January change in {key}")
    amount = final["wages_cents"] - first["wages_cents"]
    need(amount == final["salary_cents"] - first["salary_cents"] ==
         final["dietary_cents"] - first["dietary_cents"], "Unequal wage and dietary changes")
    need(final["hours_hundredths"] - first["hours_hundredths"] ==
         _hundredths(final["dietary_hours"]) - _hundredths(first["dietary_hours"]), "Unequal hours")
    return amount


def _filings(db, ccn, wage, archive):
    query = """SELECT edition, report, first_day, last_day, last_day-first_day+1 AS days,
        rpt_row, row5, row6, benefits*100 AS benefits_cents, wages*100 AS wages_cents, created
        FROM wage_reports WHERE ccn=? AND """

    def one(condition, args):
        result = db.execute(query + condition, [ccn, *args])
        record, = result.fetchall()
        return {c[0]: v.isoformat() if isinstance(v, date) else v for c, v in zip(result.description, record)}

    early = one("edition='ctearly' AND first_day=? AND last_day=?", [wage["first_day"], wage["last_day"]])
    latest = one("vintage='current' QUALIFY rank() OVER (ORDER BY last_day DESC)=1", [])
    need(all(early[k] == wage[k] for k in ("created", "benefits_cents", "wages_cents")),
         "Earlier Medicare filing differs from preliminary file")
    with ZipFile(archive) as z:
        member, = [m for m in z.namelist() if m.lower().endswith("_rpt.csv")]
        source = z.read(member).decode("ascii").splitlines()[early["rpt_row"]-1].split(",")
    need((source[0], source[2], source[11]) == (early["report"], ccn, wage["mac"]), "RPT or contractor")
    return early, latest


def _terminations(db, path):
    with TemporaryDirectory() as temp:
        file = Path(temp)/"ipsf.parquet"
        file.write_bytes(wage_inputs.ipsf27(path))
        rows = db.execute("""SELECT providerCcn, effectiveDate, terminationDate FROM read_parquet(?)
            WHERE providerCcn IN (?,?) AND effectiveDate<=DATE '2026-10-01'
            QUALIFY rank() OVER (PARTITION BY providerCcn ORDER BY effectiveDate DESC)=1""",
            [str(file), *CCNS]).fetchall()
    need(len(rows) == len(CCNS) and {r[0] for r in rows} == set(CCNS), "Ambiguous provider file")
    return {ccn: (effective.isoformat(), end.isoformat()) for ccn, effective, end in rows}


def _qies(path, psf):
    """The active-only facility extract omits both providers. Check the raw CMS responses."""
    rows = (record for page in path.read_bytes().splitlines() for record in json.loads(page))
    result = {}
    for i, r in enumerate(rows, 1):
        ccn = r["PRVDR_NUM"]
        if ccn in CCNS:
            need(ccn not in result and r["PGM_TRMNTN_CD"] == "01"
                 and _iso(r["TRMNTN_EXPRTN_DT"]) == psf[ccn][1], "Conflicting QIES termination")
            result[ccn] = i
    need(result == {"050757":1345, "390081":9376}, "QIES provider coverage")
    return result


def _delaware_detail(archive, first):
    """A missing HCRIS line is distinct from the preliminary PUF's explicit zero."""
    def window(z, suffix, start, end):
        member, = [m for m in z.namelist() if m.lower().endswith(suffix)]
        with z.open(member) as src:
            rows = {i: line.decode("ascii").strip().split(",") for i, line in
                    enumerate(islice(src, start-1, end), start)}
        need(len(rows) == end-start+1 and all(row[0] == "777766" for row in rows.values()),
             "Delaware County source window")
        return rows

    with ZipFile(archive) as z:
        alpha = window(z, "_alpha.csv", 1712315, 1712337)
        need(alpha[1712315][1:] == ["S000001","00500","00100","1"] and
             alpha[1712317][1:] == ["S000001","00700","00200",first["mac"]] and
             [alpha[i][-1] for i in (1712329,1712330,1712331,1712336,1712337)] ==
             [first["name"], "390081", "37964", "01/01/2023", "12/31/2023"], "Contractor and identity")
        numeric = window(z, "_nmrc.csv", 9065425, 9065524)
        need(numeric[9065425][1] == "S300001" and numeric[9065524][1] == "S300003"
             and numeric[9065482][1:3] == ["S300002","03400"]
             and numeric[9065483][1:3] == ["S300002","03600"]
             and not any(r[1:3] == ["S300002","03500"] for r in numeric.values()),
             "Recheck missing dietary contract line")
    return dict(status_row=1712315, status="1", contractor_row=1712317, contractor=first["mac"],
                identity_rows=[1712329,1712330,1712331], dates=[1712336,1712337],
                dietary_cents=None, dietary_hours=None, adjacent_rows=[9065482,9065483])


def _transaction(path):
    rows, _ = ownership.normalize(path.read_bytes())
    record, = [r for r in csv.DictReader(StringIO(rows.decode())) if r["seller_ccn"] in CCNS]
    need((record["seller_ccn"], record["buyer_ccn"], record["effective_date"],
          record["transaction_code"], record["source_record"]) ==
         ("050757", "050025", "2023-12-11", "AM", "47"), "Review ownership record")
    return dict(row=int(record["source_record"]), effective=record["effective_date"],
                **{k: record[k] for k in ("buyer_ccn", "seller_ccn", "buyer_name", "seller_name")})


def _area(path, providers, ccn):
    """The corrected area listing repeats each area total. Read it once and reconcile its members."""
    member, reader = _read(path, STAGES[-1][2], "provcbsaahw.txt")
    need(next(reader)[:2] == ["PROV", "CBSAGEO"], "Area listing")
    wages, hours, area, _ = providers[ccn]
    row, = [(i, r) for i, r in enumerate(reader, 2) if r and r[0] == ccn]
    n, fields = row
    group = [p for p in providers.values() if p[2] == area]
    published = _hundredths(wage_floor._amount(fields[6]))
    summed = sum(_hundredths(p[0]) for p in group)
    need((fields[1], int(fields[2]), wage_floor._amount(fields[3]), int(fields[4].replace(",", ""))) ==
         (area, len(group), wages, hours), "Provider in corrected area listing")
    need(sum(p[1] for p in group) == int(fields[7].replace(",", "")) and summed-published == 1,
         "Area hours or displayed one-cent residual changed")
    return dict(area=area, adjusted_cents=_hundredths(wages), adjusted_hours=hours, adjusted_row=n,
                adjusted_member=member, area_providers=len(group), area_cents=published, area_sum_cents=summed)


def build(db):
    records = sources()
    paths = {item["id"]: checked(item) for item in records}
    expect(" ".join(PdfReader(paths["form"]).pages[10].extract_text().split()), "35 Dietary under contract")
    expect(" ".join(PdfReader(paths["rule"]).pages[92].extract_text().split()),
           "dietary services, on either line 34 (direct) or line 35 (contract)")
    page = " ".join(paths["dshPools27"].read_text("utf8").split()).split("[[Page 49791]]")[1]
    expect(page.split("[[Page 49792]]")[0], "facilities that were IPPS hospitals in FY 2023",
           "terminated their participation", "edits for reasonableness")
    providers, _, wages = wage_floor._puf(paths["w27"], "CN")
    linked = db.sql("SELECT ccn,puf_row FROM identity_checks WHERE puf_row IS NOT NULL").fetchall()
    expected = {(c, r[0]) for c, r in wages.items()}
    need(len(linked) == len(set(linked)) and set(linked) <= expected and
         expected - set(linked) == {(c, wages[c][0]) for c in CCNS}, "Review unmatched wage rows")
    stages = _history(paths)
    psf = _terminations(db, paths["ipsf27"])
    qies = _qies(paths["qies"], psf)
    sale = _transaction(paths["ownership"])
    cases = []
    for ccn in CCNS:
        history = stages[ccn]
        first, final = history[0], history[-1]
        need(final["row"] == wages[ccn][0], "Corrected source row")
        early, latest = _filings(db, ccn, first, paths["ctearly"])
        effective, termination = psf[ccn]
        need((date.fromisoformat(latest["last_day"])+timedelta(days=1)).isoformat()==termination,
             "Termination no longer follows latest report")
        delta = _revision(history)
        if ccn == "050757":
            need((early["report"], latest["report"], latest["days"], delta) == ("777305","841575",344,0)
                 and all(early[k] == latest[k] for k in ("first_day","benefits_cents","wages_cents"))
                 and termination == sale["effective"], "Alvarado reporting boundary")
            disposition = "Shorter period"
            explanation = ("The later filing ends 21 days earlier with the same dollars. The acquisition and "
                           "provider termination both took effect the next day. Keep the buyer’s CCN separate.")
        else:
            need((early["report"], latest["report"], termination, delta) ==
                 ("777766","832571","2022-11-07",38161852) and latest["edition"] == "hcris-2022"
                 and first["dietary_cents"] == 0 and final["dietary_hours"] == "13681.02",
                 "Delaware County wage revision")
            disposition = "Earlier edition only"
            early["detail"] = _delaware_detail(paths["ctearly"], first)
            explanation = ("The earlier 2023 filing matches the preliminary wages. January adds $381,618.52 "
                           "and 13,681.02 hours on the dietary contract line. The provider file shows termination "
                           "before the reported period. Why the 2023 filing disappeared remains open.")
        cases.append(dict(ccn=ccn, name=first["name"], disposition=disposition, explanation=explanation,
                          early=early, latest=latest, history=history, ownership=sale if ccn=="050757" else None,
                          termination=termination, psf_effective=effective, qies_row=qies[ccn], delta_cents=delta,
                          **_area(paths["w27"], providers, ccn)))
    db.execute("""CREATE TABLE wage_exceptions (
        ccn VARCHAR PRIMARY KEY, first_day DATE, last_day DATE, puf_row INTEGER UNIQUE,
        benefits_cents BIGINT, wages_cents BIGINT, delta_cents BIGINT, early_report VARCHAR,
        latest_edition VARCHAR, latest_report VARCHAR, termination DATE, disposition VARCHAR,
        area VARCHAR, adjusted_cents BIGINT, adjusted_hours BIGINT, adjusted_row INTEGER)""")
    values = []
    for c in cases:
        f = c["history"][-1]
        values.append((c["ccn"], f["first_day"], f["last_day"], f["row"], f["benefits_cents"],
                       f["wages_cents"], c["delta_cents"], c["early"]["report"], c["latest"]["edition"],
                       c["latest"]["report"], c["termination"], c["disposition"], c["area"],
                       c["adjusted_cents"], c["adjusted_hours"], c["adjusted_row"]))
    db.executemany("INSERT INTO wage_exceptions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", values)
    totals = db.sql("SELECT count(*),sum(benefits_cents),sum(wages_cents) FROM wage_exceptions").fetchone()
    need(totals == (len(CCNS), *(sum(_hundredths(wages[c][1][i]) for c in CCNS) for i in (141,142))),
         "Lost or multiplied wage amounts")
    return dict(count=len(cases), cases=cases, sources=records)
