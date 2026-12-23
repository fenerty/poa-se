"""Exercise the actual dashboard URL generator and its SQL on public Parquet.

These tests use Node for the site code and DuckDB for independent execution.
Browser tests additionally cover the Wasm worker, controls, and navigation.
"""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

import duckdb

from pipeline import public_warehouse as public


ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
SCRIPT = """
global.window = global;
require("./site/workspace-files.js");
require("./site/financial-release.js");
const fs = require("node:fs");
require("node:vm").runInThisContext(fs.readFileSync("site/warehouse-metrics.js","utf8"));
const requests = JSON.parse(fs.readFileSync(0,"utf8"));
const routes = requests.map(fields => warehouseMetric(new URLSearchParams(fields)));
process.stdout.write(JSON.stringify({macro:warehouseMetric.marginMacro(),routes}));
"""


def generate(requests):
    """Run the same fixed scripts as the browser. Only parameters are data."""
    result = subprocess.run([NODE, "-e", SCRIPT], cwd=ROOT, input=json.dumps(requests),
                            encoding="utf-8", capture_output=True, check=True)
    return json.loads(result.stdout)


def view(name):
    script = (ROOT / "site" / f"{name}-release.js").read_text(encoding="utf-8")
    return json.loads(script.split(" = ", 1)[1].strip().removesuffix(";"))["view"]


def finance(key, **extra):
    return dict(step="dashboard", metric=key, region="ME", year=2022, kind="STH", **extra)


@unittest.skipUnless(NODE, "Requires Node to run the browser generator")
class QuerySources(unittest.TestCase):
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
