"""Project the two financial releases into typed DuckDB tables.

The caller pins and verifies the parent releases before calling build(db).
This module reads archive directories for exact member names, never extracts
files, and leaves export and release selection to its caller.
"""
from pathlib import Path
from zipfile import ZipFile

from pipeline.investigations import need
from pipeline.medicare import records, scalar

ROOT = Path(__file__).resolve().parents[1]
ORDER = {
    "financial_reports": "file_year, csv_record",
    "financial_statements": "edition, rpt_row",
    "financial_pairs": "file_year, csv_record NULLS LAST, rpt_row NULLS LAST",
    "financial_cells": "edition, member, source_row",
}


def _members(db):
    """Use actual ZIP names, retaining case. The Medicare manifest lacks ALPHA."""
    rows = []
    for edition, year, path, rpt, nmrc in db.execute("""
            SELECT edition, year, path, rpt, member FROM editions
            WHERE vintage='current' ORDER BY year""").fetchall():
        archive = ROOT / path
        need(archive.resolve() == archive and archive.is_relative_to(ROOT / "data/raw"),
             "Invalid financial archive path")
        with ZipFile(archive) as z:
            names = z.namelist()
        alpha = [name for name in names if name.lower().endswith("_alpha.csv")]
        need(len(alpha) == 1 and names.count(rpt) == names.count(nmrc) == 1
             and rpt.lower().endswith("_rpt.csv") and nmrc.lower().endswith("_nmrc.csv"),
             "Financial source member mismatch for " + edition)
        rows.append((edition, year, nmrc, alpha[0]))
    need(rows and len(rows) == len({r[1] for r in rows}), "Expected one current archive per year")
    return rows


def _keys(db):
    """Reject duplicate report identities and duplicate source locators independently."""
    for table, key in (
        ("financial_reports", "file_year, report_id"),
        ("financial_reports", "file_year, csv_record"),
        ("financial_statements", "edition, report"),
        ("financial_statements", "edition, rpt_row"),
        ("financial_cells", "edition, report, worksheet, line, col"),
        ("financial_cells", "edition, member, source_row"),
    ):
        need(scalar(db, f"SELECT count(*)=count(DISTINCT ({key})) FROM {table}"),
             f"Duplicate {table} key {key}")
    need(not scalar(db, """
        SELECT count(*) FROM financial_reports
        WHERE file_year IS NULL OR report_id IS NULL OR source_sha IS NULL OR csv_record IS NULL
           OR ccn IS NULL OR length(ccn)<>6 OR starts IS NULL OR ends IS NULL OR starts>ends
           OR disposition IS NULL"""), "Missing Atlas key or period")
    need(not scalar(db, """
        SELECT count(*) FROM (
            SELECT file_year FROM financial_reports GROUP BY file_year
            HAVING min(csv_record)<>1 OR max(csv_record)<>count(*) OR count(DISTINCT source_sha)<>1
        )"""), "Missing or mixed Atlas source rows")
    need(not scalar(db, """
        SELECT count(*) FROM financial_cells
        WHERE source_row IS NULL OR source_row<1 OR member IS NULL
           OR (col='000' AND (text_value IS NULL OR amount IS NOT NULL))
           OR (col<>'000' AND (amount IS NULL OR text_value IS NOT NULL))"""),
         "Invalid financial cell value or locator")


def _validate_statements(db):
    """Require complete coverage in both directions for the current archives."""
    need(scalar(db, "SELECT count(*) FROM statement_reports")
         == scalar(db, "SELECT count(*) FROM financial_statements")
         == scalar(db, "SELECT count(*) FROM filings WHERE vintage='current'"),
         "Statement filing identity or edition mismatch")
    need(not scalar(db, """
        SELECT count(*) FROM (
            SELECT e.edition FROM editions e LEFT JOIN financial_statements s USING(edition)
            WHERE e.vintage='current' GROUP BY e.edition, e.reports
            HAVING count(s.report)<>e.reports OR min(s.rpt_row)<>1 OR max(s.rpt_row)<>e.reports
        )"""), "Incomplete statement edition")
    # Compare typed totals with the G-3 source cells, including null vs zero.
    fields = {1: "gross", 2: "allowances", 3: "net", 4: "expenses", 5: "service",
              25: "other_income", 28: "other_expense", 29: "income"}
    totals = ", ".join(f"max(amount) FILTER (line='{n:03}00') AS {name}"
                       for n, name in fields.items())
    differs = " OR ".join(f"s.{name} IS DISTINCT FROM c.{name}" for name in fields.values())
    need(not scalar(db, f"""
        WITH c AS (SELECT edition, report, {totals} FROM financial_cells
                   WHERE worksheet='G3' AND col='001' GROUP BY edition, report)
        SELECT count(*) FROM financial_statements s LEFT JOIN c USING(edition, report)
        WHERE {differs}"""), "G-3 cells disagree with statement amounts")


def _annual(db, table, year, key, fields):
    """A zero sum alone cannot distinguish missing amounts from offsetting values."""
    metrics = ", ".join(f"count({f}) AS {f}_count, sum({f}) AS {f}_sum" for f in fields)
    return records(db, f"""SELECT {year} AS file_year, count(*) AS rows, {metrics}
        FROM {table} WHERE {key} IS NOT NULL GROUP BY 1 ORDER BY 1""")


def _pairs(db):
    """Only same-ID financial amounts are interchangeable in this release."""
    need(not scalar(db, """
        SELECT count(*) FROM financial_pairs WHERE
             (atlas_id IS NOT NULL AND (source_sha IS NULL OR csv_row IS NULL))
          OR (statement_id IS NOT NULL AND (edition IS NULL OR rpt_member IS NULL OR statement_sha IS NULL))
          OR (decision='exact' AND (service_fields_differ OR net_income_differs))
          OR (decision IN ('ambiguous','unmatched') AND
              (atlas_id IS NOT NULL AND statement_id IS NOT NULL OR
               service_fields_differ IS NOT NULL OR net_income_differs IS NOT NULL))"""),
         "Unsafe financial pairing or missing locator")
    totals = {}
    for name, source, year, original_id, pair_id, fields in (
        ("atlas", "atlas_reports", "file_year", "report_id", "atlas_id",
         ("revenue", "expense", "service_income", "net_income")),
        ("statement", "statement_reports", "year", "report", "statement_id",
         ("net", "expenses", "service", "income")),
    ):
        before = _annual(db, source, year, original_id, fields)
        after = _annual(db, "financial_pairs", "file_year", pair_id, fields)
        need(before == after, "Financial pairing changed annual counts or amounts for " + name)
        need(scalar(db, f"""SELECT count(*)=count(DISTINCT (file_year, {pair_id}))
                            FROM financial_pairs WHERE {pair_id} IS NOT NULL"""),
             "Financial pairing repeated an ID for " + name)
        totals[name] = {row.pop("file_year"): row for row in before}
    years = records(db, """
        SELECT file_year, count_if(pairing='same_id') AS same_id,
               count_if(pairing='different_id') AS different_id,
               count_if(pairing='ambiguous') AS ambiguous,
               count_if(pairing='atlas_only') AS atlas_only,
               count_if(pairing='statement_only') AS statement_only,
               count_if(service_fields_differ OR net_income_differs) AS differing_amounts
        FROM financial_pairs GROUP BY 1 ORDER BY 1""")
    for row in years:
        for side, values in totals.items():
            row[side] = values.get(row["file_year"])
    return years


def build(db):
    """Create the four export tables and return deterministic release controls.

    Requires atlas_reports, statement_reports and the Medicare editions and
    filings views in a fresh DuckDB connection. Does not change parent tables.
    """
    members = _members(db)
    db.execute("""CREATE TEMP TABLE financial_members (
        edition VARCHAR PRIMARY KEY, year INTEGER UNIQUE, nmrc VARCHAR, alpha VARCHAR)""")
    db.executemany("INSERT INTO financial_members VALUES (?, ?, ?, ?)", members)
    db.execute("CREATE TEMP VIEW financial_coverage AS " +
               (ROOT / "warehouse/financial_coverage.sql").read_text("utf-8"))
    db.execute((ROOT / "warehouse/financial_silver.sql").read_text("utf-8"))
    _keys(db)
    _validate_statements(db)
    years = _pairs(db)
    pairing = dict(db.execute("""
        SELECT pairing, count(*) FROM financial_pairs GROUP BY pairing ORDER BY pairing""").fetchall())
    cells = records(db, """
        SELECT edition, worksheet, count(amount) AS numeric_cells,
               count(text_value) AS text_cells, count_if(amount=0) AS explicit_zero
        FROM financial_cells GROUP BY edition, worksheet ORDER BY edition, worksheet""")
    return dict(reports=scalar(db, "SELECT count(*) FROM financial_reports"),
                statements=scalar(db, "SELECT count(*) FROM financial_statements"),
                pairs=scalar(db, "SELECT count(*) FROM financial_pairs"),
                cells=scalar(db, "SELECT count(*) FROM financial_cells"),
                pairing=pairing, by_year=years, cell_counts=cells)
