"""Independent arithmetic and linked-report checks for the national screen."""
from datetime import date,timedelta
from decimal import Decimal as D
from unittest import TestCase

from pipeline.portable import assignment


class RetirementTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=assignment("retirement-data.js")
        cls.s=cls.data["screen"]
        cls.ledger=cls.s["ledger"]

    def test_scope(self):
        self.assertEqual(self.data["parent"],assignment("connecticut-data.js")["id"])
        self.assertEqual(len({r["id"] for r in self.data["sources"]}),20)
        self.assertEqual(self.s["scope"],dict(n=20222,providers=3704,states=51,positive=6251))
        pool=self.s["cohort"]
        self.assertEqual(len({r["ccn"] for r in pool}),len(pool))
        self.assertEqual(len(pool),847)
        self.assertEqual(sum(bool(r["report"]) for r in pool),833)
        self.assertEqual(sum(r["puf5"]==r["benefits"] and r["puf6"]==r["wages"] for r in pool),803)
        self.assertEqual(len(self.s["campuses"]),7)
        self.assertEqual({r["pool"] for r in pool if r["contributors"]==1},{"CT","MA","NH"})

    def test_same_period(self):
        shifts=self.s["shifted"]
        self.assertEqual(len(shifts),89)
        for x in shifts:
            a,b=self.ledger["e"+x["prev"]],self.ledger[x["report"]]
            for k in ("ccn","start","finish"):
                self.assertEqual(a[k],b[k])
            changes=[(b[k] or 0)-(a[k] or 0) for k in ("dc","annuity","nonqualified","pension")]
            self.assertEqual((sum(changes[:3]),changes[3]),(x["other_delta"],x["pension_delta"]))
            self.assertLess(x["other_delta"]*x["pension_delta"],0)
            self.assertEqual(sum(changes)==0,x["exact_swap"])
            self.assertEqual(b["benefits"]-a["benefits"],x["benefit_delta"])
        large=[x for x in shifts if min(abs(x["other_delta"]),abs(x["pension_delta"]))>=1000000]
        self.assertEqual((len(large),sum(bool(x["pool"]) for x in large),sum(bool(x["aligned"]) for x in large)),(32,12,11))
        fixed,=[x for x in shifts if x["exact_swap"] and not x["benefit_delta"]]
        self.assertEqual((fixed["ccn"],fixed["pension_delta"]),("140135",-8974838))

    def test_pairs(self):
        def consecutive(a,b):
            self.assertEqual(a["ccn"],b["ccn"])
            self.assertEqual(date.fromisoformat(a["finish"])+timedelta(days=1),date.fromisoformat(b["start"]))
        rows=self.s["switches"]
        self.assertEqual((len(rows),len({v["ccn"] for v in rows})),(226,163))
        self.assertEqual(sum(bool(v["base_pool"]) for v in rows),13)
        for v in rows:
            a,b=self.ledger[v["prev"]],self.ledger[v["report"]]
            consecutive(a,b)
            self.assertGreaterEqual((b["dc"] or 0)-(a["dc"] or 0),1000000)
            self.assertGreaterEqual((a["pension"] or 0)-(b["pension"] or 0),1000000)
        self.assertEqual((rows[0]["ccn"],rows[0]["delta1"]),("070036",79219938))
        for v in self.s["peaks"]:
            a,b,c=[self.ledger[v[k]] for k in ("prev","report","following")]
            consecutive(a,b)
            consecutive(b,c)
            self.assertEqual(v["excess"],(b["pension"] or 0)-(a["pension"] or 0)-(c["pension"] or 0))

    def test_rolling_windows(self):
        self.assertEqual(sum(a["positive"] for a in self.s["breakdown"]),3560)
        strict=[v for v in self.s["peaks"] if v["strict"] and v["excess"]>2]
        self.assertEqual(len({v["ccn"] for v in strict}),21)
        large=[v for v in strict if v["excess"]>=1000000]
        self.assertEqual(len(large),7)
        self.assertEqual([(v["ccn"],v["excess"]) for v in large if v["pool"]],[("070036",8468518)])
        self.assertEqual({v["ccn"] for v in strict if v["aligned"]},{"070036","390150"})
        ma,=[v for v in self.s["peaks"] if v["pool"]=="MA"]
        self.assertEqual([ma["p0"],ma["pension"],ma["p2"]],[None,None,None])

    def test_audit_scope(self):
        audits=self.data["audits"]
        self.assertEqual(audits["nine"]["pension_cases"],8)
        self.assertEqual(audits["ri"]["net_pension_over"],1900458)
        self.assertEqual(audits["broward"]["thrift_overstatement"],0)
        az=audits["az"]
        self.assertIsNone(az["pension_only_payment_effect"])
        self.assertEqual(az["oig_estimated_avoided_base_payments"],11600000)
        self.assertEqual(az["published"]["corrected"]["index"],"1.0528")
        groups=[az["published"][k+"_ccns"] for k in ("urban_floor","geographic_rural","redesignated_rural")]
        self.assertEqual([len(x) for x in groups],[45,3,6])
        self.assertEqual(set(sum(groups,[])),set(az["replay"]["inputs"]))

    def test_arizona_reconstruction(self):
        a=self.data["audits"]["az"]["replay"]
        factor=3856.27*(1.0627-1.0528)+459.41*(1.0627**.6848-1.0528**.6848)
        modeled={k:v["cases"]*float(v["tacmiv36"])*factor for k,v in a["inputs"].items()}
        self.assertEqual(len(modeled),54)
        self.assertEqual(round(sum(modeled.values())),11519986)
        self.assertEqual(round(modeled.pop("030024")),542116)
        self.assertEqual(round(sum(modeled.values())),10977869)
        self.assertEqual(a["elsewhere_pct"],"95.3")

    def test_sponsor_and_filing(self):
        m=self.data["maine"]
        for year in (2023,2024):
            cash=m["fiscal_cash"]
            self.assertEqual(cash[str(year)],m["audit"]["employer_cash"][str(year)])
            self.assertEqual(sum(cash[str(y)] for y in range(year-2,year+1)),m["rolling"][str(year)]["sum"])
        self.assertEqual(self.ledger["827392"]["pension"]-self.ledger["e766073"]["nonqualified"],-4816147)
        self.assertEqual(self.ledger["844101"]["nonqualified"],38368143)
        for v in self.s["prelim"]:
            self.assertEqual(v["benefits"],self.ledger[v["report"]]["benefits"])

    def test_payroll(self):
        item=self.data["payroll"]
        self.assertEqual(item["audited"]-item["salary"],1)
        self.assertEqual(self.ledger[item["report"]]["dc"],item["line1"])
        self.assertEqual(item["line1"]*100,7*item["required_salary"])
        self.assertEqual(item["all_salary_cents"],2065238357)
        self.assertGreater(item["required_salary"],4*item["audited"])
        self.assertEqual(round(item["line1"]*100/item["salary"],2),30.01)

    def test_connecticut(self):
        full=self.data["ct"]
        for variant,target in [(full,3548733336),(full["threshold"],1621057804)]:
            rows=variant["records"]
            self.assertEqual(len({x["ccn"] for x in rows}),26)
            self.assertEqual(sum(x["hospital_specific"] for x in rows),3)
            for x in rows:
                self.assertEqual(x["before"],max(12246,x["pre_floor"],variant["floor"]))
            differences=[D(x["cases"])*D(x["case_mix"])*6848*D(".66")*(12980-x["before"])/100 for x in rows]
            self.assertEqual(round(sum(differences)),target)
            self.assertEqual(variant["all"]["cents"],target)
            self.assertEqual(round(sum(v for x,v in zip(rows,differences) if x["ccn"]!="070036")),variant["peers"]["cents"])
            self.assertLess(target,variant["unprotected"]["cents"])
        self.assertEqual(full["threshold"]["peers"]["cents"],1563038063)
