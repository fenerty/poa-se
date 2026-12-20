-- Never aggregate benefits after exploding a return into facility listings.
-- Duplicated EIN-period groups without one clear amendment are excluded from comparison.
CREATE TABLE filings AS
WITH amounts AS (
 SELECT OBJECTID AS oid, ORG_EIN AS ein, trim(concat_ws(' ',ORG_NAME_L1,ORG_NAME_L2)) AS filer,
   TAX_PERIOD_BEGIN_DATE::DATE AS starts, TAX_PERIOD_END_DATE::DATE AS ends,
   RETURN_TIME_STAMP AS submitted, RETURN_AMENDED_X::BOOLEAN AS amended,
   RETURN_GROUP_X::BOOLEAN AS group_return, RETURN_PARTIAL_X::BOOLEAN AS partial,
   SH_01_TOT_EXP_NET_COM_BEN::BIGINT AS net,
   SH_01_TOT_EXP_TOT_COM_BEN::BIGINT AS gross,
   SH_01_TOT_REV_DIRECT_OFFSET::BIGINT AS offsets,
   SH_01_TOT_PCT_EXP_TOT::DECIMAL(16,7) AS expense_fraction,
   SH_01_FA_EXP_NET_COM_BEN::BIGINT AS assistance,
   SH_01_MEDICAID_EXP_NET_COM_BEN::BIGINT AS medicaid,
   SH_01_MEAN_EXP_NET_COM_BEN::BIGINT AS other_means_tested,
   SH_01_H_SVC_EXP_NET_COM_BEN::BIGINT AS community_health,
   SH_01_H_EDU_EXP_NET_COM_BEN::BIGINT AS education,
   SH_01_H_SUBSID_EXP_NET_COM_BEN::BIGINT AS subsidized,
   SH_01_RSRCH_EXP_NET_COM_BEN::BIGINT AS research,
   SH_01_CASH_EXP_NET_COM_BEN::BIGINT AS contributions,
   URL AS xml, ordinality AS source_record
 FROM part_i
), periods AS (
 SELECT *, count(*) OVER w AS versions, count(*) FILTER (amended) OVER w AS amendments
 FROM amounts WINDOW w AS (PARTITION BY ein,starts,ends)
), site_counts AS (
 SELECT oid, count(*) AS listings, count(DISTINCT ccn) AS linked_ccns
 FROM facilities GROUP BY oid
)
SELECT *, CASE
 WHEN versions>1 AND amendments<>1 THEN 'Unresolved revisions'
 WHEN versions>1 AND NOT amended THEN 'Superseded original'
 WHEN partial OR ends-starts+1 NOT IN (365,366) THEN 'Partial or short period'
 WHEN group_return THEN 'Group return'
 WHEN coalesce(listings,0)=0 THEN 'No facility listing'
 WHEN net IS NULL OR net<=0 THEN 'Net amount missing or nonpositive'
 WHEN offsets IS NULL OR gross IS NULL THEN 'Gross or offset missing'
 WHEN gross-offsets<>net THEN 'Reported totals do not tie exactly'
 WHEN assistance IS NULL OR medicaid IS NULL THEN 'Missing component'
 WHEN least(assistance,medicaid)<0 OR assistance+medicaid>net THEN 'Inconsistent component share'
 ELSE 'Comparable' END AS comparison
FROM periods LEFT JOIN site_counts USING(oid);
ALTER TABLE filings ADD PRIMARY KEY(oid);
CREATE VIEW comparisons AS SELECT * FROM filings WHERE comparison='Comparable';

-- A relationship to a system is a dated lead, never a financial allocation.
CREATE VIEW filing_systems AS
SELECT DISTINCT f.oid,s.system_id,s.system_name,s.year
FROM facilities f JOIN systems s USING(ccn)
WHERE s.system_id IS NOT NULL AND f.status='matched';
CREATE VIEW filing_coverage AS
SELECT oid, count(*) AS listings, count(*) FILTER (status='matched') AS matched_listings,
       count(DISTINCT ccn) AS distinct_ccns
FROM facilities GROUP BY oid;

-- Keep ambiguous roles in executive_pay for audit. Never explode pay to the facility level.
CREATE VIEW pay_comparison AS
SELECT c.oid, c.ein, c.listings, c.net, c.assistance, c.medicaid, c.expense_fraction, p.role
FROM comparisons c JOIN executive_pay p USING(oid)
WHERE p.status='Matched' AND p.role IS NOT NULL;

-- Count use across ALL comparable returns before selecting single-listing filings.
CREATE VIEW unique_providers AS
WITH links AS (
    SELECT f.oid, f.ccn, c.listings, c.expense_fraction,
           count(*) OVER (PARTITION BY f.ccn) AS uses
    FROM facilities f JOIN comparisons c USING(oid) WHERE f.status='matched'
)
SELECT oid,ccn FROM links WHERE uses=1 AND listings=1 AND expense_fraction IS NOT NULL;
