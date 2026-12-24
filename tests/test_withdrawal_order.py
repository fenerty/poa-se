"""Validate the ordering diagnostic independently of classification estimates."""
from importlib.util import find_spec
from math import log
from statistics import median
import unittest

from pipeline import withdrawal_order as order


class SignalGuard(unittest.TestCase):
    def test_missing_or_repeated_panels_fail_review(self):
        for rows in ([], [{"measure": "MORT_30_AMI"}] * 41):
            with self.assertRaisesRegex(ValueError, "withdrawal order"):
                order.verify(rows)


@unittest.skipUnless(find_spec("numpy"), "Install requirements-study.txt")
class AssignmentChecks(unittest.TestCase):
    def test_rates_and_signed_days_use_different_widths(self):
        row = ("01", "ME", 200, 4, 2, 6)
        x, _, width, _ = order._arrays([row], False)
        self.assertEqual(x[0], 8)
        self.assertAlmostEqual(width[0], log(3))
        signed = ("02", "ME", 200, -4, -50, 32)
        x, _, width, _ = order._arrays([signed], True)
        self.assertEqual(x[0], 200)
        self.assertEqual(width[0], 82)
        with self.assertRaisesRegex(ValueError, "nonpositive"):
            order._arrays([signed], False)
        with self.assertRaisesRegex(ValueError, "small denominators"):
            order._arrays([("03", "ME", 24, 4, 2, 6)], False)

    def test_geographic_means_and_quadratic_trends(self):
        import numpy as np

        x = np.array([3., 15., 5., 19., 42.])
        groups = ("ME", "PA", "ME", "PA", "WI")
        np.testing.assert_allclose(order._center(x, groups), [-1., -2., 1., 2., 0.])
        position = np.arange(len(x))
        polynomial = 5 - 9 * position + 3 * position ** 2
        np.testing.assert_allclose(order._detrend(x), order._detrend(x + polynomial))
        np.testing.assert_allclose(order._detrend(polynomial), np.zeros(len(x)), atol=1e-12)

    def test_variance_removed_is_relative_to_each_original_series(self):
        import numpy as np

        # Equal variance within and between states, plus a pure order trend.
        x = np.array([0., 2., 2., 4.])
        self.assertEqual(order._removed(x, order._center(x, ("A", "A", "B", "B"))), 50.)
        self.assertEqual(order._removed(x, x), 0.)
        y = np.arange(20.) ** 2
        self.assertEqual(order._removed(y, order._detrend(y)), 100.)
        with self.assertRaisesRegex(ValueError, "baseline variance"):
            order._removed(np.ones(4), x)

    def test_only_tied_donors_move(self):
        import numpy as np

        score = np.array([1.5, 5., 1.5, 3.8, 5.])
        order_by_key = np.argsort(order._reverse_ties(score))
        np.testing.assert_array_equal(order_by_key, [2, 0, 3, 4, 1])
        np.testing.assert_array_equal(score[order_by_key], np.sort(score))

    @unittest.skipUnless(order.benchmark.BRONZE.is_dir(), "Requires local CMS archives")
    def test_replay_across_all_published_panels(self):
        results = order.audit()
        order.verify(results)
        self.assertEqual(len(results), 41)
        self.assertEqual(len({(r["measure"], r["target"]) for r in results}), 41)
        august = {r["measure"]: r for r in results if r["target"] == order.AUG}
        self.assertEqual(set(august), order.benchmark.MEASURES - {"Hybrid_HWR"})
        controls = {"OP_32", "OP_35_ADM", "OP_35_ED", "OP_36"}
        rates = set(august) - order.benchmark.EDAC - controls
        self.assertEqual(sum(august[m]["n"] for m in rates), 35197)
        self.assertEqual(sum(august[m]["n"] for m in order.benchmark.EDAC), 8292)
        self.assertTrue(all(r["own"] > r["ascending"] for r in results
                            if r["target"] == order.MAY or r["measure"] in controls))

        def stronger(group, prefix=""):
            return {m for m in group if august[m][prefix + "ascending"] > august[m][prefix + "own"]}

        self.assertEqual(stronger(rates), rates - {"MORT_30_STK", "Hybrid_HWM"})
        self.assertEqual(stronger(order.benchmark.EDAC), {"EDAC_30_HF", "EDAC_30_PN"})
        self.assertEqual(len(stronger(rates, "within_")), 6)
        self.assertEqual(stronger(rates, "trend_"),
                         {"COMP_HIP_KNEE", "READM_30_HIP_KNEE", "READM_30_CABG"})
        self.assertEqual({r["measure"] for r in results if "reverse_ties" in r}, rates)
        for prefix, expected in (("", stronger(rates)),
                                 ("trend_", stronger(rates, "trend_") | {"MORT_30_CABG"})):
            self.assertEqual({m for m in rates if august[m][prefix + "reverse_ties"]
                              > august[m][prefix + "own"]}, expected)
        for prefix, expected in (("trend_", [73.1, 0.5, 59.1]), ("within_", [87.8, 11.6, 72.3])):
            shares = [round(median(august[m][prefix + "removed_" + field] for m in rates), 1)
                      for field in ("ascending", "own", "actual")]
            self.assertEqual(shares, expected)
        self.assertEqual(august["COMP_HIP_KNEE"]["ascending"], .773)
        self.assertEqual(august["READM_30_HIP_KNEE"]["trend_ascending"], .500)
        self.assertGreater(august["MORT_30_AMI"]["descending"], august["MORT_30_AMI"]["ascending"])
