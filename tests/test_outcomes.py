"""Offline checks for the specific published heart failure measures."""

import csv
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline import outcomes as o


def fixture(dataset="ynj2-r877", **edits):
    measure, start, end, release, file = o.MEASURES[dataset]
    date_text = lambda v: o.datetime.fromisoformat(v).strftime("%m/%d/%Y")
    row = {
        "Facility ID": "010001", "Facility Name": "Synthetic, Hospital", "State": "AL",
        "Measure ID": measure, "Measure Name": "Example", "Denominator": "50", "Score": "12.3",
        "Lower Estimate": "Not Available", "Higher Estimate": "Not Available",
        "Compared to National": "Not Available", "Footnote": "", "Start Date": date_text(start),
        "End Date": date_text(end),
    }
    file_content = io.StringIO(newline="")
    writer = csv.DictWriter(file_content, fieldnames=row.keys())
    writer.writeheader()
    writer.writerow({**row, "Measure ID": "OTHER"})
    writer.writerow({**row, **edits})
    blob = file_content.getvalue().encode()
    url = o.CMS + "sites/default/files/resources/fixture/" + file
    catalog = o.CMS + "dataset/" + dataset
    meta = json.dumps({"identifier": dataset, "released": release, "modified": release,
                       "landingPage": catalog, "distribution": [{"downloadURL": url}]})
    e = dict(id=dataset, measure=measure, measure_name="Example", begin=start, end=end,
             rows=2, encoding="utf-8-sig", path=(o.RAW / file).as_posix(), sha256=o.digest(blob),
             bytes=len(blob), url=url, catalog=catalog, modified=release, publisher_date=release,
             captured_at=release + "T12:00:00+00:00", metadata_json=meta, metadata_bytes=len(meta),
             metadata_url=o.CMS + "api/1/metastore/schemas/dataset/items/" + dataset,
             metadata_sha256=o.digest(meta.encode()), metadata_path=(o.RAW / (dataset + ".json")).as_posix())
    return e, blob


class OutcomesTest(unittest.TestCase):
    def test_denominator_is_not_used_to_reconstruct_events(self):
        row, = o.normalize(*fixture())
        self.assertEqual((row["ccn"], row["score"], row["denominator"]), ("010001", "12.3", "50"))
        self.assertEqual((row["measure"], row["source_record"]), ("MORT_30_HF", 2))
        self.assertEqual((row["begin"], row["end"]), ("2022-07-01", "2025-06-30"))
        self.assertEqual((row["lower"], row["higher"], row["comparison"]), ("", "", "Not Available"))

    def test_missing_data_remain_missing(self):
        for flag in ("1", "5", "7", "19"):
            row, = o.normalize(*fixture(Score="Not Available", Denominator="Not Available", Footnote=flag))
            self.assertEqual((row["status"], row["score"], row["denominator"], row["footnote"]),
                             ("unavailable", "", "", flag))

    def test_numeric_cautions_and_zero_are_preserved(self):
        for code in ("23", "29"):
            row, = o.normalize(*fixture("632h-zaca", Footnote=code, Score="0"))
            self.assertEqual((row["score"], row["footnote"], row["status"]), ("0", code, "reported"))
            self.assertEqual((row["begin"], row["end"]), ("2023-07-01", "2025-06-30"))

    def test_reject_unexpected_dates_suppression_or_schema(self):
        for change in ({"Start Date": "07/01/2023"}, {"Facility ID": "10001"}, {"Denominator": "24"},
                       {"Footnote": "1"}, {"Score": "Not Available"}, {"Score": "100.01"},
                       {"Score": "NaN"}, {"Lower Estimate": "12.1"}, {"Measure ID": "OTHER"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                o.normalize(*fixture(**change))
        entry, data = fixture()
        with self.assertRaisesRegex(ValueError, "duplicate CCN"):
            o.normalize(entry, data + data.splitlines(keepends=True)[-1])

    def test_verified_replay_fetch_and_corruption(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(o, "ROOT", root))
        batches = [fixture(key) for key in o.MEASURES]
        output, counts = o.export(batches)
        lock = dict(editions=[e for e, _ in batches], counts=counts, output=dict(
            columns=list(o.FIELDS), path=o.OUTPUT.as_posix(), bytes=len(output), rows=2, sha256=o.digest(output)))
        o.save(root / o.LOCK, json.dumps(lock).encode())
        files = [data for _, data in batches]
        with patch.object(o, "download", side_effect=[files[0], b"tampered", *files]) as get:
            with self.assertRaises(FileNotFoundError):
                o.run(verify=True)
            get.assert_not_called()
            with self.assertRaisesRegex(ValueError, "CSV mismatch"):
                o.run(fetch=True)
            self.assertFalse((root / o.RAW).exists())
            self.assertEqual(o.run(fetch=True), counts)
            self.assertEqual(o.run(verify=True), counts)
            target = root / o.OUTPUT
            target.unlink()
            o.run()
            self.assertEqual(target.read_bytes(), output)
            target.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "extract mismatch"):
                o.run(fetch=True)
            self.assertEqual(target.read_bytes(), b"changed")
            self.assertEqual(get.call_count, 4)
