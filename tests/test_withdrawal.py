"""Recompute the positive-rate scenarios from the source CSVs in Python.

The independent EDAC test deals with signed return days. Here the national
rows supply benchmarks only. Never turn a missing hospital into an average.
"""
from collections import Counter, defaultdict
import csv
from io import TextIOWrapper
import json
from math import exp, log, sqrt
from pathlib import Path
from statistics import linear_regression
import unittest
from zipfile import ZipFile

from pipeline import benchmark as bm, withdrawal as w

DATES = (bm.APR, bm.MAY, bm.AUG)


def chart():
    return json.loads((w.ROOT / w.OUTPUT).read_bytes()[len(w.PREFIX):-2])


def archives():
    """Select archive members by file suffix, independently of the loader."""
    rates, national, groups = defaultdict(dict), {}, Counter()
    for date in DATES:
        with ZipFile(bm.BRONZE / f"hospitals_{date}.zip") as pack:
            for name in pack.namelist():
                if "REH_" in name or "__MACOSX" in name:
                    continue
                if not name.endswith(tuple(f"{stem}-{level}.csv"
                        for stem in ("Unplanned_Hospital_Visits", "Complications_and_Deaths")
                        for level in ("Hospital", "National"))):
                    continue
                with TextIOWrapper(pack.open(name), encoding="utf-8-sig") as file:
                    for r in csv.DictReader(file):
                        m = r["Measure ID"]
                        if not m.startswith(("READM_30_", "MORT_30_")) and m not in (
                                "COMP_HIP_KNEE", "Hybrid_HWM", "Hybrid_HWR", *bm.EDAC):
                            continue
                        if name.endswith("National.csv"):
                            if date == bm.AUG and m != "Hybrid_HWR":
                                fields = ("Fewer", "Average", "More") if m in bm.EDAC else ("Better", "Same", "Worse")
                                groups["national"] += sum(int(r["Number of Hospitals " + k]) for k in fields)
                            if m not in bm.EDAC and r["National Rate"] != "Not Available":
                                national[date, m] = float(r["National Rate"])
                        elif r["Lower Estimate"] != "Not Available":
                            if date == bm.AUG:
                                groups["public"] += 1
                            if m in bm.EDAC:
                                continue
                            label = {"Better": -1, "No": 0, "Worse": 1}[r["Compared to National"].split()[0]]
                            score = float(r["Score"])
                            lo, hi = float(r["Lower Estimate"]), float(r["Higher Estimate"])
                            if date == bm.AUG and not lo <= score <= hi:
                                groups[m] += 1
                            x = int(r["Denominator"]) * score * 0.01
                            observations = rates[date, m]
                            if r["Facility ID"] in observations:
                                raise ValueError("Repeated facility")
                            observations[r["Facility ID"]] = (score, x, (3.92 / log(hi / lo))**2, label)
    return rates, national, groups


class Withdrawal(unittest.TestCase):
    def test_payload_and_transition_totals(self):
        data = chart()
        assets = {p: (w.ROOT / p).read_bytes() for p in (*w.INPUTS, w.OUTPUT)}
        w.verify_public(assets)
        with self.assertRaises(ValueError):
            w.verify_public({**assets, w.MODEL: assets[w.MODEL] + b" "})
        self.assertEqual(len(data["order"]), 41)
        self.assertEqual(len(data["measures"]), 98)
        self.assertEqual([(r["labels"], r["changed"], r["facilities"], r["affected"])
                          for r in data["totals"] if r["trial"] == 0 and r["rounded"]], [
            (43489, 4842, 4273, 2351), (8292, 3143, 3677, 2050), (35197, 1699, 4270, 1173)])

    @unittest.skipUnless(all((bm.BRONZE / f"hospitals_{d}.zip").exists() for d in DATES), "Requires CMS archives")
    def test_two_earlier_patterns_and_historical_check(self):
        rates, national, groups = archives()
        self.assertEqual(groups, {"public": 43489, "national": 44268, "Hybrid_HWM": 117})
        self.assertNotIn((bm.AUG, "Hybrid_HWR"), rates)
        common = []
        data = chart()
        for t, (training, target) in enumerate(((bm.MAY,bm.AUG), (bm.APR,bm.AUG), (bm.APR,bm.MAY))):
            for rounded in (0, 1):
                changed, facilities = set(), set()
                included = [r for r in data["measures"] if r["trial"] == t
                            and r["rounded"] == rounded and r["family"] != "days"]
                self.assertEqual({r["measure"] for r in included}, {m for d,m in rates
                                 if d == target and (training,m) in rates})
                for r in included:
                    m = r["measure"]
                    _, x, precision, _ = zip(*rates[training,m].values())
                    slope, intercept = linear_regression(x, precision)
                    ref = national[target,m]
                    counts = Counter()
                    for key, (score, exposure, _, label) in rates[target,m].items():
                        radius = 1.96 / sqrt(intercept + slope * exposure)
                        lo, hi = score * exp(-radius), score * exp(radius)
                        if rounded:
                            lo, hi = round(lo,1), round(hi,1)
                        new = -1 if hi < ref else 1 if lo > ref else 0
                        facilities.add(key)
                        if new != label:
                            changed.add((m,key,new))
                            counts["changed"] += 1
                            counts[{-1:"better", 1:"worse", 0:"lost"}[new]] += 1
                    self.assertEqual(r["labels"], len(rates[target,m]))
                    for k in ("changed","better","worse","lost"):
                        self.assertEqual(counts[k], r[k], (m,t,rounded,k))
                result, = [r for r in data["totals"] if r["scope"] == "rates"
                           and r["trial"] == t and r["rounded"] == rounded]
                self.assertEqual(len({key for _,key,_ in changed}), result["affected"])
                self.assertEqual(len(facilities), result["facilities"])
                if rounded and target == bm.AUG:
                    common.append(changed)
        self.assertEqual(len(common[0] & common[1]), 1291)


if __name__ == "__main__":
    unittest.main()
