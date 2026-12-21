"""Independent checks of the live national bundle. No application imports."""
from collections import Counter, defaultdict
import csv
from hashlib import file_digest
import json
from pathlib import Path
import re
import unittest
from zipfile import ZipFile

import duckdb

ROOT = Path(__file__).resolve().parents[1]
FOCUS = {"subtotal", "operating", "offset", "twice", "bridge"}
M = 1_000_000


def read_js(path, prefix):
    text = (ROOT / path).read_text(encoding="utf-8")
    if not text.startswith(prefix) or not text.endswith(";\n"):
        raise ValueError(f"Unexpected JS wrapper at {path}")
    return json.loads(text[len(prefix):-2])


def fingerprints(path):
    with (ROOT / path).open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def physical_lines(path, targets):
    """Read ZIP bytes through complete line boundaries independently of the production regex."""
    with ZipFile(ROOT / path) as z:
        member, = (m for m in z.namelist() if m.lower().endswith("_nmrc.csv"))
        pending = set(targets)
        offset = 0
        with z.open(member) as stream:
            while pending:
                chunk = stream.read(2**20)
                if not chunk:
                    raise ValueError(f"Missing locators in {member}")
                chunk += stream.readline()
                stop = offset + chunk.count(b"\n")
                needed = {n for n in pending if n <= stop}
                if needed:
                    lines = chunk.splitlines()
                    for n in needed:
                        yield n, lines[n - offset - 1].decode("ascii").split(",")
                    pending -= needed
                offset = stop


def evidence(x, cluster, carry, jump, margin):
    """Recompute tests from source cell amounts, including sublines and missing values."""
    g = {int(k[3:6]): v for k, (v, _) in x.items() if k.startswith("G3/") and k.endswith("00/001")}
    cells = [(int(k[3:8]), int(k[-3:]), v) for k, (v, _) in x.items()
             if k.startswith("G2/") and not k.endswith("/000")]
    base = Counter()
    entries, extras = [], []
    for line, col, v in cells:
        if 1700 <= line < 2700:
            base[col] += v
        if 1800 <= line < 2800:
            entries.append(v)
        if 2700 <= line < 2800:
            extras.append((line, col, v))
    costs = {v for k, (v, _) in x.items() if k.startswith(("G3/027", "G3/02800")) and k.endswith("/001")}
    other = {v for k, (v, _) in x.items() if k.startswith("G3/024") and k.endswith("/001")}
    counts = Counter((col, v) for _, col, v in extras)
    totals = [v for _, c, v in extras if c == 3]
    gross = x.get("G2/02800/003", (None,))[0]
    identities = [(g[i], x[k][0]) for i, k in (
        (1, "G2/02800/003"), (4, "G2/04300/002"), (29, "G1/00200/002")) if i in g and k in x]
    for a, b, c, sign in ((1, 2, 3, -1), (3, 4, 5, -1), (5, 25, 26, 1), (26, 28, 29, -1)):
        if {a, b, c} <= g.keys():
            identities.append((g[a] + sign * g[b], g[c]))
    checks = {
        "subtotal": (any(c in (1, 2) for _, c, _ in extras),
                     any(c in (1, 2) and v >= M and base[c] == v for _, c, v in extras)),
        "operating": (entries and 4 in g, g.get(4) in entries and g[4] >= M),
        "offset": (entries and costs, any(v >= M for v in set(entries) & costs)),
        "twice": (extras and (other or len({l for l, _, _ in extras}) > 1),
                  any(v >= M and (n > 1 or v in other) for (_, v), n in counts.items())),
        "bridge": (identities, any(abs(a-b) >= M and abs(a-b)*100 >= max(abs(a), abs(b))
                                   for a, b in identities)),
        "share": (totals and gross and gross > 0, sum(totals) >= M and 5*sum(totals) >= 2*(gross or 0)),
        "blank": (margin is not None and gross and g[3] >= 10*M,
                  margin is not None and margin >= 50 and g.get(1) == g[3] and 2 not in g),
        "cluster": (cluster is not None, cluster),
        "carry": (carry is not None, carry),
        "jump": (jump is not None, jump),
    }
    return {k for k, (ok, _) in checks.items() if ok}, {k for k, (ok, flag) in checks.items() if ok and flag}


@unittest.skipUnless((ROOT / "data/raw/national").is_dir(), "National report warehouse and earlier releases")
class National(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = p = read_js("site/national-data.js", "window.MOC_PROFILES = {};\nwindow.MOC_NATIONAL = ")
        if p["id"] == "preview":
            raise unittest.SkipTest("Release not yet built")
        cls.path = ROOT / "data/national" / p["id"]
        cls.manifest = json.loads((cls.path / "manifest.json").read_bytes())
        cls.db = db = duckdb.connect(config={"threads": "2"})
        cls.addClassCleanup(db.close)
        watch = ROOT / "data/watch" / p["inputs"]["watch"]
        for name, filename in {
            "fin": ROOT / "data/releases" / p["inputs"]["atlas"] / "reports.parquet",
            "n": ROOT / "data/raw/national/reports.parquet", "prev": watch / "screen.parquet",
            "ch": watch / "changes.parquet", "v": ROOT / "data/raw/revisions/comparisons.parquet",
            "hist": ROOT / "data/raw/revisions/archive.parquet",
        }.items():
            db.read_parquet(str(filename)).create_view(name)
        cls.rows = {}
        cls.providers = []
        for prefix in p["prefixes"]:
            page = ROOT / "site/national" / p["id"] / (prefix + ".js")
            data = read_js(page, f'window.MOC_PROFILES["{prefix}"] = ')
            for c, items in data.items():
                if not c.startswith(prefix) or len(c) != 6:
                    raise ValueError(f"Wrong shard for {c}")
                head = max(items, key=lambda r: (r["year"], r["begin"], r["report"]))
                focus = sum(r["focus"] for r in items)
                cls.providers.append([c, head["name"], head["city"], head["state"], focus,
                                      sum(bool(r["flags"]) for r in items) - focus,
                                      sum(r["disposition"] == "Included" for r in items), len(items)])
                for item in items:
                    if item["report"] in cls.rows or c != item["ccn"]:
                        raise ValueError(f"Duplicate or misplaced report {item['report']}")
                    cls.rows[item["report"]] = item

    def test_release(self):
        p = self.p
        self.assertRegex(p["id"], "^[a-f0-9]{16}$")
        self.assertEqual(self.manifest["id"], p["id"])
        for key in ("inputs", "rules", "stats"):
            self.assertEqual(self.manifest[key], p[key])
        for name, digest in p["inputs"]["files"].items():
            self.assertEqual(fingerprints(name), digest, name)
        for name, meta in self.manifest["files"].items():
            self.assertEqual(fingerprints(name), meta["sha256"], name)
            self.assertEqual((ROOT / name).stat().st_size, meta["bytes"])
        self.assertEqual((ROOT / "site/national-data.js").read_bytes(), (self.path / "national-data.js").read_bytes())
        self.assertEqual(sorted(p["providers"]), sorted(self.providers))
        self.assertEqual(p["prefixes"], sorted({row[0][:2] for row in self.providers}))
        self.assertEqual(len(set(row[0] for row in self.providers)), len(self.providers))
        self.assertEqual(set(p["prefixes"]), {q.stem for q in (ROOT / "site/national" / p["id"]).glob("*.js")})
        self.assertEqual(p["versions"], json.loads((ROOT / "config/revisions.lock.json").read_bytes()))
        self.assertEqual(p["sources"], json.loads((ROOT / "config/worksheet.lock.json").read_bytes())["editions"])
        for src in p["maine"]["outside"]["sources"]:
            if src.get("path"):
                self.assertEqual(fingerprints(src["path"]), src["sha256"])

    def test_flags_and_overlap(self):
        db, p = self.db, self.p
        old = {r[0] for r in db.sql("FROM prev SELECT report WHERE repeats OR equals_expense OR equals_other").fetchall()}
        previous = old | {r[0] for r in db.sql("SELECT report FROM prev WHERE oversized UNION SELECT report FROM ch WHERE jump OR divergence").fetchall()}
        cluster = dict(db.sql("""SELECT report, count(DISTINCT ccn) OVER (
            PARTITION BY "begin","end",gross,net,expenses,income)>1 FROM n
            WHERE gross>1000000 AND net>1000000 AND expenses>1000000 AND income IS NOT NULL""").fetchall())
        carry = dict(db.sql("""WITH a AS (SELECT * FROM n WHERE "end"-"begin" IN (364,365)
                    QUALIFY count(*) OVER (PARTITION BY ccn,year)=1)
            SELECT x.report, x.gross=y.gross AND x.net=y.net FROM a x JOIN a y
            ON x.ccn=y.ccn AND x.year=y.year+1 AND x.begin=y.end+1
            WHERE x.gross>1000000 AND x.net>1000000 AND y.net>1000000 AND y.gross>1000000""").fetchall())
        totals, tested, allowed = Counter(), Counter(), Counter()
        flagged, focus, all_ids = set(), set(), set()
        query = db.execute("""SELECT n.report,n.ccn,n.year,n.cells,n.net,n.service,f.csv_record,f.kind,f.disposition,
            abs(ch.delta)>=30 FROM n LEFT JOIN fin f ON n.report=f.report_id AND n.year=f.file_year
             AND n.ccn=f.ccn AND n.begin=f.starts AND n.end=f.ends
            LEFT JOIN ch ON ch.report=f.report_id AND ch.year=f.file_year""")
        while batch := query.fetchmany(1000):
            for rid, ccn, year, body, net, service, record, kind, disposition, jump in batch:
                row = self.rows[rid]
                all_ids.add(rid)
                self.assertEqual((ccn, year, net, service, record, kind, disposition),
                                 tuple(row[k] for k in ("ccn", "year", "net", "service", "record", "kind", "disposition")))
                cells = json.loads(body)
                margin = 100*service/net if net and net > 0 and service is not None else None
                checked, ids = evidence(cells, cluster.get(rid), carry.get(rid), jump, margin)
                self.assertEqual(sorted(checked), sorted(row["checks"]), rid)
                self.assertEqual(sorted(ids), sorted(f["id"] for f in row["flags"]), rid)
                self.assertEqual(row["focus"], bool(ids & FOCUS))
                tested.update(checked)
                totals.update(ids)
                if disposition == "Included":
                    allowed.update(ids)
                if ids:
                    flagged.add(rid)
                    for f in row["flags"]:
                        for label, value in f["cells"]:
                            if "NMRC " not in label and "ALPHA " not in label:
                                continue
                            match = re.fullmatch(r"G-(\d) L(\d+)(?:\.(\d+))? C(\d+) · (NMRC|ALPHA) (\d+)", label)
                            self.assertIsNotNone(match, label)
                            sheet, line, sub, col, member, loc = match.groups()
                            key = f"G{sheet}/{int(line):03}{sub or '00'}/{int(col):03}"
                            self.assertEqual(cells[key], [value, int(loc)], rid)
                            self.assertEqual(member, "ALPHA" if int(col) == 0 else "NMRC")
                if ids & FOCUS:
                    focus.add(rid)
        self.assertEqual(self.rows.keys(), all_ids)
        for rule in p["rules"]:
            k = rule["id"]
            self.assertEqual([tested[k], totals[k], allowed[k]], [rule["checked"], rule["count"], rule["eligible"]])
        self.assertEqual(len(p["hits"]), len(flagged))
        self.assertEqual({hit[2] for hit in p["hits"]}, flagged)
        for hit in p["hits"]:
            row = self.rows[hit[2]]
            self.assertEqual(hit[:8], [row[k] for k in ("ccn","year","report","name","state","kind","disposition","margin")])
            self.assertEqual(hit[8:], [[f["id"] for f in row["flags"]], hit[2] not in previous, row["net"], row["service"]])
        def distinct(ids):
            return len({self.rows[r]["ccn"] for r in ids})
        self.assertEqual(p["stats"], dict(reports=len(all_ids), flagged=len(flagged), focus=len(focus),
            matched=sum(r["record"] is not None for r in self.rows.values()),
            eligible=sum(r["disposition"] == "Included" for r in self.rows.values()),
            previous=len(previous), oldExact=len(old), additional=len(flagged - previous),
            newFocus=len(focus - previous), moreExact=len(focus - old), union=len(previous | flagged),
            distinct=distinct(flagged), focusCCNs=distinct(focus), newCCNs=distinct(flagged - previous),
            unmatched=sum(self.rows[r]["record"] is None for r in flagged)))

    def test_archive_links(self):
        db, p = self.db, self.p
        urls = {e["year"]: e["url"] for e in p["versions"]["editions"]}
        seen, changed = set(), set()
        for rid, prev, c, y, net, inc, status, start, end, revised in db.sql("""
            SELECT report,old_report,ccn,old_year,old_net,old_income,old_status,"begin","end",financial_changed
            FROM v WHERE match='paired'""").fetchall():
            row = self.rows[rid]
            seen.add(rid)
            self.assertEqual([row[k] for k in ("ccn","begin","end")], [c, str(start), str(end)])
            self.assertEqual([row["revision"][k] for k in ("report","url","net","income","status","changed")],
                             [prev, urls[y], net, inc, status, revised])
            if revised and y <= 2021:
                changed.add(rid)
        self.assertEqual(seen, {k for k, r in self.rows.items() if r["revision"]})
        self.assertEqual(changed, {r[2] for r in p["changed"]})
        self.assertEqual(len(changed), len(p["changed"]))

    def test_all_map_scenarios(self):
        db = self.db
        focused = {k for k, r in self.rows.items() if r["focus"]}
        flagged = {k for k, r in self.rows.items() if r["flags"]}
        ref = read_js("site/release.js", "window.MOC_RELEASE = ")
        groups = defaultdict(lambda: [0, *[[0] * 7 for _ in range(5)]])
        rows = db.sql("""SELECT f.file_year,f.kind,f.state,f.report_id,f.service_income,f.revenue,f.net_income,
                v.old_service,v.old_net,v.old_income,v.old_expenses
            FROM fin f LEFT JOIN v ON f.file_year=v.year AND f.report_id=v.report AND f.ccn=v.ccn
            AND f.starts=v.begin AND f.ends=v.end AND v.match='paired' WHERE f.disposition='Included'""")
        def values(service, revenue, income):
            return (1, service < 0, income < 0, service < 0 < income, service, revenue, income)
        for y, kind, state, key, s, n, i, os, on, oi, oe in rows.fetchall():
            curr = values(s, n, i)
            both = y <= 2021 and None not in (os, on, oi, oe) and on > 0 and on-oe == os
            for area in (state, "US"):
                g = groups[y, kind, area]
                g[0] += key in self.rows
                for j, a in enumerate((curr, key not in focused and curr, key not in flagged and curr,
                                       both and curr, both and values(os, on, oi)), 1):
                    if a:
                        g[j] = [x + z for x, z in zip(g[j], a, strict=True)]
        self.assertEqual(len(self.p["map"]), len(groups))
        for year, kind, state, *vectors in self.p["map"]:
            self.assertEqual(groups.pop((year, kind, state)), vectors, (year, kind, state))
            self.assertEqual(vectors[1][:4], ref["series"][kind][str(year)][state])
            if (year, kind, state) == (2022, "STH", "ME"):
                self.assertEqual(vectors[1], self.p["maine"]["base"])
        self.assertFalse(groups)

    def test_case_locators(self):
        db = self.db
        def get(rid):
            ccn, y, raw = db.execute("SELECT ccn,year,cells FROM n WHERE report=?", [rid]).fetchone()
            self.assertEqual((self.rows[rid]["ccn"], self.rows[rid]["year"]), (ccn, y))
            return json.loads(raw)
        me = self.p["maine"]
        src = get("800403")
        amount = src["G2/02702/001"][0]
        self.assertEqual(src["G2/01800/001"][0], amount)
        self.assertNotIn("G2/02702/000", src)
        self.assertEqual(amount, me["amount"])
        self.assertEqual(me["case"]["gross"] - amount, me["outside"]["figures"]["gross"])
        self.assertEqual(me["case"]["net"] - amount + 1, me["outside"]["figures"]["patient"])
        self.assertEqual(me["case"]["income"] - amount + 3, me["outside"]["figures"]["income"])
        for k, v in me["case"].items():
            self.assertEqual(me["illustration"][k], v if k == "expenses" else v-amount)
        self.assertEqual(me["test"], [17,17,13,4,-1111667520,5604656562,-314580332])
        self.assertEqual(me["omit"], [16,16,12,4,-918372330,4734489820,-234177279])
        ny = self.p["nassau"]
        self.assertEqual((ny["report"], ny["revision"]["report"]), ("813015","719990"))
        self.assertEqual(ny["allowances"], 3028142348)
        self.assertIsNone(ny["revision"]["allowances"])
        self.assertEqual(ny["case"]["service"] - ny["revision"]["service"], -ny["allowances"])
        self.assertTrue(ny["revision"]["flip"])
        self.assertEqual(db.sql("""SELECT ccn,status,gross,allowances,net,service,service_row FROM hist
            WHERE report='719990'""").fetchone(), ("330198","1",3636174833,None,3636174833,2979588292,6174951))
        for rid, expected in (("605672",28485425),("639627",16454575),("663909",19056375)):
            r = get(rid)
            self.assertEqual(self.rows[rid]["ccn"], "191326")
            self.assertEqual(r["G2/02701/002"][0], expected)
            self.assertEqual(r["G3/02703/001"][0], expected)
            self.assertIn("offset", {x["id"] for x in self.rows[rid]["flags"]})
        paths = {e["year"]: e["path"] for e in self.p["sources"]}
        archived = next(e["path"] for e in self.p["versions"]["editions"] if e["year"] == 2021)
        cases = [(paths[2022], "800403", ["G2/01800/001","G2/02702/001","G3/00300/001"]),
                 (paths[2015], "605672", ["G2/02701/002","G3/02703/001"]),
                 (paths[2021], "813015", ["G3/00200/001","G3/00500/001"]),
                 (archived, "719990", ["G3/00500/001"])]
        for path, rid, keys in cases:
            cells = get(rid) if rid != "719990" else {"G3/00500/001": [2979588292,6174951]}
            expected = {}
            for k in keys:
                sheet, line, col = k.split("/")
                value, loc = cells[k]
                expected[loc] = [rid, sheet+"00000", line, col+"00", str(value)]
            self.assertEqual(dict(physical_lines(path, expected)), expected)
