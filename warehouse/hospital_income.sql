-- study: income
-- How often did net income rise despite declines in volume and service income?
-- A new claims-linked panel extends Wang et al. (JAMA Health Forum, 2022).
-- Its roster differs from the paper's historical RAND cost report sample.
WITH eligible AS (
    -- One short-term provider number, state, and calendar year per filing.
    SELECT i.year, i.ccn, i.state, i.name, i.report_id, i.worksheet_status,
           i.discharges, f.service_income, f.revenue, f.net_income
    FROM warehouse.inpatient_finance i
    JOIN warehouse.financial_reports f USING (ccn, state, report_id, starts, ends)
    WHERE i.year = f.file_year AND i.year BETWEEN 2016 AND 2020
      AND i.fiscal_status = 'aligned' AND f.kind = 'STH' AND f.disposition = 'Included'
      AND f.revenue > 0 AND f.service_income IS NOT NULL AND f.net_income IS NOT NULL
      AND i.discharges IS NOT NULL
), continuous AS (
    -- Keep the same providers throughout. Facilities or ownership can change.
    SELECT ccn, state FROM eligible GROUP BY ccn, state
    HAVING count(*) = 5 AND count(DISTINCT year) = 5
), paired AS (
    SELECT b.year, b.ccn, a.discharges AS prior_stays, b.discharges AS stays,
           100.0 * a.service_income / a.revenue AS prior_margin,
           100.0 * b.service_income / b.revenue AS margin,
           b.discharges < a.discharges AND b.service_income < a.service_income AS both_fell,
           b.net_income - a.net_income AS change_net_income,
           b.worksheet_status = 'exact' AS current_exact,
           a.worksheet_status = 'exact' AND b.worksheet_status = 'exact' AS both_exact,
           z.amount AS funding
    FROM eligible a JOIN eligible b USING (ccn, state)
    JOIN continuous USING (ccn, state)
    -- Pandemic funding is reported separately on G-3 in the 2020 file.
    -- A missing amount or an unmatched report stays unknown.
    LEFT JOIN warehouse.financial_cells z
      ON b.year = 2020 AND b.worksheet_status = 'exact' AND b.report_id = z.report
     AND z.edition = 'hcris-2020' AND z.worksheet = 'G3'
     AND z.line = '02450' AND z.col = '001'
    WHERE b.year = a.year + 1
), comparisons AS (
    -- The optional restriction checks worksheet IDs at BOTH ends of each
    -- transition. The restricted group's membership can vary by transition.
    SELECT p.*, s.exact_only, both_fell AND change_net_income > 0 AS higher
    FROM paired p CROSS JOIN (VALUES (0), (1)) s(exact_only)
    WHERE s.exact_only = 0 OR both_exact
)
-- Average the individual hospital margins, giving each provider one vote.
-- Funding comparisons use a nested subset. Amounts are not causal effects.
SELECT year, exact_only, count(*) AS providers, sum(prior_stays) AS prior_stays,
       sum(stays) AS stays, round(avg(prior_margin), 3) AS prior_margin_pct,
       round(avg(margin), 3) AS margin_pct,
       round(avg(margin - prior_margin), 3) AS change_points,
       count_if(both_fell) AS both_declined,
       count_if(higher) AS higher_net_income,
       round(100.0 * count_if(higher) / nullif(count_if(both_fell), 0), 3) AS share_pct,
       CASE WHEN year = 2020 THEN count_if(higher AND current_exact) END AS same_report,
       CASE WHEN year = 2020 THEN count_if(higher AND funding IS NOT NULL) END AS line_recorded,
       CASE WHEN year = 2020 THEN count_if(higher AND funding > 0) END AS positive_funding,
       CASE WHEN year = 2020 THEN count_if(higher AND funding >= change_net_income) END AS funding_at_least_increase
FROM comparisons
GROUP BY year, exact_only
ORDER BY year, exact_only;

-- study: funding
-- Which 2020 reports show higher net income despite both declines?
-- Use the same five-year inclusion rules as the preceding comparison.
WITH eligible AS (
    -- One short-term provider number, state, and calendar year per filing.
    SELECT i.year, i.ccn, i.state, i.name, i.report_id, i.worksheet_status,
           i.discharges, f.service_income, f.revenue, f.net_income
    FROM warehouse.inpatient_finance i
    JOIN warehouse.financial_reports f USING (ccn, state, report_id, starts, ends)
    WHERE i.year = f.file_year AND i.year BETWEEN 2016 AND 2020
      AND i.fiscal_status = 'aligned' AND f.kind = 'STH' AND f.disposition = 'Included'
      AND f.revenue > 0 AND f.service_income IS NOT NULL AND f.net_income IS NOT NULL
      AND i.discharges IS NOT NULL
), continuous AS (
    -- Keep the same providers throughout. Facilities or ownership can change.
    SELECT ccn, state FROM eligible GROUP BY ccn, state
    HAVING count(*) = 5 AND count(DISTINCT year) = 5
)
SELECT b.ccn, b.name, b.state, a.report_id AS prior_report_id, b.report_id,
       a.discharges AS prior_stays, b.discharges AS stays,
       a.service_income AS prior_service_income, b.service_income,
       a.net_income AS prior_net_income, b.net_income,
       b.net_income - a.net_income AS change_net_income,
       a.worksheet_status AS prior_worksheet_status, b.worksheet_status,
       z.amount AS funding, z.source_row
FROM eligible a JOIN eligible b USING (ccn, state)
JOIN continuous USING (ccn, state)
-- Only the matching report's numeric G-3 worksheet can supply funding.
-- Trace source_row in HOSP10_2020_nmrc.csv. This line includes multiple
-- types of pandemic support. No amount is inferred for missing entries.
LEFT JOIN warehouse.financial_cells z
  ON b.worksheet_status = 'exact' AND b.report_id = z.report
 AND z.edition = 'hcris-2020' AND z.worksheet = 'G3'
 AND z.line = '02450' AND z.col = '001'
WHERE a.year = 2019 AND b.year = 2020
  AND b.discharges < a.discharges AND b.service_income < a.service_income
  AND b.net_income > a.net_income
ORDER BY b.ccn;
