"""Reconcile the browser's SQL tables without requiring the private warehouse."""
from contextlib import closing
import json
import sqlite3
import unittest

from pipeline import catalog


class CatalogReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = [catalog.OUTPUT, "site/financial-release.js", "site/claims-release.js", "site/inpatient-release.js"]
        cls.assets = {path: (catalog.ROOT / path).read_bytes() for path in paths}
        cls.release = catalog.verify_public(cls.assets)
        cls.raw = cls.assets[catalog.OUTPUT]
        cls.data = json.loads(cls.raw[len(catalog.PREFIX):-2])
        cls.db = cls.enterClassContext(closing(sqlite3.connect(":memory:")))
        # Recreate the browser's attached databases and bind values as data.
        for schema in ("bronze", "silver", "gold"):
            cls.db.execute(f"ATTACH ':memory:' AS {schema}")
        for table in cls.data["tables"]:
            name = table["schema"] + "." + table["name"]
            fields = [f'"{col}" {kind}' for col, kind, _ in table["columns"]]
            cls.db.execute(f"CREATE TABLE {name} ({','.join(fields)})")
            parameters = ",".join("?" for _ in fields)
            cls.db.executemany(f"INSERT INTO {name} VALUES ({parameters})", table["rows"])
        cls.db.execute("PRAGMA query_only=ON")

    def test_public_manifest_and_controls(self):
        self.assertTrue(self.raw.startswith(catalog.PREFIX) and self.raw.endswith(b";\n"))
        self.assertNotIn(b"<", self.raw)
        self.assertEqual(self.data["release"], self.release)
        names = {f"{t['schema']}.{t['name']}" for t in self.data["tables"]}
        self.assertEqual(len(names), 9)
        for table in self.data["tables"]:
            self.assertTrue(set(table["parents"]) <= names)
            self.assertTrue((catalog.ROOT / "site" / table["href"]).is_file())
            self.assertTrue(table["rows"])
            for name, kind, note in table["columns"]:
                self.assertRegex(name, r"^[a-z][a-z0-9_]*$")
                self.assertIn(kind, {"TEXT", "INTEGER", "REAL"})
                self.assertTrue(note)
        for path in self.assets:
            with self.subTest(path=path), self.assertRaises(ValueError):
                catalog.verify_public({**self.assets, path: self.assets[path] + b"!"})

    def test_provider_years_and_missing_payments(self):
        # Keep every stay for volume, then narrow both sides of the payment ratio.
        result = self.db.execute("""SELECT year, count(*), count(DISTINCT ccn), sum(discharges),
            sum(visible_cases), sum(medicare), count(*)-count(medicare),
            sum(CASE WHEN medicare IS NOT NULL THEN discharges END),
            sum(detail_status='review'), count(report_id)
            FROM silver.inpatient_provider GROUP BY year ORDER BY year""").fetchall()
        history = catalog.inpatient_receipt.decode(self.assets["site/inpatient-release.js"])
        self.assertEqual(len(result), 12)
        for row, year in zip(result, history["view"]["years"], strict=True):
            self.assertEqual(row, tuple(year[k] for k in (
                "year", "providers", "providers", "discharges", "disclosed", "medicare",
                "missing_payments", "priced_cases", "review", "aligned")))
            self.assertEqual(self.db.execute("""SELECT payment_per_discharge FROM gold.inpatient_year
                WHERE year=?""", (row[0],)).fetchone(), (row[5] / row[7],))
        self.assertEqual(self.db.execute("""SELECT count(*), min(length(ccn)), max(length(ccn)),
            sum(discharges), sum(detail_status='review'), count(*)-count(medicare),
            sum((fiscal_status='aligned') != (report_id IS NOT NULL))
            FROM silver.inpatient_provider""").fetchone(), (38594, 6, 6, 102841783, 4, 20, 0))
        # A name change must not turn this one provider into two time series.
        self.assertEqual(self.db.execute("""SELECT count(*), count(DISTINCT hospital),
            count(DISTINCT lower(city)) FROM silver.inpatient_provider
            WHERE ccn='200033'""").fetchone(), (12, 2, 1))

    def test_calendar_join_preserves_counts_and_dollars(self):
        joined = """FROM silver.inpatient_provider p
            LEFT JOIN silver.aligned_reports r USING(year, ccn, report_id)"""
        for measures, source in [
            ("count(*), sum(discharges), sum(medicare), sum(total_payment), sum(charges)",
             "silver.inpatient_provider"),
            ("count(starts), sum(revenue), sum(expense), sum(service_income), sum(title_xviii)",
             "silver.aligned_reports"),
        ]:
            before = self.db.execute(f"SELECT {measures} FROM {source}").fetchone()
            self.assertEqual(self.db.execute(f"SELECT {measures} {joined}").fetchone(), before)
        self.assertEqual(self.db.execute(f"""SELECT count(DISTINCT r.report_id),
            sum(starts=year||'-01-01' AND ends=year||'-12-31'), count(title_xviii)
            {joined}""").fetchone(), (14825, 14825, 14822))

    def test_maine_matching_scope_and_revenue_checks(self):
        # A duplicated measure across worksheet coordinates cannot be summed
        # as though those coordinates were separate hospital observations.
        self.assertEqual(self.db.execute("""SELECT worksheet_status, count(*), count(c.report_id)
            FROM silver.maine_reports LEFT JOIN
            (SELECT DISTINCT report_id FROM bronze.worksheet_cells) c USING(report_id)
            GROUP BY worksheet_status ORDER BY worksheet_status""").fetchall(),
                         [("compare_only", 2, 0), ("exact", 15, 15)])
        amounts = self.db.execute("""SELECT source_row, amount FROM bronze.worksheet_cells
            WHERE report_id='800403' AND worksheet='G2' AND col='001'
              AND line IN ('01800','02702') ORDER BY source_row""").fetchall()
        self.assertEqual(amounts, [(7399690, 1179340387), (7399694, 1179340387)])
        self.assertEqual(self.db.execute("""SELECT report_id, published_revenue-state_revenue
            FROM gold.financial_ranking WHERE state_revenue IS NOT NULL ORDER BY rank""").fetchall(),
                         [("800403", amounts[0][1]-1), ("791705", 179537098)])
        for scenario, count, revenue, income, margin in self.db.execute("""SELECT scenario, reports,
                revenue, service_income, pooled_margin FROM gold.financial_maine"""):
            adjustment = amounts[0][1] if scenario == "count_once" else 0
            totals = self.db.execute("""SELECT count(*), sum(revenue)-?, sum(service_income)-?
                FROM silver.maine_reports WHERE report_id!='800403' OR ?!='omit_report'""",
                (adjustment, adjustment, scenario)).fetchone()
            self.assertEqual(totals, (count, revenue, income))
            self.assertAlmostEqual(margin, income / revenue)

    def test_fiscal_research_under_both_weightings(self):
        self.assertEqual(self.db.execute("""SELECT count(*), count(DISTINCT ccn), sum(discharges),
            count(report_id), sum(discharges=100) FROM silver.inpatient_study""").fetchone(),
                         (2702, 2702, 458259, 428, 11))
        for cohort, cutoff, weighting, expected in self.db.execute("""SELECT cohort, cutoff, weighting, round_first
                FROM gold.inpatient_sensitivity"""):
            high, low = self.db.execute("""SELECT sum(discharges), avg(avg_medicare),
                sum(avg_medicare*discharges) / sum(discharges) FROM silver.inpatient_study
                WHERE ?='all' OR report_id IS NOT NULL GROUP BY discharges<=? ORDER BY discharges<=?""",
                (cohort, cutoff, cutoff)).fetchall()
            column = 1 if weighting == "hospital" else 2
            self.assertEqual(round(low[column]-high[column])*low[0], expected)

    def test_full_warehouse_replay(self):
        if not (catalog.ROOT / "data/inpatient" / self.release).is_dir():
            self.skipTest("Requires retained local Parquet products")
        self.assertEqual(catalog.build(), self.raw)
