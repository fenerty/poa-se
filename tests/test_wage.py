"""Test the schedule comparisons without sharing production aggregation code."""
from decimal import Decimal as D
from unittest import TestCase

from pipeline.portable import assignment
from pipeline.wage import apply_rate, keyed


class WageRateTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w=assignment("wage-data.js")

    def test_guard_joins(self):
        with self.assertRaises(ValueError):
            keyed([["070036"],["070036"]])
        for changes in ([("360068",8800,9000)]*2,[("360068",8800,10001)]):
            with self.assertRaises(ValueError):
                apply_rate(changes,{},"4245.76","360068")

    def test_current_correction(self):
        v=self.w["versions"]
        self.assertEqual((v["numeric"],v["changed"],v["at_least_001"],v["impact_changed"]),(3178,2671,64,2589))
        self.assertEqual(len({x["ccn"] for x in v["large"]}),64)
        self.assertEqual({x["ccn"] for x in v["large"] if x["ccn"][:2]!="36"},{"510023","510058"})
        self.assertTrue(all(abs(x["corrected"]-x["prior"])>=10 for x in v["large"]))
        self.assertEqual(set(v["hashes"]),{"2","3","4A"})
        self.assertEqual(len(set(v["hashes"].values())),3)
        self.assertEqual([x["prior"] for x in v["examples"]],[8812,None,8812])
        for x in v["examples"]:
            self.assertEqual(x["rate"],D(x["impact"])*10000)
        self.assertEqual(self.w["rates"]["pricer"]["36"]["geo"],"0.8888")
        self.assertEqual(self.w["oh"]["routes"]["360068"]["area"],"45780")
        self.assertEqual(self.w["oh"]["routes"]["250078"]["wage"],"25060")

    def test_ohio_exclusions_and_model(self):
        oh=self.w["oh"]
        rows=oh["impact"]["records"]
        self.assertEqual(len({r["ccn"] for r in rows}),59)
        self.assertEqual({r["ccn"] for r in rows if r.get("reason")=="no_impact"},
                         {"360037","360081","360090","360148","360192","360262"})
        self.assertEqual({r["ccn"] for r in rows if r.get("reason")=="termination"},{"360055","360080"})
        peers=[r for r in rows if "effect" in r and r["ccn"]!="360068"]
        self.assertEqual(sum("isolated_cents" in r for r in rows),50)
        for row in peers:
            expected=D(row["cases"])*D(row["case_mix"])*D("4245.76")*D(".0075")
            self.assertEqual(row["isolated_cents"],round(expected*100))
        clinic=max(peers,key=lambda row:row["isolated_cents"])
        self.assertEqual((clinic["ccn"],clinic["isolated_cents"]),("360180",121102131))
        for group,expected in ((peers,604375421),([r for r in peers if not r["hospital_specific"]],542033867)):
            units=sum(D(r["cases"])*D(r["case_mix"]) for r in group)
            self.assertEqual(round(units*D("4245.76")*D(".0075")*100),expected)
        self.assertEqual(oh["peers"],{"count":50,"cents":604375421})
        self.assertEqual(oh["peers_no_hsp"],{"count":37,"cents":542033867})
        self.assertNotIn("360068",oh["members"])
        for add,expected in [(True,0.8813),(False,0.8888)]:
            cents=oh["active_wages_cents"]+add*oh["toledo_wages_cents"]
            hours=oh["active_hours"]+add*oh["toledo_hours"]
            self.assertEqual(round(round(round(cents/100/hours,2)/58.82,4)*.973452,4),expected)

    def test_wilkes_spillover(self):
        nc=self.w["nc"]
        connected=[r for r in nc["records"] if "effect" in r]
        self.assertEqual((len(nc["records"]),len(connected)),(41,39))
        for rows,expected in ((connected,nc["all"]),([r for r in connected if r["ccn"]!="340064"],nc["peers"])):
            units=sum(D(r["cases"])*D(r["case_mix"])*(r["after"]-r["before"]) for r in rows)
            self.assertEqual(round(units*D("4028.62")/100),expected["cents"])
        self.assertEqual(nc["peers"],{"count":38,"cents":50302254})
        self.assertEqual(nc["no_hsp"],{"count":23,"cents":32646088})

    def test_preproposal_revision(self):
        a,b,c=[x["benefits"] for x in self.w["ct"]["history"]]
        self.assertGreater((b-a)/(c-a),.999)
        self.assertEqual((self.w["ct"]["up"],self.w["ct"]["down"]),(20,7))
