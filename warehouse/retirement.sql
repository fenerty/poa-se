-- Source coordinates are 1-based rows within the RPT and NMRC members of each edition.
-- Keep absence distinct from a reported zero, including at the edges of rolling windows.
CREATE TEMP TABLE amounts AS
SELECT vintage, report,
  max(amount) FILTER (part=4 AND line=100) AS dc,
  max(amount) FILTER (part=4 AND line=200) AS annuity,
  max(amount) FILTER (part=4 AND line=300) AS nonqualified,
  max(amount) FILTER (part=4 AND line=400) AS pension,
  sum(amount) FILTER (part=4 AND line<400) AS other,
  max(amount) FILTER (part=4 AND line=2400) AS subtotal,
  sum(amount) FILTER (part=4 AND line<2400) AS added,
  max(amount) FILTER (part=3 AND line=500) AS benefits,
  max(amount) FILTER (part=3 AND line=600) AS wages,
  max(nmrc) FILTER (part=4 AND line=100) AS row1,
  max(nmrc) FILTER (part=4 AND line=200) AS row2,
  max(nmrc) FILTER (part=4 AND line=300) AS row3,
  max(nmrc) FILTER (part=4 AND line=400) AS row4,
  max(nmrc) FILTER (part=4 AND line=2400) AS row24,
  max(nmrc) FILTER (part=3 AND line=500) AS row5
FROM cells GROUP BY vintage,report;

CREATE TEMP TABLE joined AS
SELECT r.*, a.* EXCLUDE(vintage,report),
       coalesce(pension,0) AS db, coalesce(other,0) AS ot,
       count(*) OVER (PARTITION BY vintage,ccn,first_day,last_day) AS copies
FROM reports r LEFT JOIN amounts a USING(vintage,report);

CREATE TEMP TABLE qualified AS
SELECT * FROM joined
WHERE first_day >= DATE '2018-10-01' AND day(first_day)=1
  AND last_day+1=first_day+INTERVAL '12 months' AND copies=1
  AND (vintage='early' OR state NOT IN ('AS','GU','MP','PR','VI'))
  AND subtotal>0 AND subtotal=added AND benefits>0;

CREATE TEMP VIEW latest AS SELECT * FROM qualified WHERE vintage='current';

-- A contribution in the middle three-year sum must also be in one of its neighbors.
CREATE TEMP TABLE windows AS
SELECT b.*, a.report AS prev, c.report AS following,
       a.pension AS p0, c.pension AS p2, b.db-a.db-c.db AS excess,
       coalesce(least(a.db,b.db,c.db)>0,false) AS strict
FROM latest a JOIN latest b ON a.ccn=b.ccn AND a.last_day+1=b.first_day
JOIN latest c ON b.ccn=c.ccn AND b.last_day+1=c.first_day
WHERE least(a.db,b.db,c.db)>=0;

-- Changes between vintages of the identical period. Do not equate a
-- classification change with a change in the amount allowed for payment.
CREATE TEMP TABLE revisions AS
SELECT b.*, a.report AS prev, b.db-a.db AS pension_delta, b.ot-a.ot AS other_delta,
       b.benefits-a.benefits AS benefit_delta, b.subtotal-a.subtotal AS subtotal_delta,
       b.db-a.db=-(b.ot-a.ot) AND b.db<>a.db AS exact_swap,
       sign(b.db-a.db)*sign(b.ot-a.ot)=-1 AS opposing
FROM qualified a JOIN latest b USING(ccn,first_day,last_day)
WHERE a.vintage='early';

CREATE TEMP TABLE pairs AS
SELECT b.*, a.report AS prev, b.db-a.db AS pension_delta, b.ot-a.ot AS other_delta,
       b.benefits-a.benefits AS benefit_delta, b.subtotal-a.subtotal AS subtotal_delta,
       sign(b.db-a.db)*sign(b.ot-a.ot)=-1 AS opposing
FROM latest a JOIN latest b ON a.ccn=b.ccn AND a.last_day+1=b.first_day;
