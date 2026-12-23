"""Independent controls for the public Medicare provider-ZIP origin projection."""
import csv
from itertools import islice, product
import json
from math import isclose
import unittest
from zipfile import ZipFile

import duckdb

from pipeline import claims_origins as origins

ROOT = origins.ROOT
SOURCES = {r["id"]: r for r in origins.sources()}


class HiddenOriginScenarios(unittest.TestCase):
    def test_only_one_count_per_hidden_zip(self):
        # One hidden ZIP spans two eligible counties. The second has just
        # half its weight in an eligible county. Vary the two counts only.
        db = self.enterContext(duckdb.connect())
        db.execute("""
            CREATE TABLE origin_baseline AS SELECT '001234' AS ccn, 20.0::DOUBLE AS mapped_cases,
                9.0::DOUBLE AS poverty_pct, 8.0::DOUBLE AS uninsured_pct,
                5.0::DOUBLE AS unemployment_pct;
            CREATE TABLE claims_origins_zip AS SELECT * FROM (VALUES
                ('001234', '01001', true, 10), ('001234', '01002', true, 11),
                ('001234', '01003', true, 12), ('001234', '01004', false, 13)
            ) AS s(ccn, zip, suppressed, source_row);
            CREATE TABLE origin_hidden_zip AS SELECT * FROM (VALUES
                ('01001', 1.0, 0.2*6+0.8*16, 10, 4), ('01002', 0.5, 7, 9, 3),
                ('01004', 1.0, 80, 70, 60)
            ) AS z(zip, usable_share, poverty_pct, uninsured_pct, unemployment_pct);
        """)
        db.execute("""CREATE OR REPLACE TABLE origin_hidden_zip AS
            SELECT zip, usable_share::DOUBLE AS usable_share, poverty_pct::DOUBLE AS poverty_pct,
                   uninsured_pct::DOUBLE AS uninsured_pct, unemployment_pct::DOUBLE AS unemployment_pct
            FROM origin_hidden_zip""")
        self.assertEqual(origins._ranges(db), [1, 10])
        n, low, high = db.execute("""
            SELECT hidden_mapped_rows, poverty_min_pct, poverty_max_pct FROM claims_origins_summary
        """).fetchone()
        means = [(20*9 + a*(0.2*6 + 0.8*16) + b*0.5*7) / (20+a+b*0.5)
                 for a, b in product(range(1, 11), repeat=2)]
        self.assertEqual(n, 2)
        self.assertAlmostEqual(low, min(means))
        self.assertAlmostEqual(high, max(means))


@unittest.skipUnless(all((ROOT / r["path"]).is_file() for r in SOURCES.values()),
                     "Requires retained HSA, Census and county files")
class RetainedOrigins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = duckdb.connect()
        cls.addClassCleanup(cls.db.close)
        cls.checks = origins.build(cls.db)

    def test_disclosed_totals_are_conserved(self):
        self.assertEqual(json.loads(json.dumps(self.checks)), self.checks)
        self.assertEqual(self.db.sql("""
            SELECT count(*), count_if(disclosed_rows=0), count_if(mapped_cases=0),
                   count(poverty_pct), sum(disclosed_cases), sum(mapped_cases),
                   sum(unmapped_cases), sum(disclosed_days), sum(disclosed_charges)
            FROM claims_origins_summary""").fetchone(),
            (7535, 1125, 106, 6304, 13512386, 13159336, 353050, 75731467, 1209817156492))
        # The crosswalk expands rows. Sum the weighted contributions alone.
        n, expanded, allocated = self.db.sql("""
            SELECT count(DISTINCT source_row), count(*), sum(mapped_cases)
            FROM claims_origins_contributions""").fetchone()
        self.assertEqual((n, expanded), (1156701, 1573799))
        self.assertAlmostEqual(allocated, 13159336, places=5)

    def test_suppression_and_unmapped_are_distinct(self):
        self.assertEqual(self.db.sql("""
            SELECT ccn, disclosed_cases, disclosed_days, disclosed_charges, mapped_cases,
                   mapped_share, poverty_pct, poverty_min_pct, poverty_max_pct
            FROM claims_origins_summary WHERE ccn IN ('01M307','034030') ORDER BY ccn""").fetchall(),
            [("01M307", None, None, None, None, None, None, None, None),
             ("034030", 13, 149, 320350, 0, 0, None, None, None)])
        self.assertEqual(self.db.sql("""
            SELECT z.ccn, z.zip, z.cases, z.suppressed, c.reason, c.mapped_cases
            FROM claims_origins_zip z JOIN claims_origins_contributions c USING(source_row)
            WHERE z.source_row IN (25002,866028) ORDER BY z.source_row""").fetchall(),
            [("030013", None, 50, False, "missing_zip", None),
             ("390006", None, None, True, "missing_zip", None)])
        self.assertEqual(self.db.sql("""SELECT zip FROM claims_origins_zip
            WHERE source_row=866029""").fetchone(), ("00676",))

    def test_follow_zip_to_original_files(self):
        def line(key, index):
            src = SOURCES[key]
            path = ROOT / src["path"]
            if "member" in src:
                member = self.enterContext(ZipFile(path))
                raw = self.enterContext(member.open(src["member"]))
            else:
                raw = self.enterContext(path.open("rb"))
            return next(islice(raw, index-1, index)).decode("utf-8").strip()

        row, cases, days, charges = self.db.sql("""
            SELECT source_row, cases, days, charges FROM claims_origins_zip
            WHERE ccn='390006' AND zip='18603'""").fetchone()
        self.assertEqual((row, cases), (866458, 853))
        self.assertEqual(line("hsa", row), f"390006,18603,{days:010},{charges:010},{cases:09}")
        allocations = self.db.sql("""SELECT fips, weight, mapped_cases
            FROM claims_origins_contributions WHERE source_row=866458 ORDER BY fips""").fetchall()
        self.assertEqual([r[0] for r in allocations], ["42037", "42079"])
        self.assertAlmostEqual(allocations[0][1], 0.8231870650839002)
        self.assertAlmostEqual(sum(r[2] for r in allocations), cases)
        relationship, population = self.db.sql("""
            SELECT relationship_row, population_row FROM claims_origins_tracts
            WHERE zip='18603' AND tract='42037050400'""").fetchone()
        tract = line("rel", relationship).split("|")
        self.assertEqual((tract[1], tract[9], tract[11], tract[15]),
                         ("18603", "42037050400", "70386193", "24304837"))
        self.assertTrue(line("pop", population).startswith("42,037,050400,3982,"))
        p, h, u = self.db.sql("""SELECT saipe_row, sahie_row, laus_row
            FROM claims_origins_counties WHERE fips='42037'""").fetchone()
        self.assertEqual(line("saipe-2024", p)[34:38].strip(), "13.5")
        self.assertEqual(line("sahie-2024", h).split(",")[15].strip(), "6.5")
        self.assertEqual(next(csv.reader([line("laus", u)]))[-3:], ["UnemploymentRate", "4.4", "Percent"])

    @unittest.skipUnless((ROOT / "site/origins-data.js").is_file(), "Requires earlier comparison output")
    def test_agreement_with_existing_origin_estimates(self):
        # This release is a cross-check only. Its study cohort does not determine
        # which provider-ZIP records the new warehouse retains.
        js = (ROOT / "site/origins-data.js").read_bytes()
        prior = json.loads(js.split(b" = ", 1)[1].strip().removesuffix(b";"))
        rows = self.db.sql("""SELECT ccn, first_row, last_row, disclosed_cases, suppressed_rows,
            hidden_mapped_rows, mapped_cases, poverty_pct, uninsured_pct, unemployment_pct,
            poverty_min_pct, poverty_max_pct, uninsured_min_pct, uninsured_max_pct,
            unemployment_min_pct, unemployment_max_pct FROM claims_origins_summary""").fetchall()
        actual = {r[0]: r[1:] for r in rows}
        cases = [(r["ccn"], r, r["mapped"], r["origin"]) for r in prior["comparisons"]]
        for ccn, item in prior["examples"].items():
            metric = item["methods"]["cases"]
            cases.append((ccn, item, metric["mapped"], metric["values"]))
        self.assertEqual(len(cases), 458)
        for ccn, r, mass, rates in cases:
            with self.subTest(ccn=ccn):
                if r["hsaRows"] is None:
                    self.assertNotIn(ccn, actual)
                    continue
                start, end, visible, hidden, n_hidden, mapped, *values = actual[ccn]
                self.assertEqual([start, end], r["hsaRows"])
                self.assertEqual((visible, hidden, n_hidden),
                                 (r["visible"] or None, r["hidden"], r["hiddenMapped"]))
                if not rates:
                    self.assertTrue(all(v is None for v in values))
                    continue
                self.assertAlmostEqual(mapped, mass, places=7)
                expected = rates + [x for pair in r["ranges"] for x in pair]
                self.assertTrue(all(isclose(a, b, abs_tol=1e-9) for a, b in zip(values, expected, strict=True)))
