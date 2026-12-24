"""Can the archived CMS files independently explain the withdrawn comparisons?"""
from collections import Counter
import csv
from decimal import Decimal
from hashlib import sha256
from io import BytesIO, TextIOWrapper
import json
from pathlib import Path
from statistics import median
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from pipeline import benchmark as bm


MAY, AUG, SEP = "2026-05-13", "2026-08-13", "2026-09-30"
HIP = "COMP_HIP_KNEE"
MISSING = "Not Available"


class PortableChecks(unittest.TestCase):
    """Run on a source checkout, without DuckDB, the original ZIPs, or a network."""

    def test_selection_and_size_exception(self):
        sources = bm.sources()
        self.assertEqual(len({s["revision"] for s in sources}), 10)
        self.assertEqual([s["revision"] for s in sources if "visits" in s["members"]], ["2025-04-30", MAY, AUG, SEP])
        self.assertEqual([(s["revision"], s["index_bytes"], s["bytes"]) for s in sources
                          if s["index_bytes"] != s["bytes"]], [(AUG, 13697132, 14114406)])
        with patch.object(Path, "read_bytes", return_value=b'{"files":[]}'):
            with self.assertRaisesRegex(ValueError, "benchmark lock"):
                bm.sources()

    def test_fetch_rejects_changed_bytes_and_never_replaces_a_retained_file(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(bm, "BRONZE", directory))
        source = dict(bm.sources()[0], bytes=2, sha256=sha256(b"ok").hexdigest())
        with patch.object(bm, "urlopen") as network:
            with self.assertRaises(FileNotFoundError):
                bm.archive(source)
            with self.assertRaisesRegex(ValueError, "archive URL"):
                bm.archive(dict(source, url="https://example.org/changed.zip"), fetch=True)
            network.assert_not_called()
            network.return_value = BytesIO(b"no")
            with self.assertRaisesRegex(ValueError, "CMS has changed"):
                bm.archive(source, fetch=True)
            self.assertFalse(list(directory.iterdir()))
            network.return_value = BytesIO(b"ok")
            path = bm.archive(source, fetch=True)
            self.assertEqual(path.read_bytes(), b"ok")
            path.write_bytes(b"no")
            with self.assertRaises(ValueError):
                bm.archive(source, fetch=True)
            self.assertEqual(path.read_bytes(), b"no")
            self.assertEqual(network.call_count, 2)

    def test_public_chart_is_bound_to_every_parent(self):
        assets = {p: (bm.ROOT / p).read_bytes() for p in (*bm.INPUTS, bm.OUTPUT)}
        with patch.object(bm, "BRONZE", None), patch.dict("sys.modules", {"duckdb": None}):
            bm.verify_public(assets)
        chart = json.loads(assets[bm.OUTPUT][len(bm.PREFIX):-2])
        self.assertEqual(set(chart), {"id", "audit", "widths", "coverage", "spending"})
        self.assertEqual(chart["id"], bm.edition())
        self.assertEqual([len(chart[k]) for k in ("widths", "coverage", "spending")], [5, 21, 11])
        self.assertEqual(chart["audit"], {
            "matched": 4790, "unchanged": 1706, "removed": 1706, "changed": 0,
            "benchmark": 4.1, "labels": 3037, "small": 1331, "better": 6, "worse": 8,
            "inconsistent": 0, "touching": 2,
        })
        for path, data in assets.items():
            with self.subTest(path=path), self.assertRaises(ValueError):
                bm.verify_public({**assets, path: data + b" "})


def archive_rows(revision, level):
    """Read the original CSV with Python, independently of the Silver extractor."""
    path = bm.BRONZE / f"hospitals_{revision}.zip"
    with ZipFile(path) as archive:
        suffix = f"Complications_and_Deaths-{level}.csv"
        member, = [name for name in archive.namelist()
                   if name.endswith(suffix) and not name.startswith("__MACOSX/")]
        with TextIOWrapper(archive.open(member), encoding="utf-8-sig") as stream:
            # Count every input record, including other measures and the header.
            for number, row in enumerate(csv.DictReader(stream), start=2):
                if row["Measure ID"] == HIP:
                    yield number, row


def hospital_rows(revision):
    result = {}
    for number, row in archive_rows(revision, "Hospital"):
        key = tuple(row[k] for k in ("Facility ID", "Measure ID", "Start Date", "End Date"))
        if key in result:
            raise AssertionError(f"Duplicate hospital key in {revision}")
        result[key] = number, row
    return result


def width(row):
    """Give each hospital one vote. Round only after taking the median."""
    return 100 * (Decimal(row["Higher Estimate"]) - Decimal(row["Lower Estimate"])) / Decimal(row["Score"])


@unittest.skipUnless(all((bm.BRONZE / f"hospitals_{s['revision']}.zip").is_file() for s in bm.sources()),
                     "Requires the ten retained CMS hospital archives")
class ArchiveChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.may, cls.aug, cls.sep = map(hospital_rows, (MAY, AUG, SEP))

    def test_full_join_changes_only_comparisons_and_intervals(self):
        self.assertEqual(len(self.aug), 4790)
        self.assertEqual(self.aug.keys(), self.sep.keys())
        self.assertEqual({k[2:] for k in self.aug}, {("04/01/2023", "03/31/2025")})
        changed = Counter()
        for key, (_, before) in self.aug.items():
            _, after = self.sep[key]
            changed.update(field for field in before if before[field] != after[field])
            for field in ("Compared to National", "Lower Estimate", "Higher Estimate"):
                self.assertEqual(after[field], MISSING)
        self.assertEqual(changed, {"Compared to National": 3037, "Lower Estimate": 1706,
                                   "Higher Estimate": 1706})
        self.assertEqual(sum(r["Score"] != MISSING and r["Denominator"] != MISSING
                             for _, r in self.sep.values()), 1706)

    def test_published_labels_match_displayed_bounds_but_rounding_limits_inference(self):
        (_, before), = archive_rows(AUG, "National")
        (_, after), = archive_rows(SEP, "National")
        self.assertEqual(before["National Rate"], after["National Rate"])
        national = Decimal(before["National Rate"])
        self.assertEqual(national, Decimal("4.1"))
        self.assertEqual(before["Number of Hospitals Same"], "1706")
        self.assertEqual(after["Number of Hospitals Same"], MISSING)
        labels = Counter()
        ties = 0
        for _, row in self.aug.values():
            if row["Score"] == MISSING:
                continue
            low, score, high = (Decimal(row[f]) for f in ("Lower Estimate", "Score", "Higher Estimate"))
            self.assertTrue(low <= score <= high)
            # Endpoints equal to the national rate are inclusive as displayed.
            # We cannot infer their relation at the model's original precision.
            ties += national in (low, high)
            label = "Better" if high < national else "Worse" if low > national else "No Different"
            self.assertEqual(row["Compared to National"], label + " Than the National Rate")
            labels[label] += 1
        self.assertEqual(labels, {"Better": 6, "No Different": 1692, "Worse": 8})
        self.assertEqual(ties, 2)

    def test_interval_widths_by_volume_and_same_large_hospitals(self):
        def band(rows, lower, upper):
            # Deliberately match facility IDs across different periods only for
            # this sensitivity check. Their patient populations can change.
            return {key[0]: width(row) for key, (_, row) in rows.items()
                    if row["Score"] != MISSING and lower <= int(row["Denominator"]) < upper}

        groups = [(25, 50), (50, 100), (100, 200), (200, 500), (500, float("inf"))]

        def summary(rows):
            bands = [band(rows, *limits) for limits in groups]
            return [(len(b), float(round(median(b.values()), 1))) for b in bands]

        chart = json.loads((bm.ROOT / bm.OUTPUT).read_bytes()[len(bm.PREFIX):-2])
        self.assertEqual([r["band"] for r in chart["widths"]], [lower for lower, _ in groups])
        for month, rows in (("may", self.may), ("august", self.aug)):
            self.assertEqual(summary(rows), [(r[month + "_count"], r[month + "_width"])
                                             for r in chart["widths"]])
        may, aug = (band(rows, *groups[-1]) for rows in (self.may, self.aug))
        shared = may.keys() & aug.keys()
        self.assertEqual(len(shared), 35)
        self.assertEqual([str(round(median(b[k] for k in shared), 1)) for b in (may, aug)],
                         ["71.0", "132.4"])

    def test_silver_locators_preserve_the_independent_join_without_facility_ids(self):
        import duckdb
        with duckdb.connect() as db:
            db.execute("SET threads=1")
            bm.quality(db)
            self.assertEqual(set(db.table("quality_intervals").columns),
                             {"revision", "source_file", "source_row", "measure", "period_start",
                              "period_end", "cases", "score", "low_estimate", "high_estimate",
                              "comparison", "footnote", "august_row", "interval_status"})
            self.assertEqual(db.sql("SELECT count(*) FROM quality_national").fetchone()[0], 76)
            actual = db.execute("""
                SELECT source_row, august_row, cases, score, low_estimate, high_estimate, comparison
                FROM quality_intervals WHERE revision=? AND measure=? AND interval_status='withheld'
                ORDER BY source_row
            """, [SEP, HIP]).fetchall()
        expected = sorted((num, self.aug[key][0],
                           None if r["Denominator"] == MISSING else int(r["Denominator"]),
                           None if r["Score"] == MISSING else Decimal(r["Score"]), None, None, None)
                          for key, (num, r) in self.sep.items())
        self.assertEqual(actual, expected)
