"""Independent expected controls for the national benchmark and citation trail."""
import json
from pathlib import Path
from unittest import TestCase

from pipeline.holy_family import paired_omissions, rate_set
from decimal import Decimal


class FollowupTests(TestCase):
    @classmethod
    def setUpClass(cls):
        output = Path(__file__).resolve().parents[1] / "site/investigations-data.js"
        cls.p = json.loads(output.read_bytes().split(b" = ",1)[1].strip()[:-1])["family"]["publications"]

    def test_scope(self):
        self.assertEqual(self.p["lines"],[4289,21654,62105])
        self.assertEqual(self.p["discharges"],[4233,73220874,9587])
        self.assertEqual(self.p["single"]["n"],4391)
        self.assertEqual(self.p["single_median"],9650)
        self.assertNotEqual(self.p["single_median"],9609)
        self.assertEqual(self.p["operating"],[4360,246758470925])

    def test_national(self):
        with_row, omitted, paired = (self.p[k] for k in ("original","omitted","paired"))
        self.assertEqual([r["n"] for r in (with_row,omitted,paired)],[4468,4467,4360])
        self.assertEqual([r["income"] for r in (with_row,omitted,paired)],[119470529885,117246359295,117246359295])
        self.assertEqual(with_row["income"]-omitted["income"],2224170590)
        self.assertEqual({r["revenue"] for r in (with_row,omitted,paired)},{1322625606061})
        self.assertEqual([round(r["net"],1) for r in (with_row,omitted,paired)],[9.0,8.9,8.9])
        self.assertEqual(round(with_row["operating"],1),-3.9)
        for r in (with_row,omitted):
            self.assertEqual(round(r["income"],-10),120000000000)
            self.assertNotEqual(round(r["income"],-9),120000000000)

    def test_indiana(self):
        e = self.p["indiana"]
        self.assertEqual([g[1] for g in e["groups"]],[21,30,31,16,16])
        self.assertEqual(sum(g[2] for g in e["groups"]),31425238110)
        self.assertEqual(sum(g[3] for g in e["groups"]),4041554244)
        self.assertEqual(e["state"]["expense"]-e["appendix"]["expense"],396879220)
        self.assertEqual(round(e["state"]["operating"],1),-4.8)
        self.assertEqual(round(e["appendix"]["operating"],1),-3.5)
        net = e["state"]["net"]
        self.assertEqual(round(net,1),12.9)
        for source, displayed, exact in (("original",43,42.4),("omitted",45,45.1)):
            us = self.p[source]["net"]
            self.assertEqual(round(100*(round(net,1)/round(us,1)-1)),displayed)
            self.assertEqual(round(100*(net/us-1),1),exact)

    def test_no_imputation(self):
        self.assertRaises(ValueError,rate_set,[dict(R="NA",U=Decimal(5),S=Decimal(1))])
        values = rate_set([dict(R=Decimal(100),U=Decimal(1),S=Decimal(80)),
                           dict(R="NA",U=Decimal(9),S=".")])
        self.assertEqual(values["net"],10)
        self.assertEqual(values["operating"],20)

    def test_paired_omissions(self):
        p = self.p["prism"]
        a,b = p["years"]
        self.assertEqual(b["service"]-a["service"],862946676)
        self.assertEqual(len(p["omissions"]),6)
        for test in p["omissions"]:
            for period,field in [(a,"prior"),(b,"latest")]:
                (excluded,) = [r for r in period["records"] if r["ccn"]==test["omitted"]]
                self.assertEqual(period["service"]-excluded["service"],test[field])
            self.assertEqual(test["latest"]-test["prior"],test["change"])
        self.assertEqual({v["omitted"]:v["change"] for v in p["omissions"]},
                         {"520177":1962945619,"520103":836197660,"520063":1167116768,
                          "520107":-1380327345,"520021":868798741,"520213":860001937})
        (only_loss,) = [v for v in p["omissions"] if v["latest"]<0]
        self.assertEqual((only_loss["omitted"],only_loss["prior"],only_loss["latest"]),
                         ("520107",320363060,-1059964285))
        self.assertEqual(paired_omissions([a,dict(b,records=b["records"][::-1])]),p["omissions"])
        for bad in (b["records"][:-1],b["records"][:-1]+[b["records"][0]],
                    b["records"][:-1]+[dict(b["records"][-1],ccn="000000")]):
            with self.assertRaises(ValueError):
                paired_omissions([a,dict(b,records=bad)])

    def test_prism_scope(self):
        x = self.p["prism"]
        a,b = x["years"]
        self.assertEqual([a["revenue"],b["revenue"]],[3545211943,4525481736])
        self.assertEqual([a["service"],b["service"]],[297120995,1160067671])
        self.assertEqual(x["scenario"],-1087412329)
        for group in (a,b):
            self.assertEqual({r["ccn"] for r in group["records"]},
                             {"520177","520213","520107","520103","520063","520021"})
            self.assertEqual(sum(r["service"] for r in group["records"]),group["service"])
