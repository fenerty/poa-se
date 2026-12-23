/* Would the payment gap change if each state accounted for the same
 * share of stays in both groups? This exploratory calculation starts
 * with the matching rules in warehouse/inpatient_research.sql. The
 * original study estimate and its Gold model stay unchanged.
 */
function stateMixQuery(offline,period,cutoff,key) {
  "use strict";
  // Both callers require exact-date matches and per-discharge weights.
  // Only the public Parquet includes the overlapping calendar edition.
  if (!["common_gap","same_mix"].includes(key) || !Number.isInteger(cutoff) ||
      cutoff<25 || cutoff>250 || (period!=="FY" && (offline || period!=="CY"))) return;
  const table = offline ? "silver.inpatient_study" : "warehouse.inpatient_study";
  const edition = offline ? "" : " AND period = '"+period+"'";
  const pooled = "ROUND(SUM(low_usd) / SUM(low_n) - SUM(high_usd) / SUM(high_n), 2) AS common_gap";
  const shared = "ROUND(SUM(gap * state_n) / SUM(state_n), 2) AS same_mix";
  // Return the selected figure first so the browser can compare the
  // independently computed chart value with the corresponding SQL field.
  const fields = key==="same_mix" ? [shared,pooled] : [pooled,shared];
  return {
    name:key==="same_mix" ? "Payment gap · Same state mix" : "Payment gap · States with both groups",
    table,
    note:period+"2014 · "+cutoff+" stays or fewer · Exact report dates only. "+
      "This exploratory check gives each state the same share in both groups. Patient mix can still differ.",
    sql:`WITH volume_groups AS (
  -- Each hospital reports a mean payment and a count of stays.
  SELECT state, discharges <= ${cutoff} AS low_volume,
         SUM(discharges) AS stays,
         SUM(discharges * avg_medicare) AS payments
  FROM ${table}
  WHERE report_id IS NOT NULL${edition}
  GROUP BY state, low_volume
), shared_states AS (
  -- Keep each state once, only if both volume groups are present.
  SELECT l.state, l.stays AS low_n, h.stays AS high_n,
         l.payments AS low_usd, h.payments AS high_usd,
         l.payments / l.stays - h.payments / h.stays AS gap,
         l.stays + h.stays AS state_n
  FROM volume_groups l JOIN volume_groups h ON l.state = h.state
  WHERE l.low_volume AND NOT h.low_volume
)
-- common_gap uses the actual mix of stays in each group.
-- same_mix weights each state's gap by its stays across both groups.
SELECT ${fields.join(",\n       ")},
       COUNT(*) AS common_states,
       SUM(low_n) AS low_cases, SUM(high_n) AS high_cases,
       SUM(CASE WHEN gap > 0 THEN 1 ELSE 0 END) AS positive_states
FROM shared_states;`
  };
}
