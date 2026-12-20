"""Pre-specified exploratory families. See docs/study-plan.md."""
from collections import Counter
import numpy as np
from scipy.stats import t

PRIMARY=(("pay","margin"),("pay","benefit"),("margin","benefit"),("shared","margin"),
         ("shared","benefit"),("shared","readmission"),("shared","mortality"))
SECONDARY=(("pay","readmission"),("pay","mortality"),("pay","assistance"),("shared","assistance"),
           ("related","margin"),("related","benefit"))
BINARY={"shared","related"}


def holm(pvalues):
    """Count a suppressed comparison against the planned family size."""
    n=len(pvalues)
    result=[None]*n
    prior=0.
    for j,i in enumerate(sorted(range(n), key=lambda i:1 if pvalues[i] is None else pvalues[i])):
        if pvalues[i] is not None:
            prior=max(prior,min(1.,(n-j)*pvalues[i]))
            result[i]=prior
    return result


def fit(matrix,y,labels):
    """CR1 cluster sandwich. Coefficient 1 is the requested exposure."""
    n,k=matrix.shape
    codes,indices=np.unique(labels,return_inverse=True)
    g=len(codes)
    beta,_,rank,_=np.linalg.lstsq(matrix,y,rcond=None)
    if rank<k or g<=1 or n<=k:
        raise ValueError("Not estimable")
    residual=y-matrix@beta
    bread=np.linalg.inv(matrix.T@matrix)
    score=np.zeros((g,k))
    np.add.at(score,indices,matrix*residual[:,None])
    variance=bread@(score.T@score)@bread
    se=float(np.sqrt(variance[1,1]*(g/(g-1))*((n-1)/(n-k))))
    if not np.isfinite(se) or se<=0:
        raise ValueError("Check model uncertainty")
    delta=float(t.ppf(.975,g-1))*se
    b=float(beta[1])
    values=[]
    for i in range(g):
        keep=indices!=i
        estimate,_,r,_=np.linalg.lstsq(matrix[keep],y[keep],rcond=None)
        if r==k:
            values.append(float(estimate[1]))
    return dict(beta=b,se=se,lo=b-delta,hi=b+delta,p=float(2*t.sf(abs(b/se),g-1)),
                omit_min=min(values,default=None),omit_max=max(values,default=None),omissions=len(values))


def analyze(rows,x,y,mode="main"):
    selected=[]
    for r in rows:
        if not r["eligible"] or r[y] is None or r[x] is None:
            continue
        if mode=="confirmed" and not r["confirmed"] or mode=="history" and not r["prior_ok"]:
            continue
        # Tighter evidence excludes weaker repeats rather than recoding them as unshared.
        if mode=="split" and x=="shared" and r[x] and not r["same_split"]:
            continue
        selected.append(r)
    group=[r["cluster"] for r in selected]
    n,g=len(selected),len(set(group))
    result=dict(x=x,y=y,n=n,g=g,beta=None,lo=None,hi=None,p=None,adj=None,mode=mode,reason=None,
                largest=max(Counter(group).values(),default=0))
    if x in BINARY:
        result["groups"]=[]
        for category in (0,1):
            sub=[r for r in selected if r[x]==category]
            result["groups"].append(dict(n=len(sub),g=len({r["cluster"] for r in sub}),
                                          mean=float(np.mean([r[y] for r in sub])) if sub else None))
    if g<30 or (x in BINARY and min(a["g"] for a in result["groups"])<10):
        result["reason"]="Too few independent groups"
        return result
    a=np.array([r[x] for r in selected],float)
    b=np.array([r[y] for r in selected],float)
    if x=="pay":
        a=np.log2(a)
    if x=="margin":
        a=a/5
    if mode=="clipped":
        if x not in BINARY:
            a=np.clip(a,*np.quantile(a,[.01,.99]))
        b=np.clip(b,*np.quantile(b,[.01,.99]))
    cols=[np.ones(n),a,np.log2([r["beds"] for r in selected])]
    levels=sorted({r["region"] for r in selected})
    for col in [[r["rural"] for r in selected],[r["cah"] for r in selected]]+[
            [r["region"]==level for r in selected] for level in levels[1:]]:
        if len(set(col))>1:
            cols.append(np.asarray(col,float))
    matrix=np.column_stack(cols)
    if not (np.isfinite(matrix).all() and np.isfinite(b).all()):
        raise ValueError("Non-finite inputs")
    if np.linalg.matrix_rank(matrix)<matrix.shape[1]:
        result["reason"]="Predictors not separable"
        return result
    result["raw"]=float(np.linalg.lstsq(matrix[:,:2],b,rcond=None)[0][1])
    result.update(fit(matrix,b,group))
    return result


def run(rows):
    output={}
    for family,tests in (("primary",PRIMARY),("secondary",SECONDARY)):
        results=[analyze(rows,x,y) for x,y in tests]
        for r,corrected in zip(results,holm([h["p"] for h in results]),strict=True):
            r["adj"]=corrected
            modes=["confirmed","history","clipped"]+(["split"] if r["x"]=="shared" else [])
            r["checks"]=[analyze(rows,r["x"],r["y"],mode) for mode in modes]
        output[family]=results
    output["followup"]=followup(rows)
    return output


def followup(rows):
    """Post hoc diagnostic only. Keep the exact same observations across steps."""
    selected=[r for r in rows if r["eligible"] and r["shared"] is not None and r["prior_ok"]]
    labels=[r["cluster"] for r in selected]
    results=[]
    for key in ["shared","pay"]:
        for mode in ["base","joint","prior"]:
            design=[]
            for r in selected:
                pay=np.log2(r["pay"])
                a,b=(r["shared"],pay) if key=="shared" else (pay,r["shared"])
                line=[1,a,np.log2(r["beds"]),r["rural"],r["cah"],
                      *[r["region"]==area for area in ("Northeast","South","West")]]
                if mode!="base":
                    line.extend([b,int(bool(r["system_id"]))])
                if mode=="prior":
                    line.append(r["prior_margin"])
                design.append(line)
            estimate=fit(np.asarray(design,float),np.asarray([r["margin"] for r in selected]),labels)
            results.append(dict(x=key,mode=mode,n=len(selected),g=len(set(labels)),
                                **{k:estimate[k] for k in ("beta","lo","hi")}))
    return results
