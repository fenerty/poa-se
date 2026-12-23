"""Small, reproducible serving projection for the guided local briefing.

All values come from the same database connection as the Parquet export.
Keep raw filings local, transmit only aggregate rows, the Maine cohort and
the ten published research records at each vintage. Run every displayed SQL
example on the selected data rather than maintaining sample answers by hand.
"""
import json

from pipeline.medicare import records, scalar
from pipeline.research_trace import need

# This SQL is displayed in the engineering section. Each part demonstrates
# a separate analytical decision. Do not hide unmatched reports in a JOIN.
MARGIN = """-- The Atlas sets eligibility. An exact worksheet match is optional.
-- Pool dollars first so a small hospital does not get the same weight
-- as a hospital with ten times the patient revenue.
SELECT count(*) AS reports,
       sum(service_income) AS income,
       sum(service_income) / nullif(sum(revenue), 0) AS margin
FROM financial_lineage
WHERE file_year = 2022 AND state = 'ME' AND kind = 'STH'
  AND disposition = 'Included'"""

CELLS = """-- Require an exact filing before following a summary into its cells.
-- G-2 line 27.02 is stored as 02702. Column 3 repeats column 1 here.
SELECT c.line, c.amount, c.member, c.source_row
FROM financial_lineage AS a
JOIN financial_observations AS c
  ON a.exact_edition = c.edition AND a.report_id = c.report
WHERE a.file_year = 2022 AND a.report_id = '800403'
  AND c.worksheet = 'G2' AND c.col = '001'
  AND c.line IN ('01800', '02702')
ORDER BY c.line"""

EXHIBIT = """-- Apply the paper's definition to each filing and archive.
-- Only this measure treats an absent appropriation as zero.
SELECT edition, report, net - expenses + coalesce(appropriations, 0) AS profit
FROM financial_replication
WHERE exhibit_row = 1
ORDER BY edition_order"""


def build(db):
    """Bind named fields, stable ordering and source locators to the briefing."""
    dashboard = records(db, "SELECT * FROM financial_dashboard ORDER BY file_year, kind, region")
    scenarios = records(db, "SELECT * FROM financial_maine ORDER BY scenario")
    ranking = records(db, "SELECT * FROM financial_ranking ORDER BY rank")
    maine = records(db, """
        SELECT ccn, hospital, starts, ends, report_id, csv_row, revenue, expense, service_income,
               candidate_id, candidate_edition, exact_edition, rpt_member, rpt_row, decision
        FROM financial_lineage WHERE disposition = 'Included'
          AND state = 'ME' AND file_year = 2022 AND kind = 'STH'
        ORDER BY service_income DESC, report_id""")
    # Retrieve the exact G-3 line for every linked Maine report. A report
    # with a different ID stays visible, with no borrowed worksheet evidence.
    net_rows = records(db, """
        SELECT a.report_id, c.source_row, c.member, c.amount
        FROM financial_lineage a JOIN financial_observations c
          ON c.edition = a.exact_edition AND a.report_id = c.report
        WHERE a.file_year = 2022 AND a.state = 'ME' AND a.kind = 'STH'
          AND a.disposition = 'Included' AND c.worksheet = 'G3'
          AND c.line = '00300' AND c.col = '001' ORDER BY a.report_id""")
    cells = records(db, CELLS)
    uses = records(db, """
        SELECT family, edition, product, output_key FROM financial_uses
        WHERE report = '800403' AND ((family='atlas' AND edition='2022')
           OR (family='statement' AND edition=(SELECT exact_edition FROM financial_lineage
               WHERE file_year=2022 AND report_id='800403')))
        ORDER BY family, product, output_key""")
    editions = records(db, """
        SELECT edition, edition_order, modified::DATE AS modified, rpt_member, nmrc_member
        FROM financial_research_editions ORDER BY edition_order""")
    exhibit = records(db, """
        SELECT edition, exhibit_row, name, ccn, report, rpt_row, published_dollars,
               net, expenses, appropriations, net_row, expenses_row, appropriations_row,
               profit, matches, period_start, period_end
        FROM financial_replication ORDER BY edition_order, exhibit_row""")
    reversal, = records(db, "SELECT * FROM financial_comparisons WHERE reversal")
    n, income, rate = db.execute(MARGIN).fetchone()
    baseline = next(r for r in scenarios if r["scenario"] == "as_filed")
    need((n, income, rate) == (baseline["reports"], baseline["service_income"], baseline["pooled_margin"])
         and n == len(maine) == 17 and len(net_rows) == 15, "Maine lineage lost reports")
    need([(c["amount"], c["source_row"]) for c in cells] ==
         [(baseline["repeated"], baseline[k]) for k in ("first_row", "second_row")],
         "Briefing does not match worksheet inputs")
    need(db.execute(EXHIBIT).fetchall() == [(r["edition"], r["report"], r["profit"])
         for r in exhibit if r["exhibit_row"] == 1], "Research example differs")
    need(scalar(db, "SELECT count(*) FROM financial_lineage") ==
         scalar(db, "SELECT count(*) FROM financial_reports"), "Duplicated lineage")
    need(sorted(u["product"] for u in uses if u["family"] == "statement") ==
         ["comparison", "maine", "ranking"], "Incomplete Eastern Maine statement dependencies")
    view = dict(dashboard=dashboard, maine=maine, scenarios=scenarios, ranking=ranking,
                net_rows=net_rows, cells=cells, uses=uses, editions=editions, exhibit=exhibit,
                reversal=reversal, sql=dict(margin=MARGIN, cells=CELLS, exhibit=EXHIBIT))
    # JSON dates are always ISO dates. No money is converted to floating point.
    return json.loads(json.dumps(view, default=str, allow_nan=False))
