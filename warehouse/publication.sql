-- Retain the publisher's hospital-period grain. File year is a source attribute.
-- Multiple reports for a CCN and period fail validation before this join.
CREATE TABLE publication AS
SELECT p.*, s.report, s.file_year, s.rpt_row, s.screen_status, s.previous_signals,
       s.net AS cms_revenue, s.expenses AS cms_expenses, s.income AS cms_income,
       s.charges AS cms_charges,
       CASE WHEN s.report IS NULL THEN 'no_period'
            WHEN p.state <> s.state OR s.state IS NULL THEN 'state_conflict'
            ELSE 'linked' END AS period_status,
       CASE WHEN s.report IS NULL OR p.state IS DISTINCT FROM s.state THEN 'unlinked'
            WHEN p.revenue_marker IS NOT NULL THEN p.revenue_marker
            WHEN s.net IS NULL THEN 'cms_missing'
            WHEN p.revenue = s.net THEN 'exact' ELSE 'different' END AS revenue_check,
       CASE WHEN s.report IS NULL OR p.state IS DISTINCT FROM s.state THEN 'unlinked'
            WHEN p.income_marker IS NOT NULL THEN p.income_marker
            WHEN s.income IS NULL THEN 'cms_missing'
            WHEN p.income = s.income THEN 'exact' ELSE 'different' END AS income_check
FROM published p LEFT JOIN screened s
  ON s.ccn = p.ccn AND s.period_start = p.period_start AND s.period_end = p.period_end;

-- No sum of these nominal values is a published national estimate.
CREATE VIEW annual AS
SELECT fiscal_year, count(*) AS records, count(report) AS linked,
       count_if(income_check='exact') AS income_exact,
       count_if(revenue_check='exact') AS revenue_exact,
       count_if(income_check='exact' AND revenue_check='exact'
                AND expenses=cms_expenses AND charges=cms_charges) AS four_exact,
       count_if(revenue_marker='invalid' AND income IS NOT NULL) AS retained,
       count_if(revenue_marker='invalid' AND income_check='exact') AS retained_exact,
       count_if(screen_status='review') AS review,
       sum(income)::BIGINT AS check_income, sum(revenue)::BIGINT AS check_revenue
FROM publication GROUP BY fiscal_year;
