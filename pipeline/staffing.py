"""Verify Gao et al. and test RN coverage independently. Offline, no publisher code execution."""
import argparse
import csv
from hashlib import sha256
from io import BytesIO
import json
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd

from pipeline.investigations import ROOT, checked, digest, load
from pipeline.pe_models import panel, study
from pipeline.pe_followup import analyze

LOCK = "config/pe-staffing.lock.json"
CMS = "config/worksheet.lock.json"
OUT = ROOT / "site/staffing-data.js"

# S-3 Part II, column 5. In HCRIS a 01 subline ends in 01.
LINES = "00200 00300 00400 00401 00500 00700 00701 01100 01300 01500 01600 03800 04000".split()


def hours(path, year):
    rows = {}
    with ZipFile(path) as z:
        rpt, = [f for f in z.namelist() if f.lower().endswith("rpt.csv")]
        nmrc, = [f for f in z.namelist() if f.lower().endswith("nmrc.csv")]
        for i, r in enumerate(csv.reader(z.read(rpt).decode("latin1").splitlines()), 1):
            if (r[5],r[6]) != (f"01/01/{year}", f"12/31/{year}"):
                continue
            assert r[0] not in rows
            rows[r[0]] = dict(ccn=r[2], year=year, report=r[0], rpt=i)
        with z.open(nmrc) as stream:
            num = 0
            while block := stream.read(2**21):
                block += stream.readline()
                left = 0
                for m in re.finditer(rb",S300002,(\d{5}),00500,",block):
                    k = m[1].decode()
                    if k not in LINES:
                        continue
                    rid = block[block.rfind(b"\n",0,m.start())+1:m.start()].decode()
                    if rid not in rows:
                        continue
                    num += block.count(b"\n",left,m.start())
                    left = m.start()
                    row = rows[rid]
                    assert k not in row
                    j = block.find(b"\n",m.end())
                    row[k] = float(block[m.end():j if j >= 0 else None].strip())
                    row["nmrc"+k] = num+1
                num += block.count(b"\n",left)
    frame = pd.DataFrame(rows.values())
    assert not frame.duplicated(["ccn","year"]).any()
    return frame


def excel(path):
    """Read only the public deal spreadsheet's values. Do not evaluate formulas or links."""
    with ZipFile(path) as z:
        strings = ["".join(s.itertext()) for s in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
        records = []
        for i, row in enumerate(sheet.findall(".//{*}row"),1):
            assert int(row.get("r")) == i
            fields = {}
            for cell in row.findall("{*}c"):
                key = cell.get("r").rstrip("0123456789")
                raw = cell.findtext("{*}v","")
                fields[key] = strings[int(raw)] if cell.get("t") == "s" else raw
            if i == 1:
                names = fields
            else:
                records.append({name:fields.get(key,"") for key,name in names.items()})
    assert len(records)==704 and len(names)==23
    return pd.DataFrame(records)


def occupancy(path, members, year, source):
    b = path.read_bytes()
    for member in members:
        with ZipFile(BytesIO(b)) as bundle:
            b=bundle.read(member)
    assert len(b)==source["text_bytes"] and sha256(b).hexdigest()==source["text_sha256"]
    x = pd.read_csv(BytesIO(b),sep="\t",dtype=str,encoding="latin1",skip_blank_lines=False)
    x.columns = x.columns.str.strip().str.lower()
    x["row"] = np.arange(len(x))+2
    if year == 2006:
        x["rnhr"] = x.rntothr
    x["ccn"] = x.prov.str.strip()
    assert x.loc[x.ccn.isna(), "rnhr"].isna().all()
    x = x[x.ccn.notna()].copy()
    assert x.ccn.is_unique and x.ccn.str.fullmatch("[0-9]{6}").all()
    for k in ["rnhr","nursehr","totalhr"] + (["rnstfhr"] if year == 2006 else []):
        x[k] = pd.to_numeric(x[k].str.strip().str.replace(",",""))
    def dates(field):
        s = field.str.strip()
        serial = s.str.fullmatch("[0-9]{5}")
        dt = pd.to_datetime(s.mask(serial),format="%m/%d/%Y")
        if serial.any():
            dt.loc[serial] = pd.to_datetime(s.loc[serial].astype(int), unit="D",origin="1899-12-30")
        return dt
    x["begin"] = dates(x["from"])
    x["end"] = dates(x["to"])
    x["year"] = year
    start, end = {2006:("2006-01-01","2006-06-30"), 2008:("2007-07-01","2008-06-30")}.get(
        year,(f"{year}-01-01",f"{year}-12-31"))
    x["exact"] = x.begin.eq(start) & x.end.eq(end)
    x["staff"] = x.rnstfhr if year == 2006 else x.rnhr
    x["days"] = (x.end-x.begin).dt.days+1
    assert ((x.totalhr>=x.nursehr)&(x.nursehr>=x.rnhr)&(x.rnhr>0)).all()
    return x[["ccn","year","row","begin","end","days","exact","rnhr","nursehr","totalhr","staff"]]


def coverage(hcris, occ):
    m=hcris.merge(occ[occ.exact],on=["year","ccn"],validate='1:1')
    m["core"]=m.reindex(columns=LINES).sum(axis=1,min_count=1)
    m["lines"]=m.reindex(columns=LINES).count(axis=1)
    m["admin"]=m["03800"]
    m["proxy"]=m[["03800","04000"]].sum(axis=1,min_count=2)
    return m


def deals(k):
    k = k.copy()
    k["ccn"] = k.hospital_cms_id
    k["row"] = np.arange(len(k))+2
    k["year"] = k.deal_year.astype(int)
    for col, key in (("close", "deal_closing_date"),("exit","deal_exit_date")):
        k[col] = pd.to_datetime(pd.to_numeric(k[key], errors="coerce"), unit="D", origin="1899-12-30")
    k["stable"] = k.groupby("hospital_id").ccn.transform("nunique").eq(1) & k.groupby("ccn").hospital_id.transform("nunique").eq(1)
    k["first"] = k.groupby("hospital_id").year.transform("min").eq(k.year)
    k["clear"] = k[["stac_status_dispute_flag","opened_under_pe_flag","lbo_ambigious_flag"]].eq("0").all(axis=1)
    k["clean"] = k["first"] & k.stable & k.clear & k.close.dt.year.eq(k.year) & k.deal_type.eq("LBO") & k.ccn.str.fullmatch("[0-9]{6}")
    k["clean"] &= ~k.duplicated(["hospital_id","year"],keep=False)
    assert k.loc[k.clean,"ccn"].is_unique
    return k


def external(k, occ, hca=False, exact=True, peers=3, local=True):
    # Leave published sample anonymous. Never use its rows to match these hospitals.
    window = k.hca_flag.eq("1") if hca else k.year.between(2009,2017) & k["first"] & k.deal_type.eq("LBO")
    group = k[window & k.clean]
    sample = occ[occ.exact if exact else (occ.days.between(350,380)&occ.year.ne(2006)) |
                 (occ.year.eq(2006)&occ.days.between(170,195))].copy()
    sample["rn"] = sample.rnhr/sample.days
    sample["share"] = sample.rnhr/sample.totalhr
    sample["total"] = sample.totalhr/sample.days
    sample["staffrn"] = sample.staff/sample.days
    opts = ["rn","staffrn","share","total"]
    tab = sample.pivot(index="ccn",columns="year",values=opts).sort_index()
    targets, unmatched = [], []
    exposed = set(k.ccn)
    for r in group.itertuples():
        if hca:
            years = [2006,2008,2010,2013]
        else:
            years = [max(y for y in tab.rn if y<r.year),
                     min(y for y in tab.rn if y>r.year),
                     min(y for y in tab.rn if y>=r.year+5)]
        values = tab.rn[years].dropna()
        if r.ccn not in values.index:
            unmatched.append([r.ccn,"missing wave"])
            continue
        base = np.log(values[years[0]])
        dist = abs(base - base[r.ccn])
        allowed = ~dist.index.isin(exposed) & (dist<=np.log(2))
        if local:
            allowed &= dist.index.str[:2]==r.ccn[:2]
        ids = dist[allowed].sort_values(kind="stable").head(peers).index.tolist()
        if len(ids) < peers:
            unmatched.append([r.ccn,"too few peers"])
            continue
        rec = dict(ccn=r.ccn, deal=r.deal_id, row=r.row, year=r.year, waves=years, peers=ids,
                   exit_before_end=bool(pd.notna(r.exit) and r.exit<=pd.Timestamp(years[-1],12,31)))
        for metric in opts:
            levels = tab[metric].loc[[r.ccn]+ids,years].to_numpy()
            assert (levels>0).all()
            changes = np.log(levels[:,1:]/levels[:,0:1])
            rec[metric] = (changes[0]-changes[1:].mean(axis=0)).tolist()
        targets.append(rec)
    def mean(data, field, equal=False):
        tmp = pd.DataFrame([v[field] for v in data])
        if equal:
            tmp = tmp.groupby([v["deal"] for v in data]).mean()
        return (100*np.expm1(tmp.mean(axis=0))).tolist()
    reasons = {}
    for r in k[window & ~k.clean].itertuples():
        flags = []
        if not r.stable or len(r.ccn)!=6:
            flags.append("ambiguous provider")
        if not r.clear:
            flags.append("workbook flag")
        if pd.isna(r.close) or r.close.year!=r.year:
            flags.append("closing date")
        reasons[str(r.row)] = flags or ["repeat or ineligible deal"]
    return dict(excluded_rows=reasons, candidates=int(window.sum()), clean=len(group), missing=len(unmatched), exclusions=unmatched,
                n=len(targets), deals=len({v["deal"] for v in targets}),
                controls=len({c for v in targets for c in v["peers"]}), exits=sum(v["exit_before_end"] for v in targets),
                estimates={field:mean(targets,field) for field in opts}, equal_deal=mean(targets,"rn",True) if targets else [],
                links=targets)


def summary(targets, field="rn"):
    if not targets:
        return dict(n=0)
    arr = np.asarray([v[field] for v in targets])
    deals = np.array([v["deal"] for v in targets])
    groups = sorted(set(deals))
    avg = arr.mean(axis=0)
    out = dict(n=len(arr), deals=len(groups), pct=100*np.expm1(avg),
               median=100*np.expm1(np.median(arr,axis=0)), negative=(arr<0).sum(axis=0))
    if len(groups)>1:
        loo = 100*np.expm1(np.array([arr[deals!=key].mean(axis=0) for key in groups]))
        out.update(omit_min=loo.min(axis=0), omit_max=loo.max(axis=0))
    return out


def parallel(k, occ, m, exact=True, peers=3, local=True):
    # Buyouts closed 2009–11 put 2013 in years 2–4 and 2016 in years 5–7.
    paired = m[m.core.gt(0)].pivot(index="ccn",columns="year",values="core")[[2013,2016]].dropna()
    a = external(k,occ[occ.ccn.isin(paired.index)], exact=exact, peers=peers, local=local)
    links = []
    for v in a["links"]:
        if not 2009<=v["year"]<=2011:
            continue
        members = [v["ccn"]]+v["peers"]
        ratio = np.log(paired.loc[members,2016]/paired.loc[members,2013])
        v["line_change"] = ratio.iloc[0]-ratio.iloc[1:].mean()
        v["rn_change"] = v["rn"][1]-v["rn"][0]
        v["rn_self"] = np.log(occ.loc[(occ.ccn==v['ccn']) & (occ.year==2016),"rnhr"].item()/occ.loc[(occ.ccn==v['ccn']) & (occ.year==2013),"rnhr"].item())
        v["line_self"] = ratio.iloc[0]
        links.append(v)
    return pd.DataFrame(links)



def changes(a,b):
    d1,d2 = b.core/a.core-1,b.rnhr/a.rnhr-1
    both = d1*d2<0
    return dict(n=len(a), opposite=both.sum(), up_down=((d1>0)&(d2<0)).sum(),
                material=(both & d1.abs().ge(.1) & d2.abs().ge(.1)).sum(),
                nursing_opposite=((b.nursehr/a.nursehr-1)*d2<0).sum(),
                remove_trainees=(((b.core-b["00701"].fillna(0))-(a.core-a["00701"].fillna(0)))*d2<0).sum())


def validate_measure(hcris, occ):
    m = coverage(hcris,occ)
    assert not m.reindex(columns=LINES).lt(0).any().any()
    info = {}
    for year,q in m.groupby("year"):
        v = q[q.core.gt(0)]
        info[int(year)] = dict(reports=hcris.year.eq(year).sum(), matched=len(q), valid=len(v),
                below=v.core.lt(v.rnhr).sum(), ratio=(v.core/v.rnhr).median(),
                admin=v.admin.notna().sum(), admin_below=v.admin.lt(v.rnhr).sum(),
                admin_ratio=(v.admin/v.rnhr).median(), both_lines=v.proxy.notna().sum(),
                both_below=v.proxy.lt(v.rnhr).sum())
    a,b = [m[m.year.eq(y)&m.core.gt(0)].set_index("ccn") for y in (2013,2016)]
    idx = a.index.intersection(b.index)
    a,b = a.loc[idx],b.loc[idx]
    stable = a[LINES].notna().eq(b[LINES].notna()).all(axis=1)
    # Keep raw report, row, denominator and available hours for independent public examples.
    examples = m[m.ccn.isin(["230024","520107","310064"])].sort_values(["ccn","year"])
    return m,dict(years=info, comparison=changes(a,b), stable=changes(a[stable],b[stable]),
                  examples=json.loads(examples.to_json(orient="records",date_format="iso")))


def independent(k,occ,m):
    out = {}
    for hca in (False,True):
        base = external(k,occ,hca)
        for label,options in [("one",dict(peers=1)),("relaxed",dict(exact=False)),("national",dict(local=False))]:
            alt = external(k,occ,hca,**options)
            a = [v for v in alt["links"] if v["waves"][-1]<=2018]
            base[label] = dict(primary=summary(a),full=summary(alt["links"]))
        for label,items in [("in_period",[v for v in base["links"] if v["waves"][-1]<=2018]),
                            ("extension",[v for v in base["links"] if v["waves"][-1]>2018])]:
            if items:
                base[label]=summary(items)
                base[label]["controls"]=len({c for r in items for c in r["peers"]})
                base[label]["exits"]=sum(r["exit_before_end"] for r in items)
        out["hca" if hca else "other"] = base
    # Re-select peers among providers measured both ways. Require the same members for both endpoints.
    out["matched"] = []
    for local,n in [(False,3),(False,1),(False,5),(True,3)]:
        p = parallel(k,occ,m,local=local,peers=n)
        tests = []
        for omit in [None]+sorted(p.deal.unique()):
            z = p if omit is None else p[p.deal.ne(omit)]
            tests.append(dict(omit=omit,n=len(z),lines=100*np.expm1(z.line_change.mean()),
                              rn=100*np.expm1(z.rn_change.mean()),
                              rn_vs_pre=100*np.expm1(np.array(z.rn.tolist()).mean(axis=0))))
        out["matched"].append(dict(local=local,neighbors=n,tests=tests,
            controls=len({c for r in p.peers for c in r}), exits=int(p.exit_before_end.sum()),
            links=p.to_dict(orient="records") if not local and n==3 else []))
    return out


def clean(value):
    if isinstance(value,dict):
        return {str(k):clean(v) for k,v in value.items()}
    if isinstance(value,(list,tuple,np.ndarray)):
        return [clean(v) for v in value]
    if isinstance(value,(float,np.floating)):
        return round(float(value),8)
    if isinstance(value,np.integer):
        return int(value)
    return value


def build():
    sources = load(LOCK)["editions"]
    paths = {m["id"]:checked(m) for m in sources}
    assert len(paths)==len(sources)==23
    registry = deals(excel(paths["kim"]))
    x, full = panel(paths["package"])
    results = study(x, full)
    followup = analyze(paths, registry, x, full)
    surveys = []
    for source in sources:
        if "members" in source:
            block = occupancy(paths[source["id"]],source["members"],source["year"],source)
            source["locator"]+=f' / {len(block):,} provider numbers, {block.exact.sum():,} exact periods'
            surveys.append(block)
    occ = pd.concat(surveys,ignore_index=True)
    assert not occ.duplicated(["ccn","year"]).any()
    assert [len(g) for g in surveys]==[3365,3168,3192,3135,3113,3029,2956]
    hcris = []
    for r in load(CMS)["editions"]:
        if r["year"] in (2013,2016):
            data = hours(checked(r),r["year"])
            hcris.append(data)
            sources.append(dict(id=r["id"],publisher="CMS",title="HOSP10FY"+str(r["year"]),
                 url=r["url"],bytes=r["bytes"],sha256=r["sha256"],captured_at=r["captured_at"],
                 modified=r.get("last_modified"),locator=f"{len(data):,} calendar-year RPT rows / NMRC S-3 II, column 5"))
    m, validation = validate_measure(pd.concat(hcris,ignore_index=True),occ)
    outside = independent(registry,occ,m)
    assert validation["years"][2016]["below"]==924 and validation["comparison"]["opposite"]==309
    assert outside["other"]["in_period"]["n"]==19 and outside["matched"][0]["tests"][0]["n"]==12
    return clean(dict(study=results,followup=followup,validation=validation,external=outside,sources=sources,
         files={p:digest(p) for p in (LOCK,CMS,"pipeline/staffing.py","pipeline/pe_models.py",
                                      "pipeline/pe_followup.py",
                                      "pipeline/investigations.py","requirements-audit.txt")}))


def encode(payload):
    return json.dumps(payload,allow_nan=False,separators=(",",":")).replace("<",r"\u003c").encode()


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args=cli.parse_args()
    if not __debug__:
        raise RuntimeError("Verification requires Python assertions")
    payload=build()
    payload["id"]=sha256(encode(payload)).hexdigest()[:16]
    data=b"window.POA_STAFFING = "+encode(payload)+b";\n"
    if args.build:
        OUT.write_bytes(data)
    elif OUT.read_bytes()!=data:
        raise ValueError("Staffing release drift")
    print(payload["id"],payload["study"]["coverage"],payload["validation"]["comparison"])


if __name__=="__main__":
    main()
