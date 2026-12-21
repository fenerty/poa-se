"""Regression tests for public dashboard and lineage projections."""
from copy import deepcopy
import json
import unittest

from pipeline import portable, portfolio_inputs as views


class PortfolioInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trace = portable.assignment("research-trace-data.js")
        cls.atlas = portable.assignment("release.js")
        cls.national = json.loads((portable.ROOT / "site/national-data.js").read_bytes()
                                  .split(b"window.MOC_NATIONAL = ")[1].strip().rstrip(b";"))
        cls.parents = [portable.assignment(n + ".js") for n in (
            "medicare-release", "relationships-release", "reconciliation-release", "reconciliation-data")]

    def test_every_dashboard_cell(self):
        projection = views.opening(self.trace, self.national, self.atlas)
        self.assertEqual(projection["swing"], 999803288)
        self.assertEqual(len(projection["groups"]), 1372)
        for key, group in zip(self.national["map"], projection["groups"], strict=True):
            self.assertEqual(key[:3], group[:3])
            for i in range(2):
                self.assertEqual(group[i+3], [key[i+4][j] for j in [0, 1, 4, 5]])
        maine, = [g for g in projection["groups"] if g[:3] == [2022, "STH", "ME"]]
        self.assertEqual(maine[3], [17, 16, 67672867, 6783996949])
        self.assertEqual(maine[4], [16, 16, -918372330, 4734489820])

    def test_disallow_stale_pair(self):
        trace = deepcopy(self.trace)
        trace["ranking"]["state_pair"]["second"] += 1
        with self.assertRaisesRegex(ValueError, "no longer reconciles"):
            views.opening(trace, self.national, self.atlas)

    def test_lineage_rejects_changed_artifact_or_parent(self):
        parents = deepcopy(self.parents)
        parents[1]["manifest"]["warehouse"] = "different"
        with self.assertRaisesRegex(ValueError, "parents"):
            views.lineage(*parents)
        parents = deepcopy(self.parents)
        parents[0]["manifest"]["files"]["warehouse/medicare.sql"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Code has changed"):
            views.lineage(*parents)

    def test_portable_selections(self):
        assets = {"site/" + p: (portable.ROOT / "site" / p).read_bytes()
                  for p in ("home-figures.js", "lineage-code.js")}
        views.verify(assets, portable.assignment, self.national)
        assets["site/lineage-code.js"] += b" "
        with self.assertRaisesRegex(ValueError, "Stale portfolio"):
            views.verify(assets, portable.assignment, self.national)
