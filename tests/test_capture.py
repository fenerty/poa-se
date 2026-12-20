"""Small deterministic replicas of the catalog and two annual downloads."""

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline import capture


def dataset(year):
    # The latest CMS viewer URL can use the series ID. Only the CSV distribution
    # has a stable edition ID. The CSV isn't necessarily the first distribution.
    return {
        "@id": capture.SERIES_URL,
        "inSeries": [{"@id": capture.SERIES_URL}],
        "temporal": [{"startDate": f"{year}-01-01", "endDate": f"{year}-12-31"}],
        "distribution": [
            {"format": "API", "accessURL": capture.SERIES_URL},
            {"mediaType": "text/csv",
             "downloadURL": f"https://data.cms.gov/sites/default/files/{year}.csv",
             "modified": "2026-09-30",
             "resourcesAPI": f"https://data.cms.gov/data-api/v1/dataset-resources/"
                             f"00000000-0000-0000-0000-{year:012d}"},
        ],
    }


class CaptureTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.multiple(
            capture, ROOT=root, YEARS=(2023, 2024), HEADER=capture.digest(b"id\nvalue")
        ))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.active = root / capture.LOCK
        self.data = {"dataset": [{"title": "Other dataset"}, dataset(2024), dataset(2023)]}
        self.downloads = {
            row["distribution"][1]["downloadURL"]: f'id,value\r\n{i},"a\nb"\r\n'.encode()
            for i, row in enumerate(self.data["dataset"][1:])
        }
        self.get = self.enterContext(patch.object(
            capture, "get", side_effect=lambda url: self.catalog() if url == capture.CATALOG
            else self.downloads[url]
        ))

    def catalog(self):
        return json.dumps(self.data).encode()

    def test_discovery_ignores_alias_and_respects_configured_window(self):
        self.data["dataset"].append(dataset(2025))
        items = capture.discover(self.catalog())
        self.assertEqual([item["year"] for item in items], [2023, 2024])
        self.assertTrue(items[-1]["id"].endswith("2024"))
        self.data["dataset"].append(dataset(2024))
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            capture.discover(self.catalog())
        self.data["dataset"] = [dataset(2023)]
        with self.assertRaisesRegex(ValueError, "missing"):
            capture.discover(self.catalog())

    def test_offline_check_and_only_restore_missing_bytes(self):
        capture.refresh()
        lock = json.loads(self.active.read_bytes())
        self.get.reset_mock()
        capture.verify(lock)
        self.assertEqual(lock["editions"][0]["rows"], 1)
        row = lock["editions"][0]
        target = capture.ROOT / row["path"]
        target.unlink()
        with self.assertRaises(FileNotFoundError):
            capture.verify(lock)
        self.get.assert_not_called()
        capture.verify(lock, restore=True)
        self.get.assert_called_once_with(row["url"])
        target.unlink()
        self.downloads[row["url"]] = b"id,value\n0,changed\n"
        with self.assertRaisesRegex(ValueError, "differs"):
            capture.verify(lock, restore=True)
        self.assertFalse(target.exists())

    def test_refresh_stages_change_then_pin_and_rollback_offline(self):
        capture.refresh()
        original = self.active.read_bytes()
        with patch.object(capture, "now", return_value="2027-01-01T00:00:00+00:00"):
            capture.refresh()
        self.assertEqual(original, self.active.read_bytes())
        row = json.loads(original)["editions"][-1]
        self.downloads[row["url"]] = b"id,value\n33,changed\n"
        capture.refresh()
        self.assertEqual(original, self.active.read_bytes())
        archives = (capture.ROOT / capture.RAW / "locks").glob("*.json")
        candidate, = (path for path in archives if path.stem != capture.digest(original))
        self.get.reset_mock()
        capture.pin(candidate.stem)
        self.assertEqual(self.active.read_bytes(), candidate.read_bytes())
        capture.pin(capture.digest(original))
        self.assertEqual(self.active.read_bytes(), original)
        candidate.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "checksum"):
            capture.pin(candidate.stem)
        self.assertEqual(self.active.read_bytes(), original)
        self.get.assert_not_called()

    def test_drift_and_corruption_cannot_overwrite_a_snapshot(self):
        capture.refresh()
        original = self.active.read_bytes()
        lock = json.loads(original)
        row = lock["editions"][0]
        target = capture.ROOT / row["path"]
        with self.assertRaisesRegex(ValueError, "Refusing"):
            capture.save(target, b"corruption")
        self.assertEqual(target.read_bytes(), self.downloads[row["url"]])
        for bad in (b"id,other\n1,2\n", b"id,value\n", b"id,value\n1,2,3\n"):
            self.downloads[row["url"]] = bad
            with self.assertRaises(ValueError):
                capture.refresh()
        self.assertEqual(self.active.read_bytes(), original)
        row["path"] = "../untrusted.csv"
        with self.assertRaisesRegex(ValueError, "content address"):
            capture.verify(lock, restore=True)


if __name__ == "__main__":
    unittest.main()
