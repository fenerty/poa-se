"""Replay the profit column of Health Affairs Exhibit 3 across four FY2013 archives.

The caller supplies financial_statements and financial_cells on one candidate
DuckDB connection. This module never changes their rows or selects a release.
The historical projection is intentionally limited to the paper's ten rows.
"""
from datetime import datetime
from decimal import Decimal
from email.utils import parsedate_to_datetime
from pathlib import Path
import re
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline import investigations as inv
from pipeline.research_trace import need


ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "warehouse/financial_research.sql"
ORDER = {
    "financial_exhibit": "exhibit_row",
    "financial_research_editions": "edition_order",
    "financial_research_reports": "edition, report",
    "financial_history": "edition, report, worksheet, line, col",
    "financial_replication": "edition_order, exhibit_row",
}


def _fy2013(lock):
    record, = [r for r in inv.load(lock)["editions"] if r["year"] == 2013]
    return record


def sources():
    """Only supplemental inputs. The parent already inventories the CMS ZIP."""
    rows = inv.load(inv.LOCK)["editions"]
    by_id = {r["id"]: r for r in rows}
    need(len(by_id) == len(rows), "Duplicate publication source")
    mirror = _fy2013("config/revisions.lock.json")
    # Match the existing investigations alias while retaining the lock's ID.
    return [by_id["study"], by_id["nber-2015-7"], by_id["nber-2015-11"],
            dict(mirror, id="nber-2013", source_id=mirror["id"],
                 title="FY2013 mirror", modified=mirror["last_modified"])]


def _exhibit(text, mapping):
    """Confirm each ordered PDF row against the manually reviewed CCN mapping.

    The PDF has hospital descriptions but no CCNs. Verify state, number of
    beds, published amount and name tokens on the SAME row, in printed order.
    Do not use profit to select financial statements.
    """
    pattern = re.compile(
        r"^(\d+) (.+?), ([A-Z]{2}) (?:Nonprofit|For profit) ([\d,]+) "
        r"\$[\d,]+ \$([\d.]+)m$", re.M)
    rows = pattern.findall(text)
    need("Exhibit 3" in text and len(rows) == len(mapping) == 10
         and len({r[0] for r in mapping}) == 10, "Invalid Exhibit 3 crosswalk")
    result = []
    for n, (row, reference) in enumerate(zip(rows, mapping, strict=True), 1):
        rank, label, state, beds, millions = row
        ccn, name, expected_state, expected_beds, amount = reference
        need(re.fullmatch(r"\d{6}", ccn) and int(rank) == n and state == expected_state
             and int(beds.replace(",", "")) == expected_beds
             and millions == f"{amount:.1f}"
             and all(token in label.casefold() for token in re.findall(r"\w+", name.casefold())),
             f"Exhibit 3 identity or amount changed at rank {n}")
        result.append((n, ccn, name, state, expected_beds, int(Decimal(millions) * 1_000_000),
                       "study", 5, "10.1377/hlthaff.2015.1193"))
    return result


def _tables(db):
    db.execute("""
        CREATE TABLE financial_exhibit (
            exhibit_row INTEGER PRIMARY KEY, ccn VARCHAR UNIQUE NOT NULL,
            name VARCHAR, state VARCHAR, beds INTEGER, published_dollars BIGINT,
            source_id VARCHAR, pdf_page INTEGER, doi VARCHAR);
        CREATE TABLE financial_research_editions (
            edition VARCHAR PRIMARY KEY, edition_order INTEGER UNIQUE,
            source_id VARCHAR, archive_reports INTEGER, rpt_member VARCHAR, nmrc_member VARCHAR,
            modified TIMESTAMPTZ, captured_at TIMESTAMPTZ, url VARCHAR, sha256 VARCHAR);
        CREATE TABLE financial_research_reports (
            edition VARCHAR, report VARCHAR, ccn VARCHAR, period_start DATE, period_end DATE,
            rpt_row INTEGER, status VARCHAR, processed DATE, beds INTEGER, beds_row INTEGER,
            PRIMARY KEY (edition, report), UNIQUE (edition, ccn));
        CREATE TABLE financial_history (
            edition VARCHAR, report VARCHAR, worksheet VARCHAR, line VARCHAR, col VARCHAR,
            amount BIGINT, text_value VARCHAR, member VARCHAR, source_row INTEGER,
            PRIMARY KEY (edition, report, worksheet, line, col));
    """)


def _day(value):
    return datetime.strptime(value, "%m/%d/%Y").date()


def _archive(db, item, order, targets):
    """Use the existing streaming parser even for the current edition.

    Its current rows are independent checks on the shared projection and
    never written to the historical cell table. Retain the RPT and S-3 bed
    locators as well as the G-3 cells needed for the replication.
    """
    edition = item["id"]
    path = inv.checked(item)
    snapshot = inv.historical(path, targets)
    with ZipFile(path) as archive:
        rpt, = [m for m in archive.namelist() if m.upper().endswith("_RPT.CSV")]
    need(snapshot["reports"] == (6164, 6185, 6248, 6248)[order-1], "FY2013 RPT count")
    db.execute("INSERT INTO financial_research_editions VALUES (?,?,?,?,?,?,?,?,?,?)",
               [edition, order, item.get("source_id", edition), snapshot["reports"], rpt,
                snapshot["member"], parsedate_to_datetime(item.get("modified") or item["last_modified"]),
                datetime.fromisoformat(item["captured_at"]), item["url"], item["sha256"]])
    rows, cells, profits = [], [], {}
    for ccn, r in snapshot["records"].items():
        values = r["cells"]
        profits[ccn] = inv.profit(values)
        rows.append((edition, r["report"], ccn, _day(r["begin"]), _day(r["end"]), r["rpt"],
                     r["status"], _day(r["processed"]), *values["beds"]))
        for line, (amount, locator) in values.items():
            if line != "beds":
                cells.append((edition, r["report"], "G3", f"{int(line):03d}00", "001",
                              amount, None, snapshot["member"], locator))
    db.executemany("INSERT INTO financial_research_reports VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    if edition != "cms-2013":
        db.executemany("INSERT INTO financial_history VALUES (?,?,?,?,?,?,?,?,?)", cells)
    else:
        projected = db.execute("""
            SELECT edition, report, worksheet, line, col, amount, text_value, member, source_row
            FROM financial_cells JOIN financial_research_reports USING (edition, report)
            WHERE edition='cms-2013' AND worksheet='G3' AND col='001'
              AND line IN ('00100','00200','00300','00400','00500','02300')
        """).fetchall()
        # Preserve duplicate records in the comparison. Changed locators matter
        # even if an incorrect value still rounds to the published amount.
        need(sorted(projected, key=repr) == sorted(cells, key=repr), "FY2013 shared cell drift")
    return profits


def _check_periods(db):
    """Fail on ties or period drift. Do not silently discard a hospital."""
    current = db.execute("""
        SELECT s.ccn, s.state, s.beds, s."begin", s."end", s.report,
               s.rpt_row, s.status, s.processed
        FROM financial_statements s JOIN financial_exhibit x USING (ccn)
        WHERE s.edition='cms-2013' AND s.year=2013 ORDER BY s.ccn
    """).fetchall()
    raw = db.execute("""
        SELECT r.ccn, x.state, x.beds, r.period_start, r.period_end, r.report,
               r.rpt_row, r.status, r.processed
        FROM financial_research_reports r JOIN financial_exhibit x USING (ccn)
        WHERE r.edition='cms-2013' ORDER BY r.ccn
    """).fetchall()
    need(current == raw and len(raw) == 10, "FY2013 statement identity drift")
    valid, = db.execute("""
        SELECT count(*) FROM financial_research_reports r
        JOIN financial_research_reports current_r USING (ccn, period_start, period_end)
        JOIN financial_exhibit x ON x.ccn=r.ccn AND x.beds=r.beds
        WHERE current_r.edition='cms-2013' AND r.period_start >= DATE '2012-10-01'
          AND r.period_start < DATE '2013-10-01' AND r.period_end >= r.period_start
    """).fetchone()
    need(valid == 40, "Historical period or bed count drift")


def build(db):
    """Create five warehouse tables and return JSON-compatible release checks."""
    paper, *history = sources()
    pdf = PdfReader(inv.checked(paper))
    inv.expect(pdf.pages[1].extract_text(), "2,993", "government appropriations")
    exhibit = _exhibit(pdf.pages[paper["page"]-1].extract_text(), inv.load(inv.LOCK)["exhibit"])
    _tables(db)
    db.executemany("INSERT INTO financial_exhibit VALUES (?,?,?,?,?,?,?,?,?)", exhibit)
    targets = {r[1] for r in exhibit}
    editions = [*history, _fy2013("config/worksheet.lock.json")]
    expected = {}
    for order, item in enumerate(editions, 1):
        profits = _archive(db, item, order, targets)
        expected.update({(item["id"], ccn): v for ccn, v in profits.items()})
    _check_periods(db)
    db.execute(SQL.read_text("utf-8"))
    result = db.execute("""
        SELECT edition, ccn, profit FROM financial_replication
        WHERE gross-deductions=net AND net-expenses=service
    """).fetchall()
    need(len(result) == 40 and {(e, c): p for e, c, p in result} == expected,
         "Incomplete or inconsistent Exhibit 3 profits")
    counts = db.execute("""
        SELECT count_if(matches), sum(profit) FROM financial_replication
        GROUP BY edition_order ORDER BY edition_order
    """).fetchall()
    matches = [n for n, total in counts]
    need(matches == [10, 9, 7, 7], "Recheck Exhibit 3 editions")
    return dict(matches=matches, editions=len(editions), reports=len(expected), rows=len(result),
                history_cells=db.execute("SELECT count(*) FROM financial_history").fetchone()[0],
                profit_totals=[total for n, total in counts])
