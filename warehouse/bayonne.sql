-- study: groups
-- Which hospital had the highest average charge for each type of stay?
-- FY2011 covers the 100 most common diagnosis-related groups (DRGs).
-- CMS discloses provider groups with at least 11 stays. Absence is unknown.
WITH ranked AS (
    -- Keep every reporting provider in the ranking. Ties share a rank.
    SELECT ccn, drg, drg_desc, discharges, avg_charge, avg_total, avg_medicare, source_row,
           count(*) OVER (PARTITION BY drg) AS reporting_providers,
           rank() OVER (PARTITION BY drg ORDER BY avg_charge DESC) AS charge_rank,
           rank() OVER (PARTITION BY drg ORDER BY avg_total DESC) AS total_rank,
           rank() OVER (PARTITION BY drg ORDER BY avg_medicare DESC) AS medicare_rank
    FROM warehouse.claims_legacy_service
    WHERE fiscal_year = 2011
), bayonne AS (
    -- Compute the three lead counts across ALL disclosed Bayonne groups
    -- before choosing one diagnosis. Round dollars only after ranking.
    SELECT drg, drg_desc, discharges, reporting_providers,
           charge_rank, total_rank, medicare_rank,
           round(avg_charge, 2) AS charge_usd,
           round(avg_total, 2) AS total_usd,
           round(avg_medicare, 2) AS medicare_usd,
           round(avg_charge / avg_total, 2) AS times_total,
           round(avg_charge / avg_medicare, 2) AS times_medicare,
           count(*) OVER () AS disclosed_groups,
           count_if(charge_rank = 1) OVER () AS first_charges,
           count_if(total_rank = 1) OVER () AS first_total,
           count_if(medicare_rank = 1) OVER () AS first_medicare,
           -- Keep the same diagnoses where Bayonne billed the most. A lower
           -- rank can still put a payment in the upper half of its own group.
           count_if(charge_rank = 1 AND 2 * total_rank <= reporting_providers)
               OVER () AS high_total,
           count_if(charge_rank = 1 AND 2 * medicare_rank <= reporting_providers)
               OVER () AS high_medicare,
           source_row
    FROM ranked
    WHERE ccn = '310025'
)
SELECT * FROM bayonne ORDER BY drg;

-- study: timeline
-- Did high charges coincide with high patient-service income?
-- A separate calendar-year follow-up uses the complete Original Medicare
-- inpatient provider totals. Total payments include the patient's share.
WITH national AS (
    SELECT year, ccn, state, name, discharges, charges, total_payment, medicare,
           charges / total_payment AS ratio,
           count(*) OVER (PARTITION BY year) AS peers_including_self,
           rank() OVER (PARTITION BY year ORDER BY charges / total_payment DESC) AS ratio_rank,
           starts, ends, report_id, fiscal_status, worksheet_status, source_row
    FROM warehouse.inpatient_finance
    WHERE total_payment > 0 AND charges IS NOT NULL
)
-- Pair the all-payer filing only AFTER ranking the claims population.
-- Compare the two series separately. They cover different services and payers.
SELECT n.year, n.ccn, n.name, n.ratio_rank, n.peers_including_self,
       round(n.ratio, 2) AS charge_to_total, n.discharges, n.charges,
       n.total_payment, n.medicare, n.starts, n.ends, n.report_id,
       f.revenue AS net_patient_revenue, f.expense, f.service_income,
       f.net_income, n.worksheet_status, n.source_row, f.csv_record
FROM national n
JOIN warehouse.financial_reports f USING (ccn, state, report_id, starts, ends)
WHERE n.ccn = '310025' AND n.fiscal_status = 'aligned'
  AND n.year = f.file_year AND f.disposition = 'Included'
ORDER BY n.year;

-- study: filings
-- Can we rebuild the financial results from the reported worksheet lines?
-- The 2011 calendar report overlaps FY2011 claims for nine months. Keep
-- this calculation separate from the FY2011 diagnosis-group rankings.
WITH g3 AS (
    -- Read one numeric record per report, line, and column. The build
    -- checks uniqueness and reconciles both calculations to the summary.
    SELECT report, member AS numeric_member,
           max(amount) FILTER (WHERE line = '00100') AS gross,
           max(amount) FILTER (WHERE line = '00200') AS deductions,
           max(amount) FILTER (WHERE line = '00300') AS revenue,
           max(amount) FILTER (WHERE line = '00400') AS expense,
           max(amount) FILTER (WHERE line = '00500') AS patient_service_income,
           max(source_row) FILTER (WHERE line = '00500') AS source_row,
           max(amount) FILTER (WHERE line = '02900') AS net_income
    FROM warehouse.financial_cells
    WHERE ((edition = 'hcris-2011' AND report = '811001')
        OR (edition = 'hcris-2024' AND report = '811731'))
      AND worksheet = 'G3' AND col = '001'
    GROUP BY report, member
)
SELECT f.file_year, f.ccn, f.hospital, f.starts, f.ends, f.report_id,
       g.gross, g.deductions, g.revenue, g.expense, g.patient_service_income, g.net_income,
       g.gross - g.deductions AS calculated_revenue,
       g.revenue - g.expense AS calculated_service_income,
       g.numeric_member, g.source_row, f.csv_record
FROM g3 g JOIN warehouse.financial_reports f ON g.report = f.report_id
WHERE f.ccn = '310025' AND f.file_year IN (2011, 2024)
ORDER BY f.file_year;

-- study: forefront
-- What changes when the denominator includes only the Medicare portion?
-- Health Affairs Forefront (2013). Reproduce selected descriptive statistics.
-- Weight each disclosed group's ratio by the number of discharges. The
-- Medicare-only payment field became available after the article appeared.
WITH ratios AS (
    SELECT ccn, discharges, avg_charge / avg_total AS ratio,
           avg_charge / avg_medicare AS medicare_ratio
    FROM warehouse.claims_legacy_service
    WHERE fiscal_year = 2011
), hospitals AS (
    SELECT ccn, sum(discharges) AS n, sum(discharges * ratio) AS weighted_sum,
           sum(discharges * ratio * ratio) AS squared_sum,
           sum(discharges * medicare_ratio) / sum(discharges) AS medicare_only
    FROM ratios GROUP BY ccn
)
SELECT count(*) AS hospitals, sum(n) AS stays,
       round(sum(weighted_sum) / sum(n), 2) AS mean_ratio,
       round(sqrt(sum(squared_sum) / sum(n) - pow(sum(weighted_sum) / sum(n), 2)), 2) AS sd,
       round(min(weighted_sum / n), 2) AS low, round(max(weighted_sum / n), 2) AS high,
       count_if(weighted_sum / n < 1) AS below_one,
       count_if(medicare_only < 1) AS below_one_medicare
FROM hospitals;
