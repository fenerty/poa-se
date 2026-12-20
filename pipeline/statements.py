"""Extract selected financial statement cells with exact worksheet coordinates and line locators."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import io
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import duckdb
if __package__:
    from .worksheet import digest
    from .hcris_trace import require, iso
else:
    from worksheet import digest
    from hcris_trace import require, iso

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'data/raw/national'
REPORTS=RAW/'reports.parquet'
# G-2 patient revenue components, G-3 statement including sublines and G-1 income cross-check.
NUM=re.compile(rb',(?:G200000,0(?:1[7-9]|2[0-8]|43)\d\d,00[123]00|G300000,0[0-2]\d\d\d,00100|G100000,00200,00200|S300001,01400,00[28]00|C000001,20000,00800),[^\r\n]+')
TEXT=re.compile(rb',(?:G200000,027\d\d,00000|G300000,0(?:24|27)\d\d,00000|S200001,00[23]00,00[12]00),[^\r\n]+')
KEYS={'gross':1,'allowances':2,'net':3,'expenses':4,'service':5,'other_income':25,'other_expense':28,'income':29}
COLUMNS=['year','report','ccn','begin','end','status','processed','rpt_row','name','city','state',*KEYS,'beds','patient_days','charges','cells']
def matches(src,pattern,block=4194304):
    tail=b''
    lines=0
    while True:
        data=src.read(block)
        if data:
            body,sep,tail=(tail+data).rpartition(b'\n')
            body+=sep
            require(len(tail)<1048576,'Oversize line')
        else:body=tail
        prev=0
        for m in pattern.finditer(body):
            pos=body.rfind(b'\n',0,m.start())+1
            lines+=body.count(b'\n',prev,pos)
            prev=pos
            key=body[pos:m.start()]
            if not key.isdigit():continue
            yield lines+1,body[pos:m.end()].decode('latin1').split(',',4)
        lines+=body.count(b'\n',prev)
        if not data:break

def project(item):
    e,tmp=item
    src=ROOT/e['path']
    require(digest(src)==e['sha256'],'Unverified archive '+str(src))
    out=Path(tmp)/str(e['year'])
    with ZipFile(src) as z:
        def open_part(part):
            name,=[p for p in z.namelist() if p.lower().endswith('_'+part+'.csv')]
            return z.open(name)
        with open_part('rpt') as f:
            rows=list(csv.reader(io.TextIOWrapper(f,'latin1',newline='')))
        data={r[0]:{} for r in rows}
        require(len(data)==len(rows)==e['rows'],'Bad RPT count')
        for part,pattern in [('nmrc',NUM),('alpha',TEXT)]:
            with open_part(part) as f:
                for i,(rid,s,l,c,raw) in matches(f,pattern):
                    key=s[0:2]+'/'+l+'/'+c[:3]
                    x=data[rid]
                    if key in x:raise ValueError((rid,key))
                    value=int(raw) if part=='nmrc' else raw.strip().strip('"').replace('""','"').strip()
                    x[key]=[value,i]
        with out.open('w',encoding='utf8',newline='') as fp:
            w=csv.writer(fp)
            for i,row in enumerate(rows,1):
                x=data[row[0]]
                def cell(k):return x.get(k,[None])[0]
                w.writerow([e['year'],row[0],row[2],iso(row[5]),iso(row[6]),row[4],iso(row[7]),i,
                    cell('S2/00300/001'),cell('S2/00200/001'),cell('S2/00200/002'),
                    *[cell(f'G3/{line:03}00/001') for line in KEYS.values()],cell('S3/01400/002'),
                    cell('S3/01400/008'),cell('C0/20000/008'),json.dumps(x,separators=(',',':'))])
    return out

def build(check=False):
    editions=json.loads((ROOT/'config/worksheet.lock.json').read_bytes())['editions']
    with TemporaryDirectory() as tmp:
        with ProcessPoolExecutor(4) as pool:
            paths=list(pool.map(project,[(e,tmp) for e in editions]))
        db=duckdb.connect(config={'threads':1})
        types={k:('VARCHAR' if k in ('report','ccn','status','name','city','state','cells') else
                  'DATE' if k in ('begin','end','processed') else 'INTEGER' if k in ('year','rpt_row') else 'BIGINT')
               for k in COLUMNS}
        temp=Path(tmp)/'reports.parquet'
        db.read_csv([str(p) for p in paths],header=False,columns=types,delimiter=',',quotechar='"',
                    escapechar='"',auto_detect=False).order('year, rpt_row').to_parquet(str(temp),compression='zstd')
        db.close()
        if not check:
            RAW.mkdir(exist_ok=True,parents=True)
            REPORTS.write_bytes(temp.read_bytes())
        require(digest(REPORTS)==digest(temp),'National statement extraction changed')
        print('Verified',sum(e['rows'] for e in editions),'reports',digest(REPORTS))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true')
    build(p.parse_args().check)
