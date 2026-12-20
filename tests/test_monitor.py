"""Offline checks against disposable CMS fixtures and an immutable release."""

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline import capture, monitor


def entry(year):
    return {
        "inSeries": [{"@id": capture.SERIES_URL}],
        "temporal": [{"startDate": f"{year}-01-01", "endDate": f"{year}-12-31"}],
        "distribution": [{
            "mediaType": "text/csv",
            "resourcesAPI": f"https://data.cms.gov/data-api/v1/dataset-resources/"
                            f"00000000-0000-0000-0000-{year:012d}",
            "downloadURL": f"https://data.cms.gov/sites/default/files/{year}.csv",
            "modified": "2026-09-30",
        }],
    }


class MonitorTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(monitor, "ROOT", self.root))
        self.enterContext(patch.multiple(
            capture, ROOT=self.root, YEARS=(2023, 2024), HEADER=capture.digest(b"id\nvalue")
        ))
        self.catalog = {"dataset": [entry(2023), entry(2024)]}
        self.csv = {
            d["distribution"][0]["downloadURL"]: f"id,value\n{i},abc\n".encode()
            for i, d in enumerate(self.catalog["dataset"])
        }
        self.get = self.enterContext(patch.object(capture, "get", side_effect=self.fetch))
        capture.refresh()
        capture.save(self.root / "site/release.js", b"selected version")
        capture.save(self.root / "site/data/abc/2024.js", b"annual data")
        capture.save(self.root / "data/releases/abc/finance.duckdb", b"warehouse")
        self.get.reset_mock()
        self.before = self.snapshot()

    def fetch(self, url):
        if url == capture.CATALOG:
            return json.dumps(self.catalog).encode()
        result = self.csv[url]
        if isinstance(result, Exception):
            raise result
        return result

    def snapshot(self):
        return {p.relative_to(self.root): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.root.rglob("*") if p.is_file()
                and p.relative_to(self.root) not in (monitor.LATEST, monitor.SIDECAR)}

    def check(self, code, status):
        self.assertEqual(monitor.main(), code)
        self.assertEqual(self.before, self.snapshot())
        sidecar = (self.root / monitor.SIDECAR).read_text(encoding="utf-8")
        report = json.loads((self.root / monitor.LATEST).read_bytes())
        self.assertEqual(report, json.loads(sidecar.removeprefix(monitor.PREFIX).strip()[:-1]))
        self.assertEqual(report["status"], status)
        self.assertTrue(report["checked_at"].endswith("+00:00"))
        self.assertIsNone(report["cost"]["hosted_usd"])
        return report

    def test_unchanged_replay_is_bounded_and_counts_complete_payloads(self):
        first = self.check(0, "unchanged")
        self.catalog["dataset"].append({"title": "Unrelated CMS edit"})
        second = self.check(0, "unchanged")
        self.assertNotEqual(first["catalog_sha256"], second["catalog_sha256"])
        self.assertEqual(first["editions"], second["editions"])
        self.assertEqual(second["checked"], 2)
        self.assertEqual(second["storage"]["raw_bytes"], sum(map(len, self.csv.values())))
        self.assertEqual(second["downloaded_bytes"], second["csv_bytes"] + second["catalog_bytes"])
        self.assertEqual(list((self.root / "data/monitor").iterdir()), [self.root / monitor.LATEST])

    def test_new_year_never_joins_the_cohort(self):
        self.catalog["dataset"].append(entry(2025))
        result = self.check(2, "review")
        self.assertEqual(result["new_years"], [2025])
        self.assertEqual(result["checked"], 2)
        self.assertEqual(self.get.call_count, 3)

    def test_metadata_and_silent_same_size_revision(self):
        self.csv[next(iter(self.csv))] = b"id,value\n0,xyz\n"
        self.catalog["dataset"][1]["distribution"][0]["modified"] = "2026-11-11"
        result = self.check(2, "review")
        self.assertEqual(result["changed_years"], [2023, 2024])
        self.assertEqual([e["changes"] for e in result["editions"]], [["sha256"], ["modified"]])

    def test_missing_edition_never_passes(self):
        self.catalog["dataset"].pop()
        result = self.check(1, "failed")
        self.assertEqual(result["missing_years"], [2024])
        self.assertEqual(result["checked"], 0)

    def test_invalid_schema_and_partial_download_failure(self):
        first, second = self.csv
        self.csv[first] = b"id,wrong\n0,abc\n"
        self.csv[second] = TimeoutError("confidential network details")
        result = self.check(1, "failed")
        self.assertEqual(result["checked"], 0)
        self.assertEqual(result["changed_years"], [2023])
        self.assertEqual(len(result["errors"]), 2)
        self.assertNotIn("confidential", str(result))
        self.assertEqual(result["csv_bytes"], len(self.csv[first]))

    def test_catalog_outage_replaces_only_the_observation(self):
        self.check(0, "unchanged")
        self.get.side_effect = TimeoutError()
        result = self.check(1, "failed")
        self.assertEqual(result["checked"], 0)
        self.assertEqual(result["downloaded_bytes"], 0)
        self.assertTrue(result["errors"])

    def test_clean_checkout_does_not_need_the_warehouse_or_csv_cache(self):
        with TemporaryDirectory() as fresh:
            self.root = Path(fresh)
            with patch.object(monitor, "ROOT", self.root), patch.object(capture, "ROOT", self.root):
                capture.save(self.root / capture.LOCK, self.before[capture.LOCK][0])
                self.before = self.snapshot()
                report = self.check(0, "unchanged")
                self.assertEqual(report["checked"], 2)
                self.assertEqual(sum(report["storage"].values()), 0)


if __name__ == "__main__":
    unittest.main()
