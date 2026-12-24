"""Test the interval-order hypothesis without constructing individual classifications."""
from importlib.util import find_spec
from math import log
from pathlib import Path
import unittest
from unittest.mock import patch

from pipeline import interval_order as order


class SourceControl(unittest.TestCase):
    def test_changed_projection_never_enters_the_audit(self):
        with patch.object(Path, "exists", return_value=True), \
                patch.object(Path, "read_bytes", return_value=b"changed"), \
                patch.object(order.benchmark, "quality") as archives:
            from unittest.mock import Mock
            with self.assertRaisesRegex(ValueError, "changed quality interval"):
                order.load(Mock())
            archives.assert_not_called()

    def test_verify_requires_both_prior_anchors_and_a_placebo(self):
        with self.assertRaisesRegex(ValueError, "diagnostics"):
            order.verify([])


@unittest.skipUnless(find_spec("numpy") and find_spec("duckdb"), "Install requirements-study.txt")
class OrderControls(unittest.TestCase):
    def test_source_order_and_eligibility(self):
        import duckdb

        with duckdb.connect() as db, patch.dict(order.EXPECTED, {order.MAY: 2}):
            db.execute("""
                CREATE TABLE quality_intervals AS
                SELECT DATE '2026-05-13' revision, 'COMP_HIP_KNEE' measure, *
                FROM (VALUES (9, 30, 4.0, 1, 4), (3, 25, 3.0, 1, 3),
                             (6, NULL, NULL, NULL, NULL), (12, 24, 3.0, 1, 4),
                             (13, 30, 3.0, 0, 4), (14, 30, 3.0, 2, 2))
                     AS r(source_row, cases, score, low_estimate, high_estimate)
            """)
            exposure, score, span = order._panel(db, order.MAY)
            self.assertEqual(exposure.tolist(), [.75, 1.2])
            self.assertEqual(score.tolist(), [3, 4])
            self.assertAlmostEqual(span[0], log(3))
            self.assertAlmostEqual(span[1], log(4))
            db.execute("UPDATE quality_intervals SET source_row=3 WHERE source_row=9")
            with self.assertRaisesRegex(ValueError, "coverage"):
                order._panel(db, order.MAY)

    def test_order_mapping_with_ties_duplicates_and_two_digit_ids(self):
        """Replay a tiny example with Python lists and distinct recipient buckets."""
        import numpy as np

        size, draws, seed = 12, 53, 91
        width = np.arange(size, dtype=float) + .5
        score = np.array([4, 2, 3, 3, 1, 1, 1, 4, 2, 5, 6, 6], dtype=float)
        received = [[] for _ in range(size)]
        rng = np.random.default_rng(seed)
        for _ in range(draws):
            ids = sorted(rng.integers(size, size=size))
            present = sorted(set(ids))
            offsets = rng.integers([ids.count(recipient) for recipient in present])
            text = sorted(range(size), key=lambda i: str(i + 1))
            inverse = [text.index(i) for i in range(size)]
            scenarios = (ids,
                         sorted(ids, key=lambda i: score[i]),
                         sorted(ids, key=lambda i: -score[i]),
                         rng.permutation(ids),
                         [ids[i] for i in text],
                         [ids[i] for i in inverse])
            for recipient, offset in zip(present, offsets, strict=True):
                j = ids.index(recipient) + offset
                received[recipient].append([width[source[j]] for source in scenarios])

        expected = [np.mean(draws_for_recipient, axis=0) for draws_for_recipient in received]
        result = order._assign(width, score, draws, seed)
        np.testing.assert_allclose(result, expected)
        np.testing.assert_allclose(result[:, 0], width)
        self.assertFalse(np.allclose(result[:, 4], result[:, 5]))
        with self.assertRaisesRegex(ValueError, "never sampled"):
            order._assign(width, score, draws=0)

    @unittest.skipUnless(order.PARQUET.is_file() or order.benchmark.BRONZE.is_dir(),
                         "Requires the reviewed public table or the retained CMS archives")
    def test_public_aggregate_and_scale_mismatch(self):
        import duckdb

        with duckdb.connect() as db:
            order.load(db)
            results = order.audit(db)
        order.verify(results)
        august, earlier, placebo = results
        self.assertEqual([r["rows"] for r in results], [1706, 1706, 1655])
        self.assertAlmostEqual(august["slope"], .9843602012)
        self.assertAlmostEqual(earlier["intercept"], 9.3526710057)
        self.assertEqual(earlier["slope"], placebo["slope"])
        self.assertAlmostEqual(august["published"]["mean"], 1.22647224)
        self.assertAlmostEqual(august["ascending"]["mean"], 1.10283585)
        # The observed drop is much larger than the rank diagnostic predicts.
        def drop(series):
            return series["median_901_1000"] - series["median_1001_1100"]

        self.assertAlmostEqual(drop(august["published"]), .12353038)
        self.assertAlmostEqual(drop(august["ascending"]), .00250778)
        self.assertGreater(placebo["correlations"]["own"], .94)
        august["correlations"]["ascending"] = 0
        with self.assertRaisesRegex(ValueError, "diagnostics"):
            order.verify(results)
