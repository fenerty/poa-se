-- The archive's report number identifies a filing only within one edition.
-- Absence of a cell is different from a zero reported in the numeric member.
CREATE TABLE wage_reports AS
WITH facts AS (
    SELECT edition, report,
        max(amount) FILTER (part=3 AND line=500) AS benefits,
        max(amount) FILTER (part=3 AND line=600) AS wages,
        max(amount) FILTER (part=4 AND line=400) AS pension,
        max(nmrc) FILTER (part=3 AND line=500) AS row5,
        max(nmrc) FILTER (part=3 AND line=600) AS row6,
        max(nmrc) FILTER (part=4 AND line=400) AS row4
    FROM worksheet_cells GROUP BY edition, report
)
SELECT r.*, f.* EXCLUDE (edition, report)
FROM filings r LEFT JOIN facts f USING (edition, report);
