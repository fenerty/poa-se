"""Compare reporting scope before pooling Medicare hospital dollars."""
from collections import defaultdict,Counter
from hashlib import sha256
from pathlib import Path
from itertools import combinations
import csv,io,json,argparse
import duckdb
if __package__:
    from . import drivers as d,sensitivity
else:
    import drivers as d,sensitivity
ROOT=d.ROOT
need=d.need
FIELDS=['gross','net','expense','income']

def read_reports(db, data):
    atlas=data['inputs']['atlas']
    path='data/releases/'+atlas+'/reports.parquet'
    meta=d.read('site/data/'+atlas+'/manifest.json')['warehouse']['reports.parquet']
    need(d.sig(path)==meta['sha256'],'Atlas digest')
    db.read_parquet(str(ROOT/path)).create_view('fin')
    rows=list(d.fetch(db,"""select file_year as year,source_sha as source,csv_record as record,report_id as report,f.ccn,
      hospital as name,f.city,f.state,f.kind,f.disposition,starts::varchar as start,ends::varchar as stop,
      revenue as net,expense,service_income as service,net_income as income,f.beds,r.report is not null as linked
      from fin f left join raw r on r.ccn=f.ccn and r.report=f.report_id and r.year=f.file_year and
      f.starts=r."begin" and f.ends=r."end" order by file_year,csv_record"""))
    index={r['report']:r for r in rows}
    need(len(index)==len(rows) and sum(r['linked'] for r in rows)==data['stats']['matched'],'Report join')
    fields={'gross':'Total Patient Revenue','assets':'Total Assets','charges':'Combined Outpatient + Inpatient Total Charges',
            'discharges':'Total Discharges (V + XVIII + XIX + Unknown)','net':'Net Patient Revenue',
            'expense':'Less Total Operating Expense','income':'Net Income'}
    seen=set()
    for e in d.read('config/cms.lock.json')['editions']:
        body=d.verified(e).decode(e['encoding'])
        reader=csv.reader(io.StringIO(body,newline=''))
        col={k:i for i,k in enumerate(next(reader))}
        for n,line in enumerate(reader,1):
            rid=line[col['rpt_rec_num']]
            r=index[rid]
            need(rid not in seen and r['source']==e['sha256'] and r['record']==n and
                r['ccn']==line[col['Provider CCN']] and r['year']==e['year'],'CSV grain')
            seen.add(rid)
            r["address"]=line[col["Street Address"]]
            for key,label in fields.items():
                item=line[col[label]].strip()
                value=int(item) if item else None
                if key in r:need(r[key]==value,'CMS value mismatch')
                else:r[key]=value
        need(n==e['rows'],'Edition rows')
    need(len(seen)==len(rows),'Atlas coverage')
    return rows

def usable(r):
    return r['income'] is not None and all(r[f] is not None and r[f]>1_000_000 for f in FIELDS[:3])

def group(rows,fields=FIELDS,tolerance=0):
    """Form disjoint candidate groups. Require complete agreement across all pairs."""
    bins=defaultdict(list)
    for r in rows:
        if usable(r):bins[r['start'],r['stop']].append(r)
    hits=[]
    for period,values in bins.items():
        values.sort(key=lambda r:(r[fields[0]],r['ccn'],r['report']))
        peers=defaultdict(set)
        for i,b in enumerate(values):
            for j in range(i-1,-1,-1):
                a=values[j]
                if b[fields[0]]-a[fields[0]]>tolerance:break
                if a['ccn']!=b['ccn'] and all(abs(a[f]-b[f])<=tolerance for f in fields[1:]):
                    peers[i].add(j)
                    peers[j].add(i)
        used=set()
        for i in sorted(peers):
            if i in used:continue
            ids=peers[i]|{i}
            need(all(peers[j]|{j}==ids for j in ids),'Non-transitive match requires review')
            used.update(ids)
            members=sorted((values[j] for j in ids),key=lambda r:r['ccn'])
            need(len({r['year']for r in members})==1,'Multiple file years')
            hits.append(members)
    return sorted(hits,key=lambda g:(g[0]['year'],g[0]['ccn'],g[0]['report']))

def ids(groups):
    return {r['report'] for g in groups for r in g}

def within(groups,fields):
    for g in groups:
        buckets=defaultdict(list)
        for row in g:buckets[tuple(row[k] for k in fields)].append(row)
        for sub in buckets.values():
            if len(sub)>1:yield sub

def totals(rows):
    return dict(n=len(rows),service=sum(r['service'] for r in rows),net=sum(r['net'] for r in rows),
                income=sum(r['income'] for r in rows),losses=sum(r['service']<0 for r in rows))

def metrics(rows,groups):
    repeats=[r for g in groups for r in g[1:]]
    return dict(n=len(rows),tested=sum(map(usable,rows)),groups=len(groups),reports=sum(map(len,groups)),
                providers=len({r['ccn'] for g in groups for r in g}),excess=len(repeats),
                net=sum(r['net'] for r in repeats),income=sum(r['income'] for r in repeats),
                service=sum(r['service'] for r in repeats),
                sameAssets=sum(all(r['assets']==g[0]['assets'] and r['assets'] is not None for r in g) for g in groups),
                observedDischarges=sum(all(r['discharges'] is not None for r in g) for g in groups),
                differentDischarges=sum(len({r['discharges'] for r in g if r['discharges'] is not None})>1 for g in groups))

def scope(rows,groups):
    eligible=[r for r in rows if r['disposition']=='Included']
    pool=[x for g in groups if len(x:=[r for r in g if r['disposition']=='Included'])>=2]
    return dict(all=metrics(rows,groups),eligible=metrics(eligible,pool),
                byType=metrics(eligible,list(within(pool,['state','kind']))),
                exposed=sum(r['disposition']=='Included' for g in groups for r in g))

def atlas_analysis(rows,exact,data):
    """Restrict duplicate removal to this aggregation. Never allocate financials across providers."""
    seen=ids(exact)
    original={(s,k,y):b for y,k,s,_,b,*rest in data['map']}
    bins=defaultdict(list)
    for r in rows:
        if r['disposition']!='Included':continue
        for area in ('US',r['state']):
            for kind in ('combined',r['kind']):bins[area,kind,r['year']].append(r)
    affected=[]
    for (s,k,y),reports in sorted(bins.items()):
        before=totals(reports)
        if k!='combined':
            value=original[s,k,y]
            need([before[i] for i in ['n','losses','service','net','income']]==
                [value[i] for i in (0,1,4,5,6)],'Original atlas not replicated')
        touched=[r for r in reports if r['report'] in seen]
        if not touched:continue
        repeats=group(touched)
        omit={r['report'] for g in repeats for r in g[1:]}
        unique=totals([r for r in reports if r['report'] not in omit])
        masked=totals([r for r in reports if r['report'] not in seen])
        need(before['net']-unique['net']==sum(r['net'] for g in repeats for r in g[1:]),'Revenue bridge')
        affected.append(dict(state=s,kind=k,year=y,before=before,once=unique,masked=masked,
                             exposed=[r['report'] for r in touched],copies=len(omit)))
    return affected

def compact(model):
    st=model['study']
    hist=model['leadership']
    def fit(a):
        return {k:a[k]for k in ['x','y','n','g','beta','lo','hi','adj']}
    def compare(mode):
        return dict(study=[fit(a) for name in ('primary','secondary') for a in st[mode][name]],
                    fixed=st[mode]['followup'],events=hist[mode],benefit=model['mission'][mode],
                    county=model['county'][mode])
    return dict(n=model['flagged'],now=st['current_hits'],prior=st['prior_hits'],
        panel=hist['hits'],peers=hist['peer_hits'],filings=model['mission']['hits'],county=model['county']['hits'],
        dependent=compare('dependent'),complete=compare('complete'))

def replay(data,proof,exact,expanded):
    supported={r['report']for r in proof['review']['rows']if r['verdict']=='reconciled'}
    need(supported=={'800403','605672','639627','663909'},'Changed evidence classification')
    check=sensitivity.run(expanded,exact)
    direct=sensitivity.run(supported|{'742827'},supported)
    # The same fixed formulas and report keys must reproduce the published estimates.
    tests={'filed':check['baseline'],'exact':check['narrow'],'expanded':check['broad'],
           'direct':direct['narrow'],'loma':direct['broad'],'broad':data['models']['broad']}
    result={k:compact(v)for k,v in tests.items()}
    need(result['filed']==compact(data['models']['baseline']),'Unreconciled study')
    return result

def filing_context(queue):
    """Reviewed candidate links only. Avoid attaching filing-wide amounts to either campus."""
    plan={
        '150003':{2011:(1170,1159),2013:(1057,1053)},
        '260163':{2011:(3241,3247),2013:(3077,3083),2014:(3073,3079),2015:(3015,3021),
                  2016:(2951,2956),2017:(3030,3035)},
        '360118':{2013:(931,932),2014:(882,887),2016:(840,845),2017:(874,879)},
        '520004':{2013:(1448,1449),2017:(1354,1367)},
        '520066':{2011:(1605,1606),2012:(1531,1532),2017:(),2018:(),2021:(1278,1279)}}
    tokens={'150003':['1501','HARTFORD'],'150109':['1701','CREASY'],'260163':['1101','LIBERTY'],
            '261315':['7245','RAIDER'],'360118':['335','GLESSNER'],'361324':['20','MORRIS'],
            '520004':['700','WEST'],'521305':['310','MAIN'],'520066':['1000','MINERAL'],
            '521357':['N2950','67']}
    entries=d.read('config/benefit_history.lock.json')['editions']
    counts=Counter()
    for e in entries:
        y=e['year']
        if e['table']!='facilities' or not any(y in x for x in plan.values()):continue
        rows=list(csv.DictReader(io.StringIO(d.verified(e).decode(e['encoding']))))
        need(len(rows)==e['rows'],'Facility row count')
        for item in queue:
            g=item['members']
            if item['test']!='exact' or g[0]['year']!=y or sum(t['disposition']=='Included' for t in g)<2:continue
            ccn=g[0]['ccn']
            numbers=plan[ccn][y]
            context=dict(source=e['id'],url=e['url'],status='missing',listings=[])
            item['filing']=context
            if numbers:
                a,b=[rows[x-1] for x in numbers]
                need(a['OBJECTID']==b['OBJECTID'] and a['ORG_EIN']==b['ORG_EIN'] and
                     a['TABLE_ID']!=b['TABLE_ID'],'Filing identifiers')
                context.update(oid=a['OBJECTID'],ein=a['ORG_EIN'],filer=a['ORG_NAME_L1'],xml=a['URL'],
                            start=a['TAX_PERIOD_BEGIN_DATE'],stop=a['TAX_PERIOD_END_DATE'],status='aligned')
                if (context['start'],context['stop'])!=(g[0]['start'],g[0]['stop']):context['status']='dates'
                for t,n,v in zip(g,numbers,(a,b),strict=True):
                    address=v['SH_05_HOSPITAL_ADDR_L1'].upper()
                    need(v['SH_05_HOSPITAL_ADDR_STATE']==t['state'] and
                         v['SH_05_HOSPITAL_ADDR_CITY'].upper().replace(' ','')==t['city'].replace(' ',''),'Facility place')
                    if not all(key in address.split() and key in t['address'].upper().split() for key in tokens[t['ccn']]):
                        need((y,t['ccn'])==(2013,'361324'),'Unreviewed address mismatch')
                        context['status']='address'
                    context['listings'].append(dict(ccn=t['ccn'],row=n,table=v['TABLE_ID'],
                       address=address,name=v['SH_05_HOSPITAL_NAME_L1'],license=v.get('SH_05_HOSPITAL_STATE_LIC_NUM')))
            counts[context['status']]+=1
    need(counts=={'aligned':15,'address':1,'dates':1,'missing':2},'Review change in paired facilities')
    return counts

def calculate():
    data=d.selected()
    proof=json.loads((ROOT/'site/proof-data.js').read_bytes().split(b' = ',1)[1][:-2])
    meta=d.read('data/proof/'+proof['id']+'/manifest.json')
    need(proof['inputs']['national']==data['id'] and d.sig('site/proof-data.js')==meta['files']['proof-data.js']['sha256'],'Proof drift')
    for k,v in data['inputs']['files'].items():need(d.sig(k)==v,'Changed upstream input '+k)
    with d.source_db() as db:rows=read_reports(db,data)
    exact=group(rows)
    near=group(rows,tolerance=10)
    revenue=group(rows,['gross','net'],10)
    split=[g for g in group(rows,['gross','expense','income'],10)
           if max(r['net'] for r in g)-min(r['net'] for r in g)>10]
    # Disjoint display. Repeated gross/net with different expenses never enters the four-field totals.
    queue=[]
    seen=set()
    for label,groups in [('exact',exact),('near',near),('revenue',revenue),('split',split)]:
        for g in groups:
            keys=ids([g])
            if keys & seen:
                need(keys<=seen,'Partially overlapping clusters')
                continue
            seen.update(keys)
            queue.append(dict(test=label,members=g))
    selected=ids(exact)
    prior={v[2] for v in data['hits'] if 'cluster' in v[8]}
    matched={r['report']for g in exact for r in g if r['linked']}
    need(matched<=prior,'Inconsistent linked cluster')
    impact=atlas_analysis(rows,exact,data)
    count=sum(g['copies'] for g in impact if g['state']!='US' and g['kind']!='combined')
    measures=scope(rows,exact)
    need(count==measures['byType']['excess'],'Inconsistent type counts')
    return dict(filings=filing_context(queue),exact=measures,near=scope(rows,near),revenue=scope(rows,group(rows,['gross','net'])),
                edition=dict(worksheetOnly=sorted(prior-selected),summaryOnly=sorted(selected-prior)),
                groups=queue,impact=impact,models=replay(data,proof,selected,seen)),data,proof

def build(check):
    import numpy,scipy
    result,data,proof=calculate()
    files=['pipeline/campus.py','pipeline/drivers.py','pipeline/sensitivity.py','config/cms.lock.json','config/benefit_history.lock.json']
    inputs=dict(atlas=data['inputs']['atlas'],national=data['id'],proof=proof['id'],
                files={file:d.sig(file)for file in files},duckdb=duckdb.__version__,
                scipy=scipy.__version__,numpy=numpy.__version__)
    key=sha256(d.encode(inputs).encode()).hexdigest()[:16]
    dest=ROOT/'data/campus'/key
    if not check:dest.mkdir(parents=True,exist_ok=True)
    def put(file,b):
        if not check and (not file.exists() or file.parent==ROOT/'site'):file.write_bytes(b)
        need(file.read_bytes()==b,'Changed artifact '+str(file))
        return dict(bytes=len(b),sha256=sha256(b).hexdigest())
    export=io.StringIO(newline='')
    keys='year start stop state kind ccn report record gross net expense service income assets beds charges discharges disposition linked source'.split()
    writer=csv.writer(export)
    writer.writerow(['test','set_anchor']+keys)
    for g in result['groups']:
        for r in g['members']:writer.writerow([g['test'],g['members'][0]['report']]+[r[k]for k in keys])
    body=('window.MOC_CAMPUS = '+d.encode(dict(id=key,inputs=inputs,**result))+';\n').encode()
    saved={'campus.csv':put(dest/'campus.csv',export.getvalue().encode()),'campus-data.js':put(dest/'campus-data.js',body)}
    manifest=dict(id=key,inputs=inputs,files=saved,filings=result['filings'],exact=result['exact'],near=result['near'],edition=result['edition'])
    put(dest/'manifest.json',(json.dumps(manifest,indent=2)+'\n').encode())
    put(ROOT/'site/campus-data.js',body)
    print(key,result['exact'],result['edition'])

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    build(parser.parse_args().check)
