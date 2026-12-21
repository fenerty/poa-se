"""Render a deterministic projection of the evidence. Each array has a documented grain."""
from collections import defaultdict

from pipeline.investigations import need
from pipeline.medicare import records

COLUMNS = {
    "provider": "ccn name state periods qies directory enrollment links systems tax events".split(),
    "period": "report start finish summary".split(),
    "location": "name address city state zip row report".split(),
    "enrollment": "legal dba address city state zip row id associate".split(),
    "link": "npi role additional_row peers".split(),
    "system": "id name row".split(),
    "event": "date kind role peer row".split(),
    "tax": "ein filer name start finish oid tid row group subordinate address city state zip license rule".split(),
}


def row(kind, *values):
    need(len(values) == len(COLUMNS[kind]), "Wrong width for "+kind)
    return [v.isoformat() if hasattr(v,"isoformat") else v for v in values]


def project(db):
    locations = {}
    for s,i,*rest in db.execute("""SELECT source,source_row,name,address,city,state,zip,source_row,report
        FROM provider_locations""").fetchall():
        locations[s,i] = row("location", *rest)
    enrollment = {values[0]: row("enrollment",*values[1:]) for values in db.execute("""
        SELECT enrollment_id,legal,dba,address,city,state,zip,source_row,enrollment_id,associate
        FROM enrollments""").fetchall()}
    links, owners, systems, taxes = (defaultdict(list) for _ in range(4))
    npi_ccns = defaultdict(set)
    edges = db.execute("""SELECT ccn,npi,role,additional_row FROM npi_links
        ORDER BY ccn,additional_row NULLS FIRST,npi""").fetchall()
    for ccn,npi,_,_ in edges:
        npi_ccns[npi].add(ccn)
    for ccn,npi,role,extra in edges:
        links[ccn].append(row("link", npi, role, extra, sorted(npi_ccns[npi]-{ccn})))
    for ccn,*event in db.execute("""SELECT DISTINCT ccn,effective,kind,role,peer,source_row
        FROM provider_events ORDER BY ccn,effective,source_row""").fetchall():
        owners[ccn].append(row("event",*event))
    for ccn,*system in db.execute("""SELECT ccn,system_id,system_name,source_row FROM system_listings
        WHERE system_id IS NOT NULL ORDER BY ccn,source_row""").fetchall():
        systems[ccn].append(row("system",*system))
    for ccn,*tax in db.execute("""SELECT c.ccn,t.ein,t.filer,t.name,t.first_day,t.last_day,t.oid,t.tid,
            t.source_row,t.group_return,t.subordinate,t.address,t.city,t.state,t.zip,t.license,c.rule
        FROM tax_candidates c JOIN tax_sites t USING(oid,tid,source_row) ORDER BY c.ccn,t.source_row""").fetchall():
        taxes[ccn].append(row("tax",*tax))
    providers, periods = {}, defaultdict(list)
    for r in records(db,"SELECT * FROM provider_periods ORDER BY ccn,last_day DESC,first_day,report"):
        ccn = r["ccn"]
        periods[ccn].append(row("period", r["report"], r["first_day"], r["last_day"],
                                locations.get(("cms23",r["summary_record"]))))
        if ccn not in providers:
            providers[ccn] = row("provider",ccn,r["name"],r["state"],periods[ccn],
                                 locations.get(("qies",r["qies_record"])),
                                 locations.get(("hospitals",r["directory_record"])),
                                 enrollment.get(r["enrollment_id"]),links[ccn],systems[ccn],
                                 taxes[ccn],owners[ccn])
    pairs = records(db, "SELECT * FROM shared_identifiers ORDER BY a,b,npi")
    for pair in pairs:
        number = [pair["npi"]]
        registry, = records(db, """SELECT name,address,city,state,zip,source_row AS "row"
            FROM organization_names WHERE npi=? AND kind='legal'""",number)
        registry["aliases"] = records(db, """SELECT name,source_row AS "row",kind FROM organization_names
            WHERE npi=? AND kind<>'legal' ORDER BY source_row""",number)
        pair["registry"] = registry
    need(sum(map(len,periods.values())) == 6109 and len(providers)==6046, "Check browse population")
    return dict(columns=COLUMNS, records=list(providers.values()),pairs=pairs)
