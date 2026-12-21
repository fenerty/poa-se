"""Independent checks of published values, scenario isolation and match boundaries."""
import json
from unittest import TestCase

from pipeline import investigations as inv


class PublicationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(inv.OUTPUT.read_bytes().split(b" = ",1)[1].strip()[:-1])

    def test_scenario(self):
        h = self.data["family"]
        self.assertEqual(inv.zero_options(2497200622), {249720622})
        self.assertEqual(inv.zero_options(10203), {1203,1023})
        self.assertFalse(inv.zero_options(123))
        self.assertEqual(h["screen"]["counts"], dict(all=86216,positive=63543,gap=3412,tested=1931))
        self.assertEqual(h["screen"]["runner_up"][0], 86168)
        for measure, amount in h["original"].items():
            self.assertEqual(amount-h["test"][measure], 2247480000)
        self.assertEqual(h["test"]["gross"]-h["charges"], -2)
        self.assertEqual(h["test"]["income"]-h["wha"]["income"], -33410)
        for key, expected in (("original",96.5),("test",2.5)):
            self.assertEqual(round(100*(1-h["later"]["net"]/h[key]["net"]),1),expected)

    def test_system(self):
        h = self.data["family"]
        p = h["policy"]
        self.assertEqual(p["numeric"],4361)
        self.assertEqual(p["complete"],4344)
        amounts = {r["row"]:r["income"] for r in p["members"]}
        self.assertEqual(amounts,{4270:-5083741,4288:-25290909,4289:2224170590,4297:-1014341731,4310:9191237})
        self.assertEqual(sum(amounts.values()),1188645446)
        del amounts[4289]
        self.assertEqual(sum(amounts.values()),-1035525144)
        self.assertEqual(sum(amounts.values())+h["test"]["income"],-1058834554)
        self.assertLess(sum(amounts.values()), min(b["total"] for b in p["bars"]))
        self.assertEqual(sum(b["n"] for b in p["bars"]),117)
        self.assertEqual(sum(b["rows"] for b in p["bars"]),123)
        self.assertEqual(sum(b["total"] for b in p["bars"]),2529613498)
        self.assertEqual(p["national"],[4361,119470529885,117246359295])

    def test_chartis_limits(self):
        x = self.data["family"]["chartis"]
        self.assertEqual(x["excluded"],["520002","520033","520041","520091","520107","521300","521339"])
        self.assertEqual([a-b for a,b in zip(x["kept"]["totals"],x["target"])],[-1,-4,3,0])
        self.assertEqual(x["kept"]["median"],7.7)

    def test_study(self):
        rows = self.data["paper"]["rows"]
        expected = [302.5,271.9,224.7,211.2,210.3,192.5,184.5,172.4,171.2,163.5]
        self.assertEqual([r["amount"] for r in rows],expected)
        for i, misses in enumerate(([],[4],[1,4,6],[1,4,6])):
            actual = []
            for j, r in enumerate(rows):
                v = r["versions"][i]
                cells = v["cells"]
                value = cells["3"][0]-cells["4"][0]+cells.get("23",[0])[0]
                if round(value/1e6,1) != expected[j]:
                    actual.append(j+1)
                self.assertEqual(v["profit"],value)
            self.assertEqual(actual,misses)
        self.assertEqual([v["profit"] for v in rows[0]["versions"]],[302474941]*2+[470573289]*2)
        self.assertEqual(rows[1]["versions"][0]["cells"]["23"][0],431722)
        self.assertEqual(rows[3]["versions"][0]["profit"]-rows[3]["versions"][1]["profit"],110144531)

    def test_state(self):
        c = self.data["california"]
        self.assertEqual(c["counts"],dict(rows=61603,ids=3584,changed=62,groups=1344))
        self.assertEqual((len(c["groups"]),sum(len(g["changes"]) for g in c["groups"])),(48,62))
        a, = [g for g in c["groups"] if g["old_s"]*g["new_s"]<0]
        r, = a["changes"]
        self.assertEqual((a["size"],a["ids"],r["ccn"],r["csv"]),(248,13,"050373",1283))
        self.assertEqual((a["old_s"],a["old_n"]),(772675640,99887672305))
        self.assertEqual((a["new_s"],a["new_n"]),(-646195743,98450693044))
        for g in c["groups"]:
            for k, idx in (("s",2),("n",0)):
                self.assertEqual(g["new_"+k]-g["old_"+k],sum(v["new"][idx]-v["old"][idx] for v in g["changes"]))
        self.assertEqual(c["individual"],["050373","111305","011304"])
