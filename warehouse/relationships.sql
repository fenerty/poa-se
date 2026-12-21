-- Each source retains its own grain. These checks are many-to-one or optional.
CREATE TABLE provider_periods AS
SELECT w.edition,w.report,w.ccn,w.first_day,w.last_day,w.name,w.state,w.rpt_row,
       e.enrollment_id,e.associate,l.npi AS primary_npi,
       q.source_row AS qies_record,d.source_row AS directory_record,
       c.source_row AS summary_record,c.report AS summary_report,
       q.location_key IS NOT NULL AND d.location_key=q.location_key AS directory_agrees,
       q.location_key IS NOT NULL AND c.location_key=q.location_key AS summary_agrees,
       i.puf_status,i.puf_row
FROM wage_reports w
JOIN identity_checks i USING (edition,report,ccn,first_day,last_day)
LEFT JOIN enrollments e USING (ccn)
LEFT JOIN npi_links l ON l.ccn=e.ccn AND l.enrollment_id=e.enrollment_id AND l.role='primary'
LEFT JOIN provider_locations q ON q.ccn=w.ccn AND q.source='qies'
LEFT JOIN provider_locations d ON d.ccn=w.ccn AND d.source='hospitals'
LEFT JOIN provider_locations c ON c.ccn=w.ccn AND c.source='cms23'
    AND c.first_day=w.first_day AND c.last_day=w.last_day
WHERE w.edition='hcris-2023';

-- Neither common location nor common EIN selects a reporting entity. Keep all candidates.
CREATE TABLE tax_candidates AS
WITH candidates AS (
    SELECT p.ccn,p.report,p.first_day,p.last_day,q.source_row AS qies_record,
           t.oid,t.tid,t.ein,t.source_row,p.directory_agrees,
           count(*) OVER (PARTITION BY t.oid,t.tid) AS report_options,
           count(*) OVER (PARTITION BY p.report) AS listing_options
    FROM provider_periods p
    JOIN provider_locations q ON q.source='qies' AND q.source_row=p.qies_record
    JOIN tax_sites t ON t.location_key=q.location_key AND t.first_day=p.first_day AND t.last_day=p.last_day
)
SELECT c.*,CASE WHEN r.reason IS NOT NULL THEN 'reviewed' ELSE 'candidate' END AS rule,r.reason
FROM candidates c LEFT JOIN reviews r USING(ccn,source_row,ein,qies_record);

-- One unordered CCN pair per shared NPI. Keep separate identifier edges for the same pair.
CREATE TABLE shared_identifiers AS
WITH scoped AS (
    SELECT l.ccn,l.npi,l.role,l.enrollment_id,p.associate,p.primary_npi,p.directory_agrees,
           q.location_key,q.zip,q.address,q.city,q.state
    FROM npi_links l
    JOIN (SELECT DISTINCT ccn,enrollment_id,associate,primary_npi,directory_agrees,qies_record
          FROM provider_periods) p USING(ccn,enrollment_id)
    LEFT JOIN provider_locations q ON q.source='qies' AND q.source_row=p.qies_record
)
SELECT a.ccn AS a,b.ccn AS b,a.npi,a.role AS a_role,b.role AS b_role,
       a.associate=b.associate AS same_associate,a.primary_npi=b.primary_npi AS same_primary,
       a.enrollment_id=b.enrollment_id AS same_enrollment,
       a.location_key<>b.location_key AS different_location,a.zip=b.zip AS same_zip,
       a.directory_agrees AND b.directory_agrees AS corroborated,
       r.location_key=a.location_key AS at_a,r.location_key=b.location_key AS at_b,
       CASE WHEN r.location_key=a.location_key AND a.location_key<>b.location_key THEN a.ccn
            WHEN r.location_key=b.location_key AND a.location_key<>b.location_key THEN b.ccn END AS match,
       EXISTS (SELECT 1 FROM tax_candidates ta JOIN tax_candidates tb USING(oid)
               WHERE ta.ccn=a.ccn AND tb.ccn=b.ccn AND ta.tid<>tb.tid
                 AND ta.rule='reviewed' AND tb.rule='reviewed') AS shared_return
FROM scoped a JOIN scoped b ON a.npi=b.npi AND a.ccn<b.ccn
LEFT JOIN organization_names r ON r.npi=a.npi AND r.kind='legal';

-- Dates restrict event context, not the validity of the snapshot's identifiers.
CREATE TABLE provider_events AS
SELECT p.report,p.ccn,o.effective,o.kind,o.source_row,
       CASE WHEN p.ccn=o.buyer_ccn AND p.ccn=o.seller_ccn THEN 'both'
            WHEN p.ccn=o.buyer_ccn THEN 'buyer' ELSE 'seller' END AS role,
       CASE WHEN p.ccn=o.buyer_ccn THEN o.seller_ccn ELSE o.buyer_ccn END AS peer,
       CASE WHEN o.effective<=p.last_day THEN 'within' ELSE 'following' END AS timing
FROM provider_periods p JOIN ownership_history o
ON p.ccn IN (o.buyer_ccn,o.seller_ccn)
AND o.effective BETWEEN p.first_day AND greatest(p.last_day,DATE '2024-12-05');
