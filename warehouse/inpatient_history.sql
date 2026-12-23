-- Calendar years only. Missing amounts stay NULL, never zero.
CREATE TABLE inpatient_provider AS
SELECT year, ccn, name, state, city, beneficiaries::INTEGER AS beneficiaries,
       discharges::INTEGER AS discharges, medicare::BIGINT AS medicare,
       total_payment::BIGINT AS total_payment, charges::BIGINT AS charges, source_row
FROM history_provider;

-- Early vintages contain eight fractional digits, more than CY2024.
CREATE TABLE inpatient_service AS
SELECT year, ccn, state, drg, drg_desc, discharges::INTEGER AS discharges,
       avg_medicare::DECIMAL(19,8) AS avg_medicare,
       avg_total::DECIMAL(19,8) AS avg_total,
       avg_charge::DECIMAL(19,8) AS avg_charge, source_row
FROM history_service;

-- Reduce both inputs to one row per provider/year before attaching dollars.
CREATE TABLE inpatient_finance AS
WITH reports AS (
    SELECT f.*, u.title_xviii, u.all_discharges,
           count(*) OVER (PARTITION BY f.file_year, f.ccn) AS candidates
    FROM financial_lineage f JOIN claims_utilization u USING(file_year, report_id, ccn)
    WHERE f.kind='STH' AND f.disposition='Included'
), services AS (
    SELECT year, ccn, count(*) AS drgs, sum(discharges)::INTEGER AS visible_cases,
           sum(discharges*avg_medicare) AS visible_medicare
    FROM inpatient_service GROUP BY year, ccn
)
SELECT p.*, p.medicare / p.discharges AS avg_medicare, s.drgs, s.visible_cases,
       s.visible_medicare / s.visible_cases AS visible_avg_medicare,
       CASE WHEN s.ccn IS NULL THEN 'no_detail'
            WHEN s.visible_cases>p.discharges THEN 'review' ELSE 'partial' END AS detail_status,
       CASE WHEN detail_status!='review' THEN coalesce(s.visible_cases,0)/p.discharges END AS coverage,
       f.report_id, f.starts, f.ends, f.csv_row, f.decision AS worksheet_status,
       f.title_xviii, f.all_discharges, f.revenue AS net_patient_revenue, f.expense, f.service_income,
       CASE WHEN f.report_id IS NULL THEN 'unavailable'
            WHEN f.starts=make_date(p.year,1,1) AND f.ends=make_date(p.year,12,31) THEN 'aligned'
            ELSE 'offset' END AS fiscal_status
FROM inpatient_provider p LEFT JOIN services s USING (year,ccn)
LEFT JOIN reports f ON f.ccn=p.ccn AND f.state=p.state AND f.file_year=p.year
  AND f.candidates=1 AND f.starts<=make_date(p.year,12,31) AND f.ends>=make_date(p.year,1,1);

-- Count every discharge. Restrict a dollar average to rows reporting dollars.
-- Parquet has no signed 128-bit integer. Narrow exact sums before export.
CREATE TABLE inpatient_year AS
SELECT year, count(*) AS providers, sum(discharges)::BIGINT AS discharges,
       sum(visible_cases)::BIGINT AS disclosed, (sum(discharges)-sum(visible_cases))::BIGINT AS net_gap,
       sum(medicare)::BIGINT AS medicare, sum(total_payment)::BIGINT AS total_payment, sum(charges)::BIGINT AS charges,
       count(*)-count(medicare) AS missing_payments,
       sum(discharges) FILTER (medicare IS NOT NULL)::BIGINT AS priced_cases,
       sum(medicare)/priced_cases AS payment_per_discharge,
       count_if(detail_status='no_detail')::BIGINT AS no_detail, count_if(detail_status='review')::BIGINT AS review,
       count_if(fiscal_status='aligned')::BIGINT AS aligned, count_if(fiscal_status='offset')::BIGINT AS offsets,
       count_if(fiscal_status='unavailable')::BIGINT AS unavailable,
       count_if(fiscal_status='aligned' AND title_xviii=discharges)::BIGINT AS equal_counts
FROM inpatient_finance GROUP BY year;

-- A DRG code can change meaning. Compare services within one year only.
-- The CY2024 result must reproduce the selected claims release.
CREATE TEMP TABLE peers AS SELECT * FROM (VALUES
    ('maine','200033','200009'), ('pennsylvania','390006','390270')
) AS p(pair, left_ccn, right_ccn);

CREATE TABLE inpatient_common AS
SELECT p.*, l.year, l.drg, l.drg_desc, l.source_row AS left_row, r.source_row AS right_row,
       l.discharges AS left_cases, r.discharges AS right_cases,
       l.avg_medicare AS left_mean, r.avg_medicare AS right_mean,
       l.discharges + r.discharges AS pooled_cases,
       pooled_cases / sum(pooled_cases) OVER (PARTITION BY p.pair,l.year) AS pooled_weight
FROM peers p JOIN inpatient_service l ON p.left_ccn=l.ccn
JOIN inpatient_service r ON p.right_ccn=r.ccn AND l.year=r.year AND l.drg=r.drg;

CREATE TABLE inpatient_mix AS
WITH totals AS (
    SELECT pair, year, count(*) AS groups_shared,
           sum(left_cases)::INTEGER AS left_n, sum(right_cases)::INTEGER AS right_n,
           sum(left_cases*left_mean)/sum(left_cases) AS left_common,
           sum(right_cases*right_mean)/sum(right_cases) AS right_common,
           sum(pooled_cases*left_mean)/sum(pooled_cases) AS left_fixed,
           sum(pooled_cases*right_mean)/sum(pooled_cases) AS right_fixed
    FROM inpatient_common GROUP BY pair, year
)
SELECT p.*, t.year, t.groups_shared, m.stage, m.basis,
       m.left_cases, m.right_cases, m.left_payment, m.right_payment,
       m.right_payment-m.left_payment AS gap,
       m.left_cases/l.discharges AS left_share, m.right_cases/r.discharges AS right_share
FROM peers p JOIN totals t USING (pair)
JOIN inpatient_finance l ON p.left_ccn=l.ccn AND l.year=t.year
JOIN inpatient_finance r ON p.right_ccn=r.ccn AND r.year=t.year
CROSS JOIN LATERAL (VALUES
  (1,'provider',l.discharges,r.discharges,l.avg_medicare,r.avg_medicare),
  (2,'disclosed',l.visible_cases,r.visible_cases,l.visible_avg_medicare,r.visible_avg_medicare),
  (3,'common',t.left_n,t.right_n,t.left_common,t.right_common),
  (4,'pooled',t.left_n,t.right_n,t.left_fixed,t.right_fixed)
) m(stage,basis,left_cases,right_cases,left_payment,right_payment)
WHERE l.detail_status='partial' AND r.detail_status='partial';
