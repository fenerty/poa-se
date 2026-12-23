"""Reconcile the fixed 100-stay comparison at each edition's own grain."""
from decimal import Decimal
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

from pipeline import inpatient_receipt, public_warehouse as public, study_years as years


def packaged():
    return {k: (years.ROOT / k).read_bytes() for k in (years.OUTPUT, years.HISTORY)}


def projection(raw):
    return json.loads(raw[len(years.PREFIX):-2])


class PortableYears(unittest.TestCase):
    def test_approved_series_are_separate_and_offline(self):
        assets = packaged()
        with patch.object(public, "HOME", None), patch.dict("sys.modules", {"duckdb": None}):
            self.assertEqual(years.verify_public(assets), public.RELEASES["release"])
        data = projection(assets[years.OUTPUT])
        self.assertEqual(set(data), {"release", "financial", "claims", "cutoff", "rows"})
        self.assertEqual(data["cutoff"], 100)
        rows = {(r["period"], r["year"]): r for r in data["rows"]}
        self.assertEqual([y for p, y in rows if p == "FY"], list(range(2011, 2018)))
        self.assertEqual([y for p, y in rows if p == "CY"], list(range(2013, 2025)))
        self.assertTrue(all(r["missing"] == 0 for r in rows.values()))
        original = rows["FY", 2014]
        self.assertEqual((original["hospitals"], original["stays"]), (2702, 458259))
        self.assertEqual((original["common_hospitals"], original["common_stays"]), (2691, 454932))
        self.assertEqual((original["common_states"], original["positive_states"]), (49, 42))
        self.assertEqual((original["hospital_gap"], original["hospital_mix"]), (1157.99, 1140.08))
        self.assertEqual((original["stay_gap"], original["stay_common"], original["stay_mix"]),
                         (939.12, 940.11, 1002.47))
        self.assertEqual(rows["CY", 2014]["stays"], 455382)

    def test_reject_changed_bytes_or_inconsistent_gold_anchor(self):
        assets = packaged()
        with self.assertRaisesRegex(ValueError, "Changed study years"):
            years.verify_public({**assets, years.OUTPUT: assets[years.OUTPUT] + b" "})
        data = projection(assets[years.OUTPUT])
        fiscal = next(r for r in data["rows"] if r["period"] == "FY" and r["year"] == 2014)
        fiscal["stay_gap"] += 1
        assets[years.OUTPUT] = inpatient_receipt.script(years.PREFIX, data)
        digest = sha256(assets[years.OUTPUT]).hexdigest()
        with patch.object(years, "REVIEWED_SHA256", digest), self.assertRaisesRegex(ValueError, "anchor"):
            years.verify_public(assets)

    def test_zero_is_priced_and_missing_count_retains_volume(self):
        # One state loses its only priced high-volume provider. A missing
        # payment must not imply that Medicare paid zero for those 200 stays.
        row = years.compare("FY", 2014, [
            ("ME", 100, Decimal(0)), ("ME", 101, Decimal(10)),
            ("NY", 50, Decimal(90)), ("NY", 200, None),
        ])
        self.assertEqual((row["low_cases"], row["high_cases"], row["missing"]), (150, 301, 1))
        self.assertEqual((row["high_priced_hospitals"], row["high_priced_cases"]), (1, 101))
        self.assertEqual((row["hospital_gap"], row["stay_gap"]), (35, 20))
        self.assertEqual((row["common_states"], row["common_stays"], row["stay_mix"]), (1, 201, -10))


@unittest.skipUnless((public.HOME / "manifest.json").is_file(), "Requires the approved public Parquet export")
class PublicYears(unittest.TestCase):
    def test_alternative_boundary_and_fixed_geography(self):
        """Reproduce the two exploratory checks without changing the main rule."""
        import duckdb

        with duckdb.connect() as db:
            db.execute("""CREATE TEMP TABLE observations AS
                SELECT 'FY' AS period, 0 AS yr, state, ccn, source_row, discharges, avg_medicare
                FROM read_parquet(?) LIMIT 0""", [str(next(years.sources())[3])])
            for period, year, _, path in years.sources():
                db.execute("""INSERT INTO observations
                    SELECT ?, ?, state, ccn, source_row, discharges, avg_medicare
                    FROM read_parquet(?) WHERE drg='470'""", [period, year, str(path)])
            self.assertEqual(db.execute("""SELECT ccn, state, source_row FROM observations
                WHERE period='CY' AND yr=2023 AND discharges=100""").fetchall(),
                             [("430014", "SD", 120668)])
            # Keep the same state list and the same state weights over time.
            # Within each state, use this edition's own two discharge means.
            db.execute("""CREATE TEMP TABLE pairs AS
                WITH sides AS (
                    SELECT period, yr, state, cutoff, discharges <= cutoff AS low,
                           sum(discharges) AS stays, sum(discharges*avg_medicare)/sum(discharges) AS paid
                    FROM observations CROSS JOIN (VALUES (99),(100)) AS thresholds(cutoff)
                    WHERE cutoff=100 OR (period='CY' AND yr=2023)
                    GROUP BY period, yr, state, cutoff, low
                )
                SELECT l.period,l.yr,l.state,l.cutoff,l.stays+h.stays AS exposure,l.paid-h.paid AS gap
                FROM sides l JOIN sides h USING (period,yr,state,cutoff)
                WHERE l.low AND NOT h.low""")
            self.assertEqual(db.execute("""SELECT cutoff, count(*), round(sum(gap*exposure)/sum(exposure),2)
                FROM pairs WHERE period='CY' AND yr=2023 GROUP BY cutoff ORDER BY cutoff""").fetchall(),
                             [(99, 39, 2.23), (100, 39, -4.39)])
            fixed = db.execute("""WITH weights AS (
                    SELECT state, max(exposure) FILTER (period='FY' AND yr=2014) AS weight
                    FROM pairs WHERE cutoff=100 GROUP BY state HAVING count(*)=19
                )
                SELECT period,yr,count(*),round(sum(gap*weight)/sum(weight),2)
                FROM pairs JOIN weights USING(state) WHERE cutoff=100
                GROUP BY period,yr ORDER BY period DESC,yr""").fetchall()
            self.assertEqual(len(fixed), 19)
            self.assertTrue(all(states == 29 and gap > 0 for _, _, states, gap in fixed))
            self.assertEqual(fixed[-2:], [("CY", 2023, 29, 84.42), ("CY", 2024, 29, 308.30)])

    def test_reject_modified_manifest_or_partition(self):
        manifest = (public.HOME / "manifest.json").read_bytes()
        for values, message in (([manifest + b" "], "manifest"), ([manifest, b"changed"], "Parquet")):
            with patch.object(public, "read_file", side_effect=values), self.assertRaisesRegex(ValueError, message):
                years.build()

    def test_each_edition_against_independent_sql(self):
        """Regroup the underlying rows in DuckDB and check every public field."""
        import duckdb

        raw = years.build()
        self.assertEqual(raw, packaged()[years.OUTPUT])
        rows = projection(raw)["rows"]
        with duckdb.connect() as db:
            for row, (period, year, column, path) in zip(rows, years.sources(), strict=True):
                query = db.execute(f"""
                    WITH source AS (
                        SELECT state, discharges AS n, avg_medicare AS p, discharges <= 100 AS low
                        FROM read_parquet(?) WHERE {column} = ? AND drg = '470'
                    ), groups AS (
                        SELECT state, low, count(*) AS h, sum(n) AS stays, sum(p) AS fees, sum(p*n) AS paid
                        FROM source WHERE p IS NOT NULL GROUP BY state, low
                    ), pairs AS (
                        SELECT l.h AS lh, r.h AS rh, l.stays AS ln, r.stays AS rn,
                               l.fees AS lf, r.fees AS rf, l.paid AS lp, r.paid AS rp
                        FROM groups l JOIN groups r USING (state) WHERE l.low AND NOT r.low
                    ), national AS (
                        SELECT count(*) AS hospitals, sum(n) AS stays, countif(p IS NULL) AS missing,
                               count(DISTINCT state) AS states, countif(low) AS low_hospitals,
                               countif(NOT low) AS high_hospitals, sum(n) FILTER(low) AS low_cases,
                               sum(n) FILTER(NOT low) AS high_cases, avg(p) FILTER(low) AS a,
                               avg(p) FILTER(NOT low) AS b,
                               sum(n*p) FILTER(low)/sum(n) FILTER(low AND p IS NOT NULL) AS c,
                               sum(n*p) FILTER(NOT low)/sum(n) FILTER(NOT low AND p IS NOT NULL) AS d
                        FROM source
                    ), shared AS (
                        SELECT count(*) AS common_states, sum(lh+rh) AS common_hospitals,
                               sum(ln+rn) AS common_stays, countif(lp/ln > rp/rn) AS positive_states,
                               round(sum(lf)/sum(lh)-sum(rf)/sum(rh),2) AS hospital_common,
                               round(sum(lp)/sum(ln)-sum(rp)/sum(rn),2) AS stay_common,
                               round(sum((lh+rh)*(lf/lh-rf/rh))/sum(lh+rh),2) AS hospital_mix,
                               round(sum((ln+rn)*(lp/ln-rp/rn))/sum(ln+rn),2) AS stay_mix
                        FROM pairs
                    )
                    SELECT * EXCLUDE(a,b,c,d), round(a,2) AS low_hospital_mean, round(b,2) AS high_hospital_mean,
                           round(c,2) AS low_stay_mean, round(d,2) AS high_stay_mean, round(a-b,2) AS hospital_gap,
                           round(c-d,2) AS stay_gap FROM national CROSS JOIN shared
                """, [str(path), year])
                expected = dict(zip((col[0] for col in query.description), query.fetchone(), strict=True))
                self.assertEqual(row, dict(period=period, year=year, **expected))
