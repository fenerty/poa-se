"""Project CMS Form 2552-10 G-2 across all hospitals. Preserve explicit add-on lines."""
import concurrent.futures as futures
import hashlib
import json
import csv
import io
from pathlib import Path
import re
import zipfile
from datetime import datetime
import argparse

ROOT=Path(__file__).resolve().parents[1]
LOCK=ROOT/'config/worksheet.lock.json'
DEST=ROOT/'data/raw/worksheet'
PAT=re.compile(rb',G200000,0(?:1[7-9]|2[0-8])\d\d,00[1-3]00,[^\r\n]*')
LABEL=re.compile(rb',G200000,02700,00000,[^\r\n]*')
FIELDS='year report ccn start end ip_base op_base ip27 op27 total27 total28 extra27 label'.split()

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def records(f,pattern):
    carry=b''
    while block:=f.read(4194304):
        body,_,carry=(carry+block).rpartition(b'\n')
        for m in pattern.finditer(body):
            yield body[body.rfind(b'\n',0,m.start())+1:m.end()].split(b',',4)
    for m in pattern.finditer(carry):
        yield carry[:m.end()].split(b',',4)

def reduce_row(year,rid,row,cells,label):
    def date(x):return datetime.strptime(x,'%m/%d/%Y').date().isoformat() if x else ''
    def prior(side):
        return sum(v for (l,c),v in cells.items() if c==side and 1700<=l<2700)
    return [year,rid,row[2],date(row[5]),date(row[6]),prior(1),prior(2),
            cells.get((2700,1)),cells.get((2700,2)),cells.get((2700,3)),cells.get((2800,3)),
            sum(v for (l,c),v in cells.items() if c==3 and 2700<l<2800),label]

def extract(path):
    year=int(path.stem[-4:])
    with zipfile.ZipFile(path) as z:
        def name(part):return next(k for k in z.namelist() if k.lower().endswith('_'+part+'.csv'))
        with z.open(name('rpt')) as f:
            data=list(csv.reader(io.TextIOWrapper(f,'latin1')))
            reports={r[0]:r for r in data}
            assert len(reports)==len(data)
        values={k:{} for k in reports}
        with z.open(name('nmrc')) as f:
            for key,_,line,col,amount in records(f,PAT):
                cells=values[key.decode()]
                coord=(int(line),int(col)//100)
                if coord in cells:raise ValueError((year,key,coord))
                cells[coord]=int(amount)
        with z.open(name('alpha')) as f:
            labels={k.decode():v.decode('latin1').strip(' "') for k,_,_,_,v in records(f,LABEL)}
    out=DEST/f'g2-{year}.csv'
    s=io.StringIO(newline='')
    w=csv.writer(s);w.writerow(FIELDS)
    for rid,r in reports.items():
        w.writerow(reduce_row(year,rid,r,values[rid],labels.get(rid,'')))
    return out,s.getvalue().encode('utf-8'),len(reports)

def rebuild(item,check=False):
    source=ROOT/item['path']
    if digest(source)!=item['sha256']:raise ValueError(source)
    out,body,n=extract(source)
    if check:
        if out.read_bytes()!=body:raise ValueError(out)
    else:out.write_bytes(body)
    if check and n!=item['rows']:raise ValueError('Report count changed')
    return dict(item,rows=n,projection=out.relative_to(ROOT).as_posix(),projection_sha256=digest(out))

def verify(full=False):
    items=json.loads(LOCK.read_bytes())['editions']
    if [x['year'] for x in items]!=list(range(2011,2025)):raise ValueError('Missing year')
    for x in items:
        for key in ('','projection_'):
            f=ROOT/x['projection' if key else 'path']
            if digest(f)!=x[key+'sha256']:raise ValueError(f)
    if full:
        with futures.ProcessPoolExecutor(3) as pool:
            list(pool.map(rebuild,items,[True]*len(items)))
    return items

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    if args.check:print(len(verify(True)),'worksheets reproduced')
    else:
        with futures.ProcessPoolExecutor(3) as pool:
            items=list(pool.map(rebuild,json.loads(LOCK.read_bytes())['editions']))
        LOCK.write_bytes((json.dumps(dict(editions=items),indent=2)+'\n').encode())
