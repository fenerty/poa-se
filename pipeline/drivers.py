"""Pooled patient-service margin sensitivity, with report-level arithmetic and identified periods."""
from collections import Counter,defaultdict
import csv
from hashlib import sha256
import io,json
from pathlib import Path
import xml.etree.ElementTree as ET
import duckdb

ROOT=Path(__file__).resolve().parents[1]
def need(ok,label):
    if not ok:raise ValueError(label)

def read(rel):
    return json.loads((ROOT/rel).read_bytes())

def sig(path):
    return sha256((ROOT/path).read_bytes()).hexdigest()

def verified(e):
    b=(ROOT/e['path']).read_bytes()
    need(len(b)==e['bytes'] and sha256(b).hexdigest()==e['sha256'],e['path'])
    return b

def encode(obj):
    return json.dumps(obj,separators=(',',':'),allow_nan=False,ensure_ascii=False).replace('<',r'\u003c')

def selected():
    path='site/national-data.js'
    data=json.loads((ROOT/path).read_bytes().split(b'window.MOC_NATIONAL = ')[1][:-2])
    files=read('data/national/'+data['id']+'/manifest.json')['files']
    need(sig(path)==files['data/national/'+data['id']+'/national-data.js']['sha256'],'National dataset drift')
    return data

def compare(base,omit):
    s=base[4]-sum(r['service'] for r in omit)
    d=base[5]-sum(r['net'] for r in omit)
    return d>0 and base[4]*s<0

def effect(group,members):
    y,kind,state,coverage,base,focus,after=group[:7]
    # A positive denominator makes crossing the income threshold sufficient and necessary.
    need(len(members)==base[0]-after[0] and sum(t['service'] for t in members)==base[4]-after[4]
         and sum(t['net'] for t in members)==base[5]-after[5] and after[5]>0,'Removal totals')
    sign=1 if base[4]>0 else -1
    ordered=sorted(members,key=lambda r:(-sign*r['service'],r['report']))
    n=next(i+1 for i in range(len(ordered)) if compare(base,ordered[:i+1]))
    for r in ordered:
        r['alone']=compare(base,[r])
        r['needed']=(after[4]+r['service'])*base[4]>=0
        r['without']=100*(base[4]-r['service'])/(base[5]-r['net'])
        r['contribution']=100*(base[4]*r['net']/base[5]-r['service'])/after[5]
    delta=100*(after[4]/after[5]-base[4]/base[5])
    need(abs(sum(t['contribution'] for t in ordered)-delta)<1e-7,'Margin contributions')
    names=sorted({f for r in members for f in r['rules']})
    only=[k for k in names if compare(base,[r for r in members if k in r['rules']])]
    required=[k for k in names if not compare(base,[r for r in members if set(r['rules'])-{k}])]
    return dict(id=f'{state}-{kind}-{y}',year=y,kind=kind,state=state,coverage=coverage,base=base,
        focus=focus,after=after,change=delta,minimum=n,sole=sum(r['alone'] for r in ordered),
        only=only,required=required,drivers=ordered,paired=group[7][0])

def drivers(db,data):
    hist=read('data/watch/'+data['inputs']['watch']+'/manifest.json')
    path='data/watch/'+data['inputs']['watch']+'/changes.parquet'
    need(sig(path)==hist['files']['changes.parquet']['sha256'],'Changed pair file')
    db.read_parquet(str(ROOT/path)).create_view('moves')
    prior={r[0]:r[1:] for r in db.execute('select report,prior_id,delta,prior_margin from moves').fetchall()}
    atlas=data['inputs']['atlas']
    finance='data/releases/'+atlas+'/reports.parquet'
    need(sig(finance)==read('site/data/'+atlas+'/manifest.json')['warehouse']['reports.parquet']['sha256'],'Changed reports')
    db.read_parquet(str(ROOT/finance)).create_view('fin')
    by_report={}
    for obj in fetch(db,"""select file_year,kind,state,report_id,ccn,city,starts,ends,beds,revenue,expense,
        service_income,net_income,csv_record from fin where disposition='Included'"""):
        by_report[obj['report_id']]=obj
    groups=defaultdict(list)
    for row in data['hits']:
        code,y,rid,name,state,kind,status,margin,flags,_,net,service=row
        if status!='Included':continue
        z=by_report[rid]
        need((y,kind,state,code,net,service)==tuple(z[k] for k in ('file_year','kind','state','ccn','revenue','service_income')),'Atlas mismatch')
        pid,delta,before=prior.get(rid,(None,None,None))
        groups[y,kind,state].append(dict(ccn=code,report=rid,name=name,city=z['city'],begin=z['starts'],end=z['ends'],
              net=net,expenses=z['expense'],service=service,income=z['net_income'],beds=z['beds'],record=z['csv_record'],
              rules=flags,prior=pid,before=before,delta=delta))
    all_groups={tuple(g[:3]):g for g in data['map'] if g[2]!='US'}
    flips=[effect(g,groups[k]) for k,g in all_groups.items() if g[4][4]*g[6][4]<0]
    focus={q['id'] for q in data['rules'] if q['tier']=='focus'}
    signatures=Counter()
    for k,g in all_groups.items():
        base=g[4]
        for field,v in [(5,[r for r in groups[k] if focus.intersection(r['rules'])]),(6,groups[k])]:
            need(g[field][0]==base[0]-len(v) and g[field][4]==base[4]-sum(r['service'] for r in v)
                 and g[field][5]==base[5]-sum(r['net'] for r in v),'Check published subtotal')
        for name in ('all','narrow','no_jump','jump','only_jump'):
            matches=[a for a in groups[k] if {'all':True,'narrow':bool(focus.intersection(a['rules'])),
                        'no_jump':bool(set(a['rules'])-{'jump'}),'jump':'jump' in a['rules'],
                        'only_jump':a['rules']==['jump']}[name]]
            signatures[name]+=int(compare(base,matches))
    # Vary only the annual change threshold on the same coverage as the original rule.
    comparators=defaultdict(list)
    for y,kind,st,rid,amount,net,delta in db.execute("""select f.file_year,f.kind,f.state,f.report_id,f.service_income,
        f.revenue,m.delta from fin f join moves m on m.report=f.report_id and f.file_year=m.year
        join raw r on f.report_id=r.report and f.file_year=r.year and f.ccn=r.ccn and f.starts=r."begin" and f.ends=r."end"
        where f.disposition='Included'""").fetchall():
        comparators[y,kind,st].append(dict(report=rid,service=amount,net=net,delta=delta))
    baseline={r['id'] for r in flips}
    totals=[]
    for threshold in (20,30,40,50,75,100,None):
        out=set()
        excluded=0
        for k,g in all_groups.items():
            rules={r['report']:r for r in groups[k] if set(r['rules'])-{'jump'}}
            if threshold:
                for e in comparators[k]:
                    if abs(e['delta'])>=threshold:rules[e['report']]=e
            if compare(g[4],rules.values()):out.add(f'{k[2]}-{k[1]}-{k[0]}')
            excluded+=len(rules)
        if threshold==30:need(out==baseline and excluded==data['models']['broad']['flagged'],'Baseline not reproduced')
        totals.append(dict(threshold=threshold,excluded=excluded,count=len(out),remain=len(out&baseline),new=len(out-baseline)))
    stats=dict(groups=len(all_groups),reversals=len(flips),states=len({g['state'] for g in flips}),
        single=sum(g['minimum']==1 for g in flips),soleFlag=sum(len(g['drivers'])==1 for g in flips),
        multiple=sum(g['sole']>1 for g in flips),toSurplus=sum(g['base'][4]<0 for g in flips),
        near=sum(abs(g['base'][4])*100<g['base'][5] for g in flips),
        jumpNeeded=sum('jump' in g['required'] for g in flips),jumpSufficient=sum('jump' in g['only'] for g in flips),
        reports=sum(len(g['drivers']) for g in flips),providers=len({r['ccn'] for g in flips for r in g['drivers']}),
        counts=signatures,labels=Counter(k for g in flips for r in g['drivers'] for k in r['rules']),
        versions=sum(g[7][4]*g[8][4]<0 for g in all_groups.values()),pairCount=sum(g[7][0]>0 for g in all_groups.values()),
        overlap=sum(g[7][4]*g[8][4]<0 and g[4][4]*g[6][4]<0 for g in all_groups.values()))
    return dict(flips=flips,stats=stats,thresholds=totals)

def fetch(db,sql):
    cur=db.execute(sql)
    cols=[v[0] for v in cur.description]
    for r in cur.fetchall():
        yield dict(zip(cols,(x.isoformat() if hasattr(x,'isoformat') else x for x in r)))

def source_db():
    db=duckdb.connect(config={'threads':1})
    lock=read('config/revisions.lock.json')['current']
    need(sig(lock['path'])==lock['sha256'],'Current statement hash')
    db.read_parquet(str(ROOT/lock['path'])).create_view('raw')
    return db
