"""Check the hospital-to-rate joins and the expected reversal across editions."""
from decimal import Decimal as D, ROUND_HALF_UP
from unittest import TestCase

from pipeline.portable import assignment


class DempseyRecordsTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=assignment("dempsey-data.js")
        cls.ret=assignment("retirement-data.js")
        cls.ohs=cls.d["ohs"]
        cls.files=cls.ohs["reports"]

    def test_edition(self):
        self.assertEqual(self.d["parent"],self.ret["id"])
        self.assertEqual(len({s["id"] for s in self.d["sources"]}),33)
        self.assertEqual([f["fy"] for f in self.files],[2022,2023,2024,2025])
        for f in self.files:
            for field,change in f["change"].items():
                self.assertEqual(f["latest"][field]-f[field],change)
            self.assertEqual(f["change"]["subtotal"],f["change"]["line1"]+f["change"]["line4"])

    def test_warning_depends_on_stage(self):
        a,b,c=self.files[1:]
        self.assertEqual(b["line1"],0)
        self.assertEqual([f["line4"] for f in self.files],[23139191,24863822,22213836,13581567])
        self.assertEqual(b["line4"]-a["line4"]-c["line4"],-16231553)
        self.assertEqual(self.ohs["as_filed_gap"],-16231553)
        self.assertEqual(self.ohs["latest_gap"],8468518)
        self.assertEqual(self.ohs["latest_gap"]-self.ohs["as_filed_gap"],
                         b["change"]["line4"]-a["change"]["line4"]-c["change"]["line4"])
        self.assertEqual(self.d["checks"]["following_threshold"],b["latest"]["line4"]-a["latest"]["line4"])
        self.assertEqual(c["change"]["line4"],0)

    def test_wage_files(self):
        rows=self.d["puf"]
        self.assertEqual(len(rows),7)
        self.assertEqual(len({(r["ending"],r["revised"]) for r in rows}),7)
        for r in rows:
            self.assertEqual(r["fy"],r["ending"]+3)
            f=self.files[r["ending"]-2022]
            x=f["latest"] if r["revised"] else f
            self.assertEqual((x["benefits"],x["wages"]),(r["benefits"],r["wages"]))
        self.assertFalse(rows[-1]["revised"])
        self.assertEqual(rows[5]["benefits"]-rows[4]["benefits"],37300166)
        self.assertEqual(rows[5]["wages"]-rows[4]["wages"],38897238)

    def test_state_control(self):
        v=self.d["checks"]
        self.assertEqual(sum(v["sers"][1:]),99159772)
        self.assertEqual(v["prior_two"]+v["implied_later"],3*self.files[2]["latest"]["line4"])
        self.assertEqual(v["implied_original"],-32518264)
        self.assertEqual(v["implied_later"],56373158)
        self.assertEqual(sum(v["sers"]),135969406)
        y=self.d["state"]["years"]["2025"]
        self.assertGreater(y["arp_positive_cents"],y["arp_cents"])
        self.assertEqual(100*self.files[3]["line1"]-y["arp_positive_cents"],6079051304)
        self.assertEqual(self.d["state"]["deptid"],"UHC72000")

    def test_reclassifications(self):
        m=self.d["moves"]
        for x in m.values():
            self.assertEqual(sum(x["totals"][:2]),sum(x["totals"][2:]))
        self.assertEqual(m["Q"]["totals"][1],self.files[2]["allocation"]["total"])
        self.assertEqual(sum(v["amount"] for v in m["WJ"]["transfers"]),5012879)
        self.assertEqual(m["WI"]["totals"][0]-m["WI"]["totals"][2],55723)

    def test_public_review(self):
        mac=self.d["mac"]
        review=mac["review"]
        self.assertFalse(review["mac_desk_review"])
        self.assertTrue(review["cms_aberrancy_review"])
        self.assertIsNone(review["ccn_review_confirmed"])
        a,b=mac["s3"]
        self.assertEqual({v["active"]+v["deleted"] for v in [a,b]},{3072})
        self.assertEqual(a["deleted"]-len(review["restored"])+len(review["removed"]),b["deleted"])
        self.assertEqual(b["benefits"]-a["benefits"],1202)
        self.assertEqual(mac["fy28"]["revised"],"2027-01-29")

    def test_floor(self):
        t=self.d["rates"]
        for k,n in [("filed","1.1697"),("benefit_only","1.1755"),("revised","1.2980")]:
            v=t[k]
            ahw=(D(v["adjusted_cents"])/100/v["hours"]).quantize(D(".01"),rounding=ROUND_HALF_UP)
            relative=(ahw/D("58.82")).quantize(D(".0001"),rounding=ROUND_HALF_UP)
            raw=(relative*D(".973452")).quantize(D(".0001"),rounding=ROUND_HALF_UP)
            self.assertEqual(str(raw),n)
            self.assertEqual(v["floor"],n)
        rows=self.ret["ct"]["records"]
        for r in rows:
            self.assertEqual(max(r["cap"],r["pre_floor"],11697),r["before"])
        self.assertEqual(t["all"],dict(count=26,cents=3548733336))
        self.assertEqual(t["peers"],dict(count=25,cents=3395544523))
