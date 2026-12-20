"""Extend the frozen direct matcher with dated facility evidence. Never impute finance."""
from collections import Counter, defaultdict
import re

if __package__:
    from .linkage import ROOT, csv_rows, identity
else:
    from linkage import ROOT, csv_rows, identity


def signature(r):
    n,a,c,_=identity(r)
    n=re.sub(r"^THE ","",n)
    n=re.sub(r"\bCNTR\b","CENTER",n)
    n=re.sub(r"\bREHAB\b","REHABILITATION",n)
    a=re.sub(r"\bRT(?:E)?\b","ROUTE",a)
    a=re.sub(r"\b([NS]) ([EW])\b",r"\1\2",a)
    return r["state"],a,c,n


def during(s,r):
    return bool(s["begin"] and s["end"] and s["begin"]<=r["as_of"]<=s["end"])


def street_variant(a,b):
    """Allow a missing suffix or direction, never a different street or a contrary direction."""
    def core(s):
        number,*tokens=s.split()
        directions={"N","E","S","W","NE","NW","SE","SW"}
        suffixes={"RD","ST","AVE","DR","LN","BLVD","PKWY","CIR","CT","WAY","PL","TER"}
        suffix=tokens.pop() if tokens and tokens[-1] in suffixes else ""
        direction=[t for t in tokens if t in directions]
        rest="".join(t for t in tokens if t not in directions)
        return number,rest,direction,suffix
    n,x,d,f=core(a)
    m,y,e,g=core(b)
    return bool(x and (n,x)==(m,y) and (not d or not e or d==e) and (not f or not g or f==g))


def stamp(r,reason):
    return dict(use=reason, **{k:v for k,v in r.items() if v and k in (
        "source","as_of","ccn","name","address","address2","city","state","zip","npi","npi_role",
        "name_kind","enrollment_id","source_record","enrollment_record","additional_record",
        "npi_record","name_created","enumerated","updated","shared_ccns")})


def eligible_alias(row,end):
    # Registry snapshot is later than the return. Require evidence for the actual alias by period end.
    observed=row["name_created"] if row["name_kind"]=="dba" else row["updated"]
    return row["name_kind"] in ("dba","legal") and row["shared_ccns"]=="1" and (
        bool(observed and row["enumerated"]) and max(observed,row["enumerated"])<=end)


def sources():
    for category in ("historical","npi"):
        yield from csv_rows(ROOT/"data/raw"/category/"providers.csv")


def enhance(sites, providers, evidence=None, reviews=()):
    same_place=defaultdict(list)
    cost=defaultdict(list)
    directory=defaultdict(list)
    for p in providers:
        if p["basis"]=="cost":
            cost[p["ccn"],p["begin"],p["end"]].append(p)
        else:
            directory[signature(p)[:3]].append(p)
    for r in sources() if evidence is None else evidence:
        # Leave specialty and subunit codes intact in raw evidence. Never cast or shorten.
        if not re.fullmatch(r"[0-9]{6}",r["ccn"]):
            continue
        if r["source"]=="PECOS" and r["npi_role"]!="primary":
            continue
        key=signature(r)
        if all(key):
            same_place[key[:3]].append((key[3],r))

    proposed={}
    for s in sites:
        s.update(rule="direct" if s["ccn"] else "", prior=s["status"],identity_ccn=None,
                 proof=[], gate="", audit="")
        key=signature(s)
        if not all(key):
            s["gate"]="Incomplete location or name"
            continue
        place=key[:3]
        dated=[(n,r) for n,r in same_place[place] if r["source"]!="NPPES" and during(s,r)]
        anchors=[r for n,r in dated if n==key[3]]
        ids={r["ccn"] for r in anchors}
        pecos={r["enrollment_id"]:r for _,r in dated if r["source"]=="PECOS"}
        registry=[r for n,r in same_place[place] if n==key[3] and r["source"]=="NPPES"
                  and r["shared_ccns"]=="1" and r["name_kind"] in ("legal","dba")
                  and r["enrollment_id"] in pecos and r["ccn"]==pecos[r["enrollment_id"]]["ccn"]]
        alias=[r for r in registry if eligible_alias(r,s["end"]) and r["npi_role"]=="primary"
               and r["npi"]==pecos[r["enrollment_id"]]["npi"]]
        if s["ccn"]:
            target=s["ccn"]
            if ids-{target}:
                s["gate"]="Direct report with another dated candidate"
        elif len(ids)>1 or len(ids|{r["ccn"] for r in alias})>1:
            s.update(gate="Conflicting provider numbers",proof=[stamp(r,"conflict") for r in anchors+alias])
            continue
        elif ids:
            target=next(iter(ids))
        elif alias and len({r["ccn"] for _,r in dated})==1:
            target=alias[0]["ccn"]
        else:
            s["gate"]="No unique dated identity"
            continue
        proof=[stamp(r,"identity" if r["ccn"]==target else "conflict") for r in anchors]
        seen=set()
        for r in registry:
            if r["ccn"]!=target or (r["npi"],r["name_kind"]) in seen:
                continue
            seen.add((r["npi"],r["name_kind"]))
            if not ids and not s["ccn"] and r in alias:
                proof.append(stamp(pecos[r["enrollment_id"]],"location"))
            proof.append(stamp(r,"alias" if r in alias and not ids and not s["ccn"] else "registry"))
        s["proof"]=proof
        if s["ccn"]:
            continue

        reports=cost[target,s["begin"],s["end"]]
        # An identity without its fiscal report stays outside financial and system joins.
        if ids:
            s["identity_ccn"]=target
        if len(reports)!=1:
            s["gate"]="No report for both dates" if not reports else "Multiple reports for the period"
            continue
        p=reports[0]
        state,street,city,n=signature(p)
        same_street=street==key[1]
        same_name=n==key[3]
        zipcode=s["zip"][:5]
        same_zip=bool(re.fullmatch(r"\d{5}",zipcode) and zipcode==p["zip"][:5])
        if not street or not n or (state,city)!=(key[0],key[2]):
            s["gate"]="Report location needs review"
            continue
        if not ids:
            if not (same_street and same_zip and any(r["use"]=="alias" for r in proof)):
                s["gate"]="Later alias without a matching report location"
                continue
            rule="nppes"
        elif same_street and (same_zip or any(r["zip"][:5]==zipcode and len(zipcode)==5 for r in anchors)):
            rule="address"
        elif same_name and same_zip and street_variant(street,key[1]):
            rule="name"
        else:
            s["gate"]="Report differs in name or street"
            continue

        # A contrary exact same-period report always blocks promotion.
        if any(providers[i]["basis"]=="cost" and providers[i]["ccn"]!=target and
               (providers[i]["begin"],providers[i]["end"])==(s["begin"],s["end"]) and
               signature(providers[i])==key for i in s["options"]):
            s["gate"]="Contrary exact report"
            continue
        proposed[s["record"]]=(p,rule)

    # If several listings on a filing compete for one report, keep the original
    # direct match, if any, and leave the others for review.
    use=Counter((s["oid"],s["ccn"]) for s in sites if s["ccn"])
    use.update((s["oid"],proposed[s["record"]][0]["ccn"]) for s in sites if s["record"] in proposed)
    for s in sites:
        if s["record"] in proposed:
            p,rule=proposed[s["record"]]
            if use[s["oid"],p["ccn"]]!=1:
                s["gate"]="Multiple listings for the report"
            else:
                s.update(status="matched",ccn=p["ccn"],options=[p["idx"]],identity_ccn=None,rule=rule,
                         evidence={"address":"Dated name and location, same report street and fiscal dates",
                                   "name":"Dated name and location, same report name, street core, ZIP and fiscal dates",
                                   "nppes":"Dated enrollment, registry alias, same report location and fiscal dates"}[rule])
        if s["identity_ccn"]:
            s["status"]="review"
        # November 2026 is a held-out test, never a positive linkage key.
        if s["ccn"]:
            key=signature(s)
            test=directory[key[:3]]
            exact={r["ccn"] for r in test if signature(r)==key}
            located={r["ccn"] for r in test}
            s["audit"]=("same identity" if exact=={s["ccn"]} else "other identity" if exact and s["ccn"] not in exact
                        else "same location" if located=={s["ccn"]} else "inconclusive")
            if s["audit"]=="other identity" and s["rule"]!="direct":
                s["proof"].extend(dict(stamp(dict(r,source="directory",as_of="2026-11-12",
                    source_record=str(r["record"])),"conflict")) for r in test if signature(r)==key)
                s.update(status="review",gate="Later directory has a different CCN",rule="",
                         identity_ccn=s["ccn"],ccn=None,evidence="Check for a provider change")
    keyed={(s["oid"],s["listing"]):s for s in sites}
    for item in reviews:
        s=keyed[item["oid"],item["listing"]]
        if not s["ccn"] or any(s[k]!=item[k] for k in ("ccn","begin","end")):
            raise ValueError("Manual review needs confirmation on new inputs")
        s.update(status="review",gate=item["reason"],review=item,rule="",identity_ccn=s["ccn"],
                 ccn=None,evidence=item["note"])
    matched=[s for s in sites if s["ccn"]]
    added=[s for s in matched if s["rule"]!="direct"]
    registries=[s for s in matched if any(r["source"]=="NPPES" for r in s["proof"])]
    return dict(rules=dict(Counter(s["rule"] for s in matched)),identity=sum(bool(s["identity_ccn"]) for s in sites),
                added=len(added),registry=len(registries),registry_added=sum(s["rule"]!="direct" for s in registries),
                held=sum(bool(s["audit"]) and not s["ccn"] for s in sites),
                later=sum(s["begin"]>="2024-10-01" for s in sites),
                later_identity=sum(bool(s["identity_ccn"]) and s["begin"]>="2024-10-01" for s in sites),
                gates=dict(Counter(s["gate"] for s in sites if not s["ccn"])),
                audit=dict(Counter(s["audit"] for s in added)),
                baseline_audit=dict(Counter(s["audit"] for s in matched if s["rule"]=="direct")))


def crosscheck(sites, rows):
    """Check later raw report evidence in a distinct, non-financial lane."""
    reports=defaultdict(list)
    for r in rows:
        reports[r["ccn"],r["begin"],r["end"]].append(r)
    for s in sites:
        s["provisional"]=None
        if not s["identity_ccn"] or s["begin"]<"2024-10-01" or s["ccn"]:
            continue
        found=reports[s["identity_ccn"],s["begin"],s["end"]]
        if len(found)!=1:
            continue
        p=found[0]
        key=signature(s)
        if signature(p)[:3]==key[:3] and p["name"] and all(key):
            s["provisional"]=p
    return sum(bool(s["provisional"]) for s in sites)


def validate(sites, rows):
    """Held-out provider directory. Only measure agreement, never change decisions."""
    lookup={}
    for r in rows:
        if r["ccn"] in lookup:
            raise ValueError("Ambiguous validation record")
        lookup[r["ccn"]]=r
    counts={"direct":Counter(),"added":Counter()}
    for s in sites:
        if not s["ccn"]:
            continue
        r=lookup.get(s["ccn"])
        if r is None:
            result="absent"
        elif not during(s,r):
            result="outside"
        else:
            key=signature(s)
            other=signature(r)
            if key==other:
                result="both"
            elif key[:3]==other[:3]:
                result="street"
            elif (key[0],key[2:])==(other[0],other[2:]):
                result="name"
            else:
                result="inconclusive"
        s["qies"]=result
        if r:
            s["proof"].append(stamp(r,"validation"))
        counts["direct" if s["rule"]=="direct" else "added"][result]+=1
    return {k:dict(c,agree=sum(c[v] for v in ("both","name","street")),n=sum(c.values()))
            for k,c in counts.items()}
