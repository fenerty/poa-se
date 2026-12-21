"""Select or verify a reproducible FY2027 wage reconciliation under the provider release."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from pipeline import capture, medicare, provider_wage, relationships, uw_wage, wage_bridge, wage_cells, wage_related, wage_transition
from pipeline.ancillary import serialize
from pipeline.investigations import ROOT, checked, digest, need

HOME = ROOT/"data/reconciliation"
FILES = {"pipeline/reconciliation.py", "pipeline/wage_transition.py", "pipeline/wage_bridge.py", "pipeline/relationships.py",
         "pipeline/ancillary.py", *wage_cells.FILES, *uw_wage.FILES, *wage_related.FILES,
         "config/connecticut.lock.json", "config/dsh-years.lock.json"}
ORDER = {"wage_line15": "ccn,edition", "wage_cells": "edition,nmrc", "wage_bridges": "ccn", "wage_changes": "ccn,line",
         "wage_stage_rows": "ccn,sequence"}
# Reviewed cases, largest absolute Part III.6 gap first. Corrected wage file minus selected filing.
REVIEW = {"500008": 34505484, "050308": -26404759, "500064": 20840428, "250040": 11843191,
          "220036": 6393483, "340171": 3975119, "500088": -3459623, "190317": -2980357,
          "230089": -2696465, "340085": 2540261, "520087": -2227147, "340183": 1914240,
          "100259": 1530737, "050778": -1512113, "310084": 1167531}


def sources():
    descriptions = {"form": "PDF pp. 10–11 · S-3 Parts II and III",
                    "rule": "PDF p. 166 · A-8-1 related organizations",
                    "dshPools27": "91 FR 49795–97 · FY2027 transition for line 15 and wage calculation"}
    ids = {"ctearly", "hcris-2023", *descriptions, *(s for s, _, _ in provider_wage.STAGES)}
    items = [s for s in provider_wage.sources() if s["id"] in ids]
    need({s["id"] for s in items} == ids, "Missing wage sources")
    for s in items:
        if s["id"] in descriptions:
            s["locator"] = descriptions[s["id"]]
    return items + uw_wage.extra_sources()


def check_scope(data):
    rows, c = data["rows"], data["counts"]
    need({r["ccn"]: r["gap"] for r in rows if r["large"]} == {k: v*100 for k,v in REVIEW.items()}
         and all(r["note"] for r in rows if r["large"]), "Revisit large wage differences")
    need(c == dict(total=119, large=15, earlier_match=51, large_earlier_match=9, unchanged=49,
                   large_unchanged=9, legacy_only=26, legacy_cents=6336325200, legacy_hours=36421948,
                   same_receipt=26, same_status=19, retained_benefits=5), "Changed comparison population")
    need([(s["reports"], s["legacy"], s["matched"], s["agreement"]) for s in data["stages"]] ==
         [(3072,237,116,50),(3006,61,119,108),(3006,61,119,108),(3013,54,119,115),
          (3006,54,119,119),(3007,54,119,119)], "Wage file population drift")
    need([sum(r["large"] and r["kind"] == k for r in rows) for k in ("archive","wage","both")] ==
         [9,3,3], "Review changes in both archives")
    need([r["ccn"] for r in rows if not r["latest"]] == ["390081"], "Unexpected vintage fallback")
    for r in rows:
        need(r["totals"]["residual"] == 0, "Unexplained wage difference")
        if r["legacy_only"]:
            need(all((s["legacy"], s["legacy_hours"]) == (r["gap"], r["components"][0]["early_hours"])
                     for s in r["history"] if s), "Legacy amounts changed across stages")
    need(all(
        r["early"]["processed"] <= "2024-12-20" < r["latest"]["processed"]
        for r in rows if r["legacy_only"]), "Processing dates around reporting change")
    ochsner, = [r for r in rows if r["ccn"] == "190317"]
    need([(c["line"], c["latest"], c["latest_hours"], c["corrected"]) for c in ochsner["components"]] ==
         [("15",None,None,0),("15.01",298035700,2100600,0),("15.02",298035700,2100600,298035700)],
         "Recheck St Mary split lines")
    for item in data["followup"].values():
        row, = [r for r in rows if r["ccn"] == item["ccn"]]
        for filing in (row["early"], row["latest"]):
            need(filing["physician_benefits"] == {"500008": 811422600, "500064": 470993700}[row["ccn"]],
                 "Recheck physician wage-related costs")
        need(row["legacy_only"] and (row["adjusted"]["wages"], row["adjusted"]["hours"]) ==
             (item["replay_cents"], item["adjusted_hours"]*100), "Mismatch between Seattle controls")


def _store(db, table, columns, rows):
    db.execute(f"CREATE TABLE {table} AS SELECT unnest(?::STRUCT({columns})[], recursive:=true)", [rows])


def project(db, data):
    bridges, stages, changes = [], [], []
    for r in data["rows"]:
        ccn = r["ccn"]
        bridges.append(dict(ccn=ccn, first_day=r["start"], last_day=r["finish"],
            early_report=r["early"]["report"], latest_report=r["latest"] and r["latest"]["report"],
            puf_row=r["history"][-1]["row"], wage_gap_cents=r["gap"], benefit_gap_cents=r["benefit_gap"],
            early_gap_cents=r["totals"]["early_gap"], archive_delta_cents=r["totals"]["archive_delta"],
            residual_cents=r["totals"]["residual"], kind=r["kind"], large=r["large"],
            legacy_only=r["legacy_only"], unchanged=r["unchanged"], note=r["note"]))
        for i, (s, h) in enumerate(zip(data["stages"], r["history"], strict=True), 1):
            stages.append(dict(ccn=ccn, sequence=i, stage=s["stage"], source=s["source"],
                **{k: h[k] if h else None for k in ("row","created","wages","hours","benefits",
                                                    "legacy","legacy_hours","employee","contract")}))
        changes.extend(dict(ccn=ccn, **c) for c in r["components"])
    _store(db, "wage_bridges", """
        ccn VARCHAR, first_day DATE, last_day DATE, early_report VARCHAR, latest_report VARCHAR,
        puf_row INT, wage_gap_cents BIGINT, benefit_gap_cents BIGINT, early_gap_cents BIGINT,
        archive_delta_cents BIGINT, residual_cents BIGINT, kind VARCHAR, large BOOLEAN,
        legacy_only BOOLEAN, unchanged BOOLEAN, note VARCHAR""", bridges)
    _store(db, "wage_stage_rows", """
        ccn VARCHAR, sequence INT, stage VARCHAR, source VARCHAR, "row" INT, created DATE,
        wages BIGINT, hours BIGINT, benefits BIGINT, legacy BIGINT, legacy_hours BIGINT,
        employee BIGINT, contract BIGINT""", stages)
    _store(db, "wage_changes", """
        ccn VARCHAR, line VARCHAR, label VARCHAR, sign INT, corrected BIGINT, corrected_hours BIGINT,
        early BIGINT, early_row INT, early_hours BIGINT, early_hours_row INT, latest BIGINT,
        latest_row INT, latest_hours BIGINT, latest_hours_row INT, effect BIGINT""", changes)
    for table, key in ORDER.items():
        relationships.unique(db, table, key)
    before = db.execute("""SELECT count(*),sum(wages_cents),sum(benefits_cents),sum(wage_delta_cents)
        FROM wage_lineage WHERE wage_delta_cents<>0 OR benefit_delta_cents<>0""").fetchone()
    after = db.execute("""WITH detail AS (SELECT ccn,sum(effect) gap FROM wage_changes GROUP BY ccn)
        SELECT count(*),sum(wages),sum(benefits),sum(gap) FROM wage_bridges b
        JOIN wage_lineage l USING(ccn,puf_row,first_day,last_day)
        JOIN wage_stage_rows s USING(ccn) JOIN detail d USING(ccn)
        WHERE s.sequence=6 AND s."row"=b.puf_row AND d.gap=l.wage_delta_cents
        AND d.gap=b.wage_gap_cents AND b.benefit_gap_cents=l.benefit_delta_cents""").fetchone()
    need(before == after and before[0] == len(bridges), "Reconciliation join changed totals")


def build(db):
    db.execute("SET threads=1")
    parent, rel = relationships.attach(db)
    inputs = sources()
    paths = {s["id"]: checked(s) for s in inputs}
    controls = wage_transition.population(paths["w27"])
    extract = wage_cells.extract(db, controls)
    data = wage_bridge.reconcile(db, paths)
    data.update(parent=parent, sources=inputs, followup=uw_wage.build(db, paths),
                transitions=wage_transition.compare(db, controls, data["rows"]),
                related=wage_related.build(db, paths))
    check_scope(data)
    need(not medicare.scalar(db, """SELECT count(*) FROM wage_cells c JOIN wage_reports USING(edition,report)
        WHERE c.edition='hcris-2023' AND c.part=2 AND c.line BETWEEN 1500 AND 1502
        AND ccn IN (SELECT unnest(?))""", [[r["ccn"] for r in data["rows"] if r["legacy_only"]]]),
        "Unexpected replacement line in another column")
    project(db, data)
    info = dict(parent=parent, warehouse=rel["warehouse"], schema=1, engine=duckdb.__version__,
                sources=inputs, extract=extract, counts=data["counts"], stages=data["stages"],
                files={p: digest(p) for p in sorted(FILES)}, evidence=medicare.fingerprint(data))
    return info, data


def validate(folder, key):
    info = json.loads((folder/"manifest.json").read_bytes())
    need(medicare.fingerprint(info) == key and set(info["tables"]) == set(ORDER), "Reconciliation manifest")
    for name, table in info["tables"].items():
        f = folder/(name+".parquet")
        need(f.stat().st_size == table["bytes"] and digest(f) == table["sha256"], "Changed table "+name)
    return info


def attach(db, key=None):
    """Open the selected release or replay an older one with its own parents."""
    if key is None:
        key = json.loads((HOME/"selected.json").read_bytes())["id"]
    need(len(key)==16 and all(c in "0123456789abcdef" for c in key), "Invalid reconciliation release")
    info = validate(HOME/key, key)
    _, parent = relationships.attach(db, info["parent"])
    need(info["warehouse"] == parent["warehouse"], "Mismatched parent warehouse")
    for name in ORDER:
        db.read_parquet(str(HOME/key/(name+".parquet"))).create_view(name)
    return key, info


def run(select):
    HOME.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=HOME, prefix=".stage-") as stage:
        folder = Path(stage)/"candidate"
        folder.mkdir()
        with duckdb.connect() as db:
            info, data = build(db)
            info["tables"] = {t: medicare.export(db, folder, t, k) for t,k in ORDER.items()}
        key = medicare.fingerprint(info)
        capture.save(folder/"manifest.json", medicare.packed(info))
        validate(folder, key)
        need(info["parent"] == json.loads((relationships.HOME/"selected.json").read_bytes())["id"] and
             info["warehouse"] == medicare.selected_id(), "Parent selection changed")
        dest = HOME/key
        if select and not dest.exists():
            folder.rename(dest)
        need(validate(dest, key) == info, "Different reconciliation manifest")
        files = {ROOT/"site/reconciliation-data.js": b"window.POA_RECONCILIATION = "+
                 serialize(dict(id=key, **data))+b";\n",
                 ROOT/"site/reconciliation-release.js": b"window.POA_RECONCILIATION_RELEASE = "+
                 serialize(dict(id=key, manifest=info))+b";\n",
                 HOME/"selected.json": medicare.packed(dict(id=key))}
        for path, payload in files.items():
            if select and (not path.exists() or path.read_bytes() != payload):
                capture.save(path, payload, replace=True)
            need(path.read_bytes() == payload, "Changed "+path.name)
        print(key, info["counts"])
        print({k: v["rows"] for k,v in info["tables"].items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--verify", action="store_true")
    run(parser.parse_args().build)
