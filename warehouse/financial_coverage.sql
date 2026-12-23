-- Read-only assessment of one Atlas release and one national statement extract.
-- Supply atlas_reports and statement_reports as DuckDB views. Never use this
-- comparison to replace a filed amount or to infer that two IDs are equivalent.
WITH a AS (
    SELECT file_year, ccn, starts, ends, report_id, csv_record, disposition,
           revenue, expense, service_income, net_income,
           count(*) OVER (PARTITION BY file_year, ccn, starts, ends) AS candidates
    FROM atlas_reports
), s AS (
    SELECT year AS file_year, ccn, "begin" AS starts, "end" AS ends,
           report, rpt_row, net, expenses, service, income,
           count(*) OVER (PARTITION BY year, ccn, "begin", "end") AS candidates
    FROM statement_reports
), paired AS (
    SELECT coalesce(a.file_year,s.file_year) AS file_year, coalesce(a.ccn,s.ccn) AS ccn,
           coalesce(a.starts,s.starts) AS starts, coalesce(a.ends,s.ends) AS ends,
           a.report_id AS atlas_id, a.csv_record, s.report AS statement_id, s.rpt_row,
           a.disposition, a.revenue, s.net, a.expense, s.expenses,
           a.service_income, s.service, a.net_income, s.income,
           CASE WHEN a.candidates > 1 OR s.candidates > 1 THEN 'ambiguous'
                WHEN a.candidates IS NULL THEN 'statement_only'
                WHEN s.candidates IS NULL THEN 'atlas_only'
                WHEN a.report_id = s.report THEN 'same_id'
                ELSE 'different_id' END AS pairing
    FROM a FULL OUTER JOIN s
      ON a.file_year = s.file_year
     AND a.starts = s.starts AND a.ends = s.ends
     -- Null out only the join key for ties. The original CCNs remain visible.
     AND CASE WHEN a.candidates = 1 THEN a.ccn END =
         CASE WHEN s.candidates = 1 THEN s.ccn END
)
SELECT *,
    CASE WHEN pairing IN ('same_id', 'different_id') THEN
       revenue IS DISTINCT FROM net OR expense IS DISTINCT FROM expenses
       OR service_income IS DISTINCT FROM service END AS service_fields_differ,
    CASE WHEN pairing IN ('same_id', 'different_id') THEN
       net_income IS DISTINCT FROM income END AS net_income_differs
FROM paired
