"""Reapply nine financial rules to frozen editions, using one row per provider period."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import file_digest, sha256
import io
import json
from pathlib import Path
from zipfile import ZipFile

import duckdb
if __package__:
    from . import national_rules as rules
    from .statements import matches, NUM, KEYS
else:
    import national_rules as rules
    from statements import matches, NUM, KEYS


ROOT = Path(__file__).resolve().parents[1]
BASE = Path("data/persistence")
ARCHIVE = BASE / "archive-screen.csv.gz"
RULES = tuple(r[0] for r in rules.RULES if r[0] != "jump")
MIRROR = "config/revisions.lock.json"


def require(ok, error):
    if not ok:
        raise ValueError(error)


def digest(path):
    with (ROOT / path).open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def encoded(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")


def read(path):
    return json.loads((ROOT / path).read_bytes())


def verify(entry):
    require(digest(entry["path"]) == entry["sha256"], "Source changed " + entry["path"])


def project_year(job):
    """Only numeric cells enter these tests. Retain each first positive's worksheet locators."""
    root, e, reports = job
    path = root / e["path"]
    require(path.resolve().is_relative_to(root.resolve()) and path.stat().st_size == e["bytes"]
            and digest(path) == e["sha256"], f"Archive changed {e['year']}")
    cells = {r["report"]: {} for r in reports}
    require(len(cells) == len(reports) == e["rows"], f"Report count {e['year']}")
    with ZipFile(path) as z, z.open(e["members"]["nmrc"]["name"]) as stream:
        for i, (report, sheet, line, col, amount) in matches(stream, NUM):
            key = sheet[:2] + "/" + line + "/" + col[:3]
            row = cells[report]
            if key in row:
                raise ValueError(f"Nonunique {report} {key}")
            row[key] = [int(amount), i]
    out = []
    for r in reports:
        raw = cells.pop(r["report"])
        for k, n in KEYS.items():
            require(raw.get(f"G3/{n:03}00/001", [None, None]) == [r[k], r[k+"_row"]],
                    f"Archive mismatch {r['report']} {k}")
        r["cells"] = encoded(raw)
        flag = rules.screen(r)
        out.append((r["year"], r["report"], "|".join(flag["checks"]),
                    "|".join(f["id"] for f in flag["flags"]), encoded(flag["flags"])))
    return out


def projected(archive_root, lock):
    """Calculate on the entire vintage before restricting to matched periods."""
    import gzip
    verify(lock["history"])
    reports = defaultdict(list)
    with duckdb.connect(config={"threads": 1}) as db:
        db.read_parquet(str(ROOT / lock["history"]["path"])).create_view("reports")
        # No summary or continuity inputs exist for this earlier edition.
        db.execute("""
        CREATE VIEW fin AS SELECT year file_year, report report_id, ccn, "begin" starts, "end" ends,
            NULL::VARCHAR kind, NULL::INTEGER csv_record, NULL::VARCHAR disposition FROM reports WHERE false;
        CREATE VIEW changes AS SELECT year, report, NULL::DOUBLE delta, NULL::DOUBLE prior_margin,
            NULL::VARCHAR prior_id FROM reports WHERE false;
        """)
        cur = db.execute(rules.SQL)
        names = [d[0] for d in cur.description]
        for row in cur.fetchall():
            record = dict(zip(names, row))
            reports[record["year"]].append(record)
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow(["year", "report", "checks_run", "signals", "evidence"])
    with ProcessPoolExecutor(3) as pool:
        jobs = [(archive_root, e, reports[e["year"]]) for e in lock["editions"]]
        for rows in pool.map(project_year, jobs):
            w.writerows(rows)
            print("Replayed", rows[0][0], len(rows), flush=True)
    return gzip.compress(buf.getvalue().encode(), compresslevel=6, mtime=0)


ARCHIVE_CSV_SHA = "232edfa03936eea7033ef9ac790e2fab92a73b833a9582f193c47d568651c0df"
DOLLARS = ("gross", "net", "expenses", "income")
RANGES = ((2011, 2021), (2011, 2020), (2021, 2021), (2022, 2022))


def inputs(check, deep, archive_root):
    import gzip
    raw = (ROOT / "site/national-data.js").read_bytes()
    national = json.loads(raw.split(b"window.MOC_NATIONAL = ")[1][:-2])
    folder = "data/national/" + national["id"] + "/"
    manifest = read(folder + "manifest.json")
    require(manifest["id"] == national["id"] and manifest["inputs"] == national["inputs"], "Different national screen")
    require(sha256(raw).hexdigest() == manifest["files"][folder+"national-data.js"]["sha256"], "Changed selection")
    evidence = folder + "evidence.csv"
    require(digest(evidence) == manifest["files"][evidence]["sha256"], "Changed national evidence")
    lock = read(MIRROR)
    required = [MIRROR, "pipeline/national_rules.py", "pipeline/statements.py"]
    for k in required:
        require(national["inputs"]["files"][k] == digest(k), "Changed input " + k)
    verify(lock["output"])
    # Use the decompressed CSV identity across operating systems and zlib versions.
    if deep or not ((ROOT / ARCHIVE).exists() or check):
        blob = projected(archive_root, lock)
        require(sha256(gzip.decompress(blob)).hexdigest() == ARCHIVE_CSV_SHA, "Replay disagrees with pinned screening")
        if not check and not (ROOT / ARCHIVE).exists():
            (ROOT / ARCHIVE).parent.mkdir(parents=True, exist_ok=True)
            (ROOT / ARCHIVE).write_bytes(blob)
    require(sha256(gzip.decompress((ROOT / ARCHIVE).read_bytes())).hexdigest() == ARCHIVE_CSV_SHA,
            "Changed archival screening")
    files = {k: digest(k) for k in ["pipeline/persistence.py", *required]}
    identity = dict(national=national["id"], duckdb=duckdb.__version__, files=files,
                    archive_screen=ARCHIVE_CSV_SHA, comparisons=lock["output"]["sha256"],
                    evidence=manifest["files"][evidence]["sha256"])
    return identity, evidence, lock["output"]["path"], national


def joined(db, evidence, comparisons):
    db.read_csv(str(ROOT / ARCHIVE), all_varchar=True, header=True).create_view("historic")
    db.read_csv(str(ROOT / evidence), all_varchar=True, header=True).create_view("latest")
    db.read_parquet(str(ROOT / comparisons)).create_view("comp")
    # Peer populations include reports available on just one side. Requiring prior presence
    # here would mistake loss of coverage for a numerical disagreement.
    for prefix, alias in (("old_", "arch"), ("", "cur")):
        gross, net, exp, income = [prefix+k for k in DOLLARS]
        db.execute(f"""
            CREATE VIEW {alias} AS
            SELECT {prefix}report AS rid, list(ccn ORDER BY ccn) OVER
                (PARTITION BY "begin","end",{gross},{net},{exp},{income}) AS members
            FROM comp WHERE {prefix}report IS NOT NULL AND {income} IS NOT NULL
                 AND {gross}>1000000 AND {net}>1000000 AND {exp}>1000000
        """)
    cur = db.execute("""
         SELECT c.year, c.ccn, c."begin", c."end", c.match, c.old_report, c.report, c.old_status, c.status,
             c.old_processed, c.processed, c.old_rpt_row, c.rpt_row, c.id_changed AS changed_id,
             c.financial_changed AS changed_financial, c.old_gross, c.gross, c.old_net, c.net,
             c.old_expenses, c.expenses, c.old_income, c.income, c.old_allowances, c.allowances,
             o.checks_run AS old_checks, n.checks_run AS checks, o.signals AS old_flags, n.signals AS flags,
             o.evidence AS old_evidence, n.evidence, a.members AS old_peers, b.members AS peers
         FROM comp c
         LEFT JOIN historic o ON c.old_report=o.report AND c.old_year=o.year::INT
         LEFT JOIN latest n ON c.report=n.report AND c.year=n.year::INT AND c.ccn=n.ccn
             AND c."begin"=n.period_start::DATE AND c."end"=n.period_end::DATE
         LEFT JOIN arch a ON c.old_report=a.rid
         LEFT JOIN cur b ON c.report=b.rid
         ORDER BY c.year,c.ccn,c."begin",c."end",c.report,c.old_report
    """)
    names = [f[0] for f in cur.description]
    while part := cur.fetchmany(2048):
        for row in part:
            r = dict(zip(names, row))
            for key in ("begin", "end", "old_processed", "processed"):
                if r[key] is not None:
                    r[key] = r[key].isoformat()
            for prefix in ("old_", ""):
                require((r[prefix+"report"] is None) == (r[prefix+"evidence"] is None), "Missing evidence")
                for name in ("checks", "flags"):
                    keys = (r[prefix+name] or "").split("|")
                    require(set(keys) <= set(RULES) | {"", "jump"}, "Unknown rule")
                    r[prefix+name] = [k for k in keys if k and k != "jump"]
                r[prefix+"peers"] = sorted(set(r[prefix+"peers"] or ()) - {r["ccn"]})
                require(bool(r[prefix+"peers"]) == ("cluster" in r[prefix+"flags"]), "Peer disagreement")
                require(set(r[prefix+"flags"]) <= set(r[prefix+"checks"]), "Positive without evidence")
                if r[prefix+"flags"]:
                    proof = [f for f in json.loads(r[prefix+"evidence"]) if f["id"] != "jump"]
                    require([f["id"] for f in proof] == r[prefix+"flags"], "Evidence disagreement")
                    r[prefix+"evidence"] = proof
                else:
                    r[prefix+"evidence"] = []
            yield r


def classify(old, new, prior_checked, checked):
    """A missing test is not a negative test."""
    if prior_checked and checked:
        return "both" if old and new else "cleared" if old else "appeared" if new else "neither"
    return "old_unavailable" if old else "current_unavailable" if new else "unassessed"


def update(counts, row):
    counts["rows"][row["match"]] += 1
    if row["match"] != "paired":
        return
    for name in ("changed_id", "changed_financial"):
        counts["rows"][name] += int(row[name])
    o, n = set(row["old_flags"]), set(row["flags"])
    past, now = set(row["old_checks"]), set(row["checks"])
    rows = counts["rows"]
    rows["old_flagged"] += bool(o)
    rows["current_flagged"] += bool(n)
    rows["same_flags"] += bool(o and o == n)
    rows["any_persistent"] += bool(o & n)
    for k in RULES:
        counts[k][classify(k in o, k in n, k in past, k in now)] += 1
        if k in o and k in n:
            for name in ("changed_id", "changed_financial"):
                counts[k][name] += row[name]
    if not (o | n):
        return
    for k in ("focus", "clusters"):
        target = rules.FOCUS if k == "focus" else {"cluster"}
        stats = counts[k]
        stats["old"] += bool(o & target)
        stats["current"] += bool(n & target)
        if not o & n & target:
            continue
        stats["both"] += 1
        stats["changed_id"] += row["changed_id"]
        stats["changed_financial"] += row["changed_financial"]
        if k == "focus":
            def hits(prefix):
                return {f["id"]: f["cells"][0][1] for f in row[prefix+"evidence"] if f["id"] in target}
            stats["same_amount"] += hits("old_") == hits("")
        else:
            stats["same_members"] += row["old_peers"] == row["peers"]
            stats["same_amounts"] += all(row[k] == row["old_"+k] for k in DOLLARS)


def summary(counts, lo, hi):
    def fields(c, *keys):
        return {k: c[k] for k in keys}
    rows = counts["rows"]
    stats = []
    for k in RULES:
        s = counts[k]
        n = sum(s[v] for v in ("both", "appeared", "cleared", "neither"))
        require(n+s["old_unavailable"]+s["current_unavailable"]+s["unassessed"] == rows["paired"], "Lost pair")
        stats.append(dict(id=k, old=s["both"]+s["cleared"]+s["old_unavailable"],
                          current=s["both"]+s["appeared"]+s["current_unavailable"], comparable=n,
                          **fields(s,"both","cleared","appeared","neither","old_unavailable",
                                   "current_unavailable","changed_id","changed_financial")))
    return dict(label=f"FY{lo}" if lo == hi else f"FY{lo}–{str(hi)[2:]}",
                archived=rows["paired"]+rows["withdrawn"], current=rows["paired"]+rows["added"],
                pairs=rows["paired"], **fields(rows,"added","withdrawn","ambiguous","changed_id",
                "changed_financial","old_flagged","current_flagged","same_flags","any_persistent"),
                rules=stats, clusters=fields(counts["clusters"],"old","current","both","same_members","same_amounts",
                "changed_id","changed_financial"), focus=fields(counts["focus"],"old","current","both","same_amount",
                "changed_id","changed_financial"))


def analyze(db, evidence, comparisons):
    groups = [defaultdict(Counter) for _ in RANGES]
    examples = []
    buf = io.StringIO(newline="")
    writer = None
    n = 0
    inventory = Counter()
    for row in joined(db, evidence, comparisons):
        inventory["old"] += row["old_report"] is not None
        inventory["current"] += row["report"] is not None
        for counters, (lo,hi) in zip(groups, RANGES):
            if lo <= row["year"] <= hi:
                update(counters, row)
        if not (row["old_flags"] or row["flags"]):
            continue
        if writer is None:
            writer = csv.DictWriter(buf, fieldnames=list(row))
            writer.writeheader()
        writer.writerow({k: encoded(v) if k.endswith("evidence") else
                         "|".join(v) if isinstance(v, list) else v for k,v in row.items()})
        n += 1
        if ((row["match"] == "paired" and row["old_flags"] != row["flags"]) or
                rules.FOCUS.intersection(row["old_flags"]+row["flags"])):
            examples.append({k:v for k,v in row.items() if not k.endswith("evidence")})
    require(db.execute("SELECT count(*), count(DISTINCT report) FROM historic").fetchone() ==
            (inventory["old"],inventory["old"]), "Archive fanout")
    require(db.execute("SELECT count(*), count(DISTINCT report) FROM latest WHERE year::INT<=2022").fetchone() ==
            (inventory["current"],inventory["current"]), "Current fanout")
    periods = [summary(c,lo,hi) for c,(lo,hi) in zip(groups,RANGES)]
    require(all(p["ambiguous"] == 0 for p in periods), "Ambiguous source periods require review")
    return periods, examples, buf.getvalue().encode(), n


def build(check=False, deep=False, archive_root=ROOT):
    ident, evidence, comparisons, national = inputs(check, deep, Path(archive_root).resolve())
    key = sha256(encoded(ident).encode()).hexdigest()[:16]
    out = ROOT / BASE / key
    with duckdb.connect(config={"threads":1}) as db:
        periods, examples, csv_bytes, n = analyze(db, evidence, comparisons)
    for p in periods:
        require(p["pairs"]+p["added"] == p["current"] and p["pairs"]+p["withdrawn"] == p["archived"],
                "Imbalanced populations")
    excluded = [{"id":"jump", "reason":"The mirror lacks the vintage-specific summary and continuity cohort."},
                {"id":"FY2023–24", "reason":"No archived reports for those file years."}]
    release = dict(id=key, inputs=ident, periods=periods, examples=examples, unavailable=excluded, rows=n)
    js = ("window.MOC_PERSISTENCE = " + encoded(release) + ";\n").encode()
    def put(path, data, selector=False):
        if not check and (selector or not path.exists()):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        require(path.read_bytes() == data, f"Changed release {path.name}")
        return dict(sha256=sha256(data).hexdigest(), bytes=len(data))
    files = {"persistence-data.js":put(out/"persistence-data.js",js),
             "persistence.csv":put(out/"persistence.csv",csv_bytes)}
    manifest = dict(id=key,inputs=ident,files=files,periods=periods,rows=n,examples=len(examples),
                    projection=dict(path=ARCHIVE.as_posix(), decoded_sha256=ARCHIVE_CSV_SHA))
    put(out/"manifest.json",(json.dumps(manifest, indent=2)+"\n").encode())
    put(ROOT/"site/persistence-data.js", js, True)
    print(key, n, "signal rows", periods[0]["clusters"], periods[0]["focus"])
    return release


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--archive-root", type=Path, default=ROOT, help="Read-only root containing locked NBER archives")
    p.add_argument("--check", action="store_true", help="Compare selected outputs without writing")
    p.add_argument("--deep", action="store_true", help="Reproject the twelve NBER numeric files")
    build(**vars(p.parse_args()))
