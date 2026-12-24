-- Did Medicare pay more at hospitals with the highest markups?
-- Switch between the Appendix A roster and our independent Worksheet C screen.
-- The FY2012 release covers 100 DRGs and hides provider groups under 11 stays.
WITH stays AS (
    SELECT ccn, state, drg, discharges, avg_charge, avg_medicare, avg_total
    FROM warehouse.claims_legacy_service
    WHERE fiscal_year = 2012
), membership AS (
    -- The pipeline checks these six-digit provider IDs against the reviewed
    -- Appendix A crosswalk and local reports. Texas General (670083) is on
    -- the published list but has no disclosed FY2012 stays in this release.
    SELECT *, ccn IN ('010038','010040','010046','010054','010139','030101','040078','050118','050464','050742','100054','100071','100107','100110','100122','100137','100180','100204','100209','100211','100217','100223','100226','100236','100242','100243','100246','100256','100259','100264','180078','310025','310092','370014','390026','390076','390123','390127','390162','390180','390290','420036','440067','440072','440189','450029','450119','450688','450795','490067') AS independent,
              ccn IN ('100122','310025','100071','180078','390026','010040','100137','100226','030101','100264','670083','100223','390162','010139','040078','100180','390180','010046','440189','100217','390076','100110','010054','370014','100242','100259','100236','100204','050118','050464','100246','440067','100243','390290','390127','010038','100107','490067','100054','050742','420036','100256','450688','450029','100211','390123','440072','450119','100209','450596') AS published,
    -- Only eight reports in each group cover the exact claims dates.
              ccn IN ('010040','100071','100211','100217','100246','180078','370014','450029') AS aligned_leader
    FROM stays
    -- Omit 203 providers outside the independent financial screen.
    WHERE ccn NOT IN ('010027','010043','010047','010050','010085','010152','020018','020026','020027','030043','030071','030073','030078','030084','030100','030113','040051','040091','050016','050040','050070','050071','050072','050073','050075','050076','050091','050137','050138','050139','050140','050373','050411','050425','050448','050488','050492','050510','050512','050515','050541','050561','050604','050609','050674','050677','050686','050690','050704','050710','050717','050723','050748','050749','050760','050765','050767','050768','050772','060022','070001','070022','100012','100026','100030','100087','100157','100244','110003','110027','110059','110111','110112','110163','110219','120011','120027','140080','140100','140110','140117','140118','140119','140151','140180','140224','140251','150007','150033','150088','150129','150158','150161','170009','170010','170146','170192','190005','190006','190135','190183','190273','200018','200033','200041','200063','210007','210045','210054','220082','230037','230054','230101','230105','230297','240100','240106','250085','250134','260115','260160','270074','270086','280030','290009','310016','310040','310120','320014','320059','320060','320061','320062','320086','330002','330029','330169','330385','340055','340186','360003','360081','360084','360085','360115','360145','360360','370149','370170','370171','370172','370180','370232','370235','380005','380091','390070','390095','390108','390111','390137','390189','390304','390312','390313','390328','420064','420105','430084','440063','440141','440186','450044','450052','450099','450130','450214','450234','450438','450630','450677','450683','450813','450839','450880','450883','450884','450885','450886','450888','450890','450891','450893','450894','490027','490115','500015','510002','510085','520208','670064','670079','670080')
), panel AS (
    -- The same eligible hospitals are available on each side of this test.
    -- A hospital selected as a leader cannot also be a peer for that roster.
    SELECT *, 'independent' AS roster, independent AS leader
    FROM membership
    UNION ALL
    SELECT *, 'published' AS roster, published AS leader
    FROM membership
), leaders_by_group AS (
    SELECT roster, state, drg, sum(discharges) AS target_stays
    FROM panel WHERE leader
    GROUP BY roster, state, drg
), high_markup AS (
    -- One row per provider and DRG. Weight the published means by stays.
    SELECT roster, count(DISTINCT ccn) AS leaders,
           count(DISTINCT ccn) FILTER (WHERE aligned_leader) AS aligned,
           count(DISTINCT (state, drg)) AS cells,
           sum(discharges) AS stays,
           weighted_avg(avg_charge, discharges) AS charge,
           weighted_avg(avg_medicare, discharges) AS medicare,
           weighted_avg(avg_total, discharges) AS total
    FROM panel WHERE leader GROUP BY roster
), other_hospitals AS (
    SELECT *, sum(discharges) OVER (PARTITION BY roster, state, drg) AS group_stays
    FROM panel WHERE NOT leader
), weights AS (
    -- Pooled peers keep their own mix of stays across all reporting groups.
    SELECT 'pooled' AS mode, roster, ccn, avg_charge, avg_medicare, avg_total,
           discharges::DOUBLE AS weight
    FROM other_hospitals
    UNION ALL
    -- Give each peer group the number of stays observed in the same
    -- state and DRG at the selected hospitals. Every target group has peers.
    SELECT 'matched' AS mode, roster, ccn, avg_charge, avg_medicare, avg_total,
           discharges * target_stays / group_stays AS weight
    FROM other_hospitals JOIN leaders_by_group USING (roster, state, drg)
), peer_means AS (
    SELECT roster, mode, count(DISTINCT ccn) AS peers,
           weighted_avg(avg_charge, weight) AS peer_charge,
           weighted_avg(avg_medicare, weight) AS peer_medicare,
           weighted_avg(avg_total, weight) AS peer_total
    FROM weights GROUP BY roster, mode
), comparisons AS (
    -- Percent differences use the unrounded peer mean as denominator.
    SELECT CASE WHEN roster = 'published' THEN 'published_' || mode ELSE mode END AS mode,
           leaders, peers, stays, cells, aligned,
           round(charge, 2) AS charge, round(peer_charge, 2) AS peer_charge,
           round(100 * (charge / peer_charge - 1), 2) AS charge_pct,
           round(medicare, 2) AS medicare, round(peer_medicare, 2) AS peer_medicare,
           round(100 * (medicare / peer_medicare - 1), 2) AS medicare_pct,
           round(total, 2) AS total, round(peer_total, 2) AS peer_total,
           round(100 * (total / peer_total - 1), 2) AS total_pct
    FROM high_markup JOIN peer_means USING (roster)
)
SELECT * FROM comparisons
