-- Did hospital rates change when CMS withdrew its comparisons?
-- Each SELECT below also runs in DuckDB-Wasm when a reader selects a figure.
-- Silver matched facility IDs and dates before removing IDs for publication.
CREATE TEMP VIEW quality_diff AS
WITH paired AS (
  SELECT a.score, a.cases, a.comparison, a.low_estimate, a.high_estimate,
         b.score AS later_score, b.cases AS later_cases, b.comparison AS later_label,
         b.low_estimate AS later_low, b.high_estimate AS later_high,
         n.national_rate,
         -- This only tests internal agreement at displayed precision.
         CASE WHEN a.high_estimate < n.national_rate THEN 'Better Than the National Rate'
              WHEN a.low_estimate > n.national_rate THEN 'Worse Than the National Rate'
              ELSE 'No Different Than the National Rate' END AS implied
  FROM quality_intervals a
  JOIN quality_intervals b ON a.source_row = b.august_row AND a.source_file = b.source_file
    AND a.measure = b.measure AND a.period_start = b.period_start AND a.period_end = b.period_end
  JOIN quality_national n ON n.revision = a.revision AND n.measure = a.measure
    AND n.period_start = a.period_start AND n.period_end = a.period_end
  WHERE a.measure = 'COMP_HIP_KNEE' AND a.revision = '2026-08-13' AND b.revision = '2026-09-30'
)
SELECT count(*) AS matched, max(national_rate) AS benchmark,
       count_if(score = later_score AND cases = later_cases) AS unchanged,
       count_if(score IS DISTINCT FROM later_score OR cases IS DISTINCT FROM later_cases) AS changed,
       count_if(low_estimate IS NOT NULL AND high_estimate IS NOT NULL
                AND later_low IS NULL AND later_high IS NULL) AS removed,
       count_if(comparison IS DISTINCT FROM later_label) AS labels,
       count_if(comparison LIKE 'Better%') AS better,
       count_if(comparison LIKE 'Worse%') AS worse,
       count_if(comparison LIKE 'Number%') AS small,
       count_if(score IS NOT NULL AND comparison IS DISTINCT FROM implied) AS inconsistent,
       count_if(low_estimate = national_rate OR high_estimate = national_rate) AS touching
FROM paired;

-- These windows and methods differ. Compare the pattern across case counts
-- within each edition. A width of 100% spans the size of the rate itself.
CREATE TEMP VIEW quality_widths AS
WITH widths AS (
  SELECT revision, CASE WHEN cases < 50 THEN 25 WHEN cases < 100 THEN 50
                        WHEN cases < 200 THEN 100 WHEN cases < 500 THEN 200 ELSE 500 END AS band,
         100.0 * (high_estimate - low_estimate) / score AS relative_width
  FROM quality_intervals
  WHERE measure = 'COMP_HIP_KNEE' AND cases >= 25 AND score > 0 AND low_estimate IS NOT NULL
    AND revision IN ('2026-05-13', '2026-08-13')
)
SELECT band, count(*) FILTER (revision = '2026-05-13') AS may_count,
       count(*) FILTER (revision = '2026-08-13') AS august_count,
       round(median(relative_width) FILTER (revision = '2026-05-13'), 1) AS may_width,
       round(median(relative_width) FILTER (revision = '2026-08-13'), 1) AS august_width
FROM widths GROUP BY band;

-- Fix one year's DRG 470 stay rate, or use the mean of both rates.
-- This allocates the interaction differently. Neither setting nor patient
-- movement can be identified in the enrollment data.
CREATE TEMP VIEW enrollment_effect AS
WITH exposure AS (
  SELECT year, avg(original_a) AS covered
  FROM medicare_enrollment
  WHERE geo_level = 'National' AND state = 'US' AND year BETWEEN 2017 AND 2024
  GROUP BY year HAVING count(DISTINCT month) = 12 AND count(original_a) = 12
), annual AS (
  SELECT e.year, e.covered, j.units AS stays, j.units / e.covered AS stay_rate
  FROM exposure e JOIN joint_activity j ON e.year = j.year
  WHERE j.geo_level = 'National' AND j.code = '470' AND j.setting = 'IP'
), decomposition AS (
  SELECT y.year, s.scenario, b.stays AS baseline, y.stays, b.stays - y.stays AS decline,
         b.covered AS base_exposure, y.covered AS exposure, b.stay_rate AS base_rate, y.stay_rate,
         (b.covered - y.covered) * CASE s.scenario WHEN 0 THEN b.stay_rate WHEN 1 THEN y.stay_rate
           ELSE (b.stay_rate + y.stay_rate) / 2 END AS contribution
  FROM annual b CROSS JOIN annual y CROSS JOIN (VALUES (0),(1),(2)) s(scenario)
  WHERE b.year = 2017 AND y.year > 2017
)
SELECT year, scenario, baseline, stays, decline,
       round(base_exposure) AS part_a_2017, round(exposure) AS part_a,
       round(100000 * base_rate, 2) AS rate_2017, round(100000 * stay_rate, 2) AS rate_now,
       round(100 * (1 - exposure / base_exposure), 1) AS exposure_drop,
       round(100 * (1 - stay_rate / base_rate), 1) AS rate_drop,
       round(contribution) AS fewer, round(100 * contribution / nullif(decline, 0), 1) AS share,
       round(decline - contribution) AS residual
FROM decomposition;

-- Residence, all ages. Rank every state and DC before showing two examples.
-- CMS standardizes payments. It does not hold patients' health constant.
CREATE TEMP VIEW spending_ranks AS
WITH ranked AS (
  SELECT year, geography, actual_pc, standardized_pc, ip_stays_per_1000,
         rank() OVER (PARTITION BY year ORDER BY actual_pc DESC) AS actual_rank,
         rank() OVER (PARTITION BY year ORDER BY standardized_pc DESC) AS standard_rank
  FROM medicare_geography
  WHERE geo_level = 'State' AND geography NOT IN ('PR','VI','Territory','ZZ')
)
SELECT year, count(*) AS jurisdictions,
       count_if(actual_rank <> standard_rank) AS moved,
       max(actual_pc) FILTER (geography='CA') AS ca_actual,
       max(actual_pc) FILTER (geography='FL') AS fl_actual,
       max(standardized_pc) FILTER (geography='CA') AS ca_standard,
       max(standardized_pc) FILTER (geography='FL') AS fl_standard,
       ca_actual - fl_actual AS actual_gap, ca_standard - fl_standard AS standard_gap,
       max(actual_rank) FILTER (geography='CA') AS ca_before,
       max(actual_rank) FILTER (geography='FL') AS fl_before,
       max(standard_rank) FILTER (geography='CA') AS ca_after,
       max(standard_rank) FILTER (geography='FL') AS fl_after,
       round(max(ip_stays_per_1000) FILTER (geography='CA'), 1) AS ca_stays,
       round(max(ip_stays_per_1000) FILTER (geography='FL'), 1) AS fl_stays,
       round(100 * stddev_pop(actual_pc) / avg(actual_pc), 2) AS actual_spread,
       round(100 * stddev_pop(standardized_pc) / avg(standardized_pc), 2) AS standard_spread
FROM ranked GROUP BY year;
