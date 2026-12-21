"""Independently reconstruct the matches and all subtotal changes from source columns."""
from collections import defaultdict, Counter
import csv
import json
from pathlib import Path
import unittest

import duckdb

from pipeline.campus import group

ROOT=Path(__file__).resolve().parents[1]

def read(name):
    return json.loads((ROOT/name).read_bytes())

C=json.loads((ROOT/'site/campus-data.js').read_bytes().split(b' = ',1)[1][:-2])

@unittest.skipUnless((ROOT / "data/raw/cms").is_dir(), "Original cost report CSVs")
class Campus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use independent raw CSV column positions and period keys.
        records=[]
        for edition in read('config/cms.lock.json')['editions']:
            with (ROOT/edition['path']).open(encoding=edition['encoding'],newline='') as source:
                for r in csv.DictReader(source):
                    amounts=[r[k] for k in ('Total Patient Revenue','Net Patient Revenue','Less Total Operating Expense','Net Income')]
                    if not all(amounts):continue
                    gross,net,expenses,income=map(int,amounts)
                    if min(gross,net,expenses)<=1000000:continue
                    records.append((r['Fiscal Year Begin Date'],r['Fiscal Year End Date'],gross,net,expenses,income,r['Provider CCN'],r['rpt_rec_num']))
        cls.raw=records
        cls.groups=[g for g in C['groups'] if g['test']=='exact']
        ledger=ROOT/'data/releases'/C['inputs']['atlas']/'reports.parquet'
        with duckdb.connect() as db:
            cls.atlas={k:(y,s,t,service,net,income) for k,y,s,t,service,net,income in db.execute("""
              select report_id,file_year,state,kind,service_income,revenue,net_income
              from read_parquet(?) where disposition='Included'""",[str(ledger)]).fetchall()}

    def test_group_membership(self):
        idx=defaultdict(set)
        for r in self.raw:idx[r[:6]].add(r[6:])
        duplicates=[sorted(v)for v in idx.values() if len({i[0]for i in v})>1]
        self.assertEqual(len(self.raw),82281)
        self.assertEqual(sorted(duplicates),sorted([sorted((r['ccn'],r['report'])for r in g['members']) for g in self.groups]))
        self.assertEqual(len(duplicates),52)
        self.assertEqual(sum(map(len,duplicates)),115)
        self.assertEqual(sum(k[3]*(len(v)-1)for k,v in idx.items()),20858194189)
        copies=[g for g in duplicates if all(rid in self.atlas for ccn,rid in g)]
        self.assertEqual(len(copies),19)
        self.assertEqual(sum(self.atlas[g[0][1]][4]for g in copies),5143321342)
        same=[g for g in copies if len({self.atlas[rid][:3]for ccn,rid in g})==1]
        self.assertEqual([sorted(k[0]for k in g)for g in same],[['150003','150109']]*2)
        self.assertEqual(sum(self.atlas[g[0][1]][4]for g in same),633633228)

    def test_population_arithmetic(self):
        lookup={r[7]:r[:6]for r in self.raw}
        touch={m['report']for g in self.groups for m in g['members']}
        comparisons={(z['year'],z['state'],z['kind']):z for z in C['impact']}
        counts=Counter()
        for report,(year,state,kind,*_) in self.atlas.items():
            if report in touch:
                for a in (state,'US'):
                    for b in (kind,'combined'):counts[year,a,b]+=1
        self.assertEqual(set(comparisons),set(counts))
        for (y,s,t),z in comparisons.items():
            rows={i:v for i,v in self.atlas.items()if v[0]==y and s in ('US',v[1]) and t in ('combined',v[2])}
            self.assertEqual(set(z['exposed']),set(rows)&touch)
            unique={lookup.get(i,i):v for i,v in rows.items()}
            for k,values in [('before',list(rows.values())),('once',list(unique.values())),
                             ('masked',[v for i,v in rows.items()if i not in touch])]:
                self.assertEqual(z[k],dict(n=len(values),service=sum(v[3]for v in values),net=sum(v[4]for v in values),
                    income=sum(v[5]for v in values),losses=sum(v[3]<0 for v in values)))
        self.assertFalse(any(z['before']['service']*z['once']['service']<0 for z in C['impact']))
        self.assertEqual({k for k,z in comparisons.items()if z['before']['service']*z['masked']['service']<0},
                         {(2017,'WI','CAH'),(2021,'WI','CAH')})

    def test_schedule_h_bridge(self):
        aligned=[g for g in self.groups if g.get('filing',{}).get('status')=='aligned']
        self.assertEqual(len(aligned),15)
        self.assertEqual(C['filings'],dict(aligned=15,missing=2,dates=1,address=1))
        for g in aligned:
            audit=g['filing']
            with (ROOT/'data/raw/benefit_history'/(audit['source']+'.csv')).open(encoding='utf-8-sig',newline='') as f:
                rows={i:r for i,r in enumerate(csv.DictReader(f),1) if r['OBJECTID']==audit['oid']}
            self.assertEqual(len({v['table'] for v in audit['listings']}),2)
            for member,entry in zip(g['members'],audit['listings'],strict=True):
                r=rows[entry['row']]
                self.assertEqual((member['start'],member['stop'],entry['table'],audit['ein']),
                  (r['TAX_PERIOD_BEGIN_DATE'],r['TAX_PERIOD_END_DATE'],r['TABLE_ID'],r['ORG_EIN']))

    def test_tolerance_is_not_transitive(self):
        def row(i):
            return dict(report=str(i),ccn=str(i),year=2022,start='a',stop='b',gross=2000000,net=2000000,expense=1100000,income=i)
        self.assertEqual(len(group([row(0),row(10)],tolerance=10)),1)
        self.assertFalse(group([row(0),row(11)],tolerance=10))
        with self.assertRaises(ValueError):group([row(0),row(10),row(20)],tolerance=10)

    def test_study_overlap(self):
        c=C['models']
        rows=json.loads((ROOT/'site/study-data.js').read_bytes().split(b' = ',1)[1][:-2])['rows']
        seen={r[k]for r in rows if r['eligible'] for k in ('report','prior_report')}
        candidates=[r['report']for g in C['groups']for r in g['members']]
        self.assertEqual(len(candidates),len(set(candidates)))
        self.assertEqual(len(candidates),191)
        self.assertFalse(seen.intersection(candidates))
        for mode in ('dependent','complete'):
            for test in ('exact','expanded','direct'):
                self.assertEqual(c[test][mode],c['filed'][mode])
        self.assertAlmostEqual(c['loma']['dependent']['events']['margin']['matched']['difference'],-.59834,places=4)
        self.assertEqual(c['broad']['now'],5)
        self.assertEqual(c['broad']['prior'],8)
