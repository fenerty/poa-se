-- Courtney et al., Journal of Arthroplasty (2018), Table 2.
-- Recreate only the public DRG 470 volume and payment comparisons.
-- FY2014 was available to the authors. CY2014 is a different population.
CREATE TABLE inpatient_study AS
WITH cohorts AS (
    SELECT 'FY' AS period, ccn, state, discharges, avg_medicare, avg_charge, source_row, starts, ends
    FROM claims_legacy_service WHERE fiscal_year=2014 AND drg='470'
    UNION ALL
    SELECT 'CY', ccn, state, discharges, avg_medicare, avg_charge, source_row,
           DATE '2014-01-01', DATE '2014-12-31'
    FROM inpatient_service WHERE year=2014 AND drg='470'
), eligible AS (
    SELECT *, count(*) OVER (PARTITION BY ccn,starts,ends) AS candidates
    FROM financial_lineage WHERE disposition='Included' AND kind='STH'
)
SELECT c.*, f.file_year, f.report_id, f.csv_row, f.revenue, f.service_income
FROM cohorts c LEFT JOIN eligible f ON c.ccn=f.ccn AND c.state=f.state
    AND c.starts=f.starts AND c.ends=f.ends AND f.candidates=1;

-- The table heading includes 100. The abstract uses a strict threshold.
-- Test both conventions, then hold the population fixed while changing
-- the unit that receives equal weight. Matched financials are an extension.
CREATE TABLE inpatient_results AS
WITH variants AS (
    SELECT s.*, t.cutoff, s.discharges<=t.cutoff AS low_volume, scope.cohort
    FROM inpatient_study s CROSS JOIN (VALUES (99),(100)) t(cutoff)
    CROSS JOIN (VALUES ('all'),('aligned')) scope(cohort)
    WHERE scope.cohort='all' OR report_id IS NOT NULL
)
SELECT period, cutoff, cohort, low_volume, count(*) AS hospitals, sum(discharges)::BIGINT AS cases,
       avg(avg_medicare) AS hospital_mean, sum(discharges*avg_medicare)/sum(discharges) AS stay_mean,
       avg(avg_charge) AS mean_charge, count(report_id) AS matched,
       CASE WHEN cohort='aligned' THEN sum(service_income)/nullif(sum(revenue),0) END AS service_margin
FROM variants GROUP BY period, cutoff, cohort, low_volume;

-- This arithmetic illustrates the paper's hypothetical. Changing hospital
-- volumes cannot by itself identify savings. Retain the unrounded result
-- alongside the original method of multiplying a rounded per-stay gap.
CREATE TABLE inpatient_sensitivity AS
WITH differences AS (
    SELECT l.period, l.cohort, l.cutoff, l.hospitals AS low_hospitals, h.hospitals AS high_hospitals,
           l.cases AS low_cases, h.cases AS high_cases, l.service_margin AS low_margin,
           h.service_margin AS high_margin, w.weighting, w.low_mean, w.high_mean,
           w.low_mean-w.high_mean AS gap
    FROM inpatient_results l JOIN inpatient_results h USING(period, cohort, cutoff)
    CROSS JOIN LATERAL (VALUES ('hospital',l.hospital_mean,h.hospital_mean),
                               ('stay',l.stay_mean,h.stay_mean)) w(weighting,low_mean,high_mean)
    WHERE l.low_volume AND NOT h.low_volume
)
SELECT *, round(gap)::BIGINT * low_cases AS round_first, gap * low_cases AS unrounded
FROM differences;
