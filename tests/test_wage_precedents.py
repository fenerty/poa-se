"""Keep historical case denominators and the source of each dollar estimate distinct."""
from pathlib import Path
from unittest import TestCase, skipUnless

from pipeline.wage_precedents import verify

ROOT = Path(__file__).resolve().parents[1]


@skipUnless((ROOT / "data/raw/wage-precedents").is_dir(), "Historical wage source documents")
class WageHistoryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history = verify()

    def test_nantucket_binding_floor(self):
        m = self.history["nantucket"]
        self.assertEqual((m["other_hospitals"],m["still_bound"]),(55,13))
        self.assertEqual(m["other_estimate"],133557039)
        self.assertEqual(sum(a["estimate"] for a in m["areas"]),m["other_estimate"])
        self.assertEqual(m["own_estimate"],156131)
        self.assertTrue(m["disputed_in_part"])
        for a in m["areas"]:
            self.assertEqual(a["corrected"],max(a["pre"],m["floor_after"]))
            self.assertLess(a["corrected"],a["assigned"])

    def test_sierra_excludes_own_provider(self):
        s = self.history["sierra"]
        self.assertEqual((s["other_hospitals"],s["areas"],s["own_estimate"]),(173,16,0))
        self.assertEqual((s["end"],s["other_estimate"]),("2017-03-31",216594))

    def test_case_amounts_are_claims(self):
        b,h = self.history["baystate"],self.history["hendrick"]
        self.assertGreater(b["request"],b["deadline"])
        self.assertEqual((b["hospitals"],b["claimed_loss"]),(39,115000000))
        self.assertEqual((h["other_providers"],h["amount_sought"]),(4,2000000))
        self.assertNotEqual(self.history["nantucket"]["year"],b["year"])
        for record in (b,h):
            self.assertNotIn("other_estimate",record)
