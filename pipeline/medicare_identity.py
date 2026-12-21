"""Cross-check each FY2023 provider-period without expanding its dollar amounts.

Wage data need both fiscal dates. Enrollment is a dated snapshot, never a
historical assignment of a campus, NPI or legal owner to a filing.
"""
import csv
from datetime import datetime
from io import BytesIO, StringIO
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline import npi, ownership, wage_floor
from pipeline.investigations import checked, expect, load, need


INPUTS = {"wage": ("w27",), "npi": ("enrollments", "additional"),
          "ownership": ("ownership",), "dempsey": ("mcr24",)}
FILES = ["pipeline/medicare_identity.py", "pipeline/wage_floor.py", "pipeline/npi.py",
         "pipeline/ownership.py", "pipeline/investigations.py",
         *(f"config/{key}.lock.json" for key in INPUTS)]


def sources():
    """Select only the five inputs used here, omitting unrelated registry files."""
    result = []
    for group, keys in INPUTS.items():
        items = load(f"config/{group}.lock.json")["editions"]
        for key in keys:
            record, = [item for item in items if item["id"] == key]
            result.append(record)
    return result


def _puf(path):
    providers, _, rows = wage_floor._puf(path, "CN")
    with ZipFile(path) as outer:
        notice, = [n for n in outer.namelist() if "Correction" in n]
        with ZipFile(BytesIO(outer.read(notice))) as inner:
            member, = [n for n in inner.namelist() if n.endswith("S-3 Data PUF.txt")]
            header = inner.open(member).readline().decode("cp1252").strip().split("\t")
    need(header[:4] == ["PROV", "NAME", "FYB", "FYE"] and header[9] == "Multicamp_IND"
         and header[141:143] == ["IIIWG5", "IIIWG6"], "Corrected S-3 schema")
    data = []
    for ccn, (line, fields) in rows.items():
        start, end = [datetime.strptime(d, "%Y%m%d").date() for d in fields[2:4]]
        need(start <= end and fields[9] in ("Y", "N"), "Corrected S-3 period or scope")
        # One IIIWG6 amount carries cents. Never round it to force a match.
        data.append(dict(ccn=ccn, first_day=start, last_day=end, puf_row=line,
                         puf_benefits=int(fields[141]), puf_wages=fields[142], multicampus=fields[9] == "Y"))
    return data, len(providers.keys() - rows.keys()), [notice, member]


def _pecos(paths):
    links = npi.pecos_links(paths["enrollments"].read_bytes(), paths["additional"].read_bytes())
    return [dict(ccn=r["CCN"], eid=r["ENROLLMENT ID"], location=r["STATE"], npi=number,
                 enrollment_row=i, additional_row=int(extra) if extra else None)
            for r, i, number, _, extra in links]


def _transactions(path):
    data, _ = ownership.normalize(path.read_bytes())
    # A CCN can appear on both sides of the same transaction.
    return [dict(ccn=ccn, event_row=int(r["source_record"]), effective=r["effective_date"])
            for r in csv.DictReader(StringIO(data.decode("utf8")))
            for ccn in sorted({r["buyer_ccn"], r["seller_ccn"]})]


def _state_copy(db, path):
    """Independent custody of one original filing. The PDF repeats the hospital's claims."""
    text = " ".join(PdfReader(path).pages[17].extract_text().split())
    expect(text, "Worksheet S-3 Part III", "JOHN DEMPSEY HOSPITAL",
           "From 07/01/2023 06/30/2024 Provider CCN:07-0036",
           "5.00 Subtotal wage-related costs (see inst.) 91,915,407 0 91,915,407",
           "6.00 Total (sum of lines 3 thru 5) 357,164,274 -1,019,166 356,145,108")
    matches = db.execute("""
        SELECT edition, report, benefits, wages FROM wage_reports
        WHERE edition IN ('ctearly','hcris-2023') AND ccn='070036'
        AND first_day=DATE '2023-07-01' AND last_day=DATE '2024-06-30'
        ORDER BY edition""").fetchall()
    need(len(matches) == 2 and matches[0][0] == "ctearly" and matches[1][0] == "hcris-2023"
         and matches[0][2:] == (91915407, 356145108), "Connecticut original and early Medicare amounts")
    return matches[1][1]


def _compare(db, puf, enrollments, events, state_report=None):
    """Keep one row per report. Resolve multiplicity on each dimension before joining."""
    need(len(puf) == len({w["puf_row"] for w in puf}), "Duplicate S-3 source row")
    need(db.execute("""SELECT count(*)=0 FROM wage_reports WHERE edition='hcris-2023'
        AND (typeof(ccn)<>'VARCHAR' OR ccn IS NULL OR NOT regexp_full_match(ccn,'[0-9A-Z]{6}'))""").fetchone()[0],
         "Provider number must be six characters of text")
    db.execute("""
        CREATE TABLE identity_checks AS
        WITH reports AS (
            SELECT *, count(*) OVER (PARTITION BY ccn,first_day,last_day) AS same_period
            FROM wage_reports WHERE edition='hcris-2023'
        ), wages_file AS (
            SELECT unnest(?::STRUCT(ccn VARCHAR, first_day DATE, last_day DATE,
                puf_row INT, puf_benefits BIGINT, puf_wages DECIMAL(20,2), multicampus BOOLEAN)[],
                recursive:=true)
        ), wage_ccns AS (
            SELECT ccn, list(puf_row ORDER BY puf_row) AS puf_candidate_rows
            FROM wages_file GROUP BY ccn
        ), periods AS (
            SELECT ccn, first_day, last_day, count(*) AS n, min(puf_row) AS candidate_row
            FROM wages_file GROUP BY ccn,first_day,last_day
        ), links AS (
            SELECT unnest(?::STRUCT(ccn VARCHAR, eid VARCHAR, location VARCHAR, npi VARCHAR,
                enrollment_row INT, additional_row INT)[], recursive:=true)
        ), counted AS (
            SELECT *, count(DISTINCT ccn) OVER (PARTITION BY npi) AS npi_ccns FROM links
        ), shared AS (
            SELECT a.ccn, list(struct_pack(npi:=b.npi, ccn:=b.ccn, enrollment_row:=b.enrollment_row,
                additional_row:=b.additional_row) ORDER BY b.npi,b.ccn,b.enrollment_row,b.additional_row)
                AS shared_links
            FROM (SELECT DISTINCT ccn,npi FROM counted WHERE npi_ccns>1) a
            JOIN links b ON a.npi=b.npi AND a.ccn<>b.ccn
            GROUP BY a.ccn
        ), grouped AS (
            SELECT ccn, count(DISTINCT eid) AS enrollments, count(DISTINCT npi) AS npi_count,
                count(DISTINCT npi) FILTER (npi_ccns > 1) AS shared_npis,
                list(DISTINCT enrollment_row ORDER BY enrollment_row) AS enrollment_rows,
                list(additional_row ORDER BY additional_row) FILTER (additional_row IS NOT NULL) AS additional_rows,
                CASE WHEN enrollments=1 THEN min(eid) END AS enrollment_id,
                CASE WHEN enrollments=1 THEN min(enrollment_row) END AS enrollment_row,
                CASE WHEN enrollments=1 THEN min(location) END AS enrollment_state,
                CASE WHEN enrollments=1 THEN min(npi) FILTER (additional_row IS NULL) END AS sample_npi
            FROM counted GROUP BY ccn
        ), transactions AS (
            SELECT unnest(?::STRUCT(ccn VARCHAR, event_row INT, effective DATE)[], recursive:=true)
        ), chronology AS (
            SELECT r.report, count(DISTINCT event_row) FILTER (effective<=last_day) AS events_in_period,
                count(DISTINCT event_row) FILTER (effective>last_day) AS events_to_snapshot,
                list(DISTINCT event_row ORDER BY event_row) AS event_rows
            FROM reports r JOIN transactions t ON r.ccn=t.ccn AND effective>=first_day
                AND (effective<=last_day OR effective<=?::DATE)
            GROUP BY r.report
        )
        SELECT r.edition,r.report,r.ccn,r.first_day,r.last_day,
            CASE WHEN wc.ccn IS NULL THEN 'absent'
                 WHEN p.n IS NULL THEN 'other_period'
                 WHEN p.n>1 OR r.same_period>1 THEN 'ambiguous'
                 WHEN r.benefits IS NULL OR r.wages IS NULL OR w.puf_benefits IS NULL
                      OR w.puf_wages IS NULL THEN 'incomplete'
                 WHEN r.benefits=w.puf_benefits AND r.wages=w.puf_wages THEN 'aligned'
                 ELSE 'different' END AS puf_status,
            w.puf_row, w.puf_benefits, w.puf_wages, w.multicampus, wc.puf_candidate_rows,
            coalesce(e.enrollments,0) AS enrollments, coalesce(e.npi_count,0) AS npi_count,
            coalesce(e.shared_npis,0) AS shared_npis, e.sample_npi, e.enrollment_row, e.enrollment_id,
            e.enrollment_state, e.enrollment_rows, e.additional_rows, s.shared_links,
            CASE WHEN e.enrollments>1 THEN 'ambiguous'
                 WHEN nullif(r.state,'') IS NULL OR nullif(e.enrollment_state,'') IS NULL THEN 'missing'
                 WHEN e.enrollment_state=r.state THEN 'aligned' ELSE 'different' END AS state_status,
            coalesce(c.events_in_period,0) AS events_in_period,
            coalesce(c.events_to_snapshot,0) AS events_to_snapshot, c.event_rows,
            coalesce(r.report=?,false) AS state_copy
        FROM reports r
        LEFT JOIN wage_ccns wc ON wc.ccn=r.ccn
        LEFT JOIN periods p ON p.ccn=r.ccn AND p.first_day=r.first_day AND p.last_day=r.last_day
        LEFT JOIN wages_file w ON p.n=1 AND r.same_period=1 AND p.candidate_row=w.puf_row
        LEFT JOIN grouped e ON e.ccn=r.ccn
        LEFT JOIN shared s ON s.ccn=r.ccn
        LEFT JOIN chronology c ON c.report=r.report
        ORDER BY r.report""", [puf, enrollments, events, npi.PECOS, state_report])
    totals = "count(*),count(DISTINCT r.report),sum(r.benefits),sum(r.wages)"
    original = db.execute(f"SELECT {totals} FROM wage_reports r WHERE edition='hcris-2023'").fetchone()
    joined = db.execute(f"""SELECT {totals} FROM wage_reports r JOIN identity_checks
        USING (edition, report, ccn, first_day, last_day)""").fetchone()
    count, rows, unique_rows = db.execute("""SELECT count(*),count(puf_row),
        count(DISTINCT puf_row) FROM identity_checks""").fetchone()
    need(original == joined and count == original[0] == original[1] and rows == unique_rows,
         "Identity check dropped or multiplied a report, wage row or dollar amount")


def build(db):
    """Build identity_checks from the locked source records and return scoped coverage."""
    records = sources()
    paths = {m["id"]: checked(m) for m in records}
    need(all(m["edition"] == npi.PECOS for m in records if m["id"] in INPUTS["npi"]),
         "PECOS snapshot date")
    puf, campuses, members = _puf(paths["w27"])
    original = _state_copy(db, paths["mcr24"])
    _compare(db, puf, _pecos(paths), _transactions(paths["ownership"]), original)
    result = db.execute("""SELECT count(*) AS reports, count(puf_row) AS puf_matched,
        countif(enrollments>0) AS enrolled, countif(shared_npis>0) AS shared,
        countif(events_in_period>0) AS events, countif(events_to_snapshot>0) AS events_to_snapshot,
        countif(state_copy) AS state_copies, countif(multicampus) AS multicampus FROM identity_checks""")
    summary = dict(zip([c[0] for c in result.description], result.fetchone()))
    for name, statuses in (("state", ["aligned", "different", "missing", "ambiguous"]),
                           ("puf", ["aligned", "different", "incomplete", "ambiguous", "other_period", "absent"])):
        counts = dict.fromkeys(statuses, 0)
        counts.update(db.execute(f"SELECT {name}_status,count(*) FROM identity_checks GROUP BY 1").fetchall())
        need(sum(counts.values()) == summary["reports"] and len(counts) == len(statuses), "Check categories")
        summary[name] = counts
    linked = {r[0] for r in db.execute("SELECT puf_row FROM identity_checks WHERE puf_row IS NOT NULL").fetchall()}
    unmatched = [dict(ccn=w["ccn"], row=w["puf_row"], first_day=w["first_day"].isoformat(),
                      last_day=w["last_day"].isoformat()) for w in puf if w["puf_row"] not in linked]
    need(summary["puf_matched"] + len(unmatched) == len(puf), "Lost corrected S-3 row")
    return dict(**summary, npi_snapshot=npi.PECOS, puf_rows=len(puf), campuses=campuses,
                sources=records, puf_members=members, puf_unmatched=unmatched)
