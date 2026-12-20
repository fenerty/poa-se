"""Calculate the reach of three worksheet entries, without revising released data."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import duckdb
import scipy
import transitions
import texas_survey
from case_trace import digest, OUT, ROOT, require
from study import assignment, verified, read, encode

SLUGS={'121300':'kauai','370057':'muscogee','670102':'ad-east'}
def rows(db,sql,params=()):
    c=db.execute(sql,params)
    keys=[x[0] for x in c.description]
    return [dict(zip(keys,r)) for r in c.fetchall()]

def scenario(r,code):
    """Change both sides where the question is about classification."""
    amount=r['amount']
    net=r['net']-amount
    service=net-r['expenses']
    other=r['other_income'] or 0
    costs=r['other_expense'] or 0
    if code=='670102':
        require(costs==amount==int(r['cells']['G300000/02702/00100']['value']),'Other expense mismatch')
        costs-=amount
    elif code=='370057':
        other+=amount
    elif code=='121300':
        require(amount==r['expenses']==int(r['cells']['A000000/20000/00300']['value']),'No expense match')
    else:raise ValueError(code)
    income=service+other-costs
    require(net>0 and income==r['income']-(amount if code=='121300' else 0),'Income scenario')
    return dict(net=net,service=service,margin=100*service/net,other_income=other,other_expense=costs,income=income)

def atlas_impact(db,atlas,r,alt,area):
    """Reuse the selected denominator, including net loss and recovery indicators."""
    original,=rows(db,"""select count(*) as n,countif(service_income<0) as loss,countif(net_income<0) as overall,
        countif(service_income<0 and net_income>0) as recovery,sum(revenue) as revenue,sum(service_income) as service,
        sum(net_income) as income,countif(report_id=?) as hits from fin where disposition='Included' and file_year=?
        and kind=? and (?='US' or state=?)""",[r['report'],r['year'],r['kind'],area,area])
    require(original.pop('hits')==1,'Non-unique case')
    require([original[k] for k in ('n','loss','overall','recovery')]==atlas['series'][r['kind']][str(r['year'])][area],
            'Different map denominator')
    def replace(new):
        x=original.copy()
        x['n']-=int(not new)
        for k,j in [('revenue','net'),('service','service'),('income','income')]:
            x[k]+=new.get(j,0)-r[j]
        for k,fn in [('loss',lambda z:z['service']<0),('overall',lambda z:z['income']<0),
                     ('recovery',lambda z:z['service']<0<z['income'])]:
            x[k]+=int(bool(new) and fn(new))-int(fn(r))
        x.update(rate=100*x['loss']/x['n'],pooled=100*x['service']/x['revenue'])
        return x
    return dict(filed=replace(r),omit=replace({}),test=replace(alt))

def changes(db,edits):
    # Each adjacent pair is counted once, including pairs where the peak is the prior year.
    pairs=rows(db,"""select * from changes where report in (select id from flagged)
                       or prior_id in (select id from flagged) order by ccn,year""")
    base,=rows(db,"""select count(*) as n,countif(jump) as jumps,countif(divergence) as divergent from changes""")
    out=[]
    for p in pairs:
        before=edits.get(p['prior_id'],dict(net=p['before_net'],margin=p['prior_margin']))
        after=edits.get(p['report'],dict(net=p['after_net'],margin=p['margin']))
        delta=after['margin']-before['margin']
        divergent=(max(after['net'],before['net'])>=2*min(after['net'],before['net']) and p['before_expense']>0
                   and 4*abs(p['before_expense']-p['after_expense'])<=p['before_expense'])
        out.append(dict(ccn=p['ccn'],year=p['year'],report=p['report'],prior=p['prior_id'],filed=p['delta'],
                        test=delta,jump=p['jump'],divergence=p['divergence'],testJump=abs(delta)>=30,
                        testDivergence=divergent))
    require(len(out)==6 and all(v==2 for v in Counter(p['ccn'] for p in out).values()),'Unexpected annual neighbors')
    omit=dict(n=base['n']-len(out),jumps=base['jumps']-sum(p['jump'] for p in out),
              divergent=base['divergent']-sum(p['divergence'] for p in out))
    test=dict(n=base['n'],jumps=omit['jumps']+sum(p['testJump'] for p in out),
              divergent=omit['divergent']+sum(p['testDivergence'] for p in out))
    return dict(filed=base,omit=omit,test=test,pairs=out)

def study_reach(db,ids,study,mission,panel,county):
    # Join both paths to outcomes. A CCN by itself can point to a different filer in an earlier period.
    links=rows(db,"""select ccn,report,year,file_year,hospital,oid from annual where ccn in (select ccn from flagged)
                        order by ccn,year""")
    comp={p['oid']:p for p in rows(db,'select * from controls')}
    events=panel['events']
    scope=[]
    for name in ('margin','benefit','readmission','mortality','issuer'):
        q=[e for e in events if e['values'].get(name)]
        controls=[comp[oid] for e in q for oid in e['values'][name].get('peers',[])]
        hits=sum(e['ccn'] in SLUGS for e in q+controls)
        require(not hits,'A reviewed provider enters an endpoint')
        scope.append(dict(metric=name,n=len(q),peers=len({r['ccn'] for r in controls}),hits=hits))
    cohort=[r for r in study['rows'] if r['eligible']]
    members=[(r['ccn'],r['report']) for r in cohort if r['report'] in ids or r['prior_report'] in ids or r['ccn'] in SLUGS]
    require(not members and not any(x['report'] in ids for x in links)
            and not any(r['ccn'] in SLUGS for r in mission['sites'])
            and not any(r['ccn'] in SLUGS for r in county['hospitals']),'Recompute exposed samples')
    rolehits=rows(db,"select count(*) as n from annual where report in (select id from flagged)")[0]['n']
    require(rolehits==0,'Unexpected annual exposure')
    systems={ccn:v[0][0] for ccn,v in mission['systems'].items() if v}
    people={(r['ein'],r['year']):r for r in rows(db,'select ein,year,person from annual where valid qualify count(*) over(partition by ein,year)=1')}
    def contrast(skip):
        eligible=[e for e in events if e['values'].get('margin') and e['values']['margin']['post_report'] not in skip
                  and e['values']['margin']['pre_report'] not in skip]
        pairs=[(e,[comp[v] for v in e['values']['margin']['peers']]) for e in eligible if e['values']['margin'].get('peers')]
        result=transitions.estimate(pairs,'margin',people,systems)
        return dict(**transitions.means(eligible,'margin'),matched=result)
    baseline=contrast(set())
    drop=contrast(ids)
    require(baseline==drop,'New cases change event selection')
    saved=panel['results']['margin']
    for k in ('difference','se','lo','hi','p'):
        require(abs(saved['matched'][k]-baseline['matched'][k])<1e-7,'Peer replication failed '+k)
    return dict(scope=scope,links=links,current=len(cohort),county=county['matched'],annual_hits=rolehits,
                baseline=baseline,withoutThree=drop,withoutFour=contrast(ids|{'742827'}))

def read_context(code):
    ctx=read('config/'+SLUGS[code]+'.json')
    require(ctx['ccn']==code,'External evidence identifier')
    for entry in ctx['sources']:
        require(entry['url'].startswith('https://') and entry['locator'] and entry['checked'],'Missing review evidence')
        if entry.get('path'):
            require(entry['path'].startswith('data/raw/cases/'),'Unexpected case attachment')
            verified(entry['path'],entry)
    return ctx

def calculate():
    atlas=assignment('site/release.js','MOC_RELEASE')
    watch=assignment('site/watch-data.js','MOC_WATCH')
    panel=assignment('site/panel-data.js','MOC_PANEL')
    study=assignment('site/study-data.js','MOC_STUDY')
    mission=assignment('site/mission-data.js','MOC_MISSION')
    county=assignment('site/context-data.js','MOC_COUNTIES')
    require(watch['inputs']['atlas']==atlas['id'] and watch['inputs']['study']==study['id'] and
        watch['inputs']['panel']==panel['id'] and county['id']==watch['id'] and
        study['inputs']['mission']==mission['id'],'Mixed releases')
    wm=read('data/watch/'+watch['id']+'/manifest.json')['files']
    pm=read('data/panels/'+panel['id']+'/manifest.json')['files']
    for k in ('context-data.js','watch-data.js'):verified('site/'+k,wm[k])
    verified('site/panel-data.js',pm['web/panel-data.js'])
    verified('site/mission-data.js',read('data/mission/'+mission['id']+'/manifest.json')['outputs']['mission-data.js'])
    verified('site/study-data.js',read('data/studies/'+study['id']+'/manifest.json')['files']['study-data.js'])
    am=read('site/data/'+atlas['id']+'/manifest.json')
    verified('site/release.js',am['site']['release.js'])
    db=duckdb.connect(config={'threads':1})
    for view,name,meta in [('fin','releases/'+atlas['id']+'/reports.parquet',am['warehouse']['reports.parquet']),
            ('changes','watch/'+watch['id']+'/changes.parquet',wm['changes.parquet']),
            ('annual','panels/'+panel['id']+'/annual.parquet',pm['annual.parquet']),
            ('controls','panels/'+panel['id']+'/comparisons.parquet',pm['comparisons.parquet'])]:
        p=ROOT/'data'/name
        verified(p,meta)
        db.read_parquet(str(p)).create_view(view)
    trace=read(OUT)
    tx=texas_survey.verify()
    edits={}
    cases=[]
    db.execute('create temp table flagged (ccn varchar primary key,id varchar unique)')
    for code,slug in SLUGS.items():
        focus,=[x for x in watch['cases'] if x['ccn']==code]
        chain=sorted([r for r in trace['reports'] if r['ccn']==code],key=lambda r:r['year'])
        prev,r,nxt=chain
        require([x['report'] for x in chain]==[focus[k] for k in ('prior_id','report','next_id')],'Wrong period')
        require(r['amount']==focus['total27'] and r['label']==focus['label'] and r['service']==focus['service_income']
                and r['net']==focus['revenue'] and r['income']==focus['net_income'],'Screen disagreement')
        r.update(state=focus['state'],kind=focus['kind'])
        ext=read_context(code)
        if code=='121300':
            h=ext['figures']
            require(h['patient']+h['other']-h['expense']==h['operating'] and h['operating']+h['support']==h['excess'],
                    'Hawaii financial bridge')
        if code=='670102':ext['figures']=tx
        alt=scenario(r,code)
        edits[r['report']]=alt
        db.execute('insert into flagged values (?,?)',[code,r['report']])
        cases.append(dict(ccn=code,slug=slug,chain=chain,context=ext,test=alt,
                       state=atlas_impact(db,atlas,r,alt,r['state']),us=atlas_impact(db,atlas,r,alt,'US')))
    timeline=changes(db,edits)
    reach=study_reach(db,set(edits),study,mission,panel,county)
    db.close()
    years={r['year'] for r in trace['reports']}
    ws=[r for r in read('config/worksheet.lock.json')['editions'] if r['year'] in years]
    archives=read('config/case-archives.lock.json')['editions']
    for source in ws+archives:require(digest(ROOT/source['path'])==source['sha256'],'Archive bytes')
    source_files=['config/'+s+'.json' for s in SLUGS.values()]+['config/case-archives.lock.json','config/worksheet.lock.json',
        'config/cms.lock.json','data/raw/cases/trace.json','pipeline/case_trace.py','pipeline/hcris_trace.py',
        'pipeline/integrity.py','pipeline/transitions.py','pipeline/texas_survey.py','pipeline/study.py']
    inputs=dict(atlas=atlas['id'],mission=mission['id'],panel=panel['id'],study=study['id'],watch=watch['id'],
        files={s:digest(ROOT/s) for s in source_files},duckdb=duckdb.__version__,scipy=scipy.__version__)
    return dict(id=sha256(encode(inputs).encode()).hexdigest()[:16],inputs=inputs,cases=cases,
        timeline=timeline,reach=reach,archives=archives,worksheets=ws,
        archive_rows=[{k:r[k] for k in ('report','ccn','record','year','cells')} for r in trace['archives']],
        secondary=[r for r in trace['reports'] if r['ccn']=='670321'])

def build(check=False):
    data=calculate()
    rid=data['id']
    dest=ROOT/'data/integrity'/rid
    b=('window.MOC_INTEGRITY = '+encode(data)+';\n').encode()
    manifest=dict(id=rid,inputs=data['inputs'],files={'integrity-data.js':dict(bytes=len(b),sha256=sha256(b).hexdigest())},
                  reports=[v['chain'][1]['report'] for v in data['cases']],timeline=data['timeline'],reach=data['reach'])
    files={'integrity-data.js':b,'manifest.json':(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode()}
    if not check:dest.mkdir(exist_ok=True,parents=True)
    for name,content in files.items():
        p=dest/name
        if not check and not p.exists():p.write_bytes(content)
        require(p.read_bytes()==content,'Unexpected build artifact '+name)
    p=ROOT/'site/integrity-data.js'
    if not check:p.write_bytes(b)
    require(p.read_bytes()==b,'Selected investigation differs')
    print('Verified' if check else 'Built',rid,len(b),'bytes')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true')
    build(p.parse_args().check)
