"""Independent checks against first-level extracts and the prior published cohort."""
from pathlib import Path
import csv
import json
import unittest
from statistics import mean
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
def get(name):
    return json.loads((ROOT/'site'/name).read_bytes().split(b' = ',1)[1][:-2])

class Investigation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w=get('watch-data.js')
        cls.c=get('context-data.js')

    @unittest.skipUnless((ROOT / "data/raw/worksheet").is_dir(), "Requires data/raw/worksheet")
    def test_all_years_and_exact_repeats(self):
        tests=sized=total=0
        hits=[]
        for y in range(2011,2025):
            with (ROOT/f'data/raw/worksheet/g2-{y}.csv').open(encoding='utf8',newline='') as f:
                for r in csv.DictReader(f):
                    self.assertEqual(int(r['year']),y)
                    total+=1
                    pairs=[(int(r[s+'27'] or 0),int(r[s+'_base'])) for s in ('ip','op')]
                    tests+=any(v>=1000000 and b>0 for v,b in pairs)
                    if any(v==b>=1000000 for v,b in pairs):hits.append((r['ccn'],r['report']))
                    other,gross=int(r['total27'] or 0),int(r['total28'] or 0)
                    sized+=gross>0 and other>=1000000 and other/gross>=.4
        self.assertEqual((total,tests,sized,hits),(86216,23400,384,[('050327','742827')]))
        self.assertEqual([self.w['counts'][k] for k in ('worksheets','tested','large')],[total,tests,sized])

    def test_scenarios(self):
        ev=self.w['evidence']
        base=[r for r in get('panel-data.js')['events'] if 'margin' in r['values']]
        other=[r['values']['margin']['change'] for r in base if r['ccn']!='050327']
        self.assertEqual(len(other),19)
        self.assertAlmostEqual(mean(other),ev['withoutCase'])
        for key,gross in [('asFiled',10710993788),('withoutLine',5380496894),('crosscheck',5363552469)]:
            net=gross-4296715535
            rate=100*(1-1233753680/net)
            self.assertAlmostEqual(ev[key]['margin'],rate)
            self.assertAlmostEqual(ev[key]['mean'],mean(other+[rate+6.131312350263337]))
        self.assertEqual(self.w['trace']['diagnostics']['c200_less_c92_minus_line27'],6891)
        self.assertEqual([r['program'] for r in ev['taxes'] if r['year']==2014],[1249192094])
        self.assertEqual(sorted(r['net'] for r in ev['california'] if r['year']==2014),[290123457,963790819])

    @unittest.skipUnless((ROOT / "data/raw/cms").is_dir(), "Requires data/raw/cms")
    def test_peak_dollars_from_public_csv(self):
        cases=self.w['cases']
        self.assertEqual({r['report'] for r in cases},{'742827','820416','627251','664093'})
        reports={k for r in cases for k in [r['report'],r['prior_id'],r['next_id']]}
        src={}
        for entry in json.loads((ROOT/'config/cms.lock.json').read_bytes())['editions']:
            with (ROOT/entry['path']).open(encoding=entry['encoding'],newline='') as f:
                for i,r in enumerate(csv.DictReader(f),1):
                    if r['rpt_rec_num'] in reports:src[r['rpt_rec_num']]=(i,r)
        self.assertEqual(len(src),12)
        for case in cases:
            row,r=src[case['report']]
            self.assertEqual(case['csv_record'],row)
            self.assertEqual(int(r['Total Patient Revenue']),case['total28'])
            for k,measure in [('prior_id','prior_margin'),('report','margin'),('next_id','next_margin')]:
                raw=src[case[k]][1]
                self.assertEqual(raw['Provider CCN'],case['ccn'])
                self.assertAlmostEqual(100*(1-int(raw['Less Total Operating Expense'])/int(raw['Net Patient Revenue'])),case[measure])
            self.assertGreaterEqual(case['margin']-max(case['prior_margin'],case['next_margin']),15)
            self.assertTrue(case['continuous'])

    def test_filters(self):
        f=self.w['flags']
        self.assertEqual(len(set(r['report'] for r in f)),1619)
        self.assertEqual(sum(r['divergence'] for r in f),186)
        for r in f:
            self.assertEqual(r['jump'],abs(r['post']-r['pre'])>=30)
            self.assertEqual(r['divergence'],(r['after_net']/r['before_net']>=2 or r['after_net']/r['before_net']<=.5)
                and r['before_expense']>0 and abs(r['after_expense']-r['before_expense'])<=.25*r['before_expense'])

    def test_models(self):
        self.assertEqual(self.w['id'],self.c['id'])
        cohort={r['report']:r for r in get('study-data.js')['rows'] if r['eligible']}
        pairs=self.c['hospitals']
        self.assertEqual(set(cohort),{r['report'] for r in pairs})
        selected=[r for r in pairs if r['fips']]
        self.assertEqual((len(pairs),len(selected),len({r['fips'] for r in selected})),(478,451,374))
        self.assertTrue(all(r['reason']!='Included' for r in pairs if not r['fips']))
        subset=[cohort[r['report']] for r in selected]
        # Equal weighting, full set of region intercepts, normal equations.
        region=sorted(set(r['region'] for r in subset))
        yy=np.array([r['benefit'] for r in subset])
        for model in self.c['results']:
            mat=[]
            for h,r in zip(selected,subset):
                record=self.c['series'][h['fips']][-1]
                self.assertEqual(record[0],2024)
                rate=record[self.c['fields'].index(model['key'])]
                mat.append([rate/model['step'],np.log(r['beds']),r['cah'],r['rural']]+[int(r['region']==v) for v in region])
            x=np.array(mat)
            beta=np.linalg.solve(x.T@x,x.T@yy)
            self.assertAlmostEqual(beta[0],model['beta'])
            self.assertTrue(model['lo']<0<model['hi'] and model['adj']==1)

    def test_events(self):
        self.assertEqual(sum(bool(e['effective']) for e in self.w['events']),20)
        for e in self.w['events']:
            if not e['effective']:self.assertEqual(e['periods'],[])
            for p in e['periods']:
                if p['side']=='before':self.assertLess(p['last'],e['effective'])
                else:self.assertGreater(p['first'],e['effective'])
