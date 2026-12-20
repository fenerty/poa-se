"""Deterministic financial integrity review rules. Tier records evidence type, never intent."""
import json
M=1_000_000
RULES=[
 ('subtotal','Subtotal repeated','focus','A G-2 line 27 entry, including sublines, repeats the sum of lines 17–26 on the same side at $1 million or more.'),
 ('operating','Revenue equals operating expense','focus','A patient revenue entry on G-2 lines 18–27 equals all G-3 operating expense at $1 million or more.'),
 ('offset','Offsetting amounts','focus','A G-2 revenue component on lines 18–27 matches a G-3 other expense on line 27 or its sublines or total line 28, at $1 million or more.'),
 ('twice','Revenue amount repeated','focus','The same amount of at least $1 million appears on different line 27 entries in one column, or a line 27 entry matches G-3 other income line 24 including sublines.'),
 ('bridge','Statements do not reconcile','focus','Reported totals differ by at least $1 million and 1% of the larger absolute amount in a tested accounting identity.'),
 ('cluster','Same figures at other hospitals','context','Different CCNs with identical period dates share gross, net, operating expense and overall income. Gross, net and operating expense must each exceed $1 million.'),
 ('carry','Revenue repeats prior year','context','Gross and net patient revenue repeat exactly across contiguous full years at the same CCN with each amount over $1 million.'),
 ('share','Concentrated revenue','context','Combined line 27 including sublines represents at least 40% of positive gross patient revenue and at least $1 million.'),
 ('blank','Gross equals net at a high margin','context','Reported allowances are blank, gross and net revenue are identical at $10 million or more, and service margin is at least 50%. Chosen after inspecting a revision.'),
 ('jump','Large annual change','context','An eligible, continuous pair of annual summaries moves at least 30 percentage points in margin. The ending report gets the flag.'),
]
def rules():
    return [dict(id=i,name=n,tier=t,description=d) for i,n,t,d in RULES]
FOCUS={i for i,_,t,_ in RULES if t=='focus'}

def screen(r):
    raw=json.loads(r.pop('cells'))
    x={k:v[0] for k,v in raw.items()}
    tests=[]
    flags={}
    def consider(key,eligible):
        if eligible:tests.append(key)
        return eligible
    def mark(key,note,pairs):
        if key in flags:return
        if key not in tests:raise ValueError("Unassessed flag "+key)
        cells=[]
        for k,v in pairs:
            if k in raw:
                v,no=raw[k]
                sheet,line,col=k.split('/')
                k=sheet[0]+'-'+sheet[1:]+' L'+str(int(line[:3]))+('.'+line[3:] if line[3:]!='00' else '')+' C'+str(int(col))+' · '+('ALPHA' if col=='000' else 'NMRC')+' '+str(no)
            cells.append([k,v])
        flags[key]=dict(id=key,note=note,cells=cells)
    def details(k):
        label=k[:-3]+'000'
        return [(k,None)]+([(label,None)] if label in x else [])
    g2=[k for k in x if k.startswith('G2/') and k[-3:]!='000' and 1800<=int(k[3:8])<2800]
    adds=[k for k in g2 if k.startswith('G2/027')]
    expenses=[k for k in x if k.startswith(('G3/027','G3/02800')) and k.endswith('001')]
    incomes=[k for k in x if k.startswith('G3/024') and k.endswith('001')]
    def base(col):
        return sum(v for k,v in x.items() if k.startswith('G2/') and k.endswith(col) and 1700<=int(k[3:8])<2700)
    if consider('subtotal',any(k[-3:] in ('001','002') for k in adds)):
        for k in adds:
            if k[-3:] in ('001','002') and x[k]>=M and x[k]==base(k[-3:]):
                mark('subtotal','The same-side subtotal appears again on line 27.',details(k)+[('G-2 lines 17–26, same column',x[k])])
    if consider('operating',g2 and r['expenses'] is not None):
        for k in g2:
            if x[k]>=M and x[k]==r['expenses']:
                mark('operating','A revenue entry equals all operating expenses.',details(k)+details('G3/00400/001'))
    if consider('offset',g2 and expenses):
        for a in g2:
            for b in expenses:
                if x[a]>=M and x[a]==x[b]:
                    mark('offset','The same positive amount enters both revenue and other expenses.',details(a)+details(b))
    if consider('twice',adds and (incomes or len({k[3:8] for k in adds})>1)):
        for a in adds:
            for b in incomes+adds:
                if (b in incomes or (a!=b and a[-3:]==b[-3:])) and x[a]>=M and x[a]==x[b]:
                    mark('twice','Two separately listed revenue entries have the same value.',details(a)+details(b))
    def g(i):return f'G3/{i:03}00/001'
    checks=[]
    def identity(keys,expected,label):
        if all(k in x for k in keys):checks.append((keys,expected,label))
    identity([g(1),'G2/02800/003'],r['gross'],'Gross revenue on G-2 and G-3')
    identity([g(4),'G2/04300/002'],r['expenses'],'Operating expense on G-2 and G-3')
    identity([g(29),'G1/00200/002'],r['income'],'Net income on G-1 and G-3')
    for a,b,c in [(1,2,3),(3,4,5),(26,28,29)]:
        identity([g(a),g(b),g(c)],x.get(g(a),0)-x.get(g(b),0),f'G-3 line {a} less line {b} vs line {c}')
    identity([g(5),g(25),g(26)],x.get(g(5),0)+x.get(g(25),0),'G-3 lines 5 plus 25 vs line 26')
    if consider('bridge',checks):
        for keys,expected,label in checks:
            got=x[keys[-1]]
            if abs(got-expected)>=M and 100*abs(got-expected)>=max(abs(got),abs(expected)):
                mark('bridge',label+' differ materially.',[(k,None) for k in keys])
    if consider('cluster',r.pop('cluster_test')):
        other=r['other_ccn']
        if other:
            mark('cluster','The same four totals appear at CCN '+other+' for this period.',[(g(i),None) for i in (1,3,4,29)])
    if consider('carry',r.pop('carry_test')):
        if r['carry_id']:
            mark('carry','Gross and net equal the preceding full report '+r['carry_id']+'.',[(g(1),None),(g(3),None)])
    gross=x.get('G2/02800/003')
    totals=[k for k in adds if k.endswith('003')]
    if consider('share',totals and gross and gross>0):
        amount=sum(x[k] for k in totals)
        if amount>=M and amount*5>=gross*2:
            mark('share',f'Line 27 including sublines accounts for {100*amount/gross:.1f}% of gross revenue.',
                 [('Line 27 total',amount),('G2/02800/003',None)]+[cell for k in totals for cell in details(k)])
    if consider('blank',r['margin'] is not None and gross and r['net']>=10*M):
        if r['net']==r['gross'] and r['allowances'] is None and r['margin']>=50:
            mark('blank','Recorded gross equals net with no G-3 line 2 value. Missing does not mean zero.',
                 [(g(1),None),('G-3 L2','Blank'),(g(3),None),(g(4),None)])
    if consider('jump',r['delta'] is not None):
        if abs(r['delta'])>=30:
            mark('jump',f"Margin changed by {r['delta']:+.2f} points from report {r['prior_id']}.",
                 [('Prior margin (%)',round(r['prior_margin'],4)),('Current margin (%)',round(r['margin'],4))])
    for k in ('other_ccn','carry_id','delta','prior_id','prior_margin'):r.pop(k)
    r['checks']=tests
    r['flags']=list(flags.values())
    return r

SQL="""
WITH base AS (
 SELECT *,coalesce(least(net,gross,expenses)>1000000 and net is not null and gross is not null
          and expenses is not null and income is not null,false) as cluster_test,
         ("end"-"begin"+1 in (365,366)) full_year,
         count(*) filter ("end"-"begin"+1 in (365,366)) over (partition by ccn,year) spans
 FROM reports
), copies AS (
 SELECT report,case when first_value(ccn) over w<>ccn then first_value(ccn) over w
    when last_value(ccn) over w<>ccn then last_value(ccn) over w end other_ccn
 FROM base where cluster_test
 WINDOW w AS (PARTITION BY "begin","end",gross,net,expenses,income order by ccn,report
     rows between unbounded preceding and unbounded following)
)
select a.* exclude(full_year,spans), f.kind, f.csv_record as record,f.disposition,
       case when a.net>0 then 100*a.service/a.net end as margin, copies.other_ccn,
       b.report is not null as carry_test,
       case when a.gross=b.gross and a.net=b.net then b.report end carry_id,
       h.delta,h.prior_margin,h.prior_id
 from base a left join copies on copies.report=a.report
 left join base b on a.ccn=b.ccn and b.year+1=a.year and a."begin"=b."end"+1 and a.full_year and b.full_year
   and a.spans=1 and b.spans=1 and a.gross>1000000 and a.net>1000000 and b.gross>1000000 and b.net>1000000
 left join fin f on a.year=f.file_year and a.report=f.report_id and a.ccn=f.ccn
    and a."begin"=f.starts and a."end"=f.ends
 left join changes h on h.report=f.report_id and h.year=f.file_year
 order by a.ccn,a.year,a."begin",a.report
"""
