-- One observation per eligible summary. A different report number on the
-- same dates is useful for comparison but cannot supply a worksheet value.
{% set release = var('financial_release') %}
{% if not modules.re.fullmatch('[0-9a-f]{16}', release) %}
  {{ exceptions.raise_compiler_error('Expected a financial release ID') }}
{% endif %}
{% set folder = '../data/financial/' ~ release ~ '/' %}

with summaries as (
    select a.ccn, a.report_id, a.revenue, p.statement_id, p.edition, p.decision
    from read_parquet('{{ folder }}financial_reports.parquet') as a
    left join read_parquet('{{ folder }}financial_pairs.parquet') as p
      on p.file_year = a.file_year and p.ccn = a.ccn
     and p.starts = a.starts and p.ends = a.ends and p.atlas_id = a.report_id
    where a.file_year = 2022 and a.state = 'ME' and a.kind = 'STH'
      and a.disposition = 'Included'
), worksheet as (
    -- Retain counts so that a duplicated cell cannot silently pass max().
    select c.edition, c.report,
           count(*) filter (where c.worksheet = 'G3') as g3_cells,
           max(c.amount) filter (where c.line = '00100') as gross,
           max(c.amount) filter (where c.line = '00200') as deductions,
           max(c.amount) filter (where c.line = '00300') as net,
           count(*) filter (where c.worksheet = 'G2') as g2_cells,
           max(c.amount) filter (where c.line = '01800') as line_18,
           max(c.amount) filter (where c.line = '02702') as line_27_02,
           max(c.amount) filter (where c.line = '02800') as inpatient
    from read_parquet('{{ folder }}financial_cells.parquet') as c
    where c.col = '001' and (
          (c.worksheet = 'G3' and c.line in ('00100', '00200', '00300'))
       or (c.worksheet = 'G2' and c.line in ('01800', '02702', '02800')))
    group by c.edition, c.report
)
select s.*, w.* exclude (edition)
from summaries as s
left join worksheet as w
  on s.decision = 'exact' and s.edition = w.edition
 and s.report_id = w.report and s.statement_id = w.report
