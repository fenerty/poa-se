-- The worksheet and summary vintages can have different report numbers.
-- Keep every G-2 row. Never borrow a summary from a different filing.
CREATE TEMP TABLE screen AS
WITH joined AS (
 SELECT g.*, r.csv_record, r.hospital, r.state, r.kind, r.revenue, r.expense,
 r.other_expense, r.net_income, r.service_income, r.disposition,
 r.disposition='Included' AS eligible,
 100.0*r.service_income/nullif(r.revenue,0) AS margin,
 (ip27>=1000000 AND ip_base>0) OR (op27>=1000000 AND op_base>0) AS testable,
 (ip27>=1000000 AND ip27=ip_base) OR (op27>=1000000 AND op27=op_base) AS repeats,
 total27>=1000000 AND total28>0 AND 5*total27>=2*total28 AS oversized,
 total27>=1000000 AND total27=r.expense AS equals_expense,
 total27>=1000000 AND total27=r.other_expense AS equals_other,
 p.report_id AS prior_id, n.report_id AS next_id,
 100.0*p.service_income/nullif(p.revenue,0) AS prior_margin,
 100.0*n.service_income/nullif(n.revenue,0) AS next_margin,
 h.segment=hp.segment AND h.segment=hn.segment AND h.prior_ok AND hn.prior_ok AS continuous
 FROM g
 LEFT JOIN reports r ON g.report=r.report_id AND g.year=r.file_year AND g.ccn=r.ccn
     AND g.start=r.starts AND g."end"=r.ends
 LEFT JOIN reports p ON p.ccn=r.ccn AND p.file_year=r.file_year-1 AND p.disposition='Included'
     AND p.ends+1=r.starts AND p.kind=r.kind
 LEFT JOIN reports n ON n.ccn=r.ccn AND n.file_year=r.file_year+1 AND n.disposition='Included'
     AND n.starts=r.ends+1 AND n.kind=r.kind
 LEFT JOIN history h ON r.report_id=h.report AND r.file_year=h.year
 LEFT JOIN history hp ON p.report_id=hp.report AND p.file_year=hp.year
 LEFT JOIN history hn ON n.report_id=hn.report AND n.file_year=hn.year
)
SELECT *, eligible AND prior_margin IS NOT NULL AND next_margin IS NOT NULL AS surrounded,
   oversized AND eligible AND margin-prior_margin>=15 AND margin-next_margin>=15 AS spike
FROM joined ORDER BY year,report;

CREATE TEMP TABLE changes AS
SELECT r.ccn, r.hospital, r.state, r.kind, r.file_year AS year, r.report_id AS report,
 r.csv_record, r.starts, r.ends, p.report_id AS prior_id, p.revenue AS before_net, r.revenue AS after_net,
 p.expense AS before_expense, r.expense AS after_expense,
 100.0*p.service_income/p.revenue AS prior_margin, 100.0*r.service_income/r.revenue AS margin,
 margin-prior_margin AS delta, abs(delta)>=30 AS jump,
 (r.revenue>=2*p.revenue OR p.revenue>=2*r.revenue)
 AND p.expense>0 AND abs(r.expense-p.expense)<=p.expense*.25 AS divergence
FROM history h JOIN reports r ON h.year=r.file_year AND h.report=r.report_id
JOIN reports p ON p.report_id=h.previous AND r.ccn=p.ccn AND r.file_year=p.file_year+1
 AND p.ends+1=r.starts AND p.kind=r.kind
WHERE h.prior_ok AND r.disposition='Included' AND p.disposition='Included'
ORDER BY r.file_year, r.report_id;
