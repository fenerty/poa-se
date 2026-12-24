"""Exercise the actual dashboard URL generator and its SQL on public Parquet.

These tests use Node for the site code, DuckDB for hosted SQL, and SQLite
for the portable edition's fiscal-year study.
Browser tests additionally cover the Wasm worker, controls, and navigation.
"""
from contextlib import closing
from itertools import product
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import unittest

import duckdb

from pipeline import catalog, public_warehouse as public, study_replay


ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
SCRIPT = """
global.window = global;
require("./site/workspace-files.js");
require("./site/financial-release.js");
const fs = require("node:fs");
require("node:vm").runInThisContext(fs.readFileSync("site/state-mix.js","utf8"));
require("node:vm").runInThisContext(fs.readFileSync("site/warehouse-metrics.js","utf8"));
require("node:vm").runInThisContext(fs.readFileSync("site/offline-metrics.js","utf8"));
const requests = JSON.parse(fs.readFileSync(0,"utf8"));
const generator = process.argv[1] === "offline" ? metricQuery : warehouseMetric;
const routes = requests.map(fields => generator(new URLSearchParams(fields)));
process.stdout.write(JSON.stringify({macro:warehouseMetric.marginMacro(),routes}));
"""


def generate(requests, *, offline=False):
    """Run the same fixed scripts as the browser. Only parameters are data."""
    result = subprocess.run([NODE, "-e", SCRIPT, "offline" if offline else "hosted"],
                            cwd=ROOT, input=json.dumps(requests),
                            encoding="utf-8", capture_output=True, check=True)
    return json.loads(result.stdout)


def view(name):
    script = (ROOT / "site" / f"{name}-release.js").read_text(encoding="utf-8")
    return json.loads(script.split(" = ", 1)[1].strip().removesuffix(";"))["view"]


def finance(key, **extra):
    return dict(step="dashboard", metric=key, region="ME", year=2022, kind="STH", **extra)


DETAILS = ("low_mean", "high_mean", "gap", "low_cases", "high_cases",
           "low_hospitals", "high_hospitals", "low_margin", "high_margin")
YEAR_GAPS = ("hospital_gap", "hospital_common", "hospital_mix", "stay_gap", "stay_common", "stay_mix")
YEAR_COUNTS = ("hospitals", "stays", "states", "common_states", "common_hospitals", "common_stays", "positive_states")


def annual(**options):
    return {"from": "claims", "step": "research", "scope": "years", "period": "FY",
            "year": 2014, "cutoff": 100, "metric": "stay_mix", **options}


def replay(**options):
    return {"from": "claims", "step": "research", "scope": "replay", "period": "FY",
            "metric": "round_first", "cutoff": 101, "weighting": "hospital", "cohort": "all",
            **options}


def state_mix(**options):
    return replay(**{"metric": "same_mix", "cohort": "aligned", "weighting": "stay", **options})


def check_state_mix(test, db, *, offline=False):
    """Compare both SQL dialects with sums grouped by state in decimal dollars.

    In each edition the eligible states can change with the cutoff. Check
    both denominators, including the hospital stays lost to that restriction.
    """
    expected = {
        ("FY", 25): (772.97, 1700.34, 18, 722, 61178, 15),
        ("FY", 100): (516.46, 610.14, 31, 8960, 68234, 24),
        ("FY", 225): (-86.67, 108.07, 29, 26045, 51273, 19),
        ("FY", 250): (-182.81, -18.00, 29, 29798, 47520, 19),
        ("CY", 100): (954.64, 744.35, 40, 23163, 157801, 32),
        ("CY", 225): (506.29, 489.13, 39, 72445, 107710, 27),
    }
    columns = ["common_gap", "same_mix", "common_states", "low_cases", "high_cases", "positive_states"]
    requests = [state_mix(period=p, cutoff=n, metric=m)
                for (p, n), m in product(expected, columns[:2]) if not offline or p == "FY"]
    routes = generate(requests, offline=offline)["routes"]
    for params, route in zip(requests, routes, strict=True):
        with test.subTest(**params):
            values = dict(zip(columns, expected[params["period"], params["cutoff"]], strict=True))
            key = params["metric"]
            order = [key] + [k for k in columns if k != key]
            test.assertNotIn("source", route)  # This extension has no original study expression.
            query = db.execute(route["sql"])
            test.assertEqual([col[0] for col in query.description], order)
            test.assertEqual(query.fetchall(), [tuple(values[k] for k in order)])


def check_replay(test, db, *, offline=False):
    """Compare queries over individual hospitals with the slider's aggregate data."""
    payload = (ROOT / study_replay.OUTPUT).read_bytes()
    bins = json.loads(payload[len(study_replay.PREFIX):-2])["bins"]
    periods = ("FY",) if offline else ("FY", "CY")
    requests = [replay(period=p, cohort=c, weighting=w, cutoff=n, metric=m)
                for p, c, w, n, m in product(periods, ("all", "aligned"), ("hospital", "stay"),
                                             (25, 99, 100, 101, 250), ("round_first", "unrounded"))]
    # Each additional clickable number should appear only once, in column one.
    requests.extend(replay(metric=key) for key in DETAILS[:-2])
    routes = generate(requests, offline=offline)["routes"]
    for params, route in zip(requests, routes, strict=True):
        with test.subTest(**params):
            rows = bins[params["period"]][params["cohort"]]
            result = study_replay.replay(rows, params["cutoff"], params["weighting"])
            for key in ("unrounded", "low_mean", "high_mean", "gap"):
                result[key] = round(result[key], 2)
            key = params["metric"]
            columns = [key] + [k for k in DETAILS if k != key]
            query = db.execute(route["sql"])
            test.assertEqual([col[0] for col in query.description], columns)
            test.assertEqual(query.fetchall(), [tuple(result[k] for k in columns)])
            path, focus, _, _ = route["source"]
            test.assertIn(key, (ROOT / path).read_text(encoding="utf-8").splitlines()[focus - 1])


@unittest.skipUnless(NODE, "Requires Node to run the browser generator")
class QuerySources(unittest.TestCase):
    def test_annual_study_only_accepts_the_fixed_editions_and_comparison(self):
        invalid = [annual(period="FY", year=n) for n in (2010, 2018, "02014", "2014 OR TRUE", "")]
        invalid += [annual(period="CY", year=n) for n in (2012, 2025, "2014.0")]
        invalid += [annual(period="fy"), annual(metric="gap"), annual(metric="stay_mix; SELECT 1"),
                    annual(cohort="aligned"), annual(weighting="stay"), annual(cutoff=99),
                    annual(cutoff="0100"), annual(scope="replay"), annual(**{"from": "financial"})]
        self.assertEqual(generate(invalid)["routes"], [None] * len(invalid))
        self.assertEqual(generate([annual(), annual(period="CY")], offline=True)["routes"], [None, None])

    def test_state_mix_requires_matching_reports_and_discharge_weights(self):
        invalid = [state_mix(cohort="all"), state_mix(weighting="hospital"),
                   state_mix(period="2014"), state_mix(scope="other"), state_mix(cutoff=24),
                   state_mix(cutoff="025"), state_mix(cutoff=251), state_mix(metric="same_mix; SELECT 1"),
                   state_mix(**{"from": "financial"})]
        self.assertEqual(generate(invalid)["routes"], [None] * len(invalid))
        invalid.append(state_mix(period="CY"))
        self.assertEqual(generate(invalid, offline=True)["routes"], [None] * len(invalid))

    def test_replay_limits_and_model_bodies(self):
        invalid = [replay(cutoff=n) for n in (24, 251, "025", "1e2", "99 OR TRUE", 99.5, "")]
        invalid.extend([replay(scope="other"), replay(period="2014"), replay(weighting="provider"),
                        replay(cohort="all' OR TRUE --"), replay(metric="gap; SELECT 1"),
                        replay(**{"from": "national"})])
        self.assertEqual(generate(invalid)["routes"], [None] * len(invalid))
        invalid.append(replay(period="CY"))
        self.assertEqual(generate(invalid, offline=True)["routes"], [None] * len(invalid))
        body = (ROOT / "warehouse/inpatient_research.sql").read_text(encoding="utf-8")
        groups = body.split("CREATE TABLE inpatient_results AS\n")[1].split(";")[0]
        outcomes = body.split("CREATE TABLE inpatient_sensitivity AS\n")[1].split(";")[0]
        cutoffs = (99, 100, 101)
        routes = generate([replay(cutoff=n) for n in cutoffs])["routes"]
        for n, route in zip(cutoffs, routes, strict=True):
            expected = groups.replace("(99),(100)", "(99),(100),(101)") if n == 101 else groups
            self.assertIn("FROM warehouse.inpatient_study", route["sql"])
            self.assertIn(expected, route["sql"])
            self.assertIn(outcomes, route["sql"])

    def test_portable_study_uses_fiscal_snapshot(self):
        payload = (ROOT / catalog.OUTPUT).read_bytes()
        tables = json.loads(payload[len(catalog.PREFIX):-2])["tables"]
        study, = (t for t in tables if t["name"] == "inpatient_study" and t["schema"] == "silver")
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("ATTACH ':memory:' AS silver")
            db.execute("""CREATE TABLE silver.inpatient_study (
                ccn TEXT, state TEXT, discharges INTEGER, avg_medicare REAL, avg_charge REAL,
                report_id TEXT, revenue INTEGER, service_income INTEGER, source_row INTEGER, csv_row INTEGER)""")
            db.executemany("INSERT INTO silver.inpatient_study VALUES (?,?,?,?,?,?,?,?,?,?)", study["rows"])
            db.execute("PRAGMA query_only=ON")
            check_replay(self, db, offline=True)
            check_state_mix(self, db, offline=True)

    def test_invalid_links_cannot_supply_sql_or_change_scope(self):
        requests = [
            finance("service_income; SELECT 1"),
            finance("service_income", scope="selected", report="000000"),
            finance("service_income", scope="others", report="800403' OR TRUE --"),
            {**finance("revenue"), "region": "ME' OR TRUE --"},
            {**finance("expense"), "kind": "CAH", "region": "DC", "year": "2023"},
            {**finance("expense"), "from": "national"},
            dict(step="decision", metric="expense", scenario="unknown"),
            dict(step="decision", metric="revenue", scope="ranking", scenario="omit_report", report="800403"),
            dict(step="decision", metric="revenue", scope="ranking", scenario="count_once", report="1' OR TRUE --"),
            dict(step="coverage", metric="net_gap", year="2024 OR TRUE"),
            dict(step="coverage", metric="discharges", year=2012),
            dict(step="research", metric="round_first", period="2014",
                 weighting="stay", cohort="all", cutoff=100),
        ]
        self.assertEqual(generate(requests)["routes"], [None] * len(requests))

    def test_source_pointer_and_verbatim_body(self):
        requests = [finance("pooled_margin"), finance("revenue", scope="selected", report="800403"),
                    dict(step="decision", metric="service_losses", scenario="count_once"),
                    dict(step="coverage", metric="net_gap", year=2015),
                    dict(step="research", metric="round_first", weighting="stay", cohort="all", cutoff=99)]
        bundle = generate(requests)
        gold = (ROOT / "warehouse/financial_gold.sql").read_text(encoding="utf-8")
        self.assertIn(bundle["macro"], gold)
        self.assertIn("period = 'FY'", bundle["routes"][-1]["sql"])  # Legacy fiscal links.
        for request, record in zip(requests, bundle["routes"]):
            path, focus, start, end = record["source"]
            lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
            self.assertIn(request["metric"], lines[focus-1])
            body = "\n".join(lines[start-1:end]).removesuffix(";").removesuffix('""")')
            self.assertIn(body, record["sql"])
            self.assertLess(len(record["sql"]), 16000)
            self.assertTrue(record["table"].startswith("warehouse."))


@unittest.skipUnless(NODE and (public.HOME / "manifest.json").is_file(), "Needs Node and public Parquet")
class DashboardValues(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.financial = view("financial")
        cls.inpatient = view("inpatient")
        cls.db = cls.enterClassContext(duckdb.connect())
        cls.db.execute("CREATE SCHEMA warehouse; SET schema='warehouse'; SET threads=2")
        for table in json.loads(public.assets()["manifest.json"])["tables"]:
            parts = [str(public.HOME / f["name"]) for f in table["files"]]
            cls.db.read_parquet(parts).create_view(table["name"])
        cls.db.execute(generate([])["macro"])

    def test_outpatient_controls_and_suppression(self):
        # Compare the dashboard's JavaScript calculations against executable
        # browser SQL on the actual public Parquet for every supported control.
        js = """
        global.window=global;
        const vm=require("node:vm"), fs=require("node:fs");
        for (const file of ["outpatient-data","study-replay","outpatient"])
          vm.runInThisContext(fs.readFileSync("site/"+file+".js","utf8"));
        const results=[];
        for (let careYear=2018;careYear<=2024;careYear++)
          for (const careSource of [0,1]) for (const careExtra of [0,1]) {
            if (!careSource && careYear<2020 && careExtra) continue;
            results.push([careYear,careSource,careExtra,outpatient.estimate({careYear,careSource,careExtra})]);
          }
        process.stdout.write(JSON.stringify(results));
        """
        combos = json.loads(subprocess.check_output([NODE, "-e", js], cwd=ROOT))
        self.assertEqual(len(combos), 26)
        requests, expected = [], []
        for year, source, expanded, values in combos:
            args = {"from": "claims", "step": "research", "scope": "psps" if source else "settings",
                    "year": year, "scenario": "expanded" if expanded else "base"}
            for key, value in values.items():
                requests.append(dict(args, metric=key))
                expected.append((key, value))
        for query, (key, value) in zip(generate(requests)["routes"], expected, strict=True):
            result = self.db.sql(query["sql"])
            self.assertEqual(result.columns[0], key)
            row, = result.fetchall()
            self.assertEqual(row[0], value, query["sql"])
        invalid = [dict(requests[0], **changes) for changes in
                   (dict(year=2017), dict(year="2024 OR TRUE"), dict(scenario="expanded"),
                    dict(scenario="other"), dict(metric="centers"), dict(metric="foo"))]
        self.assertEqual(generate(invalid)["routes"], [None] * len(invalid))

    def test_hosted_study_uses_public_parquet(self):
        check_replay(self, self.db)
        check_state_mix(self, self.db)

    def test_annual_gaps_against_independent_decimal_projection(self):
        # Check every displayed figure against the public service partitions.
        # FY and CY 2014 share a label but never the same provider file.
        payload = (ROOT / "site/study-years-data.js").read_text(encoding="utf-8")
        rows = json.loads(payload.split(" = ", 1)[1].strip().removesuffix(";"))["rows"]
        editions = {(p, y) for p, years in (("FY", range(2011, 2018)), ("CY", range(2013, 2025))) for y in years}
        self.assertEqual({(row["period"], row["year"]) for row in rows}, editions)
        self.assertEqual(len(rows), len(editions))
        requests = [annual(period=r["period"], year=r["year"], metric=key) for r, key in product(rows, YEAR_GAPS)]
        routes = generate(requests)["routes"]
        for (row, key), route in zip(product(rows, YEAR_GAPS), routes, strict=True):
            with self.subTest(period=row["period"], year=row["year"], key=key):
                fiscal = row["period"] == "FY"
                table = "warehouse.claims_legacy_service" if fiscal else "warehouse.inpatient_service"
                partition = "fiscal_year" if fiscal else "year"
                self.assertEqual(route["table"], table)
                self.assertNotIn("source", route)
                self.assertIn(f"WHERE {partition} = {row['year']} AND drg = '470'", route["sql"])
                columns = [key, *(k for k in YEAR_GAPS if k != key), *YEAR_COUNTS]
                result = self.db.sql(route["sql"])
                self.assertEqual(result.columns, columns)
                self.assertEqual(result.fetchall(), [tuple(row[c] for c in columns)])

    def check_metrics(self, cases):
        output = generate([params for params, _ in cases])
        for (params, expected), result in zip(cases, output["routes"], strict=True):
            with self.subTest(**params):
                data = self.db.sql(result["sql"])
                key = params["metric"]
                self.assertEqual(data.columns[0], "margin_pct" if key == "pooled_margin" else key)
                self.assertEqual(data.fetchall(), [expected])

    def test_finance(self):
        # Rebuild all 1,372 groups from the underlying filings in one pass.
        sample = generate([finance("revenue")])["routes"][0]["sql"]
        model = sample.rsplit("\nSELECT ", 1)[0]
        data = self.db.sql(model + "\nSELECT * FROM dashboard ORDER BY file_year, kind, region")
        self.assertEqual([dict(zip(data.columns, row)) for row in data.fetchall()], self.financial["dashboard"])
        cases = [(finance("revenue"), (6783996949,)), (finance("service_losses"), (16, 17)),
                 (dict(step="dashboard", metric="service_income", region="US", year=2024, kind="STH"),
                  (-35534521364,)),
                 (dict(step="dashboard", metric="pooled_margin", region="PA", year=2019, kind="CAH"),
                  (-3.42,))]
        for filing in self.financial["maine"]:
            report = filing["report_id"]
            for key in ("revenue", "expense", "service_income"):
                cases.append((finance(key, scope="selected", report=report), (filing[key],)))
            cases.append((finance("service_income", scope="others", report=report),
                          (67672867 - filing["service_income"],)))
        self.check_metrics(cases)

    def test_scenarios(self):
        cases = []
        for row in self.financial["scenarios"]:
            for key in ("revenue", "expense", "service_income", "pooled_margin", "service_losses"):
                expected = (row[key],)
                if key == "pooled_margin":
                    expected = (round(row[key] * 100, 2),)
                if key == "service_losses":
                    expected = (row[key], row["reports"])
                cases.append((dict(step="decision", metric=key, scenario=row["scenario"]), expected))
        self.check_metrics(cases)

    def test_simulator_keeps_ranking_and_margin_populations_separate(self):
        cases = {
            "as_filed": (1.00, "Eastern Maine", 1, 2049507129, 10, 17),
            "count_once": (-19.83, "Maine Medical Center", 2, 870166742, 10, 17),
            "omit_report": (-19.40, "Maine Medical Center", None, None, 9, 16),
        }
        self.check_metrics([(dict(step="decision", metric="pooled_margin", scenario=scenario,
                                  scope="simulation"), row) for scenario, row in cases.items()])
        # A filter before the window would incorrectly put everyone first.
        checks = []
        for scenario in cases:
            ordered = []
            for row in self.financial["ranking"]:
                bangor = row["atlas_id"] == "800403"
                if bangor and scenario == "omit_report":
                    continue
                reduction = 1179340387 if bangor and scenario == "count_once" else 0
                ordered.append((row["published_revenue"] - reduction, row))
            for rank, (amount, row) in enumerate(sorted(ordered, reverse=True), 1):
                checks.append((dict(step="decision", metric="revenue", scenario=scenario,
                                    scope="ranking", report=row["atlas_id"]),
                               (amount, row["label"], rank, row["rank"])))
        self.check_metrics(checks)

    def test_annual_totals_and_both_study_periods(self):
        cases = []
        for row in self.inpatient["years"]:
            metrics = {key: row[key] for key in ("discharges", "disclosed", "net_gap")}
            metrics["visible_pct"] = round(100 * row["disclosed"] / row["discharges"], 1)
            metrics["payment_per_discharge"] = round(row["payment_per_discharge"])
            cases.extend((dict(step="coverage", metric=k, year=row["year"]), (v,)) for k, v in metrics.items())
        for row in self.inpatient["study"]:
            params = {key: row[key] for key in ("period", "cutoff", "weighting", "cohort")}
            cases.append((dict(step="research", metric="round_first", **params), (row["round_first"],)))
        self.check_metrics(cases)
