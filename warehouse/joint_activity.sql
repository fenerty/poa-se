-- Which billing rows can describe the change in site of care?
-- Grain: calendar year, geography level, geography, setting, and billing code.
-- Keep the national and state estimates separate. A stay is not a service.
-- DRG 522 is a separate sensitivity for the fracture coding change.
SELECT year, geo_level, fips, geography, 'IP' AS setting, drg AS code,
       discharges AS units, avg_medicare AS unit_payment, source_row
FROM inpatient_geo
WHERE year >= 2017 AND drg IN ('470', '522')
UNION ALL
-- The APC total also contains other surgeries. Only its procedure detail
-- can distinguish primary hips and knees. Exclude unrelated APCs like 5881.
SELECT year, geo_level, fips, geography, 'OP' AS setting, hcpcs AS code,
       services AS units, service_payment AS unit_payment, source_row
FROM outpatient_geo
WHERE year >= 2017 AND service_level = 'APC-HCPCS' AND apc = '5115'
  AND hcpcs IN ('27130', '27447')
ORDER BY year, geo_level, fips, setting, code
