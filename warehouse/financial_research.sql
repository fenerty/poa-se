-- Bai & Anderson (2016), Exhibit 3, patient-care profit only. The reviewed
-- crosswalk supplies the ten providers. Ranking all hospitals or reproducing
-- the paper's regression sample would require a separate cohort definition.
--
-- The three historical archives are projected only for these reports. The
-- fourth edition uses the SAME financial_cells as the national analysis.
-- Never join on report alone: the two 2015 files reuse report numbers.
CREATE TABLE financial_replication AS
WITH cells AS (
    SELECT edition, report, worksheet, line, col, amount, member, source_row
    FROM financial_history
    UNION ALL
    SELECT edition, report, worksheet, line, col, amount, member, source_row
    FROM financial_cells
    WHERE edition = 'cms-2013'
), scoped AS (
    SELECT c.*
    FROM cells c
    JOIN financial_research_reports r USING (edition, report)
    WHERE worksheet = 'G3' AND col = '001'
      AND line IN ('00100', '00200', '00300', '00400', '00500', '02300')
), amounts AS (
    SELECT edition, report,
           max(amount) FILTER (line = '00100') AS gross,
           max(amount) FILTER (line = '00200') AS deductions,
           max(amount) FILTER (line = '00300') AS net,
           max(amount) FILTER (line = '00400') AS expenses,
           max(amount) FILTER (line = '00500') AS service,
           max(amount) FILTER (line = '02300') AS appropriations,
           max(source_row) FILTER (line = '00300') AS net_row,
           max(source_row) FILTER (line = '00400') AS expenses_row,
           max(source_row) FILTER (line = '02300') AS appropriations_row
    FROM scoped
    GROUP BY edition, report
    -- Pivot only complete, unique inputs. An observed zero on line 23 keeps
    -- its locator. Absence has no locator and contributes zero in this formula.
    HAVING count(*) = count(DISTINCT line)
       AND count(*) = count(amount)
       AND count(*) FILTER (line <> '02300') = 5
), calculated AS (
    SELECT e.edition, e.edition_order, x.exhibit_row, x.ccn, x.name, x.state,
           x.beds, r.period_start, r.period_end, r.report, r.rpt_row, r.status,
           r.processed, x.published_dollars,
           a.gross, a.deductions, a.net, a.expenses, a.service, a.appropriations,
           a.net_row, a.expenses_row, a.appropriations_row,
           a.net - a.expenses + coalesce(a.appropriations, 0) AS profit
    FROM financial_research_editions e
    CROSS JOIN financial_exhibit x
    LEFT JOIN financial_research_reports r USING (edition, ccn)
    LEFT JOIN amounts a USING (edition, report)
)
-- This is agreement to the precision printed ($0.1 million), not to the dollar.
SELECT *, round(profit, -5) = published_dollars AS matches
FROM calculated;
