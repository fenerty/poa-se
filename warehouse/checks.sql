-- Each row names a publication blocker. Aggregate every failure before stopping.
SELECT 'missing report key or invalid reporting period' AS problem, count(*) AS failures
FROM reports WHERE report_id IS NULL OR ccn IS NULL OR length(ccn) <> 6 OR days IS NULL OR days <= 0
UNION ALL
SELECT 'CCN counted twice within a cohort', count(*) FROM (
    SELECT file_year,kind,ccn FROM eligible GROUP BY ALL HAVING count(*) > 1
)
UNION ALL
SELECT 'incorrect CMS reporting year', count(*) FROM reports
WHERE year(starts + INTERVAL 3 MONTH) <> file_year
UNION ALL
SELECT 'contradictory indicators', count(*) FROM indicators
WHERE service_loss > n OR net_loss > n OR recovery > service_loss OR recovery + net_loss > n
UNION ALL
SELECT 'national totals disagree with states', count(*) FROM (
    SELECT file_year, kind FROM indicators GROUP BY ALL
    HAVING sum(CASE WHEN region='US' THEN n ELSE -n END) <> 0
        OR sum(CASE WHEN region='US' THEN service_loss ELSE -service_loss END) <> 0
        OR sum(CASE WHEN region='US' THEN net_loss ELSE -net_loss END) <> 0
        OR sum(CASE WHEN region='US' THEN recovery ELSE -recovery END) <> 0
)
UNION ALL
SELECT 'row count or locator mismatch', count(*) FROM (
    SELECT e.file_year FROM editions e LEFT JOIN reports r USING (file_year,source_sha)
    GROUP BY e.file_year,e.source_rows HAVING count(report_id) <> e.source_rows
    OR min(csv_record)<>1 OR max(csv_record)<>e.source_rows OR count(DISTINCT csv_record)<>e.source_rows
);
