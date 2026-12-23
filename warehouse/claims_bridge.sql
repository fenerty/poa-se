-- Provider totals include hospitalizations withheld from the public service
-- breakdown. Read as text before projecting. A leading zero is part of a CCN.
CREATE TABLE claims_provider AS
SELECT 2024 AS year, Rndrng_Prvdr_CCN AS ccn, Rndrng_Prvdr_Org_Name AS name,
       Rndrng_Prvdr_State_Abrvtn AS state, Rndrng_Prvdr_City AS city,
       Tot_Benes::INTEGER AS beneficiaries, Tot_Dschrgs::INTEGER AS discharges,
       Tot_Cvrd_Days::BIGINT AS covered_days, Tot_Days::BIGINT AS days,
       Tot_Mdcr_Pymt_Amt::BIGINT AS medicare, Tot_Pymt_Amt::BIGINT AS total_payment,
       Tot_Submtd_Cvrd_Chrg::BIGINT AS charges, ordinality + 1 AS source_row
FROM raw_provider;

-- Extend the facts from the original CMS summary at its native grain. Never
-- align dates by coercing a fiscal file label to January 1. Keep missing values.
CREATE TABLE claims_utilization AS
SELECT a.file_year, a.report_id, a.ccn, a.starts, a.ends, a.source_sha, a.csv_record+1 AS csv_row,
       u."Total Discharges Title XVIII"::BIGINT AS title_xviii,
       u."Total Discharges (V + XVIII + XIX + Unknown)"::BIGINT AS all_discharges,
       u."Total Days Title XVIII"::BIGINT AS title_xviii_days,
       u."Total Days (V + XVIII + XIX + Unknown)"::BIGINT AS all_days,
       u."Inpatient Total Charges"::BIGINT AS inpatient_charges,
       u."Inpatient Revenue"::BIGINT AS inpatient_revenue
FROM financial_reports a JOIN raw_utilization u
  ON a.file_year=u.file_year AND a.source_sha=u.source_sha AND a.csv_record=u.csv_record
 AND a.report_id=u.rpt_rec_num AND a.ccn=u."Provider CCN"
 AND a.starts=strptime(u."Fiscal Year Begin Date", '%m/%d/%Y')::DATE
 AND a.ends=strptime(u."Fiscal Year End Date", '%m/%d/%Y')::DATE;

-- Store the bridge WITHOUT measures. It can contain several overlapping
-- fiscal reports per claims period. No discharges are allocated by day.
CREATE TABLE claims_periods AS
WITH scopes AS (
    SELECT 'inpatient' AS series, ccn, year AS observation_year,
           make_date(year,1,1) AS first_day, make_date(year,12,31) AS last_day FROM claims_provider
    UNION ALL
    SELECT 'origins', ccn, calendar_year, make_date(calendar_year,1,1), make_date(calendar_year,12,31)
    FROM claims_origins_summary
    UNION ALL
    SELECT 'volume', ccn, volume_fy, make_date(volume_fy-1,10,1), make_date(volume_fy,9,30)
    FROM claims_payment WHERE cases IS NOT NULL
    UNION ALL
    SELECT 'rate', ccn, rate_fy, make_date(rate_fy-1,10,1), make_date(rate_fy,9,30)
    FROM claims_payment
), candidates AS (
    SELECT s.*, a.file_year, a.report_id, a.starts, a.ends, a.disposition,
           least(s.last_day,a.ends)-greatest(s.first_day,a.starts)+1 AS overlap_days,
           s.first_day=a.starts AND s.last_day=a.ends AS aligned
    FROM scopes s JOIN financial_reports a ON s.ccn=a.ccn
    AND a.starts<=s.last_day AND a.ends>=s.first_day
)
SELECT *, count_if(aligned AND disposition='Included') OVER
    (PARTITION BY series, ccn, observation_year)::INTEGER AS exact_candidates
FROM candidates;

-- The 2024 file-year selection supplies separately labelled context for
-- offset reports. Exact-date checks, below, use the full overlap bridge.
-- Reduce each side to ONE record before joining amounts. ZIP and DRG
-- detail are independent marginals. Their joint distribution is unknown.
CREATE TABLE claims_finance AS
WITH context AS (
    SELECT a.*, u.title_xviii, u.all_discharges, u.inpatient_charges, u.inpatient_revenue,
           count(*) OVER (PARTITION BY a.ccn) AS candidates
    FROM financial_lineage a JOIN claims_utilization u USING (file_year,report_id)
    WHERE a.file_year=2024 AND a.disposition='Included' AND a.kind='STH'
), exact AS (
    SELECT ccn, report_id FROM claims_periods WHERE series='inpatient' AND aligned
      AND exact_candidates=1 AND disposition='Included'
)
SELECT p.*, p.medicare/p.discharges AS avg_medicare,
       s.discharges AS visible_cases, s.drgs, s.medicare_weighted,
       s.avg_medicare AS visible_avg_medicare,
       CASE WHEN s.ccn IS NULL THEN 'no_detail'
            WHEN s.discharges > p.discharges OR s.medicare_weighted > p.medicare+1
              OR s.total_weighted > p.total_payment+1 OR s.charge_weighted > p.charges+1 THEN 'review'
            ELSE 'partial' END AS detail_status,
       -- No visible rows means zero disclosed volume. Underlying volume
       -- remains the separate provider total. Withhold impossible shares.
       CASE WHEN detail_status <> 'review' THEN coalesce(s.discharges,0)/p.discharges END AS coverage,
       z.disclosed_cases AS origin_disclosed, z.suppressed_rows AS origin_hidden,
       z.mapped_cases AS origin_mapped, z.poverty_pct AS origin_poverty_pct,
       a.report_id, a.starts, a.ends, a.csv_row, a.decision AS worksheet_status,
       a.revenue AS net_patient_revenue, a.expense, a.service_income,
       a.title_xviii, a.all_discharges, a.inpatient_charges, a.inpatient_revenue,
       CASE WHEN a.report_id IS NULL THEN 'unavailable' WHEN a.report_id=e.report_id THEN 'aligned'
            ELSE 'offset' END AS fiscal_status
FROM claims_provider p
LEFT JOIN claims_service_summary s USING (year,ccn)
LEFT JOIN claims_origins_summary z ON z.ccn=p.ccn AND z.calendar_year=p.year
LEFT JOIN context a ON a.ccn=p.ccn AND a.candidates=1 AND a.state=p.state
    AND a.starts<=make_date(p.year,12,31) AND a.ends>=make_date(p.year,1,1)
LEFT JOIN exact e ON e.ccn=p.ccn;

-- Two comparisons chosen for continuity with the portfolio. Use the same
-- measure and four populations in each. The pooled weight is proportional
-- to BOTH providers' disclosed discharges within each shared MS-DRG.
CREATE TEMP TABLE peers AS SELECT * FROM (VALUES
    ('maine','200033','200009'), ('pennsylvania','390006','390270')
) AS p(pair, left_ccn, right_ccn);

CREATE TABLE claims_common AS
SELECT p.*, l.year, l.drg, l.drg_desc, l.source_row AS left_row, r.source_row AS right_row,
       l.discharges AS left_cases, r.discharges AS right_cases,
       l.avg_medicare AS left_mean, r.avg_medicare AS right_mean,
       l.discharges + r.discharges AS pooled_cases,
       pooled_cases / sum(pooled_cases) OVER (PARTITION BY p.pair,l.year) AS pooled_weight
FROM peers p JOIN claims_service l ON p.left_ccn=l.ccn
JOIN claims_service r ON p.right_ccn=r.ccn AND l.year=r.year AND l.drg=r.drg;

CREATE TABLE claims_mix AS
WITH totals AS (
    SELECT pair, year, count(*) AS groups_shared,
           sum(left_cases)::INTEGER AS left_n, sum(right_cases)::INTEGER AS right_n,
           sum(left_cases*left_mean)/sum(left_cases) AS left_common,
           sum(right_cases*right_mean)/sum(right_cases) AS right_common,
           sum(pooled_cases*left_mean)/sum(pooled_cases) AS left_fixed,
           sum(pooled_cases*right_mean)/sum(pooled_cases) AS right_fixed
    FROM claims_common GROUP BY pair, year
)
SELECT p.*, t.year, t.groups_shared, m.stage, m.basis,
       m.left_cases, m.right_cases, m.left_payment, m.right_payment,
       m.right_payment-m.left_payment AS gap,
       m.left_cases/l.discharges AS left_share, m.right_cases/r.discharges AS right_share
FROM peers p JOIN totals t USING (pair)
JOIN claims_finance l ON p.left_ccn=l.ccn AND l.year=t.year
JOIN claims_finance r ON p.right_ccn=r.ccn AND r.year=t.year
CROSS JOIN LATERAL (VALUES
  (1,'provider',l.discharges,r.discharges,l.avg_medicare,r.avg_medicare),
  (2,'disclosed',l.visible_cases,r.visible_cases,l.visible_avg_medicare,r.visible_avg_medicare),
  (3,'common',t.left_n,t.right_n,t.left_common,t.right_common),
  (4,'pooled',t.left_n,t.right_n,t.left_fixed,t.right_fixed)
) m(stage,basis,left_cases,right_cases,left_payment,right_payment)
WHERE l.detail_status='partial' AND r.detail_status='partial';

-- Volume-source sensitivity for the Arizona wage-floor estimate. The audit
-- used reports beginning in FFY2017 for most hospitals, with an older
-- fallback for eleven. The available files cannot establish its exact
-- historical roster. Hold v36 and rates fixed and compare only the same
-- providers with one eligible filing. This is NOT an all-payer allocation.
CREATE TABLE claims_volume_check AS
WITH reports AS (
    SELECT u.ccn, u.file_year, u.report_id, u.csv_row, u.source_sha,
           u.starts, u.ends, u.title_xviii, a.disposition
    FROM claims_utilization u
    JOIN financial_reports a USING (file_year, report_id, ccn)
    WHERE a.state='AZ' AND a.kind='STH'
      AND u.starts BETWEEN DATE '2016-10-01' AND DATE '2017-09-30'
)
SELECT p.ccn, p.cases, p.modeled_base, p.impact_row, p.tacmiv36,
       r.file_year, r.report_id, r.csv_row, r.source_sha, r.starts, r.ends,
       r.title_xviii, r.disposition,
       -- Preserve the short filing and its source row for review. Never
       -- annualize a partial period or use it on one side of the comparison.
       CASE WHEN r.disposition='Included' AND r.title_xviii IS NOT NULL THEN
            r.title_xviii * p.tacmiv36 *
            (p.labor_rate * (p.counterfactual_index - p.corrected_index) + p.capital_per_weight)
       END AS report_base
FROM claims_payment p LEFT JOIN reports r USING (ccn)
WHERE p.decision='modeled' AND p.volume_fy=2017 AND p.rate_fy=2019;
