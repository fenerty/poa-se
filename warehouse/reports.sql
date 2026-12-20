-- The raw file is a snapshot. A report number is unique inside an edition.
-- Keep identifiers as text and preserve actual dates, including short periods.
CREATE TABLE reports AS
WITH normalized AS (
    SELECT file_year, source_sha, csv_record, rpt_rec_num AS report_id,
           "Provider CCN" AS ccn, "Hospital Name" AS hospital, City AS city,
           "State Code" AS state, "Zip Code" AS zip, County AS county,
           "CCN Facility Type" AS kind, "Type of Control" AS control,
           "Rural Versus Urban" AS rural_urban,
           strptime("Fiscal Year Begin Date", '%m/%d/%Y')::DATE AS starts,
           strptime("Fiscal Year End Date", '%m/%d/%Y')::DATE AS ends,
           "Net Patient Revenue"::BIGINT AS revenue,
           "Less Total Operating Expense"::BIGINT AS expense,
           "Net Income from Service to Patients"::BIGINT AS service_income,
           "Total Other Income"::BIGINT AS other_income,
           "Total Other Expenses"::BIGINT AS other_expense,
           "Net Income"::BIGINT AS net_income,
           "Cost of Charity Care"::BIGINT AS charity_cost,
           "Cost of Uncompensated Care"::BIGINT AS uncompensated_cost,
           "Number of Beds"::INTEGER AS beds
    FROM landing
), dated AS (
    SELECT *, ends - starts + 1 AS days,
           coalesce(state IN (SELECT code FROM jurisdictions), false) AS domestic
    FROM normalized
), candidates AS (
    SELECT *, count(*) FILTER (WHERE days IN (365,366) AND domestic)
             OVER (PARTITION BY file_year, kind, ccn) AS full_reports
    FROM dated
)
SELECT *, CASE
    WHEN kind IS NULL OR kind NOT IN ('STH','CAH') THEN 'Other hospital type'
    WHEN NOT domestic THEN 'Outside 50 states and DC'
    WHEN days NOT IN (365,366) THEN 'Nonstandard duration'
    WHEN full_reports <> 1 THEN 'Multiple full reports'
    WHEN revenue IS NULL OR revenue <= 0 THEN 'Missing or nonpositive revenue'
    WHEN net_income IS NULL OR expense IS NULL OR service_income IS NULL THEN 'Incomplete income statement'
    WHEN revenue - expense <> service_income THEN 'Service income mismatch'
    ELSE 'Included' END AS disposition
FROM candidates;

ALTER TABLE reports ADD PRIMARY KEY (file_year, report_id);
CREATE VIEW eligible AS SELECT * FROM reports WHERE disposition = 'Included';
CREATE TABLE indicators AS
SELECT file_year, kind, coalesce(state,'US') AS region,
       count(*) AS n,
       count(*) FILTER (WHERE service_income < 0) AS service_loss,
       count(*) FILTER (WHERE net_income < 0) AS net_loss,
       count(*) FILTER (WHERE service_income < 0 AND net_income > 0) AS recovery
FROM eligible
GROUP BY GROUPING SETS ((file_year,kind,state), (file_year,kind));
