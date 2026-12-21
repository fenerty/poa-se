"""Seattle line 15 replay controls. No site files are read by the calculation."""
from unittest import TestCase, skipUnless

from pipeline import uw_wage as uw
from pipeline.investigations import ROOT, checked, load


def example():
    cells = {f"II{tag}{line}":"0" for tag in ("WG","HR") for line in
             "1 2 3 4_01 5 6 7 7_01 8 9 10 11 12 13 14_01 14_02 15 15_01 15_02 17 22 25_50 25_51 25_52 28 33 35".split()}
    cells.update(IIWG1="1000", IIHR1="100", IIWG15="255", IIHR15="5",
                 IIWG15_01="20", IIHR15_01="0.8", IIWG15_02="5", IIHR15_02="0.2",
                 IIIWG3="1000", IIIWG5="0", IIIWG6="1280", IIIWG7="0",
                 IIIHR2="0", IIIHR1="100", IIIHR3="100", IIIHR5="0", IIIHR6="106", IIIHR7="0")
    return cells, dict(nursesal="500", allothersal="500", totalsal="1,001")


class SeattleWageTests(TestCase):
    def test_omit_legacy_line_only(self):
        cells, survey = example()
        actual = uw._replay(cells, survey, "1", True)
        omitted = uw._replay(cells, survey, "1", False)
        self.assertEqual((actual["gross"], actual["hours"], actual["cents"]), (1280,106,128923))
        self.assertEqual((omitted["gross"], omitted["hours"], omitted["cents"]), (1025,101,103239))

    def test_totals_and_denominator_remain_checked(self):
        cells, survey = example()
        for key in ("IIWG15","IIHR15","IIIWG6","IIIHR3","IIIWG5"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                uw._replay(dict(cells,**{key:"9"}),survey,"1",True)
        with self.assertRaisesRegex(ValueError,"survey"):
            uw._replay(cells,dict(survey,totalsal="999"),"1",True)

    @skipUnless((ROOT/"data/raw/wage").exists(),"Full wage source archive")
    def test_reconcile_to_corrected_provider_outputs(self):
        meta, = [r for r in load("config/wage.lock.json")["editions"] if r["id"] == "w27"]
        v, survey, published = [uw._rows(checked(meta), filename)
                                for filename in ("S-3 Data PUF.txt","OccMix Data PUF.txt","provoccmix.txt")]
        for ccn, expected in [("500008",(119240862620,15376522)),("500064",(76737734703,10491181))]:
            result = uw._replay(v[ccn][1],survey[ccn][1],published[ccn][1]["prov nurse occmix factor"],True)
            self.assertEqual((result["cents"],result["hours"]),expected)
