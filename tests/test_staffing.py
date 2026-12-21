"""Independent checks on the staffing replay and separate public cohort."""
import math
from unittest import TestCase

import numpy as np
import pandas as pd

from pipeline import pe_models as models
from pipeline.portable import assignment
from pipeline.staffing import LINES


class StaffingTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = assignment("staffing-data.js")

    def test_absorption_against_dummy_regression(self):
        # Reused controls link some pairs. Compare to explicit least squares.
        frame = pd.DataFrame([(pair, unit, k) for pair, units in enumerate(
            (("a","b"),("c","b"),("d","e"))) for unit in units for k in range(-3,4)],
            columns=["matchid","id","gap"]).drop(index=[0,25])
        frame["v"] = np.sin(frame.index)
        frame["u"] = np.cos(frame.index)
        d = pd.get_dummies(frame,columns=models.FE,dtype=float).drop(columns=["v","u"]).to_numpy()
        y = frame[["v","u"]].to_numpy()
        expected = y-d@np.linalg.lstsq(d,y,rcond=None)[0]
        np.testing.assert_allclose(models.absorb(frame,["v","u"],models.FE),expected,atol=1e-9)

    def test_coefficients(self):
        study = self.data["study"]
        models.check_table(study)
        self.assertEqual([study["core"][k]["n"] for k in ("early","late","both")],[3690,2230,4281])
        joint = study["core"]["both"]
        self.assertAlmostEqual(joint["late"]["b"],joint["pe"]["b"]+joint["rebound"]["b"])
        self.assertAlmostEqual(joint["late"]["se"],.064191,places=6)
        self.assertAlmostEqual(joint["rebound"]["p"],.069443,places=6)
        self.assertLess(joint["late"]["lo"],-17)
        self.assertGreater(joint["late"]["hi"],6)

    def test_scope(self):
        s = self.data["study"]
        self.assertEqual(s["coverage"]["cohort2006"],[102,1,97])
        self.assertEqual(s["coverage"]["counts_by_year"],[51,49,40,36])
        self.assertEqual(s["shared"]["both"]["n"],1562)
        self.assertEqual(s["shared"]["both"]["pairs"],68)
        self.assertEqual(s["follow"]["both"]["n"]-s["core"]["both"]["n"],749)
        self.assertAlmostEqual(s["follow"]["both"]["late"]["b"],-.124254,places=6)
        self.assertAlmostEqual(s["follow_without_2006"]["late"]["pct"],-2.324,places=3)
        self.assertEqual(s["broad"]["both"]["n"],4281)

    def test_deal_link_and_time_limits(self):
        r = self.data["followup"]
        d = r["deal"]
        self.assertEqual((d["linked"],d["deal"],d["matched"],d["dominant"]),(176,282,102,101))
        self.assertEqual(sum(d["sizes"]),152)
        self.assertEqual(d["newly_public"],[96,96,95,94])
        self.assertEqual((d["public_registry"],d["registry_ipo"]),(152,139))
        t = r["timeline"]
        self.assertEqual([t[str(y)]["model"]["n"] for y in range(2011,2015)],
                         [4467,4651,4833,5010])
        self.assertEqual(t["2012"]["added"],375)
        self.assertAlmostEqual(t["2012"]["model"]["late"]["pct"],-12.926,places=3)
        self.assertAlmostEqual(t["2012"]["model"]["rebound"]["p"],.5957,places=4)
        self.assertEqual(t["2014"]["inside"]["pairs"],96)
        self.assertAlmostEqual(t["2014"]["inside"]["rebound"]["pct"],-.2332,places=4)
        self.assertEqual(r["drop_deal"]["both"]["pairs"]+d["dominant"],222)

    def test_same_targets(self):
        r = self.data["followup"]
        f = r["fixed"]
        self.assertEqual((r["deal"]["fixed_deals"],r["deal"]["largest_fixed"]),(27,7))
        self.assertEqual(f["late_years"], self.data["study"]["coverage"]["counts_by_year"])
        self.assertEqual((f["control_ids"],f["controls_observed"],f["unique_rows"]),(44,51,1133))
        for key,n,pairs,pct,p in (("only",1200,52,7.2072,.2261),
                                  ("original_design",2082,97,7.7400,.1221),
                                  ("synchronized",1104,48,7.1204,.2622)):
            fit=f[key]["both"]
            self.assertEqual((fit["n"],fit["pairs"]),(n,pairs))
            change=100*((100+fit["late"]["pct"])/(100+fit["pe"]["pct"])-1)
            self.assertAlmostEqual(change,pct,places=4)
            self.assertAlmostEqual(change,fit["rebound"]["pct"])
            self.assertAlmostEqual(fit["rebound"]["p"],p,places=4)
            self.assertLess(fit["rebound"]["lo"],0)
            self.assertGreater(fit["rebound"]["hi"],0)
        self.assertEqual(sum(o["removed"] for o in f["omissions"]),52)
        self.assertEqual(len(f["omissions"]),11)
        self.assertTrue(all(o["p"]>.05 for o in f["omissions"]))
        self.assertAlmostEqual(f["censored"]["rebound"]["pct"],7.225,places=3)

    def test_own_baselines(self):
        f = self.data["followup"]["fixed"]
        a=f["raw"]
        self.assertEqual(a["period_rows"],[184,242,sum(f["late_years"])])
        self.assertEqual((a["n"],a["fell"],a["improved"],a["restored"],a["near"]),(52,27,11,4,8))
        self.assertEqual((a["above"],a["down10"],a["down10_restored"]),(21,20,3))
        self.assertEqual((f["available"]["fell"],f["available"]["restored"]),(27,5))
        self.assertEqual(f["complete"]["n"],18)
        np.testing.assert_allclose(a["means"],[59.63,58.40,58.30],atol=.005)

    def test_dates_and_cells(self):
        v = self.data["validation"]
        self.assertEqual(v["comparison"]["n"],836)
        self.assertEqual(v["comparison"]["opposite"],309)
        self.assertEqual(v["stable"]["n"],356)
        self.assertEqual(v["stable"]["opposite"],130)
        self.assertEqual(v["years"]["2016"]["below"],924)
        self.assertEqual(v["years"]["2016"]["valid"],962)
        self.assertEqual(len(LINES),13)
        for r in v["examples"]:
            self.assertEqual(r["begin"][:10],str(r["year"])+"-01-01")
            self.assertEqual(r["end"][:10],str(r["year"])+"-12-31")
            self.assertAlmostEqual(r["core"], sum(r[k] for k in LINES if r[k] is not None))
        a,b = [r for r in v["examples"] if r["ccn"]=="230024"]
        self.assertEqual((a["core"],a["rnhr"],b["core"],b["rnhr"]),(624241,1287114,1066658,1116310))
        self.assertIsNone(a["01100"])
        self.assertEqual(b["01100"],447082)

    def test_separate_design(self):
        e = self.data["external"]
        for typ, n in (("other",32),("hca",102)):
            sample = e[typ]
            self.assertEqual(sample["n"]+len(sample["exclusions"]),sample["clean"])
            self.assertEqual(len({r["ccn"] for r in sample["links"]}),n)
            for r in sample["links"]:
                self.assertEqual(len(set([r["ccn"]]+r["peers"])),4)
                self.assertTrue(all(c[:2]==r["ccn"][:2] for c in r["peers"]))
        p = e["matched"][0]
        self.assertEqual((len(p["links"]),p["controls"],len(p["tests"])),(12,29,6))
        for trial in p["tests"]:
            rows=[v for v in p["links"] if v["deal"]!=trial["omit"]]
            for col,field in (("line_change","lines"),("rn_change","rn")):
                pct=100*math.expm1(sum(r[col] for r in rows)/len(rows))
                self.assertAlmostEqual(trial[field],pct,places=5)
        self.assertLess(p["tests"][2]["lines"],0)
        self.assertGreater(p["tests"][2]["rn"],0)
        self.assertEqual(e["other"]["in_period"]["n"],19)
        self.assertEqual(e["other"]["extension"]["n"],13)
