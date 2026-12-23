-- Provider grain throughout. The corrected rate roster is the population.
-- Keep all rows, including CCNs with no published Impact volume. A missing
-- row never carries a zero case count or a zero-dollar modeled effect.
CREATE TABLE claims_payment AS
WITH coverage AS (
    SELECT c.ccn, v.name, c.rate_fy, v.volume_fy, v.volume_as_of,
           f.wage_index AS initial_index, c.wage_index AS corrected_index,
           c.geography, c.designation,
           c.effective_area, v.post_area AS impact_post_area, c.fips,
           c.table2_row, c.table3_row, c.rural_row, f.table2_row AS initial_table2_row,
           v.impact_row, v.initial_impact_row, v.nber_row,
           v.cases, v.tacmiv36, v.tacmiv35,
           CASE WHEN v.ccn IS NULL THEN 'no_impact'
                WHEN c.wage_index <> r.corrected_index THEN 'off_floor'
                ELSE 'modeled' END AS decision,
           CASE WHEN c.wage_index = r.corrected_index AND v.ccn IS NOT NULL THEN
               CASE WHEN c.effective_area = '03' AND c.geography = '03' THEN 'geographic_rural'
                    WHEN c.effective_area = '03' AND c.redesignated THEN 'redesignated_rural'
                    WHEN c.effective_area <> '03' AND c.area_floor THEN 'urban_floor'
               END
           END AS category,
           r.labor_rate, r.capital_rate, r.gaf_exponent,
           CASE WHEN decision='modeled' THEN r.counterfactual_index END AS counterfactual_index,
           CASE WHEN decision='modeled' THEN r.capital_per_weight END AS capital_per_weight
    FROM claims_rates c
    JOIN claims_rates f ON c.ccn=f.ccn AND c.rate_fy=f.rate_fy AND f.edition='FR'
    JOIN claims_rule r ON r.rate_fy=c.rate_fy
    -- Eligibility is evaluated against the locked common-vintage volume
    -- file. Never substitute a different year when that provider is absent.
    LEFT JOIN claims_volume v ON c.ccn=v.ccn AND c.rate_fy=v.rate_fy
        AND v.volume_fy=2017 AND v.volume_as_of='2018-03'
    WHERE c.edition='CN' AND c.rate_fy=2019
), weights AS (
    SELECT *,
           CASE WHEN decision='modeled'
                THEN (cases*tacmiv36)::DECIMAL(12,4) END AS weighted_cases,
           CASE WHEN decision='modeled'
                THEN (cases*tacmiv35)::DECIMAL(12,4) END AS prior_weighted_cases
    FROM coverage
), change AS (
    -- Hold the other base-payment inputs fixed. The nonlabor term cancels.
    -- The audit's no-correction index is NOT the index in the initial release.
    SELECT *, weighted_cases * labor_rate * (counterfactual_index-corrected_index) AS operating,
           weighted_cases * capital_per_weight AS capital
    FROM weights
)
SELECT *, operating + capital AS modeled_base
FROM change;

-- Two alternative case-mix weights for exactly the same FY2017 case counts.
-- Each output covers all affected hospitals. Never sum across scenarios.
-- Keep full precision until each independently displayed subtotal is rounded.
CREATE TABLE claims_scenarios AS
WITH variants AS (
    SELECT p.ccn, r.audit_ccn, r.audit_estimate, m.scenario, m.grouper, p.cases,
           m.exposure, m.exposure * p.labor_rate *
               (p.counterfactual_index-p.corrected_index) AS op,
           m.exposure * p.capital_per_weight AS cap
    FROM claims_payment p JOIN claims_rule r USING (rate_fy)
    CROSS JOIN LATERAL (VALUES ('audit_index',36,p.weighted_cases),
                               ('prior_grouper',35,p.prior_weighted_cases))
      AS m(scenario,grouper,exposure)
    WHERE p.decision='modeled'
)
SELECT scenario, grouper, count(*) AS hospitals, sum(cases)::BIGINT AS cases,
       sum(exposure) AS weighted_cases, sum(op) AS operating, sum(cap) AS capital,
       sum(op+cap) AS modeled_base,
       sum(op+cap) FILTER (ccn=audit_ccn) AS st_joseph,
       sum(op+cap) FILTER (ccn<>audit_ccn) AS elsewhere,
       (100 * (sum(exposure) FILTER (ccn<>audit_ccn) / sum(exposure)))::DECIMAL(9,6) AS elsewhere_pct,
       audit_estimate, sum(op+cap)-audit_estimate AS difference_from_rounded_audit
FROM variants GROUP BY scenario, grouper, audit_estimate;
