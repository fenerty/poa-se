-- Each table keeps its source grain. The caller supplies the two Parquet
-- projections, Medicare parents, reviewed member names and coverage view.
-- The annual summary drives dashboard eligibility, even on a failed match.
CREATE TABLE financial_reports AS SELECT * FROM atlas_reports;

-- Match the exact report header in the selected archive. A year alone would
-- admit the earlier FY2023 edition as well. Python checks for any loss.
CREATE TABLE financial_statements AS
SELECT s.* EXCLUDE (cells), f.edition
FROM statement_reports s
JOIN filings f ON s.year = f.year AND s.report = f.report AND s.ccn = f.ccn
    AND s."begin" = f.first_day AND s."end" = f.last_day
    AND s.rpt_row = f.rpt_row AND s.status = f.status
    AND s.processed IS NOT DISTINCT FROM f.processed
JOIN editions e ON e.edition = f.edition AND e.year = f.year
WHERE e.vintage = 'current' AND f.vintage = 'current';

-- financial_coverage.sql emits each conflicting candidate on a separate row.
-- Mark the single entry on the opposite side of a tie as ambiguous too.
-- Comparing distinct IDs is permitted, borrowing another report's cells is not.
CREATE TABLE financial_pairs AS
WITH marked AS (
    SELECT * REPLACE (
        CASE WHEN bool_or(pairing = 'ambiguous') OVER
                  (PARTITION BY file_year, ccn, starts, ends)
             THEN 'ambiguous' ELSE pairing END AS pairing)
    FROM financial_coverage
)
SELECT p.*, s.edition,
       CASE p.pairing WHEN 'same_id' THEN 'exact'
                      WHEN 'different_id' THEN 'compare_only'
                      WHEN 'ambiguous' THEN 'ambiguous'
                      ELSE 'unmatched' END AS decision,
       -- csv_record counts data records. csv_row includes the header. RPT
       -- has no header and already uses one-based physical record numbers.
       a.source_sha, p.csv_record + 1 AS csv_row,
       e.rpt AS rpt_member, e.sha256 AS statement_sha
FROM marked p
LEFT JOIN financial_reports a ON p.file_year = a.file_year AND p.atlas_id = a.report_id
LEFT JOIN financial_statements s ON p.file_year = s.year AND p.statement_id = s.report
LEFT JOIN editions e ON e.edition = s.edition;

-- The statement extractor preserves each selected coordinate as
-- "G2/02702/001": [value, source_row]. Keep the leading zeros and sublines.
-- A missing coordinate produces no row. A numeric zero remains a zero.
-- ALPHA and NMRC have independent row numbering within the same archive.
CREATE TABLE financial_cells AS
WITH entries AS (
    SELECT s.year, s.report, unnest(map_entries(s.cells::JSON::MAP(VARCHAR, JSON[]))) AS entry
    FROM statement_reports s
), projected AS (
    SELECT year, report, left(entry.key, 2) AS worksheet,
           substr(entry.key, 4, 5) AS line, right(entry.key, 3) AS col,
           entry.value[1] AS raw_value,
           CASE WHEN regexp_full_match(entry.key, 'G[23]/[0-9]{5}/00[0-3]')
                 AND len(entry.value) = 2 AND json_type(entry.value[2]) = 'UBIGINT'
                THEN entry.value[2]::INTEGER ELSE error('Malformed financial cell') END AS source_row
    FROM entries WHERE left(entry.key, 2) IN ('G2','G3')
)
SELECT m.edition, p.report, p.worksheet, p.line, p.col,
       CASE WHEN p.col <> '000' AND json_type(p.raw_value) IN ('BIGINT', 'UBIGINT')
            THEN p.raw_value::BIGINT END AS amount,
       CASE WHEN p.col = '000' AND json_type(p.raw_value) = 'VARCHAR'
            THEN json_extract_string(p.raw_value, '$') END AS text_value,
       CASE WHEN p.col = '000' THEN m.alpha ELSE m.nmrc END AS member,
       p.source_row
FROM projected p JOIN financial_members m USING (year);
