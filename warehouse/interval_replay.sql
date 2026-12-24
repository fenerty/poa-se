-- What if precision still tracked caseload as it did before the withdrawal?
-- This is an empirical sensitivity test, never an official hospital rating.
-- It uses no patient data and never infers counts for small hospitals.
CREATE TEMP VIEW interval_replay AS
WITH observations AS (
  SELECT h.revision, h.source_row, h.score, h.cases, h.comparison,
         h.low_estimate, h.high_estimate, n.national_rate,
         -- A risk-standardized score times volume is an exposure proxy.
         -- It is NOT the count of complications.
         h.cases * h.score / 100.0 AS exposure,
         ln(h.high_estimate / h.low_estimate) AS log_span,
         -- On a log scale, an approximately symmetric 95% interval
         -- spans 2 x 1.96 standard errors. Use its inverse variance.
         pow(3.92 / log_span, 2) AS precision_proxy,
         lag(log_span) OVER (PARTITION BY h.revision ORDER BY h.source_row) AS previous_span,
         CASE WHEN h.high_estimate < n.national_rate THEN 'better'
              WHEN h.low_estimate > n.national_rate THEN 'worse'
              ELSE 'same' END AS reproduced,
         CASE WHEN h.comparison LIKE 'Better%' THEN 'better'
              WHEN h.comparison LIKE 'Worse%' THEN 'worse'
              WHEN h.comparison LIKE 'No Different%' THEN 'same' END AS reported
  FROM quality_intervals h
  JOIN quality_national n USING (revision, measure, period_start, period_end)
  WHERE h.measure = 'COMP_HIP_KNEE' AND h.cases >= 25 AND h.score > 0
    AND h.high_estimate > h.low_estimate AND h.low_estimate > 0
    AND h.revision IN ('2025-04-30','2026-05-13','2026-08-13')
), fits AS (
  -- Fit each edition separately. Never train August predictions on
  -- the August intervals. Its own fit measures the break in the pattern.
  SELECT revision, count(*) AS n,
         regr_intercept(precision_proxy, exposure) AS a,
         regr_slope(precision_proxy, exposure) AS b,
         regr_r2(precision_proxy, exposure) AS r2,
         corr(log_span, previous_span) AS adjacent
  FROM observations GROUP BY revision
), trials AS (
  -- The third pairing is a historical check. Its two windows overlap.
  SELECT * FROM (VALUES
    (0, DATE '2026-05-13', DATE '2026-08-13'),
    (1, DATE '2025-04-30', DATE '2026-08-13'),
    (2, DATE '2025-04-30', DATE '2026-05-13')
  ) AS dates(trial, training, target)
), estimates AS (
  SELECT t.trial, o.*, f.n AS train_n, f.a, f.b, f.r2 AS train_r2,
         g.r2 AS target_r2, f.adjacent AS train_adjacent, g.adjacent AS target_adjacent,
         -- Keep the published rate and case count. Change only the
         -- estimated half-width on the log scale.
         1.96 / sqrt(f.a + f.b * o.exposure) AS radius
  FROM trials t
  JOIN fits f ON t.training = f.revision
  JOIN fits g ON t.target = g.revision
  JOIN observations o ON t.target = o.revision
), endpoints AS (
  SELECT e.*, r.rounded,
         score * exp(-radius) AS lo, score * exp(radius) AS hi,
         -- The CMS notebook's QA example rounds fractional probabilities
         -- to three decimals, equivalent to one decimal percentage point.
         CASE WHEN r.rounded = 1 THEN round(lo, 1) ELSE lo END AS lower_used,
         CASE WHEN r.rounded = 1 THEN round(hi, 1) ELSE hi END AS upper_used
  FROM estimates e CROSS JOIN (VALUES (0),(1)) r(rounded)
), compared AS (
  SELECT *, CASE WHEN upper_used < national_rate THEN 'better'
                 WHEN lower_used > national_rate THEN 'worse'
                 ELSE 'same' END AS scenario
  FROM endpoints
)
SELECT trial, rounded, count(*) AS hospitals, max(national_rate) AS national,
       count_if(reproduced IS DISTINCT FROM reported) AS rule_misses,
       count_if(reported <> scenario) AS different,
       count_if(reported = 'better') AS prior_better,
       count_if(reported = 'worse') AS prior_worse,
       count_if(scenario = 'better') AS new_better,
       count_if(scenario = 'worse') AS new_worse,
       count_if(reported = 'same' AND scenario = 'better') AS gained_better,
       count_if(reported = 'same' AND scenario = 'worse') AS gained_worse,
       count_if(reported <> 'same' AND scenario = 'same') AS lost,
       count_if(reported <> 'same' AND scenario = reported) AS retained,
       count_if(reported <> 'same' AND scenario <> 'same' AND scenario <> reported) AS reversals,
       count_if(reported <> scenario AND cases >= 200) AS large_changes,
       count_if(cases >= 200) AS large_hospitals,
       max(train_n) AS train_n, round(max(train_r2), 5) AS train_r2,
       round(max(target_r2), 5) AS target_r2, round(max(a), 6) AS intercept,
       round(max(b), 6) AS slope, round(max(train_adjacent), 3) AS train_adjacent,
       round(max(target_adjacent), 3) AS target_adjacent
FROM compared GROUP BY trial, rounded;
