-- Inputs: the selected summary, period links, statements, worksheet cells
-- and the ten reviewed ranking rows. The Atlas determines membership once.
-- Do not filter the Atlas by worksheet ID, by signal, or by publication.
CREATE TEMP TABLE gold_cohort AS
SELECT a.file_year, a.kind, a.state, a.ccn, a.report_id, a.starts, a.ends,
       a.revenue, a.expense, a.service_income, a.net_income,
       p.edition, p.statement_id, p.pairing, p.service_fields_differ,
       p.net, p.expenses, p.service
FROM financial_reports a
LEFT JOIN financial_pairs p ON a.report_id = p.atlas_id AND a.file_year = p.file_year
    AND a.ccn = p.ccn AND a.starts = p.starts AND a.ends = p.ends
WHERE a.disposition = 'Included';

-- Dollar totals remain integers. Ratios are fractions of revenue. Sum before
-- dividing, even when the test changes a single report's denominator.
CREATE TEMP MACRO gold_margin(income_sum, revenue_sum) AS
    (income_sum / nullif(revenue_sum, 0));

CREATE TABLE financial_dashboard AS
SELECT file_year, kind, coalesce(state, 'US') AS region,
       count(*) AS reports, count_if(pairing = 'same_id')::BIGINT AS same_id,
       count_if(pairing = 'different_id')::BIGINT AS different_id,
       count_if(service_income < 0)::BIGINT AS service_losses,
       count_if(net_income < 0)::BIGINT AS net_losses,
       sum(revenue)::BIGINT AS revenue, sum(expense)::BIGINT AS expense,
       sum(service_income)::BIGINT AS service_income, sum(net_income)::BIGINT AS net_income,
       gold_margin(sum(service_income), sum(revenue)) AS pooled_margin
FROM gold_cohort
GROUP BY GROUPING SETS ((file_year, kind, state), (file_year, kind));

-- A separate comparison of two observations of the same periods. The
-- builder requires complete, one-to-one coverage and both income identities.
-- A strict sign reversal excludes a zero on either side.
CREATE TABLE financial_comparisons AS
WITH counterpart AS (
    SELECT file_year, kind, state AS region, count_if(service_fields_differ)::BIGINT AS changed,
           sum(net)::BIGINT AS statement_revenue, sum(service)::BIGINT AS statement_service_income
    FROM gold_cohort GROUP BY file_year, kind, state
)
SELECT file_year, kind, region, d.reports, d.different_id, c.changed,
       d.revenue AS atlas_revenue, d.service_income AS atlas_service_income,
       d.pooled_margin AS atlas_margin, c.statement_revenue, c.statement_service_income,
       gold_margin(c.statement_service_income, c.statement_revenue) AS statement_margin,
       (d.service_income > 0 AND c.statement_service_income < 0)
         OR (d.service_income < 0 AND c.statement_service_income > 0) AS reversal
FROM financial_dashboard d JOIN counterpart c USING (file_year, kind, region);

-- This calculation uses only the two inpatient cells. Their column 3 copies
-- and G-2 total lines must never be added to the subtotal. Require one row
-- at each coordinate in the exact same edition, report and numeric member.
CREATE TEMP TABLE gold_subtotal AS
SELECT c.report, c.amount AS repeated, c.source_row AS first_row, d.source_row AS second_row
FROM gold_cohort a
JOIN financial_cells c ON c.edition = a.edition AND c.report = a.report_id
JOIN financial_cells d ON d.edition = c.edition AND d.report = c.report AND d.member = c.member
WHERE a.pairing = 'same_id' AND a.ccn = '200033' AND a.report_id = '800403'
  AND a.state = 'ME' AND a.kind = 'STH' AND a.file_year = 2022
  AND c.worksheet = 'G2' AND d.worksheet = 'G2' AND c.col = '001' AND d.col = '001'
  AND c.line = '01800' AND d.line = '02702'
  AND c.amount > 0 AND c.amount = d.amount;

-- Keep the original filing and both sensitivities separate. With deductions
-- and expenses held fixed, the reduction passes through income exactly once.
CREATE TABLE financial_maine AS
WITH cases AS (
    SELECT scenario, a.revenue, a.expense, a.service_income, s.*,
           CASE WHEN scenario = 'count_once' AND a.report_id = s.report
                THEN s.repeated ELSE 0 END AS reduction
    FROM gold_cohort a CROSS JOIN gold_subtotal s
    CROSS JOIN (VALUES ('as_filed'), ('count_once'), ('omit_report')) cases(scenario)
    WHERE a.state = 'ME' AND a.kind = 'STH' AND a.file_year = 2022
      AND NOT (scenario = 'omit_report' AND a.report_id = s.report)
)
SELECT scenario, count(*) AS reports, sum(revenue - reduction)::BIGINT AS revenue,
       sum(expense)::BIGINT AS expense, sum(service_income - reduction)::BIGINT AS service_income,
       count_if(service_income - reduction < 0)::BIGINT AS service_losses,
       gold_margin(sum(service_income - reduction), sum(revenue - reduction)) AS pooled_margin,
       report, repeated, first_row, second_row
FROM cases GROUP BY scenario, report, repeated, first_row, second_row;

-- The ranking is a publication comparison, independent of eligibility.
-- Revenue must be unique nationally before checking the reviewed identity.
-- csv_record excludes the header. summary_row includes it. Dates refer to
-- Medicare records only. State fiscal-year tables cover the two leaders.
CREATE TABLE financial_ranking AS
WITH candidates AS (
    SELECT *, count(*) OVER (PARTITION BY revenue) AS hits
    FROM financial_reports WHERE file_year = 2022
)
SELECT r.rank, r.publisher_id, r.ccn, r.label, r.published_revenue, r.state_revenue,
       p.atlas_id, p.statement_id, p.starts, p.ends, p.csv_record, p.rpt_row,
       r.summary_row, r.discharges, r.beds, r.state_b_page, r.state_a_page
FROM gold_publication r
JOIN candidates a ON a.revenue = r.published_revenue AND a.hits = 1
JOIN financial_pairs p ON a.file_year = p.file_year AND a.report_id = p.atlas_id
    AND a.ccn = p.ccn AND a.starts = p.starts AND a.ends = p.ends
WHERE a.ccn = r.ccn AND a.report_id = r.summary_id AND a.csv_record + 1 = r.summary_row
  AND a.beds = r.beds AND a.state = 'ME' AND p.statement_id = r.worksheet_id
  AND p.csv_record = a.csv_record AND p.net = r.published_revenue
  AND p.pairing IN ('same_id', 'different_id');
