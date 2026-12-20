"""Tie fixed national screen IDs to reviewed external records and reproducible margin scenarios."""
import argparse
from collections import Counter
from pathlib import Path
from hashlib import sha256
import csv
import json
import io
import xml.etree.ElementTree as ET
import duckdb
from drivers import ROOT, selected, source_db, verified, sig, read, need, drivers, fetch, encode

LOCKS=['proof-public','proof-network','proof-state','proof-bridges.lock','proof-pa.lock','eastern-maine','loma.lock']

def register(data,db):
    # The incremental cohort is a set difference on report ID, not a cut on the "new to review" field.
    earlier='data/watch/'+data['inputs']['watch']+'/'
    need(sig(earlier+'screen.parquet')==read(earlier+'manifest.json')['files']['screen.parquet']['sha256'],'Old screen')
    db.read_parquet(str(ROOT/earlier/'screen.parquet')).create_view('old')
    known={r[0] for r in db.sql('select report from old where repeats or equals_expense or equals_other').fetchall()}
    focus={q['id'] for q in data['rules'] if q['tier']=='focus'}
    current={r[2]:r for r in data['hits'] if set(r[8])&focus}
    need(known<=set(current) and len(known)==6,'Scope changed')
    keys=set(current)-known
    refs={};seen={}
    for key in LOCKS[:3]:
        for k,r in read('config/'+key+'.json').items():
            need(k not in refs,'Duplicate review')
            refs[k]=r
    me=read('config/eastern-maine.json')
    refs['800403']=dict(verdict='reconciled',headline='The repeated inpatient amount closes the gap',
        detail='Subtracting the $1,179,340,387 on line 27.02 once reproduces Maine’s gross patient revenue exactly. Net patient revenue comes within $1 and the overall deficit within $3.',
        limitation='The state and federal records support probable duplication. They cannot establish how it happened or who was responsible.',
        sources=me['sources'],figures=me['figures'],searched=['Maine hospital disclosures','Form 990'])
    need(set(refs)==keys and len(keys)==16,'Unexpected independent review population')
    out=[]
    for rid in sorted(keys):
        ccn,y,_,name,state,kind,status,margin,flags,_,net,service=current[rid]
        shard=f'site/national/{data["id"]}/{ccn[:2]}.js'
        need(sig(shard)==read('data/national/'+data['id']+'/manifest.json')['files'][shard]['sha256'],'Changed profile')
        row,=[r for r in json.loads((ROOT/shard).read_bytes().split(b' = ',1)[1][:-2])[ccn] if r['report']==rid]
        rule,=[r for r in row['flags'] if r['id'] in focus]
        amt=rule['cells'][0][1]
        need(amt>=10**6 and row['net']==net and row['service']==service,'Financial identity')
        r=refs[rid]
        need(r['verdict'] in ('reconciled','scenario','corroborated','scope','open') and len(r['searched'])>0,'Unreviewed report')
        for s in r['sources']:
            need(s['url'].startswith('https://') and s['locator'] and s['checked'],'Missing source')
            if s.get('path'):
                need(s['path'].startswith(('data/raw/proof/','data/raw/national/')),'Source path')
                if s['path'] not in seen:
                    verified(s)
                    seen[s['path']]=s['sha256']
                need(s['sha256']==seen[s['path']],'Source mismatch')
        f=r.get('figures',{})
        if ccn=='191326':
            need(amt==f['transfer'] and row['gross']-amt==f['gross_charges']
                 and net-amt==f['net_without_transfer'] and service-amt==f['service_without_transfer'],'Reeves transfer')
        if ccn=='200033':
            need(row['gross']-amt==f['gross'] and net-amt==f['patient']-1 and row['income']-amt==f['income']-3,'Maine bridge')
        if ccn=='060119':
            need(amt==f['pharmacy'] and net+amt-(f['patient']-f['bad_debt'])==1,'Colorado bridge')
        if ccn=='110008':
            need(amt==f['nonhospital_gross'] and amt-f['nonhospital_adjustments']+f['hospital_net']==net,'Georgia split')
        if ccn=='240075':
            need(f['population_care']==amt and row['gross']==f['hospital_gross']+f['clinic_gross']
                 and net+33==f['institution_net'] and row['income']-14==f['institution_excess'],'Minnesota split')
        if ccn=='100113':
            need(f['group_operating']-net-amt==f['group_gap'] and row['other_expense']-f['group_transfers']==609,'Florida scope')
        if ccn=='260195':
            need(row['gross']-amt-f['district_gross']==f['gross_gap_after_one_removal'],'Missouri residual')
        if ccn in ('282000','282003','283025'):
            need(row['income']==f['audit_patient']+f['audit_other_operating']-f['audit_expenses']+
                 f['audit_investment']==-7712606 and f['lincoln_outpatient']==amt,'Shared results')
        if ccn=='452032':
            need(row['gross']==f['gross'] and row['charges']==f['charges'] and abs(f['gross']-f['charges'])==1,'Texas charges')
        if ccn=='230058':need(amt+f['outpatient_physician']==f['physician_total'],'Michigan components')
        if ccn=='360086':need(amt==f['equipment_revenue']==f['equipment_expense'],'Ohio components')
        if ccn=='511308':
            need(amt==f['outpatient'] and f['inpatient']+amt==f['repeated_total'] and
                 row['income']-f['repeated_total']-f['pharmacy']==f['audited_revenue']-f['audited_expenses']+2,'Braxton')
        out.append(dict(**r,report=rid,year=y,name=name,state=state,ccn=ccn,kind=kind,disposition=status,
                        begin=row['begin'],end=row['end'],net=net,service=service,income=row['income'],expense=row['expenses'],
                        margin=margin,amount=amt,match=rule))
    rank={'reconciled':0,'scenario':1,'corroborated':2,'scope':3,'open':4}
    out.sort(key=lambda v:(rank[v['verdict']],v['ccn']!='200033',v['ccn'],v['year']))
    return dict(rows=out,counts=Counter(r['verdict'] for r in out),ccns=len({r['ccn'] for r in out}),
                documents=len(seen),previous=len(known),selected=len(current))

def bridges(db,analysis):
    tax=read('config/proof-bridges.lock.json')['editions']
    for e in tax:
        doc=ET.fromstring(verified(e))
        for x in doc.iter():x.tag=x.tag.split('}')[-1]
        need(doc.findtext('.//Filer/EIN')==e['ein'] and doc.findtext('.//TaxPeriodBeginDt')==e['begin']
             and doc.findtext('.//TaxPeriodEndDt')==e['end'],'Form 990 identity')
        names=[f.findtext('.//BusinessNameLine1Txt') or f.findtext('.//BusinessNameLine1') for f in doc.findall('.//HospitalFacilitiesGrp')]
        names=[n for n in names if n]
        e['listings']=len(names)
        expected={'940562680':['CPMC-DAVIES CAMPUS',"CPMC-ST LUKE'S CAMPUS"],'390816848':['WALWORTH','JANESVILLE'],
                  '450233470':['BANNER BAYWOOD MEDICAL CENTER','BANNER ESTRELLA MEDICAL CENTER'],
                  '232720289':['ENDLESS MOUNTAINS HEALTH SYSTEMS INC']}[e['ein']]
        need(all(any(n in name.upper() for name in names) for n in expected),'Facility identity not confirmed')
        e['program']=int(doc.findtext('.//CYProgramServiceRevenueAmt'))
        if e['ein']=='232720289':
            e['auditExpenses']=int(doc.findtext('.//TotExpnsEtcAuditedFinclStmtAmt'))
    pa=read('config/proof-pa.lock.json')['editions']
    # Combining schedule, first entity column. Both published documents were read visually.
    for a in pa:
        need(verified(a).startswith(b'%PDF'),'Audit source')
        if a['year']==2024:a.update(patient=17731764,expense=24987508,page=33)
        elif a['year']==2023:a.update(patient=20657451,expense=24053531,page=29)
        filing,=[e for e in tax if e['ein']=='232720289' and int(e['year'])==a['year']]
        need(filing['auditExpenses']==a['expense'],'Schedule D expense cross-check')
    figures=list(fetch(db,"""select ccn,report,year,name,city,"begin","end",gross,allowances,net,expenses,service,
        other_income,other_expense,income,charges,beds,patient_days from raw where report in
        ('791813','575593','799866','759366','830141','823536','808935','837482','817617','785482') order by ccn,year"""))
    byid={r['report']:r for r in figures}
    need(len(byid)==10,'Selected reporting examples')
    for rid,ein in [('791813','940562680'),('575593','940562680'),('799866','940562680'),('759366','390816848'),
                    ('830141','390816848'),('823536','450233470'),('808935','450233470'),('837482','232720289'),
                    ('817617','232720289'),('785482','232720289')]:
        need(any(e['ein']==ein and e['begin']==byid[rid]['begin'] and e['end']==byid[rid]['end'] for e in tax),'Period mismatch')
    e,=[r for r in read('config/loma.lock.json')['editions'] if r['path'].endswith('ca2013.json')]
    ca,=[r for r in json.loads(verified(e))['result']['records'] if r['FAC_NO']==106380964]
    need(ca['BEG_DATE'][:10]=='2013-01-01' and ca['END_DATE'][:10]=='2013-12-31','State period')
    source=dict(year=2013,url=e['url'],facility=ca['FAC_NO'],row=ca['_id'],gross=ca['GR_PT_REV'],net=ca['NET_PT_REV'],
                income=ca['NET_INCOME'],name=ca['FAC_NAME'])
    g,=[g for g in analysis['flips'] if g['id']=='PA-CAH-2024']
    a,=[e for e in pa if e['year']==2024]
    amount=g['after'][4]+a['patient']-a['expense']
    need(len(g['drivers'])==1 and g['drivers'][0]['report']=='837482','PA population')
    return dict(tax=tax,pa=pa,ca=source,figures=byid,paTest=dict(service=amount,net=g['after'][5]+a['patient']))

def csv_file(data):
    body=io.StringIO(newline='')
    c=csv.writer(body)
    c.writerow(['year','type','state','ccn','report','begin','end','net_patient_revenue','service_income','rules',
                'filed_group_income','retained_group_income','flips_alone','required_for_broad_flip','minimum_count',
                'margin_without_this_report_pct','contribution_pp'])
    for g in data['flips']:
        for r in g['drivers']:
            c.writerow([g['year'],g['kind'],g['state'],r['ccn'],r['report'],r['begin'],r['end'],r['net'],r['service'],
                        '|'.join(r['rules']),g['base'][4],g['after'][4],r['alone'],r['needed'],g['minimum'],r['without'],r['contribution']])
    return body.getvalue().encode()

def build(check=False):
    d=selected()
    with source_db() as db:
        analysis=drivers(db,d)
        support=bridges(db,analysis)
        proof=register(d,db)
    files=['pipeline/drivers.py','pipeline/proof.py']+['config/'+k+'.json' for k in LOCKS]
    inputs=dict(national=d['id'],duckdb=duckdb.__version__,files={p:sig(p) for p in files})
    key=sha256(encode(inputs).encode()).hexdigest()[:16]
    dest=ROOT/'data/proof'/key
    if not check:dest.mkdir(parents=True,exist_ok=True)
    content=dict(id=key,inputs=inputs,review=proof,context=support,**analysis)
    release=('window.MOC_PROOF = '+encode(content)+';\n').encode()
    def put(path,body):
        if not check and (not path.exists() or path.parent==ROOT/'site'):path.write_bytes(body)
        need(path.read_bytes()==body,'Changed output '+str(path))
        return dict(bytes=len(body),sha256=sha256(body).hexdigest())
    artifacts={'proof-data.js':put(dest/'proof-data.js',release),'drivers.csv':put(dest/'drivers.csv',csv_file(analysis))}
    manifest=dict(id=key,inputs=inputs,files=artifacts,stats=analysis['stats'],thresholds=analysis['thresholds'],
                  reviews=proof['counts'],documents=proof['documents'])
    put(dest/'manifest.json',(json.dumps(manifest,indent=2)+'\n').encode())
    put(ROOT/'site/proof-data.js',release)
    print(key,proof['counts'],analysis['stats'])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true')
    build(p.parse_args().check)
