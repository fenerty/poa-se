"""Boundary, missingness, anonymous graph and inference tests with synthetic records."""
from unittest import TestCase
from pipeline import history, cohort, regression


def report(y,**kwargs):
    r=dict(ccn="010001",year=y,begin=f"{y}-01-01",end=f"{y}-12-31",report=str(y),record=y,
           annual=True,included=True,kind="STH",name="Doctors Hospital",address="1 Oak Street",
           city="Town",state="AL",zip="39000")
    return {**r,**kwargs}


def event(d="2024-01-01",c="010001",n=1):
    return dict(buyer_ccn=c,seller_ccn="010001",effective_date=d,source_record=str(n))


class StudyTest(TestCase):
    def test_same_ccn_change_once_and_separate_events_preserved(self):
        index=history.event_index([event(),event(n=2)])
        self.assertEqual(history.hits(index["010001"],"2024-01-01","2024-01-01"),[1,2])
        a,b=report(2023),report(2024)
        provider,_=history.build([b,a],index)
        self.assertEqual(b["link"],"Transaction boundary")
        self.assertNotEqual(a["segment"],b["segment"])
        self.assertFalse(b["prior_ok"])
        match=history.boundary(event(),provider)
        self.assertEqual(match["before"][0]["year"],2023)
        self.assertEqual(match["after"][0]["year"],2024)

    def test_do_not_shorten_or_stitch_identifiers(self):
        e=event(c="010001A")
        index=history.event_index([e])
        self.assertEqual(set(index),{"010001","010001A"})
        group,_=history.build([report(2023),report(2024)],index)
        self.assertEqual(history.boundary(e,group)["after"],[])
        with self.assertRaises(ValueError):
            history.event_index([e,e])

    def test_temporal_evidence(self):
        a,b=report(2023),report(2024)
        self.assertEqual(history.continuity(a,b,[]),"Same site and name")
        self.assertEqual(history.continuity(a,report(2024,name="Medical Center"),[]),"Same site, name differs")
        self.assertEqual(history.continuity(a,report(2024,address="2 Oak St"),[]),"Location needs review")
        self.assertEqual(history.continuity(a,report(2025),[]),"Reporting gap")
        self.assertEqual(history.continuity(a,report(2024,begin="2023-12-31"),[]),"Overlapping periods")
        self.assertEqual(history.continuity(a,b,[event("2024-12-31")]),"Transaction boundary")
        self.assertEqual(history.continuity(a,b,[event("2025-01-01")]),"Same site and name")

    def test_missing_excluded_clinical_observations(self):
        r=report(2024)
        p=dict(r,status="reported",score="10.4",footnote="")
        self.assertEqual(cohort.clinical(r,p,[]),("Included",10.4))
        for obs in (None,dict(p,ccn="010002"),dict(p,state="ID"),dict(p,score=""),
                    dict(p,footnote="29"),dict(p,begin="2025-01-01"),dict(p,status="unavailable")):
            self.assertIsNone(cohort.clinical(r,obs,[])[1])
        self.assertIsNone(cohort.clinical(r,p,[event()])[1])

    def test_transitive_clustering(self):
        filings=[dict(oid=k,comparison="Comparable") for k in "abcd"]
        mission=dict(filings=filings,sites=[dict(oid=k,ccn=k) for k in "ab"],
                     systems={"a":[["HSI"]],"b":[["HSI"]]})
        labels=cohort.clusters(mission,{k:dict(name_cluster="repeat") for k in "bc"})
        self.assertEqual(labels["a"],labels["c"])
        self.assertNotEqual(labels["c"],labels["d"])

    def test_multiplicity_including_suppression(self):
        self.assertEqual(regression.holm([.02,None,.001,.5]),[.06,None,.004,1.])
        self.assertEqual(regression.holm([.02,.02,.021]),[.06,.06,.06])

    def test_too_few_groups(self):
        data=[dict(eligible=True,cluster=i,shared=int(i<9),margin=float(i)) for i in range(52)]
        m=regression.analyze(data,"shared","margin")
        self.assertIsNone(m["p"])
        self.assertEqual(m["groups"][1]["g"],9)
