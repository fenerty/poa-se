"""Rebuild the labor investigation from frozen public pages and CMS originals, offline."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
from hashlib import sha256
import html
import json
import re
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline.investigations import ROOT, checked, digest, load
from pipeline.research_trace import need

LOCK = "config/labor.lock.json"
CMS = "config/worksheet.lock.json"
OUTPUT = ROOT / "site/labor-data.js"
CELLS = {b"S300004,02400,00100": "benefits", b"S300005,00100,00100": "contract",
         b"S300002,01100,00200": "wage", b"G300000,00300,00100": "net"}


def cells(stream):
    """Yield exact physical NMRC lines. These four cells are whole dollars."""
    # Keep each block on row boundaries. Look for literal cell keys in the
    # original bytes so the 100M+ unrelated cells never need to be parsed.
    offset = 0
    while block := stream.read(2**21):
        block += stream.readline()
        matches = sorted((m.start(), field) for key, field in CELLS.items()
                         for m in re.finditer(b"," + key + b",", block))
        left = 0
        for pos, field in matches:
            offset += block.count(b"\n", left, pos)
            left = pos
            end = block.find(b"\n", pos)
            raw = block[block.rfind(b"\n", 0, pos)+1:end if end >= 0 else None]
            report, rest = raw.rstrip().split(b",", 1)
            key, amount = rest.rsplit(b",", 1)
            need(report.isdigit() and CELLS[key] == field, "Malformed NMRC cell")
            yield report.decode(), field, int(amount), offset + 1
        offset += block.count(b"\n", left)


def archive(meta):
    reports = {}
    with ZipFile(checked(meta)) as z:
        rpt, = [m for m in z.namelist() if m.lower().endswith("rpt.csv")]
        nmrc, = [m for m in z.namelist() if m.lower().endswith("nmrc.csv")]
        for line, row in enumerate(csv.reader(z.read(rpt).decode("latin1").splitlines()), 1):
            rid, ccn = row[0], row[2]
            begin, end = [datetime.strptime(s, "%m/%d/%Y").date() for s in row[5:7]]
            need(rid not in reports and begin <= end, "Duplicate or invalid report")
            reports[rid] = dict(report=rid, ccn=ccn, begin=str(begin), end=str(end), year=end.year,
                                days=(end-begin).days+1, file=meta["year"], rpt=line,
                                net=None, benefits=None, contract=None, wage=None)
        need(len(reports) == meta["rows"], "RPT count")
        alpha, = [m for m in z.namelist() if m.lower().endswith("alpha.csv")]
        with z.open(alpha) as stream:
            for line, raw in enumerate(stream, 1):
                if b",S200001,00300,00100," in raw:
                    rid, name = raw.rstrip().split(b",S200001,00300,00100,", 1)
                    row = reports[rid.decode()]
                    need("name" not in row, "Duplicate provider name")
                    row.update(name=name.decode("latin1"), alpha=line)
        with z.open(nmrc) as stream:
            for rid, field, amount, line in cells(stream):
                row = reports[rid]
                need(row[field] is None, "Repeated dollar cell")
                row[field] = amount
                row[field+"_row"] = line
    return list(reports.values())


def national(reports):
    """Stress test only. No assertion of presence in a publisher's database."""
    index = defaultdict(list)
    for row in reports:
        if row["year"] in (2022, 2024):
            index[row["ccn"], row["year"]].append(row)
    reasons = Counter()
    for ccn in {c for c, _ in index}:
        groups = [index[ccn, year] for year in (2022, 2024)]
        if any(len(g) != 1 for g in groups):
            reasons["missing_or_multiple"] += 1
            continue
        a, b = [g[0] for g in groups]
        if (any(r["days"] not in (365, 366) for r in (a, b))
                or any(a[key][5:] != b[key][5:] for key in ("begin", "end"))):
            reasons["dates"] += 1
            continue
        if any(r[f] is None for f in ("benefits", "contract") for r in (a, b)):
            reasons["blank"] += 1
            continue
        iv, v = (b[f]-a[f] for f in ("benefits", "contract"))
        if iv == 0 or v == 0:
            reasons["flat"] += 1
        elif iv*v > 0:
            reasons["same"] += 1
        else:
            reasons["up_down" if iv > 0 else "down_up"] += 1
    return dict(sorted(reasons.items()))


def visible(path):
    markup = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", path.read_text("utf8"))
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", markup)).split())


def references(paths):
    need("Total contract/agency labor cost (S-3, Part IV, Line 24)" in visible(paths["dictionary"]),
         "Dictionary changed")
    need("LLM-composed briefs" in visible(paths["dictionary"]), "Check AI disclosure")
    for key, page in (("manual22", 93), ("manual24", 102), ("form", 12), ("form", 13), ("emma", 2)):
        content = " ".join(PdfReader(paths[key]).pages[page-1].extract_text().split())
        terms = {"manual": ["core wage", "Part IV, line 24", "direct patient care", "aggregate total reported on line 1"],
                 "form": ["Part IV - Wage Related Cost" if page == 12 else "Part V - Contract Labor and Benefit Cost"],
                 "emma": ["reduced monthly run rates of contract labor hours and rates"]}
        need(all(t in content for t in terms[key[:6]]), "Check PDF " + key)


def profile_rows(path):
    # Read embedded JSON as data only. A changed schema must not look like an empty profile.
    raw = path.read_text("utf8").replace('\\"', '"')
    records = re.findall(r'\{"hospital_id":\d+,"fiscal_year":\d+,"provider_number":"\d+"[^{}]+\}', raw)
    need(len(records) == raw.count("total_contract_labor"), "Profile schema changed")
    for v in map(json.loads, records):
        if 2020 <= v["fiscal_year"] <= 2024:
            yield v


def direct(sources, paths, reports):
    index = defaultdict(list)
    for r in reports:
        index[r["ccn"], r["begin"], r["end"]].append(r)
    matches, empty = {}, []
    for m in sources:
        if m["kind"] != "profile":
            continue
        items = list(profile_rows(paths[m["id"]]))
        if not items:
            empty.append(m["id"])
        for item in items:
            key = (item["provider_number"], item["fiscal_year_begin"], item["fiscal_year_end"])
            row, = index[key]
            need((row["year"], row["net"]) == (item["fiscal_year"], item["net_patient_revenue"])
                 and row["net"] is not None, "Period or revenue mismatch")
            need(row["report"] not in matches, "Duplicated hospital report")
            matches[row["report"]] = dict(row, source=m["id"], prism=item["total_contract_labor"])
    return sorted(matches.values(), key=lambda r: (r["ccn"], r["end"])), empty


def total(group, key):
    values = [v[key] for v in group if v[key] is not None]
    return sum(values) if values else None


def amount_set(rows):
    return {key: total(rows, key) for key in ("benefits", "contract", "net", "wage")}


def fixed(rows, years):
    eligible = []
    for y in years:
        eligible.append({r["ccn"] for r in rows if r["year"] == y and r["benefits"] is not None
                         and r["contract"] is not None and r["begin"] == f"{y-1}-07-01"
                         and r["end"] == f"{y}-06-30"})
    return sorted(set.intersection(*eligible))


def system(case, paths, pages, profiles, index):
    """Reconstruct against each named roster. Never search subsets for a rounded hit."""
    key = case["id"]
    brief = visible(paths[key])
    need("contract labor" in brief.lower(), "Missing labor claim")
    if key == "geo":
        need("$298M in FY2024 vs. $237M in FY2022" in brief and "7.6% of NPR" in brief, "Geisinger wording")
    if key == "uc":
        need("$90M annually" in brief, "Missing scenario")
    if case["roster"]:
        raw = paths[case["roster"]].read_text("utf8")
        slugs = list(dict.fromkeys(re.findall('href="/hospitals/([^"]+)"', raw)))
        need(slugs == [m["slug"] for m in case["mapping"]], "Roster mismatch")
    mapped = {}
    for m in case["mapping"]:
        c, slug = m["ccn"], m["slug"]
        if key in ("geo", "fro") or slug in pages:
            need(slug in pages and {r["ccn"] for r in profiles if r["source"] == pages[slug]}
                 == ({c} if c else set()), "Roster disagrees with profile")
        if c:
            need(c not in mapped, "Repeated provider")
            mapped[c] = slug
    results = []
    for y, claim in case["claims"].items():
        year = int(y)
        need(f"${claim}M" in brief, "Missing printed amount")
        chosen, alternatives = [], []
        for ccn, slug in mapped.items():
            candidates = index[ccn, year]
            if slug in pages:
                observed = [r for r in profiles if r["ccn"] == ccn and r["year"] == year]
                if not observed:
                    need(not candidates, "Missing profile period")
                    continue
                row, = observed
            elif key == "uci" and ccn != "050348":
                row, = [r for r in candidates if r["end"] == "2024-03-26"]
            else:
                row, = candidates
            chosen.append(row)
            alternatives.extend(r for r in candidates if r["report"] != row["report"])
        if key in ("me", "stl"):
            extra, = index["200037" if key == "me" else "390326", year]
            alternatives.append(extra)
        totals = amount_set(chosen)
        direct_count = sum("source" in r for r in chosen)
        results.append(dict(year=year, published=claim, providers=len(chosen), direct=direct_count,
                            match=(totals["benefits"]+500000)//1000000 == claim,
                            rows=chosen, alternatives=alternatives, **totals))
    return dict(case, results=results)


def ranking(items, reports):
    """Check article precision on 2021 ends first. Keep the adjacent Saint Vincent filing separate."""
    need([v["rank"] for v in items] == list(range(1, 21)) and len({v["ccn"] for v in items}) == 20,
         "Invalid facility list")
    output = []
    for item in items:
        row, = [r for r in reports if r["year"] == 2021 and r["ccn"] == item["ccn"]]
        value = item["millions"]
        unit = 100000 if "." in value else 1000000
        target = int(value.replace(".", ""))

        def matches(r):
            return [k for k in ("benefits", "wage", "contract")
                    if r[k] is not None and (r[k]+unit//2)//unit == target]

        record = dict(row, published=value, rank=item["rank"], matches=matches(row))
        if row["ccn"] == "220176":
            alt, = [r for r in reports if r["ccn"] == row["ccn"] and r["end"] == "2022-01-31"]
            record["adjacent"] = dict(alt, matches=matches(alt))
        output.append(record)
    counts = {k: sum(k in r["matches"] for r in output) for k in ("benefits", "wage", "contract")}
    counts["either"] = sum(bool(set(r["matches"]) & {"wage", "contract"}) for r in output)
    return dict(counts=counts, rows=output)


def build(reports, cms, prior, mirrors):
    lock = load(LOCK)
    sources = lock["editions"]
    paths = {m["id"]: checked(m) for m in sources}
    need(len(paths) == len(sources) == len({m["url"] for m in sources}), "Duplicate edition")
    references(paths)
    items = load(paths["ranking"])["items"]
    press = dict(mirror=ranking(items, prior), current=ranking(items, reports))
    need(press["mirror"]["counts"] == dict(benefits=0, wage=18, contract=10, either=19)
         and press["current"]["counts"] == dict(benefits=0, wage=5, contract=6, either=8), "Ranking changed")
    for old, new in zip(press["mirror"]["rows"], press["current"]["rows"], strict=True):
        need((old["ccn"], old["begin"], old["end"]) == (new["ccn"], new["begin"], new["end"]),
             "Ranking period drift")
    urls = set(re.findall(r"<loc>(https://hospitalprism\.com/systems/[^/]+/intel)</loc>",
                          paths["directory"].read_text("utf8")))
    need(all(m["url"] in urls for m in sources if m["kind"] == "brief"), "Brief missing from sitemap")
    pages = {m["url"].split("/")[-1]: m["id"] for m in sources if m["kind"] == "profile"}
    profiles, empty = direct(sources, paths, reports)
    index = defaultdict(list)
    for r in reports:
        index[r["ccn"], r["year"]].append(r)
    cases = [system(c, paths, pages, profiles, index) for c in lock["systems"]]
    numbers = [r for r in profiles if r["prism"] is not None]
    pairs = [r for r in numbers if r["contract"] is not None]
    stats = dict(pages=len(pages), providers=len({r["ccn"] for r in profiles}), rows=len(profiles),
                 with_values=len({r["ccn"] for r in numbers}), values=len(numbers),
                 iv=sum(r["prism"] == r["benefits"] for r in numbers), both=len(pairs),
                 v=sum(r["prism"] == r["contract"] for r in pairs), directory=len(urls),
                 matches=sum(r["match"] for c in cases for r in c["results"] if r["year"] == 2024))
    subset = [r for r in profiles if r["source"].startswith("gp")]
    panel = fixed(subset, (2022, 2024))
    trend = []
    for y in (2021, 2022, 2023, 2024):
        group = [r for r in subset if r["ccn"] in panel and r["year"] == y]
        need(len(group) == 6 and fixed(group, [y]) == panel, "Uneven panel")
        trend.append(dict(year=y, **amount_set(group)))
    need(len(profiles) == 89 and len(empty) == 7 and len(cases) == 9, "Selection changed")
    need(panel == ["390001", "390003", "390006", "390048", "390270", "393047"], "Changed panel")
    need([(t["benefits"], t["contract"]) for t in trend[1::2]]
         == [(234946061, 163358564), (293031840, 39184866)], "Changed reversal")
    need((stats["values"], stats["iv"], stats["both"], stats["v"], stats["matches"]) == (82, 82, 60, 0, 8),
         "Review claims and sample " + str(stats))
    sensitivity = national(reports)
    need(sensitivity == dict(blank=3011, dates=345, missing_or_multiple=460, flat=9,
                             down_up=170, same=826, up_down=1390), "National exclusions changed")
    entries = [dict(id=m["id"], publisher=m.get("publisher", "CMS"), title="HOSP10FY"+str(m["year"]), url=m["url"],
                    modified=m["last_modified"], captured_at=m["captured_at"], bytes=m["bytes"],
                    sha256=m["sha256"], locator=f'{m["rows"]:,} RPT rows. ALPHA provider names. NMRC S-3 and G-3.')
               for m in cms+mirrors]
    return dict(press=press, files={p: digest(p) for p in (LOCK, CMS, "config/revisions.lock.json", "pipeline/labor.py", "pipeline/investigations.py",
                                             "pipeline/research_trace.py")},
                sources=sources+entries, stats=stats, empty=empty, profiles=profiles, panel=panel,
                trend=trend, systems=cases, national=sensitivity)


def encode(data):
    return json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c").encode()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--build", action="store_true")
    args = cli.parse_args()
    cms = [m for m in load(CMS)["editions"] if 2019 <= m["year"] <= 2024]
    need([m["year"] for m in cms] == list(range(2019, 2025)), "Incomplete CMS selection")
    reports = [r for m in cms for r in archive(m)]
    mirrors = [m for m in load("config/revisions.lock.json")["editions"] if m["year"] in (2020, 2021)]
    prior = [r for m in mirrors for r in archive(m)]
    data = build(reports, cms, prior, mirrors)
    data["id"] = sha256(encode(data)).hexdigest()[:16]
    raw = b"window.MOC_LABOR = " + encode(data) + b";\n"
    if args.build:
        OUTPUT.write_bytes(raw)
    else:
        need(OUTPUT.read_bytes() == raw, "Stale labor edition")
    print(data["id"], data["stats"], data["national"])


if __name__ == "__main__":
    main()
