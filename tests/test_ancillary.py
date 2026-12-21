"""Regression checks for national scope, reversed comparisons and the fixed pool."""
from decimal import Decimal
from unittest import TestCase

from pipeline.ancillary_screen import search
from pipeline.dsh_charge import allocation, s10
from pipeline.portable import assignment


class NationalTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = assignment("ancillary-data.js")
        cls.summary = cls.data["summary"]
        cls.rows = {r["report"]:r for r in cls.summary["examples"]}

    def test_denominators(self):
        s = self.summary
        self.assertEqual(s["reports"], sum(s["excluded"].values()) + 72558)
        self.assertEqual(s["exposure"]["three"], 20300)
        self.assertEqual(len(s["annual"]),14)
        for k,v in s["counts"].items():
            self.assertEqual(sum(y[k] for y in s["annual"]),v["reports"])
        self.assertEqual(s["counts"]["exact"]["reports"],1)
        self.assertEqual(s["counts"]["small"]["reports"],24)
        self.assertEqual(self.data["zeros"]["counts"]["exact_split"],1)

    def test_hendrick(self):
        a,b = self.rows["765141"],self.rows["763441"]
        self.assertEqual(a["blocks"][0]["core_error"],0)
        self.assertEqual(a["blocks"][0]["error"],5485)
        self.assertEqual(b["blocks"][0]["residual"],1)
        self.assertGreater(b["blocks"][0]["core_error"],58000000)
        other = [v for v in self.rows.values() if v["flags"]["fixed"] and v["ccn"]!="450229"]
        self.assertEqual(len(other),5)
        self.assertTrue(all(abs(r["gap"])<=1 for r in other))

    def test_subline_or_discontinuity(self):
        r=dict(anc=3000000,ip_anc=2000000,op_anc=1000000,gap=3000000,ip_gap=2000000,op_gap=1000000)
        rows=[(5000,1900000,0,4,None),(5001,100000,0,6,None),(5100,0,1000000,None,8)]
        self.assertEqual(search(r,rows)[0][0]["core_error"],0)
        self.assertFalse(search(r,rows[:2]+[(5200,0,1000000,None,8)])[0])
        self.assertGreater(search(dict(r,ip_anc=1999990,op_anc=1000010),rows)[0][0]["core_error"],0)

    def test_california(self):
        self.assertEqual(len(self.rows["799640"]["digits"]),2)
        for rid in ("760320","799640","832075"):
            r=self.rows[rid]
            state=r["state_accounts"]
            self.assertEqual(r["published"]["charges"],r["charges"])
            self.assertLess(abs(state["gross"]-r["gross"]),abs(state["gross"]-r["charges"]))
            self.assertTrue(all(v["error"]<=5 for v in r["digits"]))

    def test_aspirus(self):
        a = self.data["system"]
        self.assertEqual(len({r["ccn"] for r in a["members"]}),17)
        self.assertEqual(a["reported"]["income"],-1748028948)
        self.assertEqual(a["replace_patient_only"]["income"],-19874265)
        self.assertEqual(a["replace_patient_reverse_other"]["income"],59489523)
        self.assertEqual(a["replace_both"]["income"],59312578)
        self.assertLess(a["replace_both"]["patient_margin"],0)
        self.assertEqual(a["lake"]["income"]+a["duluth"]["income"]+a["omit_both"]["income"],59312578)
        self.assertEqual([r["ccn"] for r in a["members"] if r["gross"] is None],["241308"])

    def test_fixed_pool(self):
        p = self.data["payment"]
        self.assertEqual(p["recipients"],2400)
        self.assertEqual(p["published"]["residual_cents"],-13)
        self.assertEqual(p["joint"]["delta_cents"],7577110)
        self.assertEqual(p["digits"],p["joint"])
        for m in p["records"]:
            self.assertEqual(s10(m["cells"],m["filed"]["charges"])["ucc"],m["years"][2])
            self.assertEqual(m["joint_cents"]-m["published_cents"],m["delta_cents"])
        self.assertEqual(p["joint"]["others_cents"]+p["joint"]["delta_cents"],12)
        weights,cents,_ = allocation({"A":[1,1,1],"B":[1,1,1],"C":[0,0,0]})
        self.assertEqual(weights["A"],Decimal("0.5"))
        self.assertEqual(cents["C"],0)
        with self.assertRaises(ValueError):
            allocation({"A":[0,1,1]})
