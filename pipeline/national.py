"""Build the national financial integrity release from locked observations, rules and comparisons."""
import argparse
from collections import defaultdict, Counter
from hashlib import sha256
from pathlib import Path
import json
import csv
import io
import duckdb
import scipy
import numpy as np
import national_rules as rules
from statements import REPORTS, digest, require, ROOT
from study import assignment, read, encode, verified
import sensitivity

def stream(c):
    keys=[col[0] for col in c.description]
    while batch:=c.fetchmany(1500):
        for values in batch:
            yield dict(zip(keys,(v.isoformat() if hasattr(v,'isoformat') else v for v in values)))

def old_reports(db,versions):
    urls={e['year']:e['url'] for e in versions['editions']}
    query="""select year, old_year, report as current, old_report as report,old_processed as processed,
        old_status as status, old_gross as gross, old_allowances as allowances, old_net as net,
        old_expenses as expenses,old_service as service,old_income as income,old_margin as margin,
        old_other_income as other_income,old_other_expense as other_expense,
        old_beds as beds,financial_changed as changed, loss_flip as flip, comparable,
        id_changed,beds_changed,income_flip,margin_delta,service_delta,old_rpt_row as rpt_row
        from rev where match='paired' order by year,report"""
    old={}
    for r in stream(db.execute(query)):
        r['url']=urls[r['old_year']]
        old[r.pop('current')]=r
    return old

def bucket(reports,old):
    providers=[]
    split=defaultdict(dict)
    focus=set()
    broad=set()
    for r in reports:
        c=r['ccn']
        require(len(c)==6 and c[:2].isdigit(),'Invalid provider shard')
        r['revision']=old.get(r['report'])
        r['focus']=any(f['id'] in rules.FOCUS for f in r['flags'])
        if r['disposition']=='Included':
            if r['flags']:broad.add(r['report'])
            if r['focus']:focus.add(r['report'])
        split[c[:2]].setdefault(c,[]).append(r)
    for data in split.values():
        for c,history in data.items():
            r=history[-1]
            providers.append([c,r['name'],r['city'],r['state'],sum(t['focus'] for t in history),
                sum(bool(t['flags']) and not t['focus'] for t in history),
                sum(t['disposition']=='Included' for t in history),len(history)])
    return providers,split,focus,broad

def shard(prefix,data):
    return ('window.MOC_PROFILES['+encode(prefix)+'] = '+encode(data)+';\n').encode()

def bundle(summary):
    return ('window.MOC_PROFILES = {};\nwindow.MOC_NATIONAL = '+encode(summary)+';\n').encode()

def summarize(db,records,old):
    checks,counts,eligible=Counter(),Counter(),Counter()
    hits=[]
    changed=[]
    previous={r[0] for r in db.sql("""select report from prior where repeats or equals_expense or equals_other or oversized
        union select report from changes where jump or divergence""").fetchall()}
    exact={r[0] for r in db.sql("select report from prior where repeats or equals_expense or equals_other").fetchall()}
    flags=[]
    for r in records:
        checks.update(r['checks'])
        ids=[f['id'] for f in r['flags']]
        counts.update(ids)
        if r['disposition']=='Included':eligible.update(ids)
        if ids:
            flags.append(r)
            hits.append([r['ccn'],r['year'],r['report'],r['name'],r['state'],r['kind'],r['disposition'],r['margin'],
                         ids,r['report'] not in previous,r['net'],r['service']])
        v=r['revision']
        if v and v['changed'] and r['year']<=2021:
            changed.append([r['ccn'],r['year'],r['report'],r['name'],r['state'],v['report'],v['margin'],r['margin'],
                            v['service_delta'],v['flip'],v['income_flip'],v['margin_delta']])
    core=[r for r in flags if r['focus']]
    new=[r for r in flags if r['report'] not in previous]
    stats=dict(reports=len(records),matched=sum(r['record'] is not None for r in records),
        eligible=sum(r['disposition']=='Included' for r in records),flagged=len(flags),focus=len(core),
        distinct=len(set(r['ccn'] for r in flags)),focusCCNs=len(set(r['ccn'] for r in core)),
        previous=len(previous),oldExact=len(exact),additional=len(new),newFocus=sum(r['focus'] for r in new),
        moreExact=sum(r['report'] not in exact for r in core),union=len(previous)+len(new),
        newCCNs=len(set(r['ccn'] for r in new)),unmatched=sum(r['record'] is None for r in flags))
    require(stats['matched']==db.sql("select count(csv_record) from prior").fetchone()[0]
            and len(set(r['report'] for r in records))==len(records)==db.sql("select count(*) from reports").fetchone()[0],
            'Check report joins')
    require(db.sql("""select count(*) from reports a join fin b on a.report=b.report_id and a.year=b.file_year
        and a.ccn=b.ccn and a."begin"=b.starts and a."end"=b.ends where a.net is distinct from b.revenue
        or a.expenses is distinct from b.expense or a.income is distinct from b.net_income
        or a.service is distinct from b.service_income""").fetchone()[0]==0,'Financial values differ on exact matches')
    return dict(stats=stats,hits=hits,changed=changed,
        rules=[dict(rule,checked=checks[k],count=counts[k],eligible=eligible[k]) for rule in rules.rules() for k in [rule['id']]])

def effects(db,atlas,reports,focus,broad,old):
    ix={r['report']:r for r in reports if r['record'] is not None}
    rows=list(stream(db.execute("""select file_year as year,kind,state,report_id as report,service_income as service,
        net_income as income,revenue as net,expense as expenses from fin where disposition='Included' order by file_year,report_id""")))
    groups=defaultdict(list)
    for r in rows:
        for area in (r['state'],'US'):groups[(r['year'],r['kind'],area)].append(r)
    def aggregate(items):
        n=len(items)
        losses=sum(v['service']<0 for v in items)
        netloss=sum(v['income']<0 for v in items)
        rec=sum(v['service']<0<v['income'] for v in items)
        income=sum(v['income'] for v in items)
        num=sum(v['service'] for v in items)
        den=sum(v['net'] for v in items)
        return [n,losses,netloss,rec,num,den,income]
    table=[]
    for (year,kind,state),g in sorted(groups.items()):
        base=aggregate(g)
        require(base[:4]==atlas['series'][kind][str(year)][state],'Map failed replication')
        narrow=aggregate([r for r in g if r['report'] not in focus])
        wider=aggregate([r for r in g if r['report'] not in broad])
        archive=[]
        for r in g:
            v=old.get(r['report'])
            if year<=2021 and v and v['comparable'] and v['income'] is not None:
                archive.append((r,v))
        table.append([year,kind,state,sum(r['report'] in ix for r in g),base,narrow,wider,
                      aggregate([r for r,_ in archive]),aggregate([v for _,v in archive])])
    maine=groups[(2022,'STH','ME')]
    emmc=ix['800403']
    amount=1179340387
    require(emmc['ccn']=='200033' and any(f['id']=='subtotal' and f['cells'][0][1]==amount for f in emmc['flags']),
            'Review the case evidence')
    test=dict(emmc,net=emmc['net']-amount,gross=emmc['gross']-amount,
              service=emmc['service']-amount,income=emmc['income']-amount)
    independent=read('config/eastern-maine.json')
    numbers=independent['figures']
    require(numbers['gross']==test['gross'] and numbers['patient']==test['net']+1 and numbers['income']==test['income']+3,'Verify Maine comparison')
    for e in independent['sources']:
        if e.get('path'):verified(e['path'],e)
    kept=[r for r in maine if r['report']!=emmc['report']]
    require(len(kept)==len(maine)-1,'Maine case scope')
    def metrics(v):
        return {k:v[k] for k in ('gross','net','expenses','income','service')}
    other=ix['813015']
    return dict(map=table,maine=dict(base=aggregate(maine),omit=aggregate(kept),test=aggregate(kept+[test]),
         amount=amount,case=metrics(emmc),illustration=metrics(test),outside=independent),
         nassau=dict(case=metrics(other),revision=other['revision'],report=other['report'],processed=other['processed'],
                     gross=other['gross'],allowances=other['allowances'],margin=other['margin']))

def export_rows(out,records):
    buf=io.StringIO(newline='')
    wr=csv.writer(buf)
    wr.writerow(['year','ccn','report','period_start','period_end','disposition','focus','checks_run','signals',
                 'old_report','financial_change','loss_flip','prior_margin_pct','current_margin_pct','evidence'])
    for r in records:
        v=r['revision'] or {}
        wr.writerow([r['year'],r['ccn'],r['report'],r['begin'],r['end'],r['disposition'],int(r['focus']),
                     '|'.join(r['checks']),'|'.join(f['id'] for f in r['flags']),v.get('report'),v.get('changed'),v.get('flip'),
                     v.get('margin'),r['margin'],encode(r['flags'])])
    out.write_bytes(buf.getvalue().encode())

def inputs():
    atlas=assignment('site/release.js','MOC_RELEASE')
    watch=assignment('site/watch-data.js','MOC_WATCH')
    prior=assignment('site/integrity-data.js','MOC_INTEGRITY')
    require(prior['inputs']['watch']==watch['id'] and watch['inputs']['atlas']==atlas['id'],'Mixed editions')
    files=['pipeline/'+n+'.py' for n in ('national','national_rules','statements','revisions','sensitivity',
            'worksheet','regression','transitions','panel_links','study','hcris_trace')]
    files+=['config/'+s+'.json' for s in ('eastern-maine','revisions.lock','worksheet.lock','cms.lock')]
    info=dict(atlas=atlas['id'],watch=watch['id'],case=prior['id'],files={f:digest(ROOT/f) for f in files},
              duckdb=duckdb.__version__,scipy=scipy.__version__,numpy=np.__version__)
    versions=read('config/revisions.lock.json')
    sources=read('config/worksheet.lock.json')['editions']
    wm=read('data/watch/'+watch['id']+'/manifest.json')['files']
    am=read('site/data/'+atlas['id']+'/manifest.json')
    verified('site/release.js',am['site']['release.js'])
    finance='data/releases/'+atlas['id']+'/reports.parquet'
    verified(finance,am['warehouse']['reports.parquet'])
    db=duckdb.connect(config={'threads':1})
    db.read_parquet(str(ROOT/finance)).create_view('fin')
    for view,key in [('reports','current'),('rev','output')]:
        meta=versions[key]
        verified(meta['path'],meta)
        db.read_parquet(str(ROOT/meta['path'])).create_view(view)
    for view,name in [('changes','changes.parquet'),('prior','screen.parquet')]:
        f='data/watch/'+watch['id']+'/'+name
        verified(f,wm[name])
        db.read_parquet(str(ROOT/f)).create_view(view)
    return info,db,versions,sources,atlas

def build(check=False):
    info,db,versions,sources,atlas=inputs()
    rid=sha256(encode(info).encode()).hexdigest()[:16]
    reports=[rules.screen(r) for r in stream(db.execute(rules.SQL))]
    prev=old_reports(db,versions)
    providers,parts,narrow,broad=bucket(reports,prev)
    analysis=summarize(db,reports,prev)
    metrics=effects(db,atlas,reports,narrow,broad,prev)
    require(len(providers)==len(set(r['ccn'] for r in reports)),'CCN mismatch')
    db.close()
    models=sensitivity.run(broad,narrow)
    summary=dict(id=rid,inputs=info,providers=providers,years=atlas['years'],sources=sources,
        prefixes=sorted(parts),versions=versions,models=models,**analysis,**metrics)
    dest=ROOT/'data/national'/rid
    products={}
    def save(file,body):
        if check or (file.exists() and file!=ROOT/'site/national-data.js'):
            require(file.read_bytes()==body,'Release changed '+file.name)
        else:
            file.parent.mkdir(exist_ok=True,parents=True)
            file.write_bytes(body)
        products[file.relative_to(ROOT).as_posix()]=dict(sha256=sha256(body).hexdigest(),bytes=len(body))
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        csvfile=Path(tmp)/'evidence.csv'
        export_rows(csvfile,reports)
        save(dest/'evidence.csv',csvfile.read_bytes())
    for prefix,hist in sorted(parts.items()):
        save(ROOT/'site/national'/rid/(prefix+'.js'),shard(prefix,hist))
    save(dest/'national-data.js',bundle(summary))
    manifest=dict(id=rid,inputs=info,stats=summary['stats'],rules=summary['rules'],files=products,
                  exclusions=dict(narrow=len(narrow),broad=len(broad)))
    save(dest/'manifest.json',(json.dumps(manifest,indent=2)+'\n').encode())
    save(ROOT/'site/national-data.js',bundle(summary))
    print('Verified' if check else 'Built',rid,len(parts),'shards',analysis['stats'])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true')
    build(p.parse_args().check)
