"""Check the Wilkes correction against the selected federal track."""
from collections import Counter
from decimal import Decimal
from unittest import TestCase

from pipeline.portable import assignment


class WilkesTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case=assignment("wage-data.js")["case"]

    def test_three_hour_measures(self):
        x=self.case
        a,b=x["history"][-2:]
        self.assertEqual(int(a["hours"])-int(b["hours"]),146210)
        self.assertEqual(a["related"],b["related"])
        self.assertEqual(b["related"],"146208")
        self.assertEqual(int(a["total_hours"])-int(b["total_hours"]),144077)
        self.assertEqual(x["before"]["provider_hours"]-x["after"]["provider_hours"],137112)
        self.assertEqual(len(x["diffs"]),18)
        for k,(_,new) in x["diffs"].items():
            if k!="FC_date":
                self.assertEqual(x["settled"]["cells"][k][0],new)

    def test_only_one_rural_contributor_changed(self):
        x=self.case
        a,b=x["before"],x["after"]
        for column in ("hours","wages"):
            def change(k):
                return Decimal(b[k+"_"+column])-Decimal(a[k+"_"+column])
            self.assertEqual(change("rural"),change("provider"))
        for edition in (a,b):
            self.assertEqual(edition["rural_providers"],24)
            self.assertEqual(round(Decimal(edition["provider_wages"])/edition["provider_hours"],4),
                             Decimal(edition["ahw"]))
        self.assertEqual((a["rural_index"],b["rural_index"]),("0.8795","0.8803"))

    def test_adjusted_index_and_roster(self):
        x=self.case
        self.assertEqual((x["providers"],x["campuses"],x["nc"]),(3343,29,85))
        changes=x["changes"]
        self.assertEqual(len({r["ccn"] for r in changes}),69)
        self.assertEqual(Counter(r["ccn"][:2] for r in changes),
                         {"34":41,"41":10,"09":7,"08":6,"42":4,"44":1})
        wilkes,=[r for r in changes if r["ccn"]=="340064"]
        self.assertEqual([wilkes[k] for k in ("geo","pay","before","after")],
                         ["34","16740","0.9131","0.9140"])
        self.assertEqual(sum(r["before"]=="0.8795" and r["after"]=="0.8803" for r in changes),30)

    def test_national_snf_components(self):
        s=self.case["snf"]
        self.assertEqual([s["before_factor"],s["after_factor"]],["0.9997","0.9996"])
        delta=[x-y for area in ("urban","rural")
               for x,y in zip(s["before"][area],s["after"][area],strict=True)]
        self.assertEqual(Counter(delta),{0:3,1:8,2:1})
        self.assertEqual(s["labels"][3],"Nursing")
        self.assertEqual([s[key]["rural"][3] for key in ("before","after")],[11703,11701])

    def test_rural_nc_snf_index(self):
        s=self.case["snf"]
        self.assertEqual([s["before_index"],s["after_index"]],["0.7962","0.7992"])
        delta=Decimal(s["after_index"])-Decimal(s["before_index"])
        self.assertEqual(1000*Decimal(s["labor_share"])*delta, Decimal("2.133"))
