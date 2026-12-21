from unittest import TestCase

from pipeline.digit_audit import components, options, selected


class DigitTests(TestCase):
    def test_only_single_side_components(self):
        cells = {"G2/01700/001":[31,1], "G2/01700/003":[31,2],
                 "G2/02701/001":[12,3], "G2/02701/002":[5000,4], "G2/02701/003":[5012,5],
                 "G2/02701/000":["PROFESSIONAL",6], "G2/02800/001":[43,7],
                 "G2/02800/002":[5000,8], "G2/02800/003":[5043,9]}
        leaves = components(cells, 5043)
        self.assertEqual(leaves, {"G2/01700/001":31, "G2/02701/001":12, "G2/02701/002":5000})
        self.assertEqual(options(leaves,4500), [(0,"G2/02701/002",5000,500)])
        self.assertIsNone(components(cells,5044))
        for key in ("G2/02701/003","G2/02800/001","G2/02800/002"):
            self.assertIsNone(components({**cells,key:[1,11]},5043))

    def test_internal_zero_and_adjacent_zeros(self):
        self.assertEqual(options({"k":10402734},9360000)[0], (0,"k",10402734,1042734))
        self.assertEqual(len(options({"k":2497200622},2247479998)), 1)
        self.assertEqual(options({"k":0,"j":-500,"s":1234},9), [])

    def test_keep_small_exact_matches_and_distinguish_scaled_threshold(self):
        self.assertTrue(selected(0,9,10,6119753178))
        self.assertFalse(selected(1,9,10,6119753178))
        self.assertTrue(selected(500,1_000_000,1_200_000,5_000_000))
        self.assertFalse(selected(501,1_000_000,1_200_000,5_000_000))
        self.assertTrue(selected(10_000,1_000_000,4_500_000,4_000_000))
        self.assertFalse(selected(10_001,1_000_000,4_500_000,4_000_000))
        self.assertFalse(selected(10_000,1_000_000,4_500_000,3_999_999))
        self.assertTrue(selected(114894,518219496,575927100,61848154))
