"""Project complete S-3 Parts II–IV for the wage discrepancies and exact earlier filings."""
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime
from io import TextIOWrapper
import re
from zipfile import ZipFile

from pipeline.investigations import checked, load, need
from pipeline.medicare import records
from pipeline.statements import matches


LOCKS = {"ctearly": "config/connecticut.lock.json", "hcris-2023": "config/worksheet.lock.json"}
FILES = ["pipeline/wage_cells.py", "pipeline/statements.py", "pipeline/medicare.py",
         "pipeline/investigations.py", *LOCKS.values()]
PARTS = re.compile(rb",S30000[234],[^\r\n]*")
NUMBER = re.compile(r"-?[0-9]{1,18}(?:\.[0-9]{1,2})?")


def _scan(stream, reports, block=4194304):
    """One-based NMRC lines. Keep sublines as hundredths and columns as integers."""
    seen = set()
    for n, fields in matches(stream, PARTS, block=block):
        if fields[0] not in reports:
            continue
        need(len(fields) == 5, f"Malformed S-3 record at NMRC {n}")
        report, sheet, line, col, value = fields
        need(re.fullmatch("[0-9]{5}", line) and re.fullmatch("00[1-6]00", col),
             f"Unexpected S-3 coordinate at NMRC {n}")
        need(NUMBER.fullmatch(value), f"Invalid amount or precision at NMRC {n}")
        key = (report, int(sheet[-1]), int(line), int(col[2]))
        need(key not in seen, f"Duplicate S-3 coordinate at NMRC {n}")
        seen.add(key)
        # A missing source cell produces no row. A printed zero remains a numeric value.
        yield dict(report=report, part=key[1], line=key[2], col=key[3], amount=value, nmrc=n)


def _reports(db):
    """Accept an earlier counterpart only for one exact CCN and both fiscal dates."""
    targets = {edition: {} for edition in LOCKS}
    rows = db.execute("""
        SELECT d.edition,d.report,d.ccn,d.first_day,d.last_day,d.rpt_row,
               d.filed_benefits_cents,d.filed_wages_cents,r.edition,r.report,r.rpt_row,
               r.benefits,r.wages
        FROM wage_lineage d LEFT JOIN wage_reports r
          ON d.ccn=r.ccn AND d.first_day=r.first_day AND d.last_day=r.last_day
          AND (r.edition=d.edition OR r.edition='ctearly')
        WHERE d.benefit_delta_cents<>0 OR d.wage_delta_cents<>0
        ORDER BY d.puf_row,r.edition""").fetchall()
    principal, periods = set(), set()
    for source, rid, ccn, first, last, rpt, b, w, edition, report, row, benefits, wages in rows:
        period = ccn, first, last
        need(source in LOCKS and edition in LOCKS and report and row and report not in targets[edition]
             and (edition, period) not in periods, "Missing or ambiguous wage report")
        periods.add((edition, period))
        targets[edition][report] = (ccn, first, last, row)
        if source == edition:
            need((rid, rpt) == (report, row) and benefits is not None and wages is not None
                 and (b, w) == (benefits*100, wages*100), "Changed wage lineage")
            principal.add((source, rid))
    expected = db.execute("""SELECT count(*) FROM wage_lineage
        WHERE benefit_delta_cents<>0 OR wage_delta_cents<>0""").fetchone()[0]
    need(len(principal) == expected > 0, "Unlinked wage discrepancy")
    return targets


def _read(item):
    edition, reports = item["edition"], item["targets"]
    source, = [e for e in load(LOCKS[edition])["editions"] if e["id"] == edition]
    need(all(source[k] == item[k] for k in ("sha256", "bytes", "path")), "Mixed HCRIS editions")
    with ZipFile(checked(source)) as z:
        rpt, = [s for s in z.namelist() if s.lower().endswith("_rpt.csv")]
        member, = [s for s in z.namelist() if s.lower().endswith("_nmrc.csv")]
        need((rpt, member) == (item["rpt"], item["member"]), "Changed HCRIS members")
        # Verify the raw report key and period before using it to subset the numeric file.
        found = set()
        with z.open(rpt) as stream:
            reader = csv.reader(TextIOWrapper(stream, encoding="ascii", newline=""), strict=True)
            for n, r in enumerate(reader, 1):
                if r[0] in reports:
                    start, end = (datetime.strptime(s, "%m/%d/%Y").date() for s in r[5:7])
                    need(r[0] not in found and reports[r[0]] == (r[2], start, end, n),
                         f"Conflicting filing at {edition} RPT {n}")
                    found.add(r[0])
        need(found == reports.keys(), f"Missing filing in {edition}")
        with z.open(member) as stream:
            cells = list(_scan(stream, reports))
    need({c["report"] for c in cells} == found, f"Missing S-3 evidence in {edition}")
    return cells


def _reconcile(db):
    # Both directions detect added, missing, relocated, or changed cells. Preserve nulls.
    changed = db.execute("""
        WITH scope AS (SELECT DISTINCT edition,report FROM wage_cells),
        prior AS (SELECT edition,report,part,line,col,amount,nmrc FROM worksheet_cells
                  JOIN scope USING (edition,report) WHERE part IN (2,3,4)),
        raw AS (SELECT edition,report,part,line,col,value,nmrc FROM wage_cells
                WHERE (part=2 AND line BETWEEN 1700 AND 2599 AND col=4)
                   OR (part=3 AND line IN (500,600) AND col=4)
                   OR (part=4 AND col=1))
        SELECT count(*) FROM ((FROM prior EXCEPT ALL FROM raw) UNION ALL
                              (FROM raw EXCEPT ALL FROM prior))""").fetchone()[0]
    need(not changed, "S-3 values or row locators disagree with the Medicare warehouse")
    rows, unique_rows, linked = db.execute("""SELECT count(*), count(DISTINCT (edition,nmrc)), count(r.report)
        FROM wage_cells LEFT JOIN wage_reports r USING (edition,report)""").fetchone()
    need(rows == linked == unique_rows, "Wage report join dropped or multiplied source rows")


def extract(db, controls=()):
    """Read the locked archives after relationships.attach(db). Return source receipts."""
    targets = _reports(db)
    # Keep the unaffected providers in the line 15 control group without duplicating the overlap.
    if controls:
        matches = db.execute("""SELECT r.edition,r.report,r.ccn,r.first_day,r.last_day,r.rpt_row
            FROM wage_lineage l JOIN wage_reports r USING(ccn,first_day,last_day)
            WHERE r.edition IN ('ctearly','hcris-2023') AND r.ccn IN (SELECT unnest(?))""",
            [list(controls)]).fetchall()
        need(len(matches) == 2*len(controls) == len({(r[0], r[2]) for r in matches}),
             "Missing or repeated control period")
        for edition, report, *meta in matches:
            need(targets[edition].setdefault(report,tuple(meta)) == tuple(meta), "Different control period")
    items = records(db, """SELECT edition,sha256,bytes,path,rpt,member FROM editions
        WHERE year=2023 AND edition IN ('ctearly','hcris-2023') ORDER BY edition""")
    need(len(items) == 2 and {e["edition"] for e in items} == LOCKS.keys(), "HCRIS archive coverage")
    for item in items:
        item["targets"] = targets[item["edition"]]
    with ThreadPoolExecutor(max_workers=2) as pool:
        batches = list(pool.map(_read, items))
    db.execute("""CREATE TABLE wage_cells(
        edition VARCHAR NOT NULL, report VARCHAR NOT NULL, part INT NOT NULL, line INT NOT NULL,
        col INT NOT NULL, value DECIMAL(20,2) NOT NULL, nmrc INT NOT NULL)""")
    receipts = []
    for item, batch in zip(items, batches):
        db.execute("""INSERT INTO wage_cells
            SELECT ? AS edition, unnest(?::STRUCT(report VARCHAR, part INT, line INT, col INT,
                amount DECIMAL(20,2), nmrc INT)[], recursive:=true)""", [item["edition"], batch])
        reports, cells, zeroes = db.execute("""SELECT count(DISTINCT report), count(*), countif(value=0)
            FROM wage_cells WHERE edition=?""", [item["edition"]]).fetchone()
        need((reports, cells) == (len(item["targets"]), len(batch)), "S-3 coverage drift")
        receipts.append(dict(id=item["edition"], member=item["member"], rpt=item["rpt"],
                             sha256=item["sha256"], reports=reports, cells=cells, zeroes=zeroes))
    _reconcile(db)
    return dict(editions=receipts, reports=sum(r["reports"] for r in receipts),
                cells=sum(r["cells"] for r in receipts))
