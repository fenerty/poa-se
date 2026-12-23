"""Build the public claims briefing from reconciled tables on one connection.

Keep CMS whole-dollar payments and counts as integers. Round only the
browser's displayed estimates, leaving source precision in Parquet. Publish
no ZIP-level rows or inferred amounts for individual withheld service groups.
"""
from datetime import date
from decimal import Decimal
import json

from pipeline.medicare import records
from pipeline.research_trace import need


# The SQL shown in the explorer also runs during the build. Aggregate before
# joining. A direct join of two detail tables would multiply discharges.
COVERAGE = """-- Count each hospital once. Missing detail contributes no visible rows.
-- The difference is a net gap. One hospital has more detail than total.
SELECT sum(discharges) AS provider_cases,
       sum(visible_cases) AS disclosed_cases,
       sum(discharges) - sum(visible_cases) AS net_gap
FROM claims_finance
WHERE year = 2024"""

MIX = """-- Keep only groups disclosed at both Maine hospitals.
-- Apply the same pooled discharge weights to both sets of means.
SELECT sum(pooled_cases * left_mean) / sum(pooled_cases) AS bangor,
       sum(pooled_cases * right_mean) / sum(pooled_cases) AS portland
FROM claims_common
WHERE pair = 'maine' AND year = 2024"""

DATES = """-- Match the period before comparing counts.
-- Even exact dates do not guarantee the same payer or unit definition.
SELECT count(*) AS same_dates,
       count_if(title_xviii = discharges) AS same_counts
FROM claims_finance
WHERE fiscal_status = 'aligned'"""

MODEL = """-- Hold utilization fixed. The difference is a counterfactual
-- increase in base payments, not an amount any hospital received.
SELECT sum(cases) AS cases,
       round(sum(operating + capital)) AS modeled_base
FROM claims_payment
WHERE decision = 'modeled' AND volume_fy = 2017 AND rate_fy = 2019"""

VOLUME = """-- Same 53 hospitals, FY2019 rates and v36 case weights.
-- Change the volume source. Fiscal dates and reporting scope can differ.
SELECT count(*) AS hospitals, sum(cases) AS medpar_cases,
       sum(title_xviii) AS report_cases,
       round(sum(modeled_base)) AS medpar_dollars,
       round(sum(report_base)) AS report_dollars,
       round(sum(report_base - modeled_base)) AS difference
FROM claims_volume_check
WHERE report_base IS NOT NULL"""


def _encode(value):
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError(type(value).__name__)


def project(db):
    """Publish all provider summaries plus a limited set of service locators."""
    need(db.execute(COVERAGE).fetchone() == (6904504, 4952481, 1952023), "Coverage example")
    need(db.execute(DATES).fetchone() == (1207, 29), "Period example")
    need(db.execute(MODEL).fetchone() == (146607, 11519986), "Reimbursement example")
    need(db.execute(VOLUME).fetchone() == (53, 146362, 150945, 11506216, 11862325, 356109),
         "Review paired volume scenario")
    need(db.execute(MIX).fetchone() == db.execute("""SELECT left_payment,right_payment
         FROM claims_mix WHERE pair='maine' AND basis='pooled'""").fetchone(), "Pooled mix example")

    # A column list plus short tuples avoids repeating the field names 3,044
    # times. Source-level averages and the unrounded model remain queryable.
    result = db.execute("""
        SELECT ccn, name, state, city, discharges, beneficiaries, medicare, total_payment,
               charges, source_row, visible_cases, drgs, detail_status,
               origin_disclosed, origin_hidden, round(origin_mapped,1) AS origin_mapped,
               fiscal_status, report_id, starts, ends, csv_row, worksheet_status, title_xviii,
               all_discharges, net_patient_revenue, expense, service_income,
               inpatient_charges, inpatient_revenue
        FROM claims_finance ORDER BY state, name, ccn""")
    fields = [col[0] for col in result.description]
    providers = result.fetchall()
    mixes = records(db, "SELECT * FROM claims_mix ORDER BY pair, stage")
    groups = records(db, """
        SELECT pair, drg, drg_desc, left_row, right_row, left_cases, right_cases,
               round(left_mean,2) AS left_mean, round(right_mean,2) AS right_mean,
               round(pooled_weight,8) AS weight
        FROM claims_common ORDER BY pair, pooled_cases DESC, drg""")
    examples = records(db, """
        SELECT ccn, drg, source_row, discharges FROM claims_service
        WHERE ccn IN (SELECT ccn FROM claims_finance WHERE detail_status='review')
        ORDER BY ccn, drg""")
    audit = records(db, "SELECT * FROM claims_scenarios ORDER BY scenario")
    arizona = records(db, """
        SELECT p.ccn, p.name, p.category, p.decision, p.cases, p.tacmiv36,
               p.corrected_index, p.counterfactual_index, p.table2_row, p.impact_row,
               round(p.modeled_base,2) AS modeled_base, v.report_id, v.starts, v.ends,
               v.title_xviii, v.csv_row, v.disposition, round(v.report_base,2) AS report_base
        FROM claims_payment p LEFT JOIN claims_volume_check v USING (ccn) ORDER BY p.ccn""")
    public = dict(fields=fields, providers=providers, mixes=mixes, groups=groups,
                  exceptions=examples, audit=audit, arizona=arizona,
                  volume=records(db, VOLUME)[0],
                  sql=dict(coverage=COVERAGE, mix=MIX, dates=DATES, model=MODEL, volume=VOLUME))
    return json.loads(json.dumps(public, allow_nan=False, default=_encode))
