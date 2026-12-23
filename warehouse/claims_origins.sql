-- CY2024 Hospital Service Area is already aggregated. Medicare provider codes
-- can contain letters and a blank ZIP is still a real row. Keep charges only
-- at the published grain. They are neither payments nor a county allocation.
CREATE TABLE claims_origins_zip AS
SELECT 2024 AS calendar_year, medicare_prov_num AS ccn, zip_cd_of_residence AS zip,
       source_row, total_cases='*' AS suppressed,
       nullif(total_cases, '*')::INTEGER AS cases,
       nullif(total_days_of_care, '*')::INTEGER AS days,
       nullif(total_charges, '*')::BIGINT AS charges
FROM origin_hsa WHERE medicare_prov_num <> chr(26);

-- Preserve both original Census record numbers for every tract intersection.
-- The 2020 ZCTA is a proxy for a postal ZIP. Within a tract, apportion its
-- population by land area. Unusable intersections have no population weight.
CREATE TABLE claims_origins_tracts AS
SELECT 2020 AS geography_year, r.geoid_zcta5_20 AS zip, r.geoid_tract_20 AS tract,
       left(r.geoid_tract_20, 5) AS fips, r.source_row AS relationship_row,
       p.source_row AS population_row, p.population::INTEGER AS population,
       r.arealand_part::BIGINT AS part_land, r.arealand_tract_20::BIGINT AS tract_land,
       CASE WHEN zip IS NOT NULL AND p.population::INTEGER > 0 AND part_land > 0
            THEN p.population::DOUBLE * part_land / tract_land END AS estimated_population
FROM origin_rel r LEFT JOIN origin_pop p
  ON r.geoid_tract_20 = p.statefp || p.countyfp || p.tractce;

CREATE TABLE claims_origins_weights AS
WITH county AS (
    SELECT geography_year, zip, fips, count(*) AS intersections,
           sum(estimated_population ORDER BY relationship_row) AS estimated_population
    FROM claims_origins_tracts WHERE estimated_population IS NOT NULL
    GROUP BY geography_year, zip, fips
)
SELECT *, estimated_population /
       sum(estimated_population) OVER (PARTITION BY geography_year, zip ORDER BY fips
           ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS weight
FROM county;

-- Do not redistribute a missing county's share among the remaining counties.
-- Preserve the reason a ZIP contributes only partly or cannot be mapped at all.
CREATE TEMP TABLE origin_geography AS
SELECT w.zip, w.fips, w.weight, c.poverty_pct, c.uninsured_pct, c.unemployment_pct,
       CASE WHEN c.fips IS NULL THEN 'missing_county'
            WHEN c.poverty_pct IS NULL OR c.uninsured_pct IS NULL
              OR c.unemployment_pct IS NULL THEN 'missing_indicator'
            ELSE 'mapped' END AS reason
FROM claims_origins_weights w
LEFT JOIN claims_origins_counties c ON c.fips = w.fips AND c.calendar_year = 2024;

-- Retain every CMS row. Only disclosed cases have a count to apportion.
-- A provider-ZIP can appear several times here. Never sum its original volume
-- after expanding to counties. The apportioned amounts are discharge equivalents.
CREATE TABLE claims_origins_contributions AS
SELECT z.calendar_year, z.ccn, z.zip, z.source_row, g.fips, g.weight,
       coalesce(g.reason='mapped', false) AS usable,
       CASE WHEN g.reason='mapped' THEN z.cases * g.weight END AS mapped_cases,
       CASE WHEN z.zip IS NULL THEN 'missing_zip'
            ELSE coalesce(g.reason, 'missing_zcta') END AS reason
FROM claims_origins_zip z LEFT JOIN origin_geography g ON z.zip=g.zip;

-- A single hypothetical count applies to the entire hidden ZIP, including
-- when it spans several counties. No hidden count is assigned to a source row.
CREATE TEMP TABLE origin_hidden_zip AS
SELECT zip, sum(weight ORDER BY fips) AS usable_share,
       sum(weight * poverty_pct ORDER BY fips) / usable_share AS poverty_pct,
       sum(weight * uninsured_pct ORDER BY fips) / usable_share AS uninsured_pct,
       sum(weight * unemployment_pct ORDER BY fips) / usable_share AS unemployment_pct
FROM origin_geography WHERE reason='mapped' GROUP BY zip;

CREATE TEMP TABLE origin_baseline AS
WITH cases AS (
    SELECT calendar_year, ccn, count(*) AS zip_rows,
           count(cases) AS disclosed_rows, count_if(suppressed)::BIGINT AS suppressed_rows,
           sum(cases)::BIGINT AS disclosed_cases, sum(days)::BIGINT AS disclosed_days,
           sum(charges)::BIGINT AS disclosed_charges,
           min(source_row) AS first_row, max(source_row) AS last_row
    FROM claims_origins_zip GROUP BY calendar_year, ccn
), mapped AS (
    SELECT c.calendar_year, c.ccn,
           sum(c.mapped_cases ORDER BY source_row, fips) AS mass,
           sum(c.mapped_cases * a.poverty_pct ORDER BY source_row, fips) / mass AS poverty_pct,
           sum(c.mapped_cases * a.uninsured_pct ORDER BY source_row, fips) / mass AS uninsured_pct,
           sum(c.mapped_cases * a.unemployment_pct ORDER BY source_row, fips) / mass AS unemployment_pct
    FROM claims_origins_contributions c JOIN claims_origins_counties a USING(calendar_year, fips)
    WHERE c.mapped_cases IS NOT NULL GROUP BY c.calendar_year, c.ccn
)
SELECT s.*,
       -- A fully suppressed provider has no visible denominator. A provider
       -- with disclosed but unmappable cases has a known coverage of zero.
       -- Cancel floating-point noise from county shares adding to one,
       -- retaining any substantive fractional mass for partly usable ZIPs.
       CASE WHEN disclosed_cases IS NULL THEN NULL
            WHEN abs(round(mass) - mass) < 1e-9 THEN round(mass)
            ELSE coalesce(mass, 0) END AS mapped_cases,
       disclosed_cases - mapped_cases AS unmapped_cases,
       mapped_cases / disclosed_cases AS mapped_share,
       poverty_pct, uninsured_pct, unemployment_pct
FROM cases s LEFT JOIN mapped USING (calendar_year, ccn);
