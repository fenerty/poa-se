"""Reproducible CMS G-series and operating context for three annual peaks and a short-period comparator."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import file_digest
import io
import json
from pathlib import Path
from zipfile import ZipFile
if __package__:
    from .hcris_trace import selected_lines, iso, require, STATUS, PUF
else:
    from hcris_trace import selected_lines, iso, require, STATUS, PUF

ROOT=Path(__file__).resolve().parents[1]
TARGETS={'121300':2015,'370057':2016,'670102':2023,'670321':2023}
YEARS=sorted(set(y+s for y in TARGETS.values() for s in (-1,0,1)))
def digest(p):
    with p.open('rb') as f:return file_digest(f,'sha256').hexdigest()

def extract(e):
    y=e['year']
    p=ROOT/e['path']
    require(digest(p)==e['sha256'],'Input changed '+str(p))
    selected={}
    with ZipFile(p) as z:
        def member(k):return next(n for n in z.namelist() if n.lower().endswith('_'+k+'.csv'))
        with z.open(member('rpt')) as f:
            for i,row in enumerate(csv.reader(io.TextIOWrapper(f,encoding='ascii',newline='')),1):
                rid,ccn=row[0],row[2]
                if ccn not in TARGETS or abs(y-TARGETS[ccn])>1: continue
                selected[rid]=dict(ccn=ccn,year=y,report=rid,record=i,begin=iso(row[5]),end=iso(row[6]),
                    status=STATUS[row[4]],processed=iso(row[7]),received=iso(row[17]),cells={})
        for k in ('nmrc','alpha'):
            with z.open(member(k)) as stream:
                for no,raw in selected_lines(stream,selected):
                    rid,s,l,c,v=next(csv.reader([raw],strict=True))
                    key='/'.join([s,l,c])
                    cells=selected[rid]['cells']
                    require(key not in cells,key)
                    cells[key]=dict(file=k,record=no,value=v)
    return list(selected.values())

def raw():
    ws=json.loads((ROOT/'config/worksheet.lock.json').read_bytes())['editions']
    editions=[e for e in ws if e['year'] in YEARS]
    with ProcessPoolExecutor(3) as pool:
        return [r for rows in pool.map(extract,editions) for r in rows]
OUT=ROOT/'data/raw/cases/trace.json'
def keep(key):
    s,l,c=key.split('/')
    if not (c.isdigit() and l.isdigit()):return False
    line,col=int(l[:3]),int(c[:3])
    return ((s=='G200000' and (17<=line<=29 or line==43))
            or s in {'G300000','G100000'}
            or (s=='A000000' and line==200 and col in (3,5))
            or (s=='C000001' and line==200 and col in (6,7,8))
            or (s=='S300001' and line==14 and col in (2,3,8,15))
            or (s=='S200001' and line==3 and col in (1,2)))
def summarize(r):
    r['cells']={k:v for k,v in r['cells'].items() if keep(k)}
    def at(sheet,line,col=1):
        x=r['cells'].get(f'{sheet}/{line:03}00/{col:03}00')
        return None if not x else (int(x['value']) if x['file']=='nmrc' else x['value'])
    require(at('S200001',3,2)==r['ccn'],'Identity')
    g=lambda i:at('G300000',i)
    r.update(hospital=at('S200001',3,1),gross=g(1),allowances=g(2),net=g(3),expenses=g(4),service=g(5),
             income=g(29),other_income=g(25),other_expense=g(28),beds=at('S300001',14,2),
             bed_days=at('S300001',14,3),patient_days=at('S300001',14,8),discharges=at('S300001',14,15),
             charges=at('C000001',200,8),inpatient=at('G200000',28),outpatient=at('G200000',28,2),
             amount=at('G200000',27,3),label=at('G200000',27,0),margin=100*g(5)/g(3))
    require(g(1)==at('G200000',28,3)==(r['outpatient'] or 0)+(r['inpatient'] or 0),'Gross bridge')
    for col in range(1,4):
        base=sum(int(v['value']) for k,v in r['cells'].items()
                 if k.startswith('G200000/') and k.endswith(f'/{col:03}00') and 17<=int(k[8:11])<28)
        require(base==(at('G200000',28,col) or 0),'G-2 line 28')
    require(g(1)-(g(2) or 0)==g(3) and g(3)-g(4)==g(5) and g(4)==at('G200000',43,2),'Patient income')
    require(g(5)+(g(25) or 0)==g(26) and g(26)-(g(28) or 0)==g(29)==at('G100000',2,2),'Overall income')
    return r

def reconcile(rows,pufs):
    for e in pufs:
        lookup={r['report']:r for r in rows if r['year']==e['year']}
        if not lookup:continue
        path=ROOT/e['path']
        require(digest(path)==e['sha256'],'Summary changed')
        with path.open(encoding=e['encoding'],newline='') as fp:
            for i,src in enumerate(csv.DictReader(fp),1):
                r=lookup.pop(src['rpt_rec_num'],None)
                if not r:continue
                require(src['Provider CCN']==r['ccn'] and iso(src['Fiscal Year Begin Date'])==r['begin']
                        and iso(src['Fiscal Year End Date'])==r['end'],'Cross-vintage identity')
                for k,name in PUF.items():
                    if k=='routine_beds':continue
                    require((int(src[name]) if src[name] else None)==r[k],f"Summary mismatch {r['report']} {k}")
                r['csv_record']=i
        require(not lookup,'Missing PUF report')
    require(len(rows)==11 and len({r['report'] for r in rows})==11 and all('csv_record' in r for r in rows),
            'Unexpected coverage')
    return rows

def build(check):
    old=json.loads((ROOT/'config/case-archives.lock.json').read_bytes())['editions']
    with ProcessPoolExecutor(2) as pool:
        archives=[summarize(r) for part in pool.map(extract,old) for r in part if r['year']==TARGETS[r['ccn']]]
    rows=reconcile([summarize(r) for r in raw()],json.loads((ROOT/'config/cms.lock.json').read_bytes())['editions'])
    for prior in archives:
        new,=[r for r in rows if r['report']==prior['report'] and r['ccn']==prior['ccn']]
        def fields(row):
            return {k:v['value'] for k,v in row['cells'].items()}
        require(fields(new)==fields(prior),'Archive disagreement')
    require(len(archives)==2,'Historical evidence incomplete')
    b=(json.dumps(dict(reports=rows,archives=archives),indent=2)+'\n').encode()
    if not check:
        OUT.parent.mkdir(parents=True,exist_ok=True)
        OUT.write_bytes(b)
    require(OUT.read_bytes()==b,'Different case evidence')
    print('Matched',len(rows),'reports,',sum(len(r['cells']) for r in rows),'cells plus',
          sum(len(r['cells']) for r in archives),'archive cells')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true')
    build(p.parse_args().check)
