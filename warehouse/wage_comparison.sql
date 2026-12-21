-- Use the complete inventory, including one-sided reports and missing cells.
-- Never choose between two reports for one provider and period. Preserve every
-- candidate as an individual exception, even on the unique side of a tie.
CREATE TABLE wage_comparisons AS
WITH counts AS (
    SELECT *, count(*) FILTER (vintage='early') OVER period_key AS n_early,
              count(*) FILTER (vintage='current') OVER period_key AS n_latest
    FROM wage_reports WHERE year=2023
    WINDOW period_key AS (PARTITION BY ccn, first_day, last_day)
), paired_scope AS (
    SELECT *, CASE WHEN n_early>1 OR n_latest>1 THEN vintage ELSE 'single' END AS pair_slot
    FROM counts
), aligned AS (
    SELECT ccn, first_day, last_day, n_early, n_latest,
        CASE WHEN n_early>1 OR n_latest>1 THEN 'ambiguous'
             WHEN n_early=0 THEN 'latest_only'
             WHEN n_latest=0 THEN 'early_only' ELSE 'paired' END AS match,
        a.edition AS early_edition, b.edition AS latest_edition,
        a.report AS early_report, b.report AS latest_report,
        a.benefits AS early_amount, b.benefits AS latest_amount,
        a.report<>b.report AS new_id,
        a.status=b.status AND a.receipt=b.receipt AS same_metadata,
        b.benefits-a.benefits AS delta
    FROM (SELECT * FROM paired_scope WHERE vintage='early') a
    FULL OUTER JOIN (SELECT * FROM paired_scope WHERE vintage='current') b
    USING (ccn, first_day, last_day, n_early, n_latest, pair_slot)
)
SELECT *, match='paired' AND new_id AND same_metadata AS reissued
FROM aligned;
