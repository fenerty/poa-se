"""Separate national benchmark, provider counts and single-provider calculation paths."""
from decimal import Decimal
from unittest import TestCase

from pipeline.portable import assignment
from pipeline.wage_floor import _variant


class WageFloorTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = assignment("wage-data.js")["floor"]

    def test_rural_benchmarks(self):
        for label, national, factor, n in (("fr",58.83,.973492,3033),("cn",58.82,.973452,3034)):
            v = self.audit[label]
            self.assertEqual((v["national"],v["factor"],v["providers"]),(national,factor,n))
            self.assertEqual(set(v["imputed"]),{"DC","NJ","RI"})
            self.assertEqual(len(set(r["state"] for r in v["states"])),49)
            self.assertEqual({r["state"] for r in v["states"] if r["frontier"]},{"ND","SD","WY"})
            for r in v["states"]:
                self.assertEqual(r["published"],1.0 if r["frontier"] else r["floor"])
                self.assertEqual(max(m["floor"] or 0 for m in r["variants"]),r["floor"])

    def test_recipient_scope(self):
        ct,ma,nh = self.audit["singles"]
        self.assertEqual([(r["ccn"],r["matching"],r["rows"],r["numeric_matching"],r["floor"])
                          for r in (ct,ma,nh)],
                         [("070036",29,29,27,1.298),("220177",55,55,54,1.3072),
                          ("300003",10,13,10,1.1204)])
        for r in (ct,ma,nh):
            self.assertEqual(r["winners"],[1])
            self.assertEqual(set(r["members"])-set(r["outbound"]),{r["ccn"]})
            self.assertEqual(r["variants"][2]["n"],len(set(r["members"])|set(r["inbound"])))

    def test_national_uses_total_hours(self):
        wages = {"A":(Decimal("100.01"),1),"B":(Decimal("200.01"),3)}
        v = _variant(wages,set(wages),Decimal(50),Decimal(".98"))
        self.assertEqual(v,dict(n=2,ahw=75.01,index=1.5002,floor=1.4702))
        self.assertIsNone(_variant(wages,(),Decimal(50),Decimal(".98"))["floor"])
