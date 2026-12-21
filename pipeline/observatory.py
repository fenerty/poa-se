"""Project the selected Medicare release into offline, row-traceable browser assets."""
import argparse
from decimal import Decimal
from hashlib import sha256

import duckdb

from pipeline import capture, medicare
from pipeline.ancillary import serialize
from pipeline.investigations import ROOT, digest, need

COLUMNS = {
    "row": "ccn name state start finish match early latest identity".split(),
    "filing": "report status receipt processed rpt_row benefits row5 wages row6 pension row4".split(),
    "identity": ("puf_status puf_row puf_benefits puf_wages enrollments npi_count shared_npis "
                 "state_status events_in_period events_to_snapshot state_copy sample_npi enrollment_row "
                 "multicampus shared_links").split()
}


def display(value):
    if isinstance(value, Decimal):
        return str(value)
    return value.isoformat() if hasattr(value, "isoformat") else value


def project(db):
    filings = {}
    for f in medicare.records(db, "SELECT * FROM wage_reports WHERE year=2023"):
        filings[f["edition"], f["report"]] = f
    evidence = {i["report"]: i for i in medicare.records(db, "SELECT * FROM identity_checks")}
    result = []
    linked = set()
    providers = {i["ccn"] for i in evidence.values()}

    def fields(item, kind):
        return [display(item[k]) for k in COLUMNS[kind]] if item else None

    for pair in medicare.records(db, "SELECT * FROM wage_comparisons ORDER BY "+medicare.ORDER["wage_comparisons"]):
        def take(side):
            if pair[side+"_report"] is None:
                return None
            item = filings.pop((pair[side+"_edition"], pair[side+"_report"]))
            need(all(item[k] == pair[k] for k in ("ccn", "first_day", "last_day")), "Provider-period drift")
            return item

        a, b = take("early"), take("latest")
        identity = evidence.pop(b["report"]) if b else None
        if identity and any(s["ccn"] in providers for s in identity["shared_links"] or []):
            linked.add(b["report"])
        label = b or a
        item = dict(ccn=pair["ccn"], name=label["name"], state=label["state"],
                    start=pair["first_day"], finish=pair["last_day"], match=pair["match"],
                    early=fields(a, "filing"), latest=fields(b, "filing"), identity=fields(identity, "identity"))
        result.append(fields(item, "row"))
    need(not filings and not evidence, "Unaccounted filing or provider record")
    need(len(linked) == 16, "Review shared enrollment identifiers within the report population")
    return result, len(linked)


def join_test(db):
    """Intentionally repeat each filing once per distinct linked NPI, keeping unmatched reports."""
    result, = medicare.records(db, """SELECT count(*) AS reports,
        sum(greatest(npi_count,1)) AS rows, sum(benefits) AS correct,
        sum(benefits*greatest(npi_count,1)) AS repeated, countif(npi_count>1) AS multi,
        countif(npi_count>1 AND benefits IS NOT NULL) AS with_amount
        FROM wage_reports JOIN identity_checks USING(edition,report,ccn,first_day,last_day)""")
    need(result == dict(reports=6109, rows=8554, correct=113427666637, repeated=244883392361,
                        multi=875, with_amount=582), "Review the provider join simulation")
    return result


def assets():
    with duckdb.connect() as db:
        key, manifest = medicare.attach(db, medicare.selected_id())
        rows, linked = project(db)
        simulation = join_test(db)
    sources = [dict(m, modified=m["modified"][:10]) for m in manifest["sources"] if m["year"] == 2023]
    need([s["vintage"] for s in sources] == ["early", "current"], "Check comparison order")
    summary = dict(manifest["identity"], shared_in_archive=linked)
    data = dict(warehouse=key, counts=manifest["counts"], sources=sources, identity=summary,
                columns=COLUMNS, records=rows, join_test=simulation, files={f: digest(f) for f in
                    ["pipeline/observatory.py", "site/observatory-rows.js"]})
    data["id"] = sha256(serialize(data)).hexdigest()[:16]
    return {
        "medicare-release.js": b"window.POA_MEDICARE = "+serialize(dict(id=key, manifest=manifest))+b";\n",
        "observatory-data.js": b"window.POA_OBSERVATORY = "+serialize(data)+b";\n",
    }


def run(build):
    for name, blob in assets().items():
        dest = ROOT/"site"/name
        if build and (not dest.exists() or dest.read_bytes() != blob):
            capture.save(dest, blob, replace=True)
        need(dest.read_bytes() == blob, "Changed "+name)
        print(name, len(blob), sha256(blob).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--verify", action="store_true")
    run(cli.parse_args().build)
