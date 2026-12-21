"""Patient-origin sensitivity. Reuse the original county study and preserve the hospital denominator."""
import argparse
from collections import defaultdict, Counter
from datetime import date
import csv,io,json,math,urllib.request
from hashlib import sha256
from pathlib import Path
import numpy as np
from scipy.stats import t
import scipy
if __package__:
    from . import sensitivity,regression
else:
    import sensitivity,regression

ROOT=Path(__file__).resolve().parents[1]
METRICS=['poverty_pct','uninsured_pct','unemployment_pct']
TESTS=('cases','days','dominant','single','low','high')
# Hypothetical cases per suppressed provider-ZIP row, not recovered counts.
HIDDEN_MIN,HIDDEN_MAX=1,10
CHANGE_POINTS=1

def require(ok,msg):
    if not ok:raise ValueError(msg)

def raw(path):return (ROOT/path).read_bytes()
def digest(b):return sha256(b).hexdigest()
def info(path):return json.loads(raw(path))
def encode(x):return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<',r'\u003c')
def pinned(e,fetch=False):
    dest=ROOT/e['path']
    if fetch and not dest.exists():
        require(e['url'].startswith(('https://data.cms.gov/','https://www2.census.gov/')),'Publisher')
        with urllib.request.urlopen(e['url'],timeout=90) as src:b=src.read(e['bytes']+1)
        require(len(b)==e['bytes'] and digest(b)==e['sha256'],'Changed download')
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open('xb') as f:f.write(b)
    b=raw(dest)
    require(len(b)==e['bytes'] and digest(b)==e['sha256'],'Changed input '+e['path'])
    return b

def records(e,delim=','):
    reader=csv.DictReader(io.StringIO(pinned(e).decode('utf-8-sig')),delimiter=delim)
    for i,r in enumerate(reader,1):yield i,r
    require(i==e['rows'],'Source record count')

def crosswalk(sources):
    # Population assigned to the part of each tract in a given ZCTA, proportional to land.
    pops={r['STATEFP']+r['COUNTYFP']+r['TRACTCE']:int(r['POPULATION'])for _,r in records(sources['pop'])}
    require(len(pops)==sources['pop']['rows'],'Duplicate population tract')
    weight=defaultdict(Counter)
    used=Counter()
    for _,r in records(sources['rel'],'|'):
        z,tr=r['GEOID_ZCTA5_20'],r['GEOID_TRACT_20']
        if tr not in pops:
            require(tr[:2] in {'60','66','69','78'},'Unexplained missing population')
            continue
        if not z or not pops[tr]:continue
        land,part=int(r['AREALAND_TRACT_20']),int(r['AREALAND_PART'])
        require(0<=part<=land,'Invalid area')
        if part:
            weight[z][tr[:5]]+=pops[tr]*part/land
            used[tr]+=part/land
    require(max(used.values())<=1.0001,'Land duplicated')
    shares={z:{k:v/sum(d.values())for k,v in sorted(d.items())}for z,d in weight.items()}
    require(all(abs(sum(d.values())-1)<1e-10 for d in shares.values()),'Geographic weights do not sum to one')
    return shares

def encounter_rows(source,wanted):
    b=pinned(source)
    require(b.endswith(b'\r\n\x1a'),'Unexpected CMS record terminator')
    reader=csv.reader(io.StringIO(b[:-1].decode('ascii'),newline=''))
    require(next(reader)==['MEDICARE_PROV_NUM','ZIP_CD_OF_RESIDENCE','TOTAL_DAYS_OF_CARE','TOTAL_CHARGES','TOTAL_CASES'],'HSA schema')
    totals=Counter()
    selected=defaultdict(list)
    seen=set()
    for i,(ccn,z,days,charge,n) in enumerate(reader,1):
        require(len(ccn)==6 and (not z or (len(z)==5 and z.isdigit())),f'HSA key row {i}')
        masked=n=='*'
        require(masked==(days=='*')==(charge=='*'),'Uneven suppression')
        totals['hidden' if masked else 'visible']+=1
        if not masked:
            require(int(n)>=11 and int(days)>=0,'Unexpected cell')
            totals['cases']+=int(n)
        if ccn in wanted:
            require((ccn,z) not in seen,'Duplicated ZIP')
            seen.add((ccn,z))
            # The reviewed edition groups each CCN contiguously. Count the CSV header as row 1.
            if selected[ccn]:
                require(selected[ccn][-1][3]==i,'Noncontiguous HSA provider rows')
            selected[ccn].append((z,None if masked else int(n),None if masked else int(days),i+1))
    require(i==source['rows']==totals['hidden']+totals['visible'],'HSA count')
    return selected,totals

def context():
    county,_,_=sensitivity._load('context','COUNTIES','watch')
    study,_,_=sensitivity._load('study','STUDY','studies')
    mission,_,_=sensitivity._load('mission','MISSION','mission')
    release=info(f"data/watch/{county['id']}/manifest.json")
    require(release['inputs']['study']==study['id'] and study['inputs']['mission']==mission['id'],'Mixed releases')
    geography=info('config/community.lock.json')
    areas={}
    for _,r in records(geography['output']):
        if r['year']=='2024' and all(r[k] for k in METRICS):
            areas[r['fips']]=dict(state=r['state'],county=r['county'],values=[float(r[k])for k in METRICS])
    sites={r['ccn']:r for _,r in records(geography['providers']) if r['year']=='2024' and r['status']=='matched'}
    by_report={r['report']:r for r in study['rows']if r['eligible']}
    baseline=[]
    for h in county['hospitals']:
        if not h['fips']:continue
        s=by_report[h['report']]
        require((s['ccn'],s['oid'],s['benefit'])==(h['ccn'],h['oid'],h['benefit']),'Study link')
        values=areas[h['fips']]['values']
        baseline.append({**s,'fips':h['fips'],**dict(zip(METRICS,values))})
    require(len(baseline)==len({r['ccn'] for r in baseline})==county['matched'],'Duplicate study link')
    return county,study,mission,baseline,areas,sites

def scenario_range(mass,mean,cells):
    """Extrema of the mapped mean, holding ZIP-to-county shares fixed.

    Each hidden ZIP contributes one (rate, usable share) pair. At the minimum,
    increasing the count of any ZIP below the optimum would lower the mean, so
    all such ZIPs must be at the upper count limit. ZIPs above it must be at
    the lower limit. Ties do not matter. Reverse the ordering for the maximum.
    """
    ordered=sorted(cells)
    numerator=mean*mass+HIDDEN_MIN*math.fsum(x*w for x,w in ordered)
    denominator=mass+HIDDEN_MIN*math.fsum(w for _,w in ordered)
    def extreme(sequence,sign):
        a,b=numerator,denominator
        for rate,share in sequence:
            if sign*(rate-a/b)<=0:break
            extra=(HIDDEN_MAX-HIDDEN_MIN)*share
            a+=rate*extra
            b+=extra
        return a/b
    return [extreme(ordered,-1),extreme(reversed(ordered),1)]

def suppression_ranges(rows,areas,shares,methods):
    cells=[]
    for z,n,_,_ in rows:
        if n is not None:continue
        # A split ZIP has one count, even where only part of it maps.
        usable=[(areas[f]['values'],w) for f,w in shares.get(z,{}).items() if f in areas]
        mass=math.fsum(w for _,w in usable)
        if not mass:continue
        require(0<mass<=1+1e-10,'Invalid hidden ZIP weight')
        rates=[math.fsum(v[k]*w for v,w in usable)/mass for k in range(len(METRICS))]
        cells.append((rates,mass))
    visible=methods['cases']
    if not visible:
        return len(cells),None  # Never manufacture a visible baseline from hidden counts.
    for mode,count in (('low',HIDDEN_MIN),('high',HIDDEN_MAX)):
        total=visible['mapped']+count*math.fsum(w for _,w in cells)
        require(math.isclose(methods[mode]['mapped'],total,abs_tol=1e-8),'Hidden ZIP mass mismatch')
    ranges=[]
    for k,mean in enumerate(visible['values']):
        lo,hi=scenario_range(visible['mapped'],mean,[(rates[k],w) for rates,w in cells])
        require(all(lo-1e-9<=methods[mode]['values'][k]<=hi+1e-9 for mode in ('low','high')),
                'Uniform count scenario outside conditional range')
        ranges.append([lo,hi])
    return len(cells),ranges

def profile(rows,home,areas,shares,detail=False):
    hidden=sum(n is None for z,n,d,i in rows)
    visible=sum(n or 0 for z,n,d,i in rows)
    values={}
    for mode in TESTS:
        weights=Counter()
        total=0
        for z,n,days,i in rows:
            if n is None and mode not in ('low','high'):continue
            value=(HIDDEN_MIN if mode=='low' else HIDDEN_MAX) if n is None else days if mode=='days' else n
            total+=value
            if not value or z not in shares:continue
            mix=shares[z]
            if mode=='single' and len(mix)!=1:continue
            if mode=='dominant':mix={max(mix,key=mix.get):1}
            for f,w in mix.items():
                if f in areas:weights[f]+=value*w
        mass=sum(weights.values())
        if not mass:
            values[mode]=None
            continue
        require(mass<=total+.00001,'Discharge fanout')
        means=[sum(w*areas[f]['values'][k] for f,w in weights.items())/mass for k in range(3)]
        metrics=dict(total=total,mapped=mass,coverage=mass/total,homeShare=weights[home]/mass,values=means)
        if detail and mode=='cases':
            metrics['distribution']=[dict(fips=f,share=w/mass,**areas[f])for f,w in weights.most_common()]
            require(abs(sum(r['share']for r in metrics['distribution'])-1)<1e-9,'Total county weight')
        values[mode]=metrics
    hidden_mapped,ranges=suppression_ranges(rows,areas,shares,values)
    return dict(home=dict(fips=home,**areas[home]),cells=len(rows),hidden=hidden,visible=visible,methods=values,
                hsaRows=[rows[0][3],rows[-1][3]] if rows else None,hiddenMapped=hidden_mapped,ranges=ranges)

def robust_shifts(rows):
    """Count initial changes that retain at least one point in the same direction."""
    shifted=[0]*len(METRICS)
    retained=[0]*len(METRICS)
    for r in rows:
        for k,(home,origin,(lo,hi)) in enumerate(zip(r['home'],r['origin'],r['ranges'],strict=True)):
            delta=origin-home
            if abs(delta)<CHANGE_POINTS:continue
            shifted[k]+=1
            if (lo-home if delta>0 else home-hi)>=CHANGE_POINTS:
                retained[k]+=1
    return dict(n=len(rows),shifted=shifted,retained=retained)

def groups(rows):
    # Same connected components as sensitivity._county_fit, built once for both models.
    parent={}
    def root(k):
        while parent.setdefault(k,k)!=k:
            parent[k]=parent[parent[k]]
            k=parent[k]
        return k
    for r in rows:
        county='f'+r['fips']
        for label in ('s'+(r['system_id'] or r['oid']),'c'+r['cluster']):
            parent[root(label)]=root(county)
    return [root('f'+r['fips']) for r in rows]

def paired(rows,values,state=False):
    # CR1 covariance for a same-outcome, same-sample coefficient contrast.
    labels=[r['state'] for r in rows] if state else groups(rows)
    unique,ix=np.unique(labels,return_inverse=True)
    g=len(unique)
    y=np.asarray([r['benefit'] for r in rows])
    x0=np.log2([r['beds'] for r in rows])
    covars=[np.ones(len(rows)),x0]
    for series in [[r[k] for r in rows] for k in ('rural','cah')]+[
        [r['region']==area for r in rows]for area in sorted({r['region'] for r in rows})[1:]]:
        if len(set(series))>1:covars.append(series)
    answer=[]
    for k,step in enumerate((5,5,1)):
        def fit(source):
            x=np.column_stack([np.asarray(source)/step,*covars])
            n,p=x.shape
            require(g>=30 and np.linalg.matrix_rank(x)==p,'Insufficient clusters or singular design')
            coeff=np.linalg.lstsq(x,y,rcond=None)[0]
            influence=np.linalg.inv(x.T@x)[0]@x.T
            scores=np.bincount(ix,weights=influence*(y-x@coeff),minlength=g)
            return coeff[0],scores*math.sqrt((g/(g-1))*((n-1)/(n-p)))
        before,u=fit([r[METRICS[k]] for r in rows])
        after,v=fit([a[k] for a in values])
        def estimate(b,s):
            se=float(np.linalg.norm(s))
            span=se*t.ppf(.975,g-1)
            return dict(beta=float(b),lo=float(b-span),hi=float(b+span),
                        p=float(2*t.sf(abs(b/se),g-1)) if se else None)
        answer.append(dict(key=METRICS[k],step=step,home=estimate(before,u),
                    origin=estimate(after,v),difference=estimate(after-before,v-u)))
    for mode in ('home','origin','difference'):
        for row,p in zip(answer,regression.holm([a[mode]['p']for a in answer]),strict=True):
            row[mode]['adj']=p
    return dict(n=len(rows),groups=g,estimates=answer)

def map_shapes(e):
    """Read the fixed Census polygon edition. Equirectangular projection at 41 degrees north."""
    import struct,zipfile
    with zipfile.ZipFile(io.BytesIO(pinned(e))) as z:
        stem='cb_2024_us_county_5m'
        table=z.read(stem+'.dbf')
        shape=z.read(stem+'.shp')
        require(z.read(stem+'.prj').startswith(b'GEOGCS["GCS_North_American_1983"'),'Map projection')
    count,head,stride=struct.unpack_from('<IHH',table,4)
    require(count==e['rows'] and table[32:39]==b'STATEFP' and table[64:72]==b'COUNTYFP','Boundary schema')
    paths={}
    pos=100
    for i in range(count):
        index,length=struct.unpack_from('>ii',shape,pos)
        pos+=8
        base=head+stride*i
        key=table[base+1:base+6].decode()
        require(index==i+1 and table[base:base+1]==b' ','Geometry key mismatch')
        if key[:2]=='42':
            require(struct.unpack_from('<i',shape,pos)[0]==5,'Expected county polygon')
            parts,n=struct.unpack_from('<ii',shape,pos+36)
            offsets=list(struct.unpack_from('<'+'i'*parts,shape,pos+44))+[n]
            pts=[]
            for j in range(n):
                x,y=struct.unpack_from('<dd',shape,pos+44+4*parts+16*j)
                require(-81<x<-74 and 39<y<43,'Outside Pennsylvania bounds')
                pts.append(f'{(x+80.65)*100:.1f},{(42.65-y)*132.5:.1f}')
            paths[key]=''.join('M'+' '.join(pts[a:b])+'Z'for a,b in zip(offsets,offsets[1:]))
        pos+=2*length
    require(len(paths)==67 and pos==len(shape),'Unbalanced shape rows')
    return paths

def analyze(fetch=False):
    lock=info('config/origins.lock.json')
    sources={e['id']:e for e in lock['editions']}
    if fetch:
        for e in sources.values():pinned(e,True)
    county,study,mission,baseline,areas,sites=context()
    shares=crosswalk(sources)
    wanted=set(lock['providers'])|{r['ccn']for r in baseline}
    entries,stats=encounter_rows(sources['hsa'],wanted)
    existing=paired(baseline,[[r[k] for k in METRICS] for r in baseline])
    for r,v in zip(existing['estimates'],county['results'],strict=True):
        require(r['key']==v['key'] and existing['groups']==v['g'] and all(abs(r['home'][k]-v[k])<1e-8
                for k in ('beta','lo','hi','p','adj')),'Published model mismatch')
    example={}
    for cc,name in lock['providers'].items():
        record=sites[cc]
        out=profile(entries[cc],record['fips'],areas,shares,True)
        require(out['methods']['cases'],'No reported cells')
        example[cc]=dict(name=name,report=record['report_id'],**out)
    filing,=[r for r in mission['filings'] if r['oid']=='OID-202543219349319044']
    linked=[r for r in mission['sites'] if r['oid']==filing['oid']]
    require(len(linked)==2 and any(r['identity_ccn']=='390006' for r in linked)
            and filing['net']==filing['gross']-filing['offsets'],'Unexpected Schedule H')
    registry={r['ccn']:profile(entries[r['ccn']],r['fips'],areas,shares)for r in baseline}
    def included(r,minimum=.90):
        m=registry[r['ccn']]['methods']['cases']
        return bool(m and m['coverage']>=minimum)
    keep=[r for r in baseline if included(r)]
    def compare(rows,mode='cases',state=False):
        return paired(rows,[registry[r['ccn']]['methods'][mode]['values'] for r in rows],state)
    models={mode:compare(keep,mode)for mode in ('cases','days','dominant','low','high')}
    models['state']=compare(keep,state=True)
    calendar=[r for r in keep if r['begin']=='2024-01-01' and r['end']=='2024-12-31']
    models['calendar']=compare(calendar)
    models['allVisible']=compare([r for r in baseline if included(r,0)])
    models['strict']=compare([r for r in baseline if included(r,.99)])
    models['single']=compare([r for r in keep if registry[r['ccn']]['methods']['single']],'single')
    contrasts=[row['difference'] for m in models.values() for row in m['estimates']]
    for r,value in zip(contrasts,regression.holm([r['p']for r in contrasts]),strict=True):
        r['acrossTests']=value
    comparisons=[]
    for r in baseline:
        p=registry[r['ccn']]
        m=p['methods']['cases']
        why='Included' if included(r) else 'Below 90% mapped' if m else 'No visible cases' if p['cells'] else 'Absent CCN'
        # The study uses the annual summary. The worksheet edition can have a different report ID.
        require(r['kind'] in ('CAH','STH') and r['begin'][:4]=='2024','Unexpected study report type or period')
        comparisons.append(dict(ccn=r['ccn'],hospital=r['hospital'],state=r['state'],report=r['report'],oid=r['oid'],kind=r['kind'],
            begin=r['begin'],end=r['end'],benefit=r['benefit'],fips=r['fips'],county=p['home']['county'],
            home=p['home']['values'],visible=p['visible'],hidden=p['hidden'],reason=why,
            origin=m['values'] if m else None,mapped=m['mapped'] if m else None,homeShare=m['homeShare'] if m else None,
            hsaRows=p['hsaRows'],hiddenMapped=p['hiddenMapped'],ranges=p['ranges']))
    selected=[r for r in comparisons if r['reason']=='Included']
    deltas=np.asarray([np.subtract(r['origin'],r['home']) for r in selected])
    shifts=[dict(medianAbsolute=float(np.median(abs(x))),atLeastOne=int(sum(abs(x)>=1)),
        atLeastTwo=int(sum(abs(x)>=2)),up=int(sum(x>1e-8)),down=int(sum(x< -1e-8)))for x in deltas.T]
    calendar_ccns={r['ccn'] for r in calendar}
    suppression=dict(minCases=HIDDEN_MIN,maxCases=HIDDEN_MAX,threshold=CHANGE_POINTS,
                     all=robust_shifts(selected),calendar=robust_shifts([r for r in selected if r['ccn'] in calendar_ccns]))
    require(suppression['all']['shifted']==[s['atLeastOne'] for s in shifts]
            and suppression['all']['n']==models['cases']['n']
            and suppression['calendar']['n']==models['calendar']['n'],'Suppression sample mismatch')
    totals=dict(stats,zctas=len(shares),grouped=sum(len(d)>1 for d in shares.values()),candidates=len(county['hospitals']),
                baseline=len(baseline),excluded=dict(Counter(r['reason'] for r in comparisons)))
    inputs=dict(watch=county['id'],study=study['id'],mission=mission['id'],numpy=np.__version__,scipy=scipy.__version__,
                files={p:digest(raw(p))for p in ('pipeline/origins.py','pipeline/regression.py','pipeline/sensitivity.py',
                                                 'config/origins.lock.json','config/community.lock.json')})
    return dict(inputs=inputs,map=map_shapes(sources["map"]),
                names={f:r['county']for f,r in areas.items()if f.startswith('42')},sources=lock['editions'],totals=totals,examples=example,shifts=shifts,
                models=models,original=county['results'],filing={k:filing[k]for k in
                ('net','gross','offsets','expense_fraction','assistance','oid','ein','starts','ends')},
                suppression=suppression,comparisons=comparisons)

def build(check=False,fetch=False):
    results=analyze(fetch)
    key=digest(encode(results['inputs']).encode())[:16]
    out=ROOT/'data/origins'/key
    if not check:out.mkdir(parents=True,exist_ok=True)
    def save(f,b):
        if not check and (not f.exists() or f.parent==ROOT/'site'):f.write_bytes(b)
        require(f.read_bytes()==b,'Output drift '+str(f))
        return dict(bytes=len(b),sha256=digest(b))
    results['id']=key
    body=('window.MOC_ORIGINS = '+encode(results)+';\n').encode()
    lead={k:results[k] for k in ('id','suppression','filing')}
    lead['examples']={ccn:results['examples'][ccn] for ccn in ('390006','390270')}
    preview=('window.MOC_ORIGINS_LEAD = '+encode(lead)+';\n').encode()
    stream=io.StringIO(newline='')
    writer=csv.writer(stream)
    cols='ccn state report oid begin end benefit fips visible hidden reason mapped homeShare'.split()
    writer.writerow(cols+[side+'_'+k for side in ['home','origin'] for k in METRICS]
                    +['kind','hsaFirstRow','hsaLastRow','hiddenMapped']
                    +[end+'_'+k for k in METRICS for end in ('scenario_min','scenario_max')])
    for r in results['comparisons']:
        limits=[x for pair in r['ranges'] for x in pair] if r['ranges'] else [None]*(2*len(METRICS))
        writer.writerow([r[k]for k in cols]+r['home']+(r['origin'] or [None]*3)
                        +[r['kind']]+(r['hsaRows'] or [None,None])+[r['hiddenMapped']]+limits)
    meta={k:results[k] for k in ('id','inputs','sources','totals','models','shifts','suppression')}
    meta['files']={'origins-data.js':save(out/'origins-data.js',body),
                   'origins-lead.js':save(out/'origins-lead.js',preview),
                   'comparisons.csv':save(out/'comparisons.csv',stream.getvalue().encode())}
    save(out/'manifest.json',(json.dumps(meta,indent=2)+'\n').encode())
    save(ROOT/'site/origins-lead.js',preview)
    save(ROOT/'site/origins-data.js',body)
    print(key,results['totals'],results['shifts'],results['suppression'])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true')
    p.add_argument('--fetch',action='store_true')
    build(**vars(p.parse_args()))
