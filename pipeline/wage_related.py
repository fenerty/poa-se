"""Compare two hospitals' S-3 wage entries with A-8-1 related organization costs."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import re
from zipfile import ZipFile

from pipeline.investigations import checked, load, need
from pipeline.statements import matches
from pipeline.wage_cells import LOCKS


FILES = ["pipeline/wage_related.py", "pipeline/wage_cells.py", "pipeline/statements.py",
         "pipeline/investigations.py", *LOCKS.values()]
CCNS = ("500008", "500064")
LABEL = "SCHOOL OF MEDICINE ADMIN"
PATTERN = re.compile(rb",A810000,[^\r\n]+")


def _cents(value):
    cents = Decimal(value)*100
    need(cents.is_finite() and cents == int(cents), "Inexact A-8-1 amount")
    return int(cents)


def _read(path, ids):
    """Keep source coordinates separate from cell content when comparing versions."""
    fields = {report: {} for report in ids}
    members = {}
    with ZipFile(path) as archive:
        for kind in ("alpha", "nmrc"):
            member, = [n for n in archive.namelist() if n.lower().endswith("_"+kind+".csv")]
            members[kind] = member
            with archive.open(member) as data:
                for n, (report, _, line, col, raw) in matches(data, PATTERN):
                    if report not in fields:
                        continue
                    key = kind, int(line), int(col)
                    need(key not in fields[report], "Duplicate A-8-1 cell")
                    value = Decimal(raw) if kind == "nmrc" else raw
                    fields[report][key] = value, n
    return members, fields


def _detail(cells, members, edition, report, wage):
    label, alpha = cells["alpha", 300, 300]
    need(label == LABEL, "Unrecognized A-8-1 expense category")
    amounts, rows = zip(*(cells["nmrc", 300, i] for i in (400, 500, 600)))
    need(amounts[0]-amounts[1] == amounts[2], "A-8-1 line 3 arithmetic")
    for column in (400, 500, 600):
        total = sum(v for (kind, line, col), (v, _) in cells.items()
                    if kind == "nmrc" and line < 500 and col == column)
        need(total == cells["nmrc", 500, column][0], "A-8-1 Part A subtotal")
    return dict(edition=edition, report=report, label=label, alpha=alpha,
                nmrc=list(rows), cents=[_cents(v) for v in amounts],
                s3_cents=_cents(wage[0]) if wage else None, s3_row=wage[1] if wage else None,
                alpha_member=members["alpha"], member=members["nmrc"])


def _compare(ccn, early, current, first, last):
    need(early["s3_cents"] is not None and current["s3_cents"] is None,
         "Review S-3 line 15 presence")
    unchanged = {k: v for k, (v, _) in first.items()} == {k: v for k, (v, _) in last.items()}
    need(unchanged, "Review changes to the related organization worksheet")
    # Search every individual expense and subline. Exclude the row 5 total and Part B.
    found = sorted(line for (kind, line, col), (amount, _) in first.items()
                   if kind == "nmrc" and line < 500 and col == 600
                   and _cents(amount) == early["s3_cents"])
    gap = early["cents"][2] - early["s3_cents"]
    expected = {"500008": ([], 779823900), "500064": ([300], 0)}
    need((found, gap) == expected[ccn], "Review the hospital-specific A-8-1 comparison")
    return dict(early=early, current=current, exact=gap == 0, gap_cents=gap,
                matches=found, unchanged=unchanged)


def build(db, paths):
    """Read both A-8-1 schedules, then compare the independently located S-3 cells."""
    reports = {}
    wages = {}
    for edition, report, ccn, value, nmrc in db.execute("""
        SELECT r.edition,r.report,r.ccn,c.value,c.nmrc
        FROM wage_reports r
        JOIN wage_cells t ON r.edition=t.edition AND r.report=t.report AND t.part=3
          AND t.line=600 AND t.col=4 AND t.nmrc=r.row6 AND t.value=r.wages
        LEFT JOIN wage_cells c
          ON r.edition=c.edition AND r.report=c.report AND c.part=2 AND c.line=1500 AND c.col=4
        WHERE r.edition IN ('ctearly','hcris-2023') AND r.ccn IN ('500008','500064')
          AND r.first_day=DATE '2023-07-01' AND r.last_day=DATE '2024-06-30'""").fetchall():
        key = edition, ccn
        need(key not in reports, "Ambiguous Seattle filing")
        reports[key] = report
        wages[key] = (value, nmrc) if nmrc is not None else None
    need(len(reports) == 4, "Missing Seattle filing")

    def read_edition(edition):
        item, = [r for r in load(LOCKS[edition])["editions"] if r["id"] == edition]
        need(paths[edition].resolve() == checked(item), "Unexpected Medicare cost report source")
        return _read(paths[edition], [reports[edition, ccn] for ccn in CCNS])

    with ThreadPoolExecutor(max_workers=2) as pool:
        data = dict(zip(LOCKS, pool.map(read_edition, LOCKS)))
    result = {}
    for ccn in CCNS:
        details, raw = [], []
        for edition in ("ctearly", "hcris-2023"):
            report = reports[edition, ccn]
            members, records = data[edition]
            raw.append(records[report])
            details.append(_detail(records[report], members, edition, report, wages[edition, ccn]))
        result[ccn] = _compare(ccn, *details, *raw)
    return result
