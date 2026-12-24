"""Protect the published crosswalk, independent screen, and claims comparison."""
from io import BytesIO
import json
import unittest

from pipeline import markup_study as study


class MarkupStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = {path: (study.ROOT / path).read_bytes()
                      for path in (*study.INPUTS, study.RECEIPT, study.OUTPUT)}
        cls.data = json.loads(cls.assets[study.OUTPUT][len(study.PREFIX):-2])

    def test_public_bytes_and_editor_contract(self):
        study.verify_public(self.assets)
        for key, value in self.assets.items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                study.verify_public({**self.assets, key: value + b"x"})
        sql = self.data["sql"]
        self.assertTrue(sql.endswith("SELECT * FROM comparisons"))
        self.assertLess(len(sql), 15000)
        self.assertEqual(sql.count("warehouse.claims_legacy_service"), 1)
        self.assertIn("WHERE fiscal_year = 2012", sql)

    def test_source_coordinates(self):
        # A row outside Worksheet C, Part I or an intervening inpatient-only
        # charge is counted for source location but excluded from the ratio.
        rows = BytesIO(b"17,C000002,20200,00500,12\n17,C000001,20200,00500,31\n"
                       b"17,C000001,20200,00600,55\n17,C000001,20200,00800,82\n")
        self.assertEqual(list(study.numeric_rows(rows)), [("17", "00500", 31, 2), ("17", "00800", 82, 4)])

    def test_published_crosswalk_and_claims_coverage(self):
        crosswalk = json.loads(self.assets[study.CROSSWALK])
        with self.assertRaisesRegex(ValueError, "Unexpected Appendix A"):
            study.verify_appendix(b"unreviewed PDF", crosswalk)
        published = self.data["published"]
        roster = published["roster"]
        self.assertEqual([r["rank"] for r in roster], list(range(1, 51)))
        self.assertEqual(len({r["ccn"] for r in roster}), 50)
        self.assertEqual((published["hospitals"], published["claims"], published["ratioMatches"]),
                         (50, 49, 45))
        for source, row in zip(crosswalk["roster"], roster):
            self.assertRegex(source["ccn"], r"^[0-9]{6}$")
            for key in ("rank", "name", "ccn", "state"):
                self.assertEqual(row[key], source[key])
            self.assertEqual(row["publishedRatio"], source["ratio"])
        self.assertEqual([r["rank"] for r in crosswalk["roster"] if r["year"] == 2013],
                         [2, 3, 23, 25, 45])
        overlap = sum(1 for r in roster if r["independentRank"] and r["independentRank"] <= 50)
        self.assertEqual((overlap, self.data["overlap"]), (48, 48))
        self.assertEqual([(r["ccn"], r["independentRank"], r["stays"]) for r in published["extras"]],
                         [("450795", 1, 88), ("310092", 19, 2042)])
        texas, granbury = roster[10], roster[49]
        self.assertEqual((texas["ccn"], texas["independentRank"], texas["independentRatio"], texas["stays"]),
                         ("670083", None, 10.765, None))
        self.assertEqual((granbury["ccn"], granbury["independentRank"], granbury["stays"]),
                         ("450596", 51, 608))
        self.assertEqual(sum(r["stays"] for r in roster if r["stays"] is not None), 125558)
        # The ranking and the claim release are different sources. Keep both
        # published values and our independently calculated ratios visible.
        self.assertEqual((roster[1]["publishedRatio"], roster[1]["independentRatio"]), (12.6, 12.53))
        self.assertEqual((roster[33]["publishedRatio"], roster[33]["independentRatio"]), (9.5, 10.281))

    def test_same_stays_two_comparators(self):
        matched, pooled = self.data["rows"][:2]
        self.assertEqual((matched["mode"], pooled["mode"]), ("matched", "pooled"))
        self.assertEqual((matched["peers"], pooled["peers"]), (1395, 3064))
        for r in (matched, pooled):
            self.assertEqual((r["leaders"], r["aligned"], r["stays"], r["cells"]), (50, 8, 127080, 982))
            self.assertEqual((r["charge"], r["medicare"], r["total"]), (70736.66, 7241.45, 8449.52))
            for key in ("charge", "medicare", "total"):
                # Both displayed means are rounded. The SQL uses full precision.
                expected = 100 * (r[key] / r["peer_" + key] - 1)
                self.assertAlmostEqual(r[key + "_pct"], expected, delta=0.006)
        self.assertEqual((matched["charge_pct"], matched["medicare_pct"], matched["total_pct"]),
                         (72.21, -2.91, -2.76))
        self.assertEqual((pooled["charge_pct"], pooled["medicare_pct"], pooled["total_pct"]),
                         (91.87, -15.82, -14.75))
        self.assertEqual(self.data["exact"]["medicare"], 7112.37)
        self.assertEqual(self.data["exact"]["peer_medicare"], 7149.36)

    def test_published_roster_recomputes_the_peer_mix(self):
        matched, pooled = self.data["rows"][2:]
        self.assertEqual((matched["mode"], pooled["mode"]), ("published_matched", "published_pooled"))
        self.assertEqual((matched["peers"], pooled["peers"]), (1396, 3065))
        for r in (matched, pooled):
            self.assertEqual((r["leaders"], r["aligned"], r["stays"], r["cells"]), (49, 8, 125558, 961))
            self.assertEqual((r["charge"], r["medicare"], r["total"]), (70212.97, 7221.27, 8427.64))
        self.assertEqual((matched["charge_pct"], matched["medicare_pct"], matched["total_pct"]),
                         (72.16, -3.03, -2.92))
        self.assertEqual((pooled["charge_pct"], pooled["medicare_pct"], pooled["total_pct"]),
                         (90.35, -16.05, -14.97))

    def test_a_leader_in_one_roster_can_be_a_peer_in_the_other(self):
        import duckdb
        with duckdb.connect() as db:
            db.execute("CREATE SCHEMA warehouse")
            db.execute("""CREATE TABLE warehouse.claims_legacy_service AS
                SELECT 2012 AS fiscal_year, 'TX' AS state, '001' AS drg, 35 AS discharges,
                       ccn, avg_charge, avg_charge / 3 AS avg_medicare, avg_charge / 2 AS avg_total
                FROM (VALUES ('450795', 100), ('450596', 700), ('999991', 300)) AS s(ccn, avg_charge)
            """)
            rows = db.sql(self.data["sql"] + " ORDER BY mode").fetchall()
            self.assertEqual(rows[0][:8], ("matched", 1, 2, 35, 1, 0, 100, 500))
            self.assertEqual(rows[2][:8], ("published_matched", 1, 2, 35, 1, 0, 700, 200))

    def test_weights_ignore_disclosed_rows_outside_target_mix(self):
        import duckdb
        with duckdb.connect() as db:
            db.execute("CREATE SCHEMA warehouse")
            db.execute("""CREATE TABLE warehouse.claims_legacy_service AS
                SELECT *, avg_charge / 3 AS avg_medicare, avg_charge / 2 AS avg_total
                FROM (VALUES
                    (2012, '010040', 'AL', '123', 30, 200),
                    (2012, '010040', 'AL', '456', 90, 300),
                    (2012, '999991', 'AL', '123', 30,  20),
                    (2012, '999992', 'AL', '123', 90, 100),
                    (2012, '999991', 'AL', '456', 30, 200),
                    (2012, '999993', 'TX', '123', 30, 500),
                    (2012, '010027', 'AL', '456', 30, 900),
                    (2013, '999991', 'AL', '456', 30, 800)
                ) AS s(fiscal_year, ccn, state, drg, discharges, avg_charge)
            """)
            rows = db.sql(self.data["sql"] + " ORDER BY mode").fetchall()
            # The weighted AL peer means are 80 and 200. Apply target mix
            # 1:3 only in matched mode. TX participates only in pooled mode.
            self.assertEqual(rows[0][:8], ("matched", 1, 2, 120, 2, 1, 275, 170))
            self.assertEqual(rows[1][:8], ("pooled", 1, 3, 120, 2, 1, 275, 170))
            db.execute("UPDATE warehouse.claims_legacy_service SET avg_charge = 800 WHERE state = 'TX'")
            self.assertEqual(db.sql(self.data["sql"] + " WHERE mode='matched'").fetchone()[7], 170)
            self.assertEqual(db.sql(self.data["sql"] + " WHERE mode='pooled'").fetchone()[7], 220)

    @unittest.skipUnless((study.ROOT / "data/public-warehouse/manifest.json").is_file(),
                         "Requires public Parquet files")
    def test_real_provider_partition(self):
        import duckdb
        with duckdb.connect() as db:
            db.execute("CREATE SCHEMA warehouse")
            slug = study.PARQUET["claims_legacy_service"][:16]
            path = study.ROOT / "data/public-warehouse" / f"claims_legacy_service-2012-{slug}.parquet"
            db.read_parquet(str(path)).create_view("claims_input")
            db.execute("CREATE VIEW warehouse.claims_legacy_service AS SELECT * FROM main.claims_input")
            sql = self.data["sql"]
            counts = db.sql(sql[:sql.rindex("SELECT * FROM comparisons")] + """
                SELECT roster, leader, count(*), sum(discharges) FROM panel
                GROUP BY roster, leader ORDER BY roster, leader
            """).fetchall()
            self.assertEqual(counts, [("independent", False, 149086, 6311491),
                                      ("independent", True, 3257, 127080),
                                      ("published", False, 149124, 6313013),
                                      ("published", True, 3219, 125558)])
            for expected in self.data["rows"]:
                result = db.sql(self.data["sql"] + " WHERE mode = '" + expected["mode"] + "'")
                self.assertEqual([dict(zip(result.columns, r)) for r in result.fetchall()], [expected])


if __name__ == "__main__":
    unittest.main()
