-- One disclosed CY2024 provider and Medicare Severity Diagnosis Related Group.
-- Parse amounts only after the ingestion checks have ruled out truncation.
-- Some DRGs share labels. Keep the code as text, including leading zeros.
CREATE TABLE claims_service AS
SELECT 2024 AS year, Rndrng_Prvdr_CCN AS ccn, Rndrng_Prvdr_Org_Name AS name,
       Rndrng_Prvdr_State_Abrvtn AS state, Rndrng_Prvdr_City AS city,
       Rndrng_Prvdr_St AS street, Rndrng_Prvdr_Zip5 AS zip,
       Rndrng_Prvdr_State_FIPS AS state_fips, Rndrng_Prvdr_RUCA AS ruca,
       Rndrng_Prvdr_RUCA_Desc AS ruca_desc, DRG_Cd AS drg, DRG_Desc AS drg_desc,
       Tot_Dschrgs::INTEGER AS discharges,
       Avg_Mdcr_Pymt_Amt::DECIMAL(18,7) AS avg_medicare,
       Avg_Tot_Pymt_Amt::DECIMAL(18,7) AS avg_total,
       Avg_Submtd_Cvrd_Chrg::DECIMAL(18,7) AS avg_charge,
       (ordinality + 1)::INTEGER AS source_row
FROM service_input;

-- Disclosed services only. Do not fill a missing group with zero, round
-- each row to cents, or treat these products of published averages and
-- counts as exact claim totals. The separate CMS provider file includes
-- discharges from groups withheld here. Its denominator is different.
CREATE TABLE claims_service_summary AS
WITH totals AS (
    SELECT year, ccn, name, state, count(*) AS drgs, sum(discharges)::BIGINT AS discharges,
           sum(avg_medicare * discharges)::DECIMAL(24,7) AS medicare_weighted,
           sum(avg_total * discharges)::DECIMAL(24,7) AS total_weighted,
           sum(avg_charge * discharges)::DECIMAL(24,7) AS charge_weighted
    FROM claims_service GROUP BY year, ccn, name, state
)
SELECT year, ccn, name, state, drgs, discharges,
       medicare_weighted / discharges AS avg_medicare,
       total_weighted / discharges AS avg_total,
       charge_weighted / discharges AS avg_charge,
       medicare_weighted, total_weighted, charge_weighted
FROM totals;
