-- Public analytical interfaces, recreated at attach time. Both archives use
-- the same worksheet key. Historical coverage is limited to the paper sample.
CREATE VIEW financial_observations AS
SELECT * FROM financial_cells
UNION ALL BY NAME
SELECT * FROM financial_history;

-- One row per summary, including excluded rows. A candidate from a different
-- edition can appear beside a summary but must never supply its source cells.
-- Use exact_edition + report_id to drill into financial_observations.
CREATE VIEW financial_lineage AS
SELECT a.*, p.csv_row, p.pairing, p.decision, p.statement_id AS candidate_id,
       p.edition AS candidate_edition, p.service_fields_differ, p.net_income_differs,
       CASE WHEN p.decision = 'exact' THEN p.edition END AS exact_edition,
       CASE WHEN p.decision = 'exact' THEN p.rpt_member END AS rpt_member,
       CASE WHEN p.decision = 'exact' THEN p.rpt_row END AS rpt_row
FROM financial_reports a
LEFT JOIN financial_pairs p ON a.file_year = p.file_year AND a.report_id = p.atlas_id;

-- This is a dependency index, never a financial fact table. Each row identifies
-- an input to one output. Summing amounts AFTER joining this one-to-many index
-- would double-count a report that supports both state and national dashboards.
-- Summary IDs are scoped to their file year within this Atlas release.
CREATE VIEW financial_uses AS
WITH eligible AS (
    SELECT file_year, report_id, state, kind FROM financial_reports
    WHERE disposition = 'Included'
)
SELECT 'atlas' AS family, file_year::VARCHAR AS edition, report_id AS report,
       'dashboard' AS product, region || '/' || kind AS output_key
FROM eligible CROSS JOIN LATERAL (VALUES (state), ('US')) g(region)
UNION ALL
SELECT 'atlas', file_year::VARCHAR, report_id, 'comparison', state || '/' || kind
FROM eligible
UNION ALL
SELECT 'statement', p.edition, p.statement_id, 'comparison', a.state || '/' || a.kind
FROM eligible a JOIN financial_pairs p ON a.file_year = p.file_year AND a.report_id = p.atlas_id
WHERE p.decision IN ('exact','compare_only')
UNION ALL
SELECT 'atlas', '2022', atlas_id, 'ranking', rank::VARCHAR FROM financial_ranking
UNION ALL
SELECT 'statement', p.edition, r.statement_id, 'ranking', r.rank::VARCHAR
FROM financial_ranking r JOIN financial_pairs p
  ON p.file_year = 2022 AND p.atlas_id = r.atlas_id AND p.statement_id = r.statement_id
UNION ALL
SELECT 'atlas', '2022', a.report_id, 'maine', m.scenario
FROM eligible a CROSS JOIN financial_maine m
WHERE a.file_year = 2022 AND a.state = 'ME' AND a.kind = 'STH'
  AND (m.scenario <> 'omit_report' OR a.report_id <> m.report)
UNION ALL
SELECT 'statement', p.edition, p.statement_id, 'maine', m.scenario
FROM financial_maine m JOIN financial_pairs p ON p.atlas_id = m.report AND p.file_year = 2022
WHERE m.scenario = 'count_once' AND p.decision = 'exact'
UNION ALL
SELECT 'statement', edition, report, 'replication', exhibit_row::VARCHAR
FROM financial_replication;
