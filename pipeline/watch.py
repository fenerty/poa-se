"""Financial screens, source-dated leadership roles and hospital county context."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
import duckdb
import numpy as np
import scipy
import worksheet
import regression
from study import read, encode, expect, verified, assignment, ROOT

def records(db,sql):
    c=db.execute(sql)
    names=[x[0] for x in c.description]
    return [dict(zip(names,r)) for r in c.fetchall()]

def compare(t,panel,editions):
    states=[]
    taxes=[]
    for e in editions:
        b=verified(e['path'],e)
        year=e['year']
        if e['id'].startswith('OID-'):
            doc=ET.fromstring(b)
            for node in doc.iter():node.tag=node.tag.split('}')[-1]
            def first(a,b):
                return doc.findtext('.//'+a) or doc.findtext('.//'+b)
            expect(doc.findtext('.//Filer/EIN')=='953522679','Wrong organization')
            expect(first('TaxPeriodBeginDt','TaxPeriodBeginDate')==f'{year}-01-01' and
                   first('TaxPeriodEndDt','TaxPeriodEndDate')==f'{year}-12-31','Wrong period')
            revenue=int(first('CYTotalRevenueAmt','TotalRevenueCurrentYear'))
            expense=int(first('CYTotalExpensesAmt','TotalExpensesCurrentYear'))
            program=int(first('CYProgramServiceRevenueAmt','ProgramServiceRevenueCY'))
            taxes.append(dict(year=year,oid=e['id'],program=program,revenue=revenue,expense=expense,
                              surplus=revenue-expense,url=e['url']))
        else:
            s=json.loads(b)['result']
            expect(s['total']==len(s['records'])==e['rows'],'Truncated California file')
            for x in s['records']:
                if x['FAC_NO'] not in (106361246,106364502):continue
                expect(x['BEG_DATE'][:10]==f'{year}-01-01' and x['END_DATE'][:10]==f'{year}-12-31'
                       and 'LOMA LINDA' in x['FAC_NAME'],'State year/identity')
                states.append(dict(year=year,row=x['_id'],fac=x['FAC_NO'],name=x['FAC_NAME'],audit=x['AUDIT_IND'],
                                   gross=x['GR_PT_REV'],net=x['NET_PT_REV'],income=x['NET_INCOME'],url=e['url']))
    expect(len(states)==6 and len(taxes)==4,'Loma Linda records')
    row=t['years'][2]
    event,=[r for r in panel['events'] if r['ccn']=='050327' and r['values'].get('margin')]
    obs=event['values']['margin']
    expect(obs['post_report']==row['report'] and abs(obs['after']-row['margin'])<1e-8,'Loma report')
    result=panel['results']['margin']
    def scenario(gross):
        net=gross-row['allowances']
        margin=100*(net-row['expenses'])/net
        mean=result['change']+(margin-obs['after'])/result['n']
        return dict(gross=gross,net=net,margin=margin,change=margin-obs['before'],mean=mean)
    less=row['gross']-row['line27']
    return dict(california=states,taxes=taxes,asFiled=scenario(row['gross']),withoutLine=scenario(less),
                crosscheck=scenario(less+row['observation_charges']-row['home_health_gap']),
                withoutCase=result['influence']['without']['change'],median=result['median'],n=result['n'])

def scan(db,items):
    db.read_csv([str(ROOT/i['projection']) for i in items],header=True,
                dtype={'ccn':'VARCHAR','report':'VARCHAR','label':'VARCHAR'}).create_view("g")
    db.execute((ROOT/'pipeline/screen.sql').read_text())
    counts=records(db,"""select count(*) as worksheets,count(csv_record) as linked,
        countif(testable) as tested,countif(repeats) as exact,countif(oversized) as large,
        countif(oversized and eligible) as included,countif(oversized and surrounded) as trios,
        countif(spike) as peaks,countif(spike and continuous) as clean,
        countif(equals_expense) as expenses,countif(equals_other) as offsets from screen""")[0]
    expect(counts['worksheets']==sum(i['rows'] for i in items)==db.sql(
        'select count(distinct (year,report)) from screen').fetchone()[0],'Worksheet fan-out')
    counts.update(records(db,"""select count(*) as pairs,countif(jump) as jumps,
        countif(divergence) as divergent,countif(jump and divergence) as both from changes""")[0])
    counts['puf']=db.sql('select count(*) from reports').fetchone()[0]
    cases=records(db,"""select * replace(cast(start as varchar) as start,cast("end" as varchar) as "end")
            from screen where spike or repeats order by total27 desc""")
    flags=records(db,"""select ccn,hospital,state,year,report,prior_id,prior_margin as pre,
        margin as post,jump,divergence,before_net,after_net,before_expense,after_expense
        from changes where jump or divergence order by abs(delta) desc,ccn,year""")
    offsets=records(db,"""select ccn,year,report,hospital,label,total27,disposition from screen
           where equals_other or equals_expense order by year,report""")
    return dict(counts=counts,cases=cases,flags=flags,offsets=offsets)

def group_labels(rows):
    # Connected components prevent independent inference for same-system or same-county hospitals.
    parent={}
    def root(k):
        parent.setdefault(k,k)
        while parent[k]!=k:
            parent[k]=parent[parent[k]]
            k=parent[k]
        return k
    for r in rows:
        for k in ('s'+(r['system_id'] or r['oid']),'c'+r['cluster']):
            parent[root(k)]=root('f'+r['fips'])
    return [root('f'+r['fips']) for r in rows]

def models(rows):
    answer=[]
    for x,step in [('poverty_pct',5),('uninsured_pct',5),('unemployment_pct',1)]:
        sub=[r for r in rows if r[x] is not None and r['benefit'] is not None]
        groups=group_labels(sub)
        columns=[np.ones(len(sub)),np.array([r[x] for r in sub])/step,
                 np.log2([r['beds'] for r in sub])]
        for col in [[r[k] for r in sub] for k in ('rural','cah')]+[
                    [r['region']==v for r in sub] for v in sorted({r['region'] for r in sub})[1:]]:
            if len(set(col))>1:columns.append(col)
        result=dict(key=x,n=len(sub),g=len(set(groups)),step=step,p=None)
        if result['g']>=30:
            result.update(regression.fit(np.column_stack(columns),np.array([r['benefit'] for r in sub]),groups))
        answer.append(result)
    for row,adj in zip(answer,regression.holm([r['p'] for r in answer])):row['adj']=adj
    return answer

def context(db,study,lock):
    for name in ('output','providers'):
        e=lock[name]
        verified(e['path'],e)
        db.read_csv(str(ROOT/e['path']),header=True,dtype={'fips':'VARCHAR',**(
            dict(ccn='VARCHAR',report_id='VARCHAR') if name=='providers' else {})}).create_view(name)
    db.execute("""create temp table area as select p.file_year,p.report_id,p.ccn,p.status,p.reason,
        a.* from providers p join reports r using(file_year,report_id,ccn)
        left join output a on a.year=p.file_year and p.fips=a.fips and p.state=a.state
        order by p.file_year,p.report_id""")
    n,u,m= db.sql("select count(*), count(distinct (file_year,report_id)),count(fips) from area").fetchone()
    expect(n==u==lock['counts']['reports'] and m==lock['counts']['matched'],'County join')
    lookup={(x['ccn'],x['report_id']):x for x in records(db,"select * from area where file_year=2024")}
    eligible=[r for r in study['rows'] if r['eligible']]
    subset=[dict(r,**{k:v for k,v in lookup[r['ccn'],r['report']].items() if k not in r or k=="reason"}) for r in eligible]
    expect(len(subset)==len(set(r['report'] for r in subset)),'Duplicated hospital')
    expect(sum(r['benefit'] or 0 for r in subset)==sum(r['benefit'] or 0 for r in eligible),'Benefit changed')
    keys='year fips county state uninsured_pct poverty_pct unemployment_pct uninsured_moe poverty_lower poverty_upper sahie_record saipe_record laus_record'.split()
    # Compact annual series with one record per FIPS and year. Preserve missing cells.
    counties={}
    for x in records(db,'select * from output order by fips,year'):
        counties.setdefault(x['fips'],[]).append([x[k] for k in keys])
    keep='hospital kind state ccn report fips reason benefit oid begin end'.split()
    return dict(counts=lock['counts'],results=models(subset),matched=sum(bool(r['fips']) for r in subset),
                hospitals=[{k:r[k] for k in keep} for r in subset],fields=keys,series=counties)

def roles(db):
    events=read('config/leadership-events.json')['events']
    for event in events:
        dt=event['effective']
        event['periods']=[]
        if not dt:continue
        for side,clause,order in [('before','ends < ?::DATE','ends desc'),('after','starts > ?::DATE','starts')]:
            query=f"""select {side!r} as side, report_id as report, starts::varchar as first,
                ends::varchar as last,100.0*service_income/revenue as margin, csv_record as record, file_year
                from reports where ccn=? and disposition='Included' and {clause}
                and abs(({'ends' if side=='before' else 'starts'})-?::DATE)<=366 order by {order} limit 1"""
            c=db.execute(query,[event['ccn'],dt,dt])
            event['periods'] += [dict(zip([v[0] for v in c.description],r)) for r in c.fetchall()]
    return events

def build(check=False):
    files=['config/'+n+'.lock.json' for n in ['community','worksheet','loma','hcris_trace']]
    files+=['pipeline/'+n+'.py' for n in ['community','hcris_trace','worksheet','watch','regression']]
    files+=['pipeline/screen.sql','config/leadership-events.json']
    atlas=assignment('site/release.js','MOC_RELEASE')
    study=assignment('site/study-data.js','MOC_STUDY')
    panel=assignment('site/panel-data.js','MOC_PANEL')
    expect(panel['inputs']['study']==study['id'] and study['inputs']['atlas']==atlas['id'],'Mixed releases')
    inputs=dict(atlas=atlas['id'],study=study['id'],panel=panel['id'],duckdb=duckdb.__version__,
                numpy=np.__version__,scipy=scipy.__version__,files={k:worksheet.digest(ROOT/k) for k in files})
    rid=sha256(encode(inputs).encode()).hexdigest()[:16]
    hist=Path('data/studies')/study['id']
    audits=read(hist/'manifest.json')['files']
    verified(hist/'provider_history.parquet',audits['provider_history.parquet'])
    verified('site/study-data.js',audits['study-data.js'])
    verified('site/panel-data.js',read(Path('data/panels')/panel['id']/'manifest.json')['files']['web/panel-data.js'])
    fin=Path('data/releases')/atlas['id']/'reports.parquet'
    verified(fin,read(Path('site/data')/atlas['id']/'manifest.json')['warehouse'][fin.name])
    ws=worksheet.verify()
    trace,area,local=[read(f'config/{n}.lock.json') for n in ('hcris_trace','community','loma')]
    for e in trace['editions'][-1:]+area['editions']+[trace['output']]:
        expect(worksheet.digest(ROOT/e['path'])==e['sha256'],'Source changed '+e['path'])
    db=duckdb.connect(config={'threads':1})
    db.read_parquet(str(ROOT/fin)).create_view('reports')
    db.read_parquet(str(ROOT/hist/'provider_history.parquet')).create_view('history')
    t=read(trace['output']['path'])
    summary=scan(db,ws)
    county=context(db,study,area)
    print(summary['counts'],county['matched'],'county matches')
    sources=[{k:e[k] for k in ('year','id','name','publisher_date','last_modified','modified','rows',
                    'county_rows','url','captured_at','bytes','sha256','path','projection','projection_sha256') if k in e}
            for e in ws+trace['editions'][-1:]+local['editions']+area['editions']]
    watch=dict(id=rid,inputs=inputs,trace=t,evidence=compare(t,panel,local['editions']),events=roles(db),
               county=dict(counts=county['counts'],matched=county['matched'],results=county['results']),
               sources=sources,**summary)
    dest=ROOT/'data/watch'/rid
    def write(p,b):
        if check or (p.parent==dest and p.exists()):
            expect(p.read_bytes()==b,'Changed output '+str(p))
        else:
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(b)
    artifacts={}
    def save(name,b):
        write(dest/name,b)
        artifacts[name]=dict(bytes=len(b),sha256=sha256(b).hexdigest())
    with TemporaryDirectory() as tmp:
        for table in ('screen','changes','area'):
            name=table+'.parquet'
            path=Path(tmp)/name
            db.table(table).to_parquet(str(path),compression='zstd')
            save(name,path.read_bytes())
    db.close()
    for name,key,data in [('watch-data.js','MOC_WATCH',watch),('context-data.js','MOC_COUNTIES',dict(id=rid,**county))]:
        b=('window.'+key+' = '+encode(data)+';\n').encode()
        save(name,b)
        write(ROOT/'site'/name,b)
    write(dest/'manifest.json',(json.dumps(dict(id=rid,inputs=inputs,counts=summary['counts'],
        events=len(watch['events']),county=watch['county'],files=artifacts),indent=2,allow_nan=False)+'\n').encode())
    print('Verified' if check else 'Built',rid)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true')
    build(p.parse_args().check)
