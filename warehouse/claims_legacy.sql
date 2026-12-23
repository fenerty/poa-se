-- The original official ZIPs predate the calendar-year series. Use a separate
-- key and keep the actual discharge window visible even in one-year extracts.
-- legacy_input contains both provider detail and independently published
-- national statistics. Provider rows cannot recover the national denominator.
CREATE TEMP MACRO legacy_amount(x) AS
    CASE WHEN regexp_full_match(trim(x), '[$]?([0-9]+|[0-9]{1,3}(,[0-9]{3})+)([.][0-9]{1,7})?')
         THEN replace(replace(trim(x), '$', ''), ',', '')::DECIMAL(18,7)
         ELSE error('Invalid legacy amount or precision loss') END;

CREATE TEMP VIEW legacy_values AS
SELECT fiscal_year, make_date(fiscal_year-1, 10, 1) AS starts,
       make_date(fiscal_year, 9, 30) AS ends,
       CASE WHEN fiscal_year <= 2013 THEN 'top100' ELSE 'all' END AS drg_scope,
       left(definition, 3) AS drg, substr(definition, 7) AS drg_desc,
       replace(volume, ',', '')::INTEGER AS discharges,
       legacy_amount(charge) AS avg_charge, legacy_amount(total_payment) AS avg_total,
       legacy_amount(medicare) AS avg_medicare,
       edition, member, source_row, service,
       raw_ccn, name, street, city, state, raw_zip, hrr
FROM legacy_input;

-- Some editions omit the leading zero. The loader checks widths before
-- padding so a malformed identifier cannot silently lose a digit.
CREATE TABLE claims_legacy_service AS
SELECT * EXCLUDE(service), lpad(raw_ccn, 6, '0') AS ccn, lpad(raw_zip, 5, '0') AS zip
FROM legacy_values WHERE service;

CREATE TABLE claims_legacy_national AS
SELECT fiscal_year, starts, ends, drg_scope, drg, drg_desc, discharges,
       avg_charge, avg_total, avg_medicare, edition, member, source_row
FROM legacy_values WHERE NOT service;

DROP VIEW legacy_values;
DROP MACRO legacy_amount;
DROP TABLE legacy_input;
