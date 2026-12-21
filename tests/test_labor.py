"""Independent arithmetic and selection tests for the contract labor publication."""
from io import BytesIO
from unittest import TestCase

from pipeline import labor
from pipeline.portable import assignment


class LaborTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = assignment("labor-data.js")
        cls.groups = {s["id"]: s["results"] for s in cls.data["systems"]}

    def test_physical_rows(self):
        b = b"2,other\r\n" * 250000
        b += b"12,S300004,02400,00100,0\r\n12,S300005,00100,00200,35\n12,S300005,00100,00100,61"
        self.assertEqual(list(labor.cells(BytesIO(b))),
                         [("12", "benefits", 0, 250001), ("12", "contract", 61, 250003)])

    def test_profiles(self):
        records = self.data["profiles"]
        self.assertEqual((len(records), len({r["report"] for r in records})), (89, 89))
        self.assertEqual(len(self.data["empty"]), 7)
        values = [r for r in records if r["prism"] is not None]
        both = [r for r in values if r["contract"] is not None]
        self.assertEqual((len(values), len({r["ccn"] for r in values}), len(both)), (82, 17, 60))
        self.assertTrue(all(r["prism"] == r["benefits"] for r in records))
        self.assertFalse(any(r["prism"] == r["contract"] for r in both))
        self.assertIsNone(labor.total([{"a": None}], "a"))
        self.assertEqual(labor.total([{"a": None}, {"a": 0}], "a"), 0)
        sample, = [r for r in records if r["report"] == "825435"]
        self.assertEqual((sample["ccn"], sample["benefits"], sample["contract"]),
                         ("390006", 147892134, 25044134))

    def test_group_membership(self):
        old, new = self.groups["geo"]
        self.assertEqual([sum(r["prism"] for r in g["rows"] if r["prism"] is not None) for g in (old, new)],
                         [236900499, 298324203])
        self.assertEqual([len(g["rows"]) for g in (old, new)], [8, 9])
        self.assertEqual(new["net"], 3901434133)
        old_rows, new_rows = [{r["ccn"]:r for r in g["rows"]} for g in (old, new)]
        self.assertLess(old_rows["390337"]["days"],365)
        self.assertIsNone(new_rows["390337"]["contract"])
        common = {c for c in old_rows.keys() & new_rows.keys()
                  if all(r["days"] in (365,366) and None not in (r["benefits"],r["contract"])
                         for r in (old_rows[c],new_rows[c]))}
        self.assertEqual(sorted(common),self.data["panel"])
        self.assertEqual([sum(r[c]["contract"] for c in common) for r in [old_rows,new_rows]],
                         [163358564,39184866])
        self.assertEqual([sum(r[c]["wage"] for c in common) for r in [old_rows,new_rows]],
                         [166079086,39184108])
        self.assertEqual([c for c in common if new_rows[c]["contract"] > old_rows[c]["contract"]],["393047"])
        self.assertEqual(sum(r[c]["wage"]!=r[c]["contract"] for r in (old_rows,new_rows) for c in common),6)

    def test_rosters(self):
        current = {k:v[-1] for k,v in self.groups.items()}
        self.assertEqual([k for k,v in current.items() if v["direct"] == len(v["rows"])],["geo","fro"])
        self.assertEqual([k for k,v in current.items() if not v["match"]],["uci"])
        for item in current.values():
            self.assertEqual(len({r["ccn"] for r in item["rows"]}),len(item["rows"]))
            self.assertEqual(item["benefits"],sum(r["benefits"] or 0 for r in item["rows"]))
        self.assertEqual(current["uc"]["benefits"]-self.groups["uc"][0]["benefits"],90166078)
        self.assertFalse(self.groups["uc"][2]["match"])
        self.assertEqual(current["stl"]["net"],2619300693)

    def test_national(self):
        counts=self.data["national"]
        self.assertEqual(sum(counts.values()),6211)
        self.assertEqual(counts["down_up"]+counts["up_down"],1560)
        rows=[dict(ccn="000001",year=y,begin=f"{y}-01-01",end=f"{y}-12-31",days=365,
                   benefits=y,contract=2024-y) for y in (2022,2024)]
        self.assertEqual(labor.national(rows),{"up_down":1})
        self.assertEqual(labor.national(rows+[rows[-1]]),{"missing_or_multiple":1})
        rows[0]["contract"]=None
        self.assertEqual(labor.national(rows),{"blank":1})

    def test_ranking(self):
        for edition,counts in (("mirror",(18,10,19)),("current",(5,6,8))):
            rows=self.data["press"][edition]["rows"]
            self.assertEqual([r["rank"] for r in rows],list(range(1,21)))
            self.assertEqual(len({r["ccn"] for r in rows}),20)
            for r in rows:
                self.assertTrue(r["end"].startswith("2021-"))
                self.assertNotIn("benefits",r["matches"])
                self.assertNotEqual(round(r["benefits"]/1e6,1 if "." in r["published"] else 0),float(r["published"]))
            self.assertEqual(tuple(sum(k in r["matches"] for r in rows) for k in ("wage","contract"))+
                             (sum(bool(r["matches"]) for r in rows),),counts)
        old=self.data["press"]["mirror"]["rows"]
        self.assertEqual(old[17]["matches"],["contract"])
        self.assertEqual(old[11]["matches"],[])
        self.assertEqual(old[11]["adjacent"]["wage"],129965182)
        self.assertEqual(old[11]["adjacent"]["end"],"2022-01-31")
