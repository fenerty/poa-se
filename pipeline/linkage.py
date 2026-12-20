"""Conservative identity resolution. A campus, a CCN and a filer are separate keys."""
from collections import defaultdict
import csv
from datetime import datetime
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "data/raw/nonprofit"
ADDRESS = dict(zip(
    "NORTH SOUTH EAST WEST BOULEVARD STREET AVENUE ROAD COURT CIRCLE PLACE DRIVE HIGHWAY LANE PARKWAY TERRACE FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH ONE".split(),
    "N S E W BLVD ST AVE RD CT CIR PL DR HWY LN PKWY TER 1ST 2ND 3RD 4TH 5TH 6TH 7TH 8TH 9TH 10TH 1".split(), strict=True))
NAME = {"ST":"SAINT","MT":"MOUNT","CTR":"CENTER","HOSP":"HOSPITAL","MED":"MEDICAL",
        "REG":"REGIONAL","HLTH":"HEALTH","MEM":"MEMORIAL","UNIV":"UNIVERSITY"}


def csv_rows(path, encoding="utf-8-sig"):
    with path.open(encoding=encoding, newline="") as stream:
        yield from csv.DictReader(stream, strict=True)


def words(value):
    ascii_text = unicodedata.normalize("NFKD",value).encode("ascii","ignore").decode()
    return re.findall("[A-Z0-9]+", ascii_text.upper().replace("&"," AND ").replace("'",""))


def name(value):
    tokens = [NAME.get(k,k) for k in words(value)]
    while tokens and tokens[-1] in {"INC","LLC","CORPORATION","CORP","INCORPORATED","LTD"}:
        tokens.pop()
    return " ".join(tokens)


def street(value):
    text = re.split(r"\b(?:PO|P O|POST OFFICE) BOX\b"," ".join(words(value)))[0]
    tokens = [ADDRESS.get(k,k) for k in text.split()]
    return " ".join(tokens) if len(tokens)>=2 and tokens[0][0].isdigit() else ""


def identity(row):
    return name(row["name"]), street(row["address"]), name(row["city"]), row["zip"][:5]


class Matcher:
    def __init__(self, providers):
        self.providers = providers
        self.index = defaultdict(set)
        for i, row in enumerate(providers):
            row["idx"] = i
            n, a, _, _ = identity(row)
            for kind, key in (("name",n), ("address",a)):
                if key:
                    self.index[row["state"],kind,key].add(i)

    def link(self, site):
        n,a,c,z = identity(site)
        if not site["state"]:
            return [],"unmatched","No state"
        found = (self.index[site["state"],"name",n] | self.index[site["state"],"address",a])
        matches, candidates = [],[]
        for i in sorted(found):
            p = self.providers[i]
            pn,pa,pc,pz = identity(p)
            if not ((c and c==pc) or (len(z)==5 and z.isdigit() and z==pz)):
                continue
            same_name = bool(n and n==pn)
            same_address = bool(a and a==pa)
            exact_dates = (site["begin"],site["end"]) == (p["begin"],p["end"])
            if (same_name and same_address and exact_dates and not (c and pc and c!=pc)
                    and site["begin"] and site["end"] and p["basis"]=="cost"):
                matches.append(i)
            candidates.append(i)
        if len(matches)==1:
            return matches,"matched","Name, street, state, city or ZIP, and fiscal dates"
        if len(matches)>1:
            return matches,"review","Multiple exact reports"
        if candidates:
            return candidates,"review","Partial identity or different period"
        return [],"unmatched","No qualifying evidence"


def providers(edition, directory):
    for i,r in enumerate(csv_rows(ROOT/edition["path"]),1):
        def stamp(k):
            return datetime.strptime(r[k],"%m/%d/%Y").date().isoformat()
        yield dict(ccn=r["Provider CCN"],name=r["Hospital Name"],address=r["Street Address"],
                   city=r["City"],state=r["State Code"],zip=r["Zip Code"],kind=r["CCN Facility Type"],
                   begin=stamp("Fiscal Year Begin Date"),end=stamp("Fiscal Year End Date"),
                   record=i,report=r["rpt_rec_num"],basis="cost")
    for i,r in enumerate(csv_rows(ROOT/directory["path"],directory["encoding"]),1):
        yield dict(ccn=r["Facility ID"],name=r["Facility Name"],address=r["Address"],
                   city=r["City/Town"],state=r["State"],zip=r["ZIP Code"],kind=r["Hospital Type"],
                   begin="",end="",record=i,report="",basis="directory")


def facilities(matcher):
    for i,r in enumerate(csv_rows(DIR/"facilities.csv"),1):
        record=dict(oid=r["OBJECTID"],listing=r["TABLE_ID"],record=i,ein=r["ORG_EIN"],
                    filer=r["ORG_NAME_L1"],begin=r["TAX_PERIOD_BEGIN_DATE"],end=r["TAX_PERIOD_END_DATE"])
        record.update({k:r["SH_05_HOSPITAL_"+key] for k,key in {
            "number":"FACILITY_NUM","name":"NAME_L1","second":"NAME_L2","city":"ADDR_CITY",
            "address":"ADDR_L1","state":"ADDR_STATE","zip":"ADDR_ZIP","license":"STATE_LIC_NUM"}.items()})
        record["name"]=(record["name"]+" "+record.pop("second")).strip()
        options,status,reason=matcher.link(record)
        record.update(status=status,
                      evidence=reason,options=options,
                      ccn=matcher.providers[options[0]]["ccn"] if status=="matched" else None)
        yield record
