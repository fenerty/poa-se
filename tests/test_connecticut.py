"""Independent control totals for the two wage follow-ups."""
from decimal import Decimal
from unittest import TestCase

from pipeline.portable import assignment


class ConnecticutTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=assignment("connecticut-data.js")
        cls.ct=cls.result["case"]
        cls.replay=cls.result["replay"]

    def test_versions(self):
        prior=assignment("wage-data.js")
        self.assertEqual(self.result["parent"],prior["id"])
        self.assertEqual(len({s["id"] for s in self.result["sources"]}),35)
        self.assertEqual([x["benefits"] for x in self.ct["history"]],
                         [91915407,129214371,129214371,129215573,129215573,129215573])
        self.assertEqual([x["report"] for x in self.ct["reports"]],["793196","830234"])
        for r in self.ct["reports"]:
            self.assertEqual(r["state_retirement"][0],98153779)
            self.assertEqual(r["salaries"][0],264042862)
            self.assertEqual(r["status"],"1")

    def test_increment(self):
        early,late=[r["cells"] for r in self.ct["reports"]]
        self.assertNotIn("IVWG1",early)
        a=late["IVWG1"][0]
        b=late["IVWG4"][0]-early["IVWG4"][0]
        self.assertEqual(a+b,38949189)
        self.assertEqual(a+3*b,98210137)
        self.assertEqual(a+b-sum(self.ct["bridge"]["offsets"].values()),37300166)
        for amount in [a+3*b,98153779]:
            self.assertEqual(round(amount,-5),self.result["state"]["state_rounded"])
        self.assertEqual(a+3*b-98153779,56358)
        self.assertEqual(self.ct["next_year"]["cells"]["IVWG1"][0],88538653)
        self.assertLess(3*self.ct["next_year"]["cells"]["IVWG4"][0],3*b)

    def test_accounting_sensitivity(self):
        state=self.result["state"]
        self.assertEqual(sum(state["movements"]),122832257)
        self.assertEqual(state["reported"]+sum(state["movements"]),33439941)

    def test_rate_scenarios(self):
        for key,actual in [("scenario","1.1755"),("revised","1.2980")]:
            model=self.ct[key]
            hourly=round(Decimal(model["adjusted_cents"])/100/model["hours"],2)
            self.assertEqual(hourly,Decimal(model["ahw"]))
            rate=round(round(hourly/Decimal("58.82"),4)*Decimal(".973452"),4)
            self.assertEqual(rate,Decimal(actual))

    def test_sample_change(self):
        s=self.replay
        self.assertEqual(s["columns"],[0,0,2396])
        self.assertEqual(s["changed"],{"2023":1302})
        self.assertEqual((s["increases"],s["max_change"]),(532,101))
        self.assertEqual(s["added"],[["250078",2023,428952],["450097",2019,447920]])
        self.assertFalse(s["removed"])
        self.assertEqual(s["before"]["rows"]+2,s["after"]["rows"])
        self.assertEqual(s["held"]["rows"],14547)
        self.assertEqual([r["year"] for r in s["editions"]],list(range(2016,2028)))
        for r in s["editions"][:8]:
            self.assertEqual(r["joined"],r["impact"])
            self.assertLessEqual(r["joined"],r["table"])

    def test_linear_check(self):
        for k in ("before","held","after"):
            v=self.replay[k]
            self.assertEqual(v["providers"],2213)
            self.assertEqual(round(v["slope"],4),-.0014)
            self.assertEqual(round(v["se"],4),.0010)
            self.assertLess(v["ci95"][0],0)
            self.assertGreater(v["ci95"][1],0)
        self.assertLess(abs(self.replay["before"]["slope"]-self.replay["after"]["slope"]),.000001)

    def test_prior_projection(self):
        c=self.result["controls"]
        self.assertAlmostEqual((c["revised"]-c["before"])/(c["original"]-c["before"]),2.68888889)
        self.assertEqual(c["amounts"],[634360,637587])
