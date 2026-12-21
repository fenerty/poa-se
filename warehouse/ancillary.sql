-- Grain is a single HCRIS report. Preserve missing reports and test the rollups.
CREATE TEMP TABLE c_line AS
SELECT report,line,
       sum(amount) FILTER (col=6)::BIGINT AS ip,
       sum(amount) FILTER (col=7)::BIGINT AS op,
       sum(amount) FILTER (col=8)::BIGINT AS both_amt,
       max(nmrc) FILTER (col=6) AS irow,
       max(nmrc) FILTER (col=7) AS orow,
       max(nmrc) FILTER (col=8) AS trow
FROM worksheet_c GROUP BY report,line;

CREATE TEMP TABLE c_check AS
SELECT report,
       max(ip) FILTER (line=20000) AS ci,
       max(op) FILTER (line=20000) AS co,
       max(both_amt) FILTER (line=20000) AS ct,
       sum(ip) FILTER (line<20000)::BIGINT AS sumi,
       sum(op) FILTER (line<20000)::BIGINT AS sumo,
       sum(both_amt) FILTER (line<20000)::BIGINT AS sumt,
       sum(ip) FILTER (line>=5000 AND line<8800)::BIGINT AS ai,
       sum(op) FILTER (line>=5000 AND line<8800)::BIGINT AS ao,
       sum(both_amt) FILTER (line>=5000 AND line<8800)::BIGINT AS atotal,
       bool_and(coalesce(ip,0)+coalesce(op,0)=coalesce(both_amt,0)) AS split
FROM c_line GROUP BY report;

CREATE TEMP VIEW paired AS
SELECT r.year,r.report,r.ccn,r.rpt_row,r.gross,r.charges,r.net,r.income,r.cells,
       c.* EXCLUDE (report)
FROM reports r LEFT JOIN c_check c USING(report);
