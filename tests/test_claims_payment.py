"""Provider pairing, audit scenario isolation and source-level IPPS controls."""
from decimal import Decimal as D
import json
import unittest

import duckdb

from pipeline import claims_payment as payment


class PaymentGrainTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(duckdb.connect())
        payment._tables(self.db)
        # Deliberately artificial rates. The prior year and different snapshot
        # must never fill in missing rows or expand the model population.
        self.db.execute("""
            INSERT INTO claims_rule (rate_fy,audit_ccn,audit_estimate,initial_index,
                                      corrected_index,counterfactual_index,labor_rate,capital_per_weight)
            VALUES (2019,'030024',1000,1.01,1.05,1.06,1000,2);
            INSERT INTO claims_rates (ccn,rate_fy,edition,geography,designation,effective_area,
                                      redesignated,area_floor,wage_index)
            SELECT ccn,2019,edition,geo,area,coalesce(area,geo),area IS NOT NULL,TRUE,
                   CASE WHEN edition='FR' THEN 1.01 ELSE rate END
            FROM (VALUES ('030024','38060','03',1.05), ('030001','38060',NULL,1.05),
                         ('030002','38060',NULL,1.11), ('030003','38060',NULL,1.05),
                         ('030004','38060',NULL,1.05)) r(ccn,geo,area,rate)
            CROSS JOIN (VALUES ('FR'),('CN')) e(edition);
            INSERT INTO claims_volume (ccn,rate_fy,volume_fy,volume_as_of,cases,tacmiv36,tacmiv35)
            VALUES ('030024',2019,2017,'2018-03',10,2,1), ('030001',2019,2017,'2018-03',20,3,2),
                   ('030002',2019,2017,'2018-03',10,2,1), ('030003',2019,2016,'2017-03',55,1,1),
                   ('030004',2019,2017,'2018-04',99,1,1), ('030024',2019,2016,'2017-03',77,1,1)
        """)
        self.db.execute(payment.SQL.read_text("utf-8"))

    def test_unmatched_and_outside_floor(self):
        observed = self.db.execute("""
            SELECT ccn, decision, cases, category, counterfactual_index, modeled_base
            FROM claims_payment ORDER BY ccn""").fetchall()
        self.assertEqual(observed, [
            ("030001", "modeled", 20, "urban_floor", D("1.06"), 720),
            ("030002", "off_floor", 10, None, None, None),
            ("030003", "no_impact", None, None, None, None),
            ("030004", "no_impact", None, None, None, None),
            ("030024", "modeled", 10, "redesignated_rural", D("1.06"), 240),
        ])

    def test_only_exposure_weights_change(self):
        rows = self.db.execute("""
            SELECT scenario, hospitals, cases, weighted_cases, operating, capital,
                   modeled_base, st_joseph, elsewhere, elsewhere_pct
            FROM claims_scenarios ORDER BY scenario""").fetchall()
        self.assertEqual(rows, [("audit_index", 2, 30, 80, 800, 160, 960, 240, 720, 75),
                                ("prior_grouper", 2, 30, 50, 500, 100, 600, 120, 480, 80)])

    def test_duplicate_provider_rejected(self):
        for table in ("claims_volume", "claims_rates"):
            with self.assertRaises(duckdb.ConstraintException):
                self.db.execute(f"INSERT INTO {table} SELECT * FROM {table} LIMIT 1")


@unittest.skipUnless(all((payment.ROOT / row["path"]).is_file() for row in payment.sources()),
                     "Requires pinned CMS, NBER and OIG sources")
class PaymentReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = cls.enterClassContext(duckdb.connect())
        cls.checks = payment.build(cls.db)

    def test_coverage_and_publication_reconciliation(self):
        self.assertEqual(self.checks["coverage"], {"modeled":54, "no_impact":3, "off_floor":9})
        self.assertEqual(self.checks["unmatched"], ["030118", "030126", "030135"])
        self.assertEqual(self.checks["impact_cases"], 155334)
        rows = self.db.execute("""
            SELECT edition, count(*), count_if(wage_index=rural_index), min(rural_index)
            FROM claims_rates GROUP BY edition ORDER BY edition""").fetchall()
        self.assertEqual(rows, [("CN", 66, 54, D("1.0528")), ("FR", 66, 57, D("1.0520"))])
        totals = self.db.execute("""
            SELECT category, count(*), sum(cases), round(sum(modeled_base))
            FROM claims_payment WHERE decision='modeled' GROUP BY category ORDER BY category""").fetchall()
        self.assertEqual(totals, [("geographic_rural",3,2409,152398),
                                  ("redesignated_rural",6,25957,2187318),
                                  ("urban_floor",45,118241,9180269)])
        self.assertEqual(json.loads(json.dumps(self.checks)), self.checks)

    def test_st_joseph_locator_and_case_mix(self):
        row = self.db.execute("""
            SELECT p.rate_fy, p.volume_fy, p.geography, p.designation,
                   p.table2_row, p.table3_row, p.impact_row, p.nber_row,
                   p.cases, p.tacmiv36, v.initial_tacmiv36, round(p.modeled_base,2)
            FROM claims_payment p JOIN claims_volume v USING (rate_fy,volume_fy,ccn)
            WHERE ccn='030024'""").fetchone()
        self.assertEqual(row, (2019,2017,"38060","03",111,5,107,106,5233,
                               D("2.5122"),D("2.512228076"),D("542116.05")))

    def test_both_exposure_methods_against_decimal_formula(self):
        op = D("3856.27") * (D("1.0627") - D("1.0528"))
        cap = D("459.41") * (D("1.0627")**D(".6848") - D("1.0528")**D(".6848"))
        for scenario, weight in (("audit_index",D("279360.2525")), ("prior_grouper",D("279456.2255"))):
            n, cases, weighted, operating, capital, base, share, benchmark = self.db.execute("""
                SELECT hospitals,cases,weighted_cases,operating,capital,modeled_base,elsewhere_pct,
                       audit_estimate FROM claims_scenarios WHERE scenario=?""", [scenario]).fetchone()
            self.assertEqual((n, cases, weighted, benchmark), (54, 146607, weight, 11600000))
            self.assertEqual(operating, weight*op)
            self.assertAlmostEqual(capital, weight*cap, places=14)
            self.assertAlmostEqual(base, weight*(op+cap), places=14)
            self.assertEqual(round(share,1), D("95.3"))
