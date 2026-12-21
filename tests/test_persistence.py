"""Independent checks of national signal retention, release inventory and provider scope."""
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import unittest

import duckdb

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless((ROOT / "data/raw/revisions").is_dir(), "Archived reports and screening results")
class PersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (ROOT/"site/persistence-data.js").exists():
            raise unittest.SkipTest("No persistence release selected")
        cls.js = (ROOT/"site/persistence-data.js").read_bytes()
        cls.payload = json.loads(cls.js.removeprefix(b"window.MOC_PERSISTENCE = ").removesuffix(b";\n"))
        cls.folder = ROOT/"data/persistence"/cls.payload["id"]
        cls.manifest = json.loads((cls.folder/"manifest.json").read_bytes())
        with (cls.folder/"persistence.csv").open(encoding="utf-8", newline="") as f:
            cls.csv = list(csv.DictReader(f))
        cls.db = duckdb.connect(config={"threads":1})
        cls.addClassCleanup(cls.db.close)
        cls.screen = ROOT/"data/persistence/archive-screen.csv.gz"
        cls.evidence = ROOT/"data/national"/cls.payload["inputs"]["national"]/"evidence.csv"
        cls.db.read_csv(str(cls.screen), all_varchar=True).create_view("first_checks")
        cls.db.read_csv(str(cls.evidence), all_varchar=True).create_view("last_checks")
        cls.db.read_parquet(str(ROOT/"data/raw/revisions/archive.parquet")).create_view("first_reports")
        cls.db.read_parquet(str(ROOT/"data/raw/national/reports.parquet")).create_view("last_reports")
        # Rebuild the correspondence from original period keys without comparisons.parquet.
        cls.db.execute("""
            create temp table pairs as
            with earlier as (select a.*, e.signals, e.checks_run from first_reports a
                             join first_checks e using(report)),
            later as (select b.*, e.signals, e.checks_run from last_reports b
                      join last_checks e using(report) where b.year<=2022)
            select coalesce(a.year,b.year) as year, a.report as old_report, b.report,
                   a.ccn, a."begin",a."end", a.signals as old_flags, b.signals as flags,
                   a.checks_run as old_tests, b.checks_run as tests
            from earlier a full outer join later b using(ccn,"begin","end")
        """)

    def test_inventory_and_digests(self):
        self.assertEqual(self.js, (self.folder/"persistence-data.js").read_bytes())
        self.assertEqual(self.payload["periods"], self.manifest["periods"])
        self.assertEqual(self.payload["inputs"], self.manifest["inputs"])
        for name, data in self.manifest["files"].items():
            content = (self.folder/name).read_bytes()
            self.assertEqual([len(content),sha256(content).hexdigest()],[data["bytes"],data["sha256"]])
        self.assertEqual(sha256(gzip.decompress(self.screen.read_bytes())).hexdigest(),
                         self.manifest["projection"]["decoded_sha256"])
        for name, h in self.payload["inputs"]["files"].items():
            self.assertEqual(sha256((ROOT/name).read_bytes()).hexdigest(), h)
        self.assertEqual(self.db.execute("select count(*),count(distinct report),count(distinct old_report) from pairs").fetchone(),
                         (74003,73994,67276))
        self.assertEqual((len(self.csv),len(self.payload["examples"])),(877,29))
        unique = {(r["ccn"],r["begin"],r["end"]) for r in self.csv}
        self.assertEqual(len(unique),len(self.csv))

    def test_rule_denominators_and_transitions(self):
        bounds = ((2011,2021),(2011,2020),(2021,2021),(2022,2022))
        for p, years in zip(self.payload["periods"],bounds,strict=True):
            totals = self.db.execute("""
                select count(old_report),count(report),count(*) filter (old_report is not null and report is not null),
                       count(*) filter (old_report is null), count(*) filter (report is null),
                       sum(old_report<>report)
                from pairs where year between ? and ?""",years).fetchone()
            self.assertEqual(totals,tuple(p[x] for x in ["archived","current","pairs","added","withdrawn","changed_id"]))
            self.assertEqual({r["id"] for r in p["rules"]},
                             {"cluster","share","carry","blank","subtotal","operating","offset","twice","bridge"})
            for r in p["rules"]:
                result = self.db.execute("""
                 with states as (
                     select coalesce(contains(old_flags,?),false) a, coalesce(contains(flags,?),false) b,
                            coalesce(contains(old_tests,?),false) x, coalesce(contains(tests,?),false) y,
                            old_report<>report as changed
                     from pairs where year between ? and ? and report is not null and old_report is not null)
                 select sum(a),sum(b),sum(x and y),sum(a and b),sum(a and not b and y),sum(b and not a and x),
                        sum(a and not y),sum(b and not x),sum(a and b and changed)
                 from states""",[r["id"]]*4+list(years)).fetchone()
                self.assertEqual(result,tuple(r[k] for k in ("old","current","comparable","both","cleared","appeared",
                    "old_unavailable","current_unavailable","changed_id")), (years,r["id"]))
        self.assertEqual(self.payload["periods"][3]["pairs"],57)
        self.assertEqual(self.payload["periods"][3]["current"],6069)

    def test_peer_sets_from_unfiltered_original_financials(self):
        matches = []
        for table, column in (("first_reports","old_report"),("last_reports","report")):
            rows = self.db.execute(f"""
              select a."begin",a."end",a.gross,a.net,a.expenses,a.income,a.ccn,a.report
              from {table} a where a.year<=2021 and gross>1000000 and net>1000000 and expenses>1000000
              and income is not null""").fetchall()
            groups = defaultdict(list)
            for row in rows:
                groups[row[:6]].append(row[6:])
            linked = {r[0] for r in self.db.execute(f"""
               select {column} from pairs where report is not null and old_report is not null and year<=2021""").fetchall()}
            expected = {}
            for key, members in groups.items():
                providers = sorted({ccn for ccn,_ in members})
                if len(providers)<2:
                    continue
                for ccn,rid in members:
                    if rid in linked:
                        expected[(key[0],key[1],ccn)] = (key[2:],tuple(x for x in providers if x!=ccn))
            matches.append(expected)
        old, now = matches
        self.assertEqual((len(old),len(now)),(106,100))
        self.assertTrue(now.items()<=old.items())
        self.assertEqual({(a.year,c) for a,_,c in old.keys()-now.keys()},
                         {(y,c) for y in (2019,2020,2021) for c in ("260163","261315")})
        sizes = [len({(a,b,values[0]) for (a,b,_),values in side.items()}) for side in matches]
        self.assertEqual(sizes,[49,46])
        self.assertEqual(self.payload["periods"][0]["clusters"]["same_members"],100)
        self.assertEqual(self.payload["periods"][0]["clusters"]["same_amounts"],100)

    def test_examples_and_unavailable(self):
        by_id = {v["report"]:v for v in self.payload["examples"]}
        self.assertEqual(by_id["783847"]["old_peers"],["260163"])
        self.assertEqual(by_id["783847"]["peers"],[])
        self.assertFalse(by_id["779639"]["changed_financial"])
        for r in ("761681","775083","783847"):
            q = by_id[r]
            self.assertEqual(q["expenses"]-q["old_expenses"],q["old_income"]-q["income"])
            self.assertEqual(q["old_net"],q["net"])
        self.assertIsNone(by_id["813015"]["old_allowances"])
        self.assertEqual(by_id["813015"]["allowances"],3028142348)
        for r in ("763567","787681"):
            self.assertIn("share",by_id[r]["flags"])
            self.assertNotIn("share",by_id[r]["old_checks"])
        self.assertEqual(by_id["800403"]["match"],"added")
        self.assertIsNone(by_id["800403"]["old_report"])
        self.assertEqual(Counter(r["match"] for r in self.csv),{"paired":802,"added":75})
        self.assertTrue(all("jump" not in r[k] for r in self.csv for k in ("checks","old_checks","flags","old_flags")))

    def test_focus_dollars_and_first_locator(self):
        exact = {"subtotal","operating","offset","twice","bridge"}
        shared = 0
        for r in self.csv:
            if r["match"]!="paired":
                continue
            def amounts(key):
                return {x["id"]:x["cells"][0][1] for x in json.loads(r[key]) if x["id"] in exact}
            self.assertEqual(amounts("evidence"),amounts("old_evidence"))
            shared += bool(amounts("evidence"))
        self.assertEqual(shared,13)
        self.assertEqual(shared,self.payload["periods"][0]["focus"]["same_amount"])
        loma = next(r for r in self.csv if r["report"]=="742827")
        self.assertEqual(loma["old_report"],"621835")
        self.assertIn("NMRC",json.loads(loma["old_evidence"])[0]["cells"][0][0])


if __name__=="__main__":
    unittest.main()
