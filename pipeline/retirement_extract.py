"""Select Medicare retirement costs with source row numbers. Preserve missing cells."""
from concurrent.futures import ProcessPoolExecutor
import csv
import re
from zipfile import ZipFile

from pipeline.investigations import ROOT, checked, load, need
from pipeline.statements import matches

OUT=ROOT/"data/raw/retirement-extract"
PATTERN=re.compile(rb',(?:S300004,\d{5},00100|S300003,00[56]00,00400|S300002,0(?:1[789]|2[0-5])\d\d,00400|S300005,00[12]00,00200),[^\r\n]+')


def extract(meta):
    path=checked(meta)
    name=OUT/f"{meta['year']}.csv"
    temp=name.with_suffix(".tmp")
    with ZipFile(path) as z, temp.open("w",encoding="ascii",newline="") as f:
        member,=[s for s in z.namelist() if s.lower().endswith("_nmrc.csv")]
        c=csv.writer(f,lineterminator="\n")
        c.writerow(["report","part","line","amount","nmrc"])
        with z.open(member) as src:
            for i,(r,s,l,_,v) in matches(src,PATTERN):
                need(v.lstrip("-").isdigit(),"Unexpected noninteger cost")
                c.writerow([r,s[-1],int(l),v,i])
    temp.replace(name)
    print(name.name,flush=True)


def earlier():
    meta,=[r for r in load("config/connecticut.lock.json")["editions"] if r["id"]=="ctearly"]
    extract(dict(meta,year="earlier"))


if __name__=="__main__":
    OUT.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(extract,reversed(load("config/worksheet.lock.json")["editions"])))
    earlier()
