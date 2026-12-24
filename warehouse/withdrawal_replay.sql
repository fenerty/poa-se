-- How many hospital comparisons would change if the earlier relationship
-- between case volume and uncertainty still held? Keep every signed score
-- and its own reporting period. A published label is the baseline even
-- when rounded endpoints alone cannot reproduce it.
CREATE TEMP VIEW withdrawal_rows AS
WITH observations AS (
  SELECT h.revision, h.source_file, h.source_row, h.measure, h.cases, h.score,
         h.low_estimate, h.high_estimate,
         CASE WHEN starts_with(h.measure, 'EDAC_') THEN 0 ELSE n.national_rate END AS reference_value,
         CASE WHEN starts_with(h.measure, 'EDAC_') THEN 'days'
              WHEN starts_with(h.measure, 'MORT_') THEN 'mortality'
              WHEN starts_with(h.measure, 'READM_') THEN 'readmission'
              WHEN h.measure = 'Hybrid_HWM' THEN 'hybrid' ELSE 'complication' END AS family,
         CASE WHEN h.comparison LIKE 'Better%' OR h.comparison LIKE 'Fewer%' THEN -1
              WHEN h.comparison LIKE 'Worse%' OR h.comparison LIKE 'More%' THEN 1
              WHEN h.comparison LIKE 'No Different%' OR h.comparison LIKE 'Average%' THEN 0 END AS reported
  FROM quality_intervals h
  JOIN quality_national n USING (revision, measure, period_start, period_end)
  WHERE h.revision IN (DATE '2025-04-30', DATE '2026-05-13', DATE '2026-08-13')
    AND h.cases >= 25 AND h.high_estimate > h.low_estimate AND h.score IS NOT NULL
), precision_sample AS (
  -- Same log-width model as the hip and knee investigation. Never pool
  -- unrelated measures. Exposure is a proxy, not an observed event count.
  SELECT revision AS training, measure, cases * score / 100.0 AS exposure,
         pow(3.92 / ln(high_estimate / low_estimate), 2) AS precision_proxy
  FROM observations
  WHERE family <> 'days' AND low_estimate > 0 AND revision < DATE '2026-08-13'
), rate_fit AS (
  SELECT training, measure, regr_intercept(precision_proxy, exposure) AS a,
         regr_slope(precision_proxy, exposure) AS b
  FROM precision_sample GROUP BY training, measure
),
-- An EDAC score can be negative. Fit the two positive distances to the
-- endpoints separately, since the upper side is often wider. The two
-- predictors are log case count and the signed score in days per 100.
days_sample AS (
  SELECT revision AS training, measure, ln(cases) AS x, score::DOUBLE AS y,
         ln(score - low_estimate) AS lower_z,
         ln(high_estimate - score) AS upper_z
  FROM observations
  WHERE starts_with(measure, 'EDAC_')
    AND revision IN (DATE '2025-04-30', DATE '2026-05-13')
), days_moments AS (
  SELECT training, measure, avg(x) AS mx, avg(y) AS my,
         avg(lower_z) AS ml, avg(upper_z) AS mu,
         var_pop(x) AS xx, var_pop(y) AS yy, covar_pop(x, y) AS xy,
         covar_pop(x, lower_z) AS xl, covar_pop(y, lower_z) AS yl,
         covar_pop(x, upper_z) AS xu, covar_pop(y, upper_z) AS yu
  FROM days_sample GROUP BY training, measure
), days_slopes AS (
  -- Solve the two centered normal equations for each log distance.
  SELECT training, measure, mx, my, ml, mu,
         (xl * yy - yl * xy) / (xx * yy - xy * xy) AS lower_b,
         (yl * xx - xl * xy) / (xx * yy - xy * xy) AS lower_d,
         (xu * yy - yu * xy) / (xx * yy - xy * xy) AS upper_b,
         (yu * xx - xu * xy) / (xx * yy - xy * xy) AS upper_d
  FROM days_moments
), days_fit AS (
  SELECT training, measure,
         ml - lower_b * mx - lower_d * my AS lower_a, lower_b, lower_d,
         mu - upper_b * mx - upper_d * my AS upper_a, upper_b, upper_d
  FROM days_slopes
),
trials AS (
  -- April has no hybrid series. Hybrid readmissions have no August
  -- intervals at all. Missing pairs cannot supply changes or zeroes.
  SELECT * FROM (VALUES
    (0, DATE '2026-05-13', DATE '2026-08-13'),
    (1, DATE '2025-04-30', DATE '2026-08-13'),
    (2, DATE '2025-04-30', DATE '2026-05-13')
  ) AS dates(trial, training, target)
), predicted AS (
  SELECT t.trial, o.*,
         o.score * exp(-1.96 / sqrt(a + b * (cases * score / 100.0))) AS lo,
         o.score * exp( 1.96 / sqrt(a + b * (cases * score / 100.0))) AS hi
  FROM trials t JOIN observations o ON t.target = o.revision
  JOIN rate_fit f ON t.training = f.training AND o.measure = f.measure
  UNION ALL
  SELECT t.trial, o.*,
         o.score - exp(lower_a + lower_b * ln(cases) + lower_d * score) AS lo,
         o.score + exp(upper_a + upper_b * ln(cases) + upper_d * score) AS hi
  FROM trials t JOIN observations o ON t.target = o.revision
  JOIN days_fit d ON t.training = d.training AND o.measure = d.measure
), endpoints AS (
  SELECT p.*, r.rounded,
         CASE WHEN rounded = 1 THEN round(lo, 1) ELSE lo END AS model_low,
         CASE WHEN rounded = 1 THEN round(hi, 1) ELSE hi END AS model_high
  FROM predicted p CROSS JOIN (VALUES (1), (0)) r(rounded)
)
SELECT trial, rounded, revision, source_file, source_row, family, measure, reported,
       score NOT BETWEEN low_estimate AND high_estimate AS outside_interval,
       CASE WHEN high_estimate < reference_value THEN -1
            WHEN low_estimate > reference_value THEN 1 ELSE 0 END AS implied,
       CASE WHEN model_high < reference_value THEN -1
            WHEN model_low > reference_value THEN 1 ELSE 0 END AS modeled
FROM endpoints;

-- The grain here is one label per hospital and measure, never one patient
-- or one unique hospital. Distinct facility counts are checked locally.
CREATE TEMP VIEW withdrawal_replay AS
SELECT trial, rounded, family, measure, count(*) AS labels,
       count_if(reported <> modeled) AS changed,
       count_if(reported = 0 AND modeled = -1) AS better,
       count_if(reported = 0 AND modeled = 1) AS worse,
       count_if(reported <> 0 AND modeled = 0) AS lost,
       count_if(reported * modeled = -1) AS reversed,
       count_if(reported <> 0 AND reported = modeled) AS retained,
       count_if(reported <> implied) AS mismatches,
       count_if(outside_interval) AS outside_count
FROM withdrawal_rows
GROUP BY trial, rounded, family, measure;
