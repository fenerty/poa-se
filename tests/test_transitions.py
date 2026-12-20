from unittest import TestCase
from collections import defaultdict
from pipeline import panel_links as links, transitions as tr


def role(y,status,ein="A",start=1):
    return dict(ein=ein,year=y,valid=True,exposure=status,person="P",group="G",oid=ein+str(y),
                begin=f"{y}-{start:02}-01",end=f"{y+int(start==7)}-"+("06-30" if start==7 else "12-31"),
                ccn="123456",segment="S",kind="STH",rural="R",beds=20)


class TestPanel(TestCase):
    def test_unknown_and_gaps_never_fill_a_switch(self):
        for year,status in [(2014,None),(2013,0)]:
            data=[role(year,status),role(2015,1),role(2015,1,"B")]
            self.assertEqual(links.events(data)[1],[])

    def test_only_first_observed_transition(self):
        r=[role(2014,0),role(2015,1),role(2016,0),role(2017,1),role(2015,1,"B"),role(2017,1,"B")]
        _,cohort,_=links.events(r)
        self.assertEqual(len(cohort),1)
        self.assertEqual(cohort[0]["t"],2015)

    def test_fiscal_window_omits_all_of_switch_year(self):
        for start in (1,7):
            ix=links.annual_index([role(i,0,start=start) for i in range(2013,2017)])
            pair,why=tr.window({"ein":"A","t":2015},ix)
            self.assertIsNone(why)
            self.assertEqual(pair[0]["year"],2014 if start==1 else 2013)
            self.assertLess(pair[0]["end"],"2015-01-01")
            self.assertGreater(pair[-1]["begin"],"2015-12-31")

    def test_clinical_population_and_boundary(self):
        obs=dict(ccn="123456",state="AL",begin="2012-01-01",end="2014-12-31",status="reported",
                 measure="READM_30_HF",score="17",population="FFS",footnote="",flags="",source="x",
                 source_record="1",member="",pandemic="0")
        after=dict(obs,begin="2016-01-01",end="2018-12-31")
        event=dict(ccn="123456",state="AL",segment="S",t=2015)
        def pair(last,events=None):
            return tr.clinical_window(event,"readmission",tr.rates_index([obs,last]),events or {},{})[0]
        self.assertIsNotNone(pair(after))
        self.assertIsNone(pair(dict(after,begin="2015-12-31")))
        self.assertIsNone(pair(dict(after,population="FFS_MA")))
        self.assertIsNone(pair(dict(after,footnote="29")))
        self.assertIsNone(pair(after,{"123456":[dict(effective_date="2016-01-01",source_record=1)]}))
        with self.assertRaises(ValueError):
            tr.rates_index([obs,obs])

    def test_no_estimate_without_support(self):
        self.assertIsNone(tr.estimate([],"margin",{}, {})["p"])

    def test_reused_peer_connects_groups(self):
        ix={}
        def item(i):
            ix[str(i),2014]=ix[str(i),2015]={"person":str(i)}
            return dict(ein=str(i),ccn=str(i),t=2015,values={"margin":dict(change=i,contrast=i,peer_change=0)})
        common=item(0)
        result=tr.estimate([(item(i),[common]) for i in range(1,16)],"margin",ix,{})
        self.assertEqual((result["groups"],result["n"],result["p"]),(1,15,None))
