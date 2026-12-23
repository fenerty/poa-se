"""Independent source and denominator checks for inpatient claims comparisons."""
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
from decimal import Decimal
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import duckdb

from pipeline import claims_bridge as bridge
from pipeline import claims_origins, claims_payment, claims_service, financial, financial_receipt, medicare


def csv_records(source):
    """Read original CMS files independently of DuckDB, counting the header as row one."""
    with (bridge.ROOT / source["path"]).open(encoding=source.get("encoding", "utf-8-sig"),
                                             newline="") as stream:
        yield from enumerate(csv.DictReader(stream), 2)


class ProviderCatalogTest(unittest.TestCase):
    def test_same_year_with_different_dates_is_not_the_selected_release(self):
        provider = dict(catalog_id="fixture", catalog_modified="2026-04-23", url="example.csv")
        entry = dict(identifier="fixture", modified="2026-04-23",
                     temporal=[dict(startDate="2024-01-01", endDate="2024-12-30")],
                     distribution=[dict(downloadURL="example.csv")])
        db = self.enterContext(duckdb.connect())
        with (patch.object(bridge, "sources", return_value=[provider]),
              patch.object(bridge, "load", return_value={"dataset": [entry]}),
              patch.object(bridge, "checked") as read_source):
            with self.assertRaisesRegex(ValueError, "catalog"):
                bridge.project(db)
            read_source.assert_not_called()


class RetainedClaimsBridgeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Each parent is read once. All child tables live in a private
        # connection, so the tests never select or overwrite releases.
        required = [r for module in (claims_service, claims_payment, claims_origins, bridge)
                    for r in module.sources()]
        if (not financial.SELECTOR.is_file() or not (medicare.HOME / "selected.json").is_file()
                or not all((bridge.ROOT / r["path"]).is_file() for r in required)):
            raise unittest.SkipTest("Requires local claims sources and financial parents")
        selected = financial_receipt.decode(financial.SELECTOR.read_bytes())
        if not (financial.HOME / selected["id"]).is_dir():
            raise unittest.SkipTest("Requires local financial Parquet exports")
        cls.db = cls.enterClassContext(duckdb.connect(":memory:"))
        cls.db.execute("SET threads=2")
        financial.attach(cls.db)
        for module in (claims_payment, claims_service, claims_origins):
            module.build(cls.db)
        cls.checks = bridge.build(cls.db)

        # Reconstruct the full cohort independently. Retain individual
        # service rows only for the Maine pair and the review exception.
        provider, *summaries = bridge.sources()
        cls.summary, = [r for r in summaries if r["year"] == 2024]
        cls.providers = {}
        for i, row in csv_records(provider):
            cls.providers[row["Rndrng_Prvdr_CCN"]] = (
                i, int(row["Tot_Dschrgs"]), int(row["Tot_Mdcr_Pymt_Amt"]),
                int(row["Tot_Pymt_Amt"]), int(row["Tot_Submtd_Cvrd_Chrg"]))
        detail, = [r for r in claims_service.sources() if r["id"] == "service-2024"]
        cls.visible = Counter()
        cls.services = defaultdict(dict)
        for i, row in csv_records(detail):
            ccn, n = row["Rndrng_Prvdr_CCN"], int(row["Tot_Dschrgs"])
            cls.visible[ccn] += n
            if ccn in ("200033", "200009", "110209"):
                cls.services[ccn][row["DRG_Cd"]] = (i, n, Decimal(row["Avg_Mdcr_Pymt_Amt"]))

    def test_full_provider_file_survives_all_joins(self):
        self.assertEqual((len(self.providers), len(self.visible)), (3044, 2906))
        self.assertEqual(sum(self.visible.values()), 4952481)
        self.assertEqual(set(self.visible) - set(self.providers), set())
        self.assertEqual(len(set(self.providers) - set(self.visible)), 138)
        rows = self.db.sql("""SELECT ccn, source_row, discharges, medicare, total_payment, charges,
            visible_cases, coverage, detail_status FROM claims_finance""").fetchall()
        self.assertEqual(len(rows), len(self.providers))
        self.assertEqual({r[0]: r[1:6] for r in rows}, self.providers)
        for ccn, _, n, _, _, _, visible, coverage, status in rows:
            self.assertEqual(visible, self.visible.get(ccn))
            if ccn == "110209":
                self.assertEqual((coverage, status), (None, "review"))
            elif ccn not in self.visible:
                self.assertEqual((coverage, status), (0, "no_detail"))
            else:
                self.assertEqual((coverage, status), (self.visible[ccn] / n, "partial"))

    def test_provider_service_disagreement_is_preserved(self):
        # Summing only the published DRGs can exceed the reported provider
        # volume in this case. Do not force the inputs to agree or cap the ratio.
        source = self.services["110209"]
        self.assertEqual({k: v[:2] for k, v in source.items()},
                         {"894": (40627, 20), "895": (40628, 448), "897": (40629, 72)})
        self.assertEqual(self.providers["110209"][:3], (810, 539, 4592816))
        amount = sum(n * mean for _, n, mean in source.values())
        self.assertEqual(self.db.sql("""SELECT ccn, discharges, visible_cases, medicare,
            medicare_weighted, coverage FROM claims_finance WHERE detail_status='review'""").fetchall(),
            [("110209", 539, 540, 4592816, amount, None)])

    def test_maine_shared_codes_and_discharge_weights(self):
        left, right = self.services["200033"], self.services["200009"]
        common = left.keys() & right.keys()
        self.assertEqual((len(left), len(right), len(common)), (91, 182, 84))
        pooled = {key: left[key][1] + right[key][1] for key in common}
        linked = self.db.sql("""SELECT drg, left_row, right_row, pooled_cases, pooled_weight
            FROM claims_common WHERE pair='maine'""").fetchall()
        self.assertEqual(len(linked), len(common))
        self.assertEqual({r[0] for r in linked}, common)
        for key, lrow, rrow, cases, weight in linked:
            self.assertEqual((lrow, rrow, cases), (left[key][0], right[key][0], pooled[key]))
            self.assertAlmostEqual(weight, pooled[key] / sum(pooled.values()), places=14)

        def observations(ccn, detail):
            _, volume, paid, _, _ = self.providers[ccn]
            stages = [(volume, Decimal(paid) / volume)]
            for keys in (detail.keys(), common):
                n = sum(detail[k][1] for k in keys)
                stages.append((n, sum(detail[k][1] * detail[k][2] for k in keys) / n))
            # Both hospitals use the same DRG distribution. Retain each
            # hospital's actual shared volume for the coverage denominator.
            stages.append((stages[-1][0], sum(pooled[k] * detail[k][2] for k in common)
                           / sum(pooled.values())))
            return stages

        stages = self.db.sql("""SELECT basis, left_cases, right_cases, left_payment, right_payment,
            gap, left_share, right_share FROM claims_mix WHERE pair='maine' ORDER BY stage""").fetchall()
        self.assertEqual([s[0] for s in stages], ["provider", "disclosed", "common", "pooled"])
        for actual, (ln, lp), (rn, rp) in zip(stages, observations("200033", left),
                                             observations("200009", right), strict=True):
            self.assertEqual(actual[1:3], (ln, rn))
            for value, expected in zip(actual[3:], (lp, rp, rp-lp, ln/3886, rn/7830), strict=True):
                self.assertAlmostEqual(value, float(expected), places=8)
        self.assertEqual([round(s[5], 2) for s in stages], [2602.95, 2535.34, 1567.95, 1143.81])

    def test_volume_sensitivity_pairs_the_same_hospitals_from_both_originals(self):
        # Read corrected Impact rows directly. Line one is a title and line
        # two contains column names. Only the 54 Arizona floor rows qualify.
        impact, = [r for r in claims_payment.sources() if r["id"] == "impact"]
        with ZipFile(bridge.ROOT / impact["path"]) as archive:
            lines = archive.read(claims_payment.IMPACT["CN"]).decode("cp1252").splitlines()
        volume = {}
        for i, r in enumerate(csv.DictReader(lines[1:], delimiter="\t"), 3):
            ccn = r["Provider Number"]
            if ccn.startswith("03") and r["FY 2019 Wage Index"] == "1.0528":
                self.assertNotIn(ccn, volume)
                volume[ccn] = (i, int(r["Bills"]), Decimal(r["TACMIV36"]))
        self.assertEqual(len(volume), 54)

        # A filing beginning in FY2017 need not cover the MedPAR period.
        # Preserve its actual dates and test the short filing separately.
        summary, = [r for r in bridge.sources() if r.get("year") == 2017]
        reports = {}
        first, last = date(2016, 10, 1), date(2017, 9, 30)
        for i, r in csv_records(summary):
            ccn = r["Provider CCN"]
            if ccn not in volume:
                continue
            self.assertEqual((r["State Code"], r["CCN Facility Type"]), ("AZ", "STH"))
            start = datetime.strptime(r["Fiscal Year Begin Date"], "%m/%d/%Y").date()
            end = datetime.strptime(r["Fiscal Year End Date"], "%m/%d/%Y").date()
            self.assertTrue(first <= start <= last)
            self.assertNotIn(ccn, reports)
            reports[ccn] = (r["rpt_rec_num"], i, start, end, int(r["Total Discharges Title XVIII"]))
        self.assertEqual(reports.keys(), volume.keys())
        self.assertEqual(sum(r[2:4] == (first, last) for r in reports.values()), 6)
        self.assertEqual(reports["030001"], ("711312", 4180, date(2017, 1, 1), date(2017, 4, 30), 158))

        # Reprice the two volume sources separately, with fixed v36 weights
        # and rates. Rounding a hospital before aggregating changes the sum.
        low, high, exponent = Decimal("1.0528"), Decimal("1.0627"), Decimal(".6848")
        rate = Decimal("3856.27") * (high-low) + Decimal("459.41") * (high**exponent-low**exponent)
        rows = self.db.sql("""SELECT ccn, impact_row, cases, tacmiv36, file_year, source_sha,
            report_id, csv_row, starts, ends, title_xviii, disposition, modeled_base, report_base
            FROM claims_volume_check""").fetchall()
        self.assertEqual(Counter(row[0] for row in rows), Counter(volume.keys()))
        paired = []
        for row in rows:
            ccn = row[0]
            self.assertEqual(row[1:4], volume[ccn])
            self.assertEqual(row[4:6], (2017, summary["sha256"]))
            self.assertEqual(row[6:11], reports[ccn])
            _, cases, weight = volume[ccn]
            _, _, start, end, count = reports[ccn]
            status, modeled, alternative = row[11:]
            self.assertAlmostEqual(modeled, cases * weight * rate, places=10)
            if ccn == "030001":
                self.assertEqual((status, alternative), ("Nonstandard duration", None))
                continue
            self.assertEqual((status, (end-start).days+1), ("Included", 365))
            self.assertAlmostEqual(alternative, count * weight * rate, places=10)
            paired.append((cases, count, modeled, alternative))
        n, m, base, substitute = map(sum, zip(*paired))
        self.assertEqual((len(paired), n, m), (53, 146362, 150945))
        self.assertEqual((round(base), round(substitute), round(substitute-base)),
                         (11506216, 11862325, 356109))

    def test_overlap_is_not_a_period_match_or_a_payment_allocation(self):
        self.assertEqual(self.db.sql("""SELECT fiscal_status, count(*), count(report_id)
            FROM claims_finance GROUP BY 1 ORDER BY 1""").fetchall(),
            [("aligned", 1207, 1207), ("offset", 1667, 1667), ("unavailable", 170, 0)])
        self.assertEqual(self.db.sql("""SELECT count(*) FROM claims_periods
            WHERE starts > last_day OR ends < first_day
               OR aligned IS DISTINCT FROM (starts=first_day AND ends=last_day)
               OR (series IN ('inpatient','origins') AND (month(first_day)<>1 OR month(last_day)<>12))
               OR (series IN ('rate','volume') AND (month(first_day)<>10 OR month(last_day)<>9))"""
            ).fetchone(), (0,))
        self.assertEqual(self.db.sql("""SELECT series, count(*), count_if(aligned),
            count_if(aligned AND disposition='Included') FROM claims_periods GROUP BY 1 ORDER BY 1"""
            ).fetchall(), [("inpatient", 4263, 1218, 1207), ("origins", 8406, 2289, 1706),
                            ("rate", 105, 13, 6), ("volume", 113, 13, 6)])
        # Both leaders' 2024 summary reports start in 2023. They overlap
        # the calendar year but neither qualifies for an aligned comparison.
        self.assertEqual(self.db.sql("""SELECT ccn, report_id, overlap_days, aligned, exact_candidates
            FROM claims_periods WHERE series='inpatient' AND ccn IN ('200009','200033') ORDER BY ccn"""
            ).fetchall(), [("200009", "800099", 274, False, 0), ("200033", "799688", 274, False, 0)])
        source = [(i, r["rpt_rec_num"], int(r["Total Discharges Title XVIII"]),
                   int(r["Total Discharges (V + XVIII + XIX + Unknown)"]))
                  for i, r in csv_records(self.summary) if r["rpt_rec_num"] in ("800099", "799688")]
        self.assertEqual(len(source), 2)
        self.assertEqual(self.db.sql("""SELECT csv_row, report_id, title_xviii, all_discharges
            FROM claims_finance WHERE ccn IN ('200009','200033') AND fiscal_status='offset'
            ORDER BY csv_row""").fetchall(), source)
