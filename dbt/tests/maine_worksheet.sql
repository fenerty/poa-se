-- Each result row is a failed check. Test population and dollars separately
-- so an empty result set or a dropped hospital cannot pass by accident.
with maine as (
    select * from {{ ref('maine_revenue') }}
)
select 'Maine' as report_id, 'Population or revenue changed' as failure
from maine
having count(*) <> 17 or count(distinct report_id) <> 17
    or count(*) filter (where decision = 'exact') <> 15
    or count(*) filter (where decision = 'compare_only') <> 2
    or count(*) filter (where ccn = '200033' and report_id = '800403'
                        and decision = 'exact') <> 1
    or count(revenue) <> 17 or sum(revenue) <> 6783996949

union all
select report_id, 'A different filing supplied worksheet values'
from maine
where decision = 'compare_only'
  and (statement_id <> report_id and report is null) is not true

union all
select report_id, 'G-3 gross minus deductions must equal both net amounts'
from maine
where decision = 'exact'
  and (report = report_id and statement_id = report_id and g3_cells = 3
       and gross - deductions = net and net = revenue) is not true

union all
-- This verifies the published arithmetic. The independent state accounts
-- are what make the repeated amount worth investigating.
select report_id, 'Eastern Maine inpatient subtotal changed'
from maine
where report_id = '800403'
  and (g2_cells = 3 and line_18 = 1179340387 and line_18 = line_27_02
       and line_18 + line_27_02 = inpatient) is not true
