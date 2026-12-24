/* Which source rows produced this number?
 *
 * The build materializes tables. In a read-only browser, reuse each exact
 * SELECT as a common table expression (CTE) and let DuckDB resolve the
 * input names in the warehouse schema. The last SELECT applies the clicked
 * filters and the display units. The SQL itself never travels in a URL.
 */
const warehouseMetric = (() => {
  "use strict";
  const finance = "warehouse/financial_gold.sql";
  const history = "warehouse/inpatient_history.sql";
  const study = "warehouse/inpatient_research.sql";

  // Locate both the executable body and the corresponding source lines in
  // the verified file bundle. Refuse an unexpected definition rather than
  // quietly substituting another formula or opening the wrong source line.
  function definition(path, start, stop = /;$/m) {
    const text = window.POA_WORKSPACE.find(file=>file.path===path)?.text;
    const marker = text?.match(start);
    const offset = marker && marker.index + marker[0].length;
    const rest = marker && text.slice(offset);
    const end = rest?.search(stop);
    if (!marker || end<1) throw Error("Missing model definition in "+path);
    const sql = rest.slice(0,end);
    const first = text.slice(0,offset).split("\n").length;
    const lines = sql.split("\n");
    return {sql, source(needle) {
      const index = lines.findIndex(line=>line.includes(needle));
      if (index<0) throw Error("Missing calculation in "+path);
      return [path,first+index,first,first+lines.length-1];
    }};
  }
  function model(path,name) {
    // Names here come only from fixed model names below.
    return definition(path,new RegExp("^CREATE (?:TEMP )?(?:TABLE|VIEW) "+name+" AS\\r?\\n","m"));
  }
  const cte = (name,body)=>name+" AS (\n"+body+"\n)";
  const query = (steps,output)=>"WITH "+steps.join(",\n")+"\n"+output+";";

  const labels = new Map([
    ["revenue","Net patient revenue"],["expense","Operating expenses"],
    ["service_income","Service income"],["pooled_margin","Combined margin"],
    ["reports","Reports"],["service_losses","Patient-service losses"],
    ["net_losses","Net losses"],["net_income","Net income"]
  ]);
  function project(key) {
    if (key==="pooled_margin") return "round(100 * pooled_margin, 2) AS margin_pct";
    if (key==="service_losses") return "service_losses, reports";
    return key;
  }
  const cohort = ()=>cte("gold_cohort",model(finance,"gold_cohort").sql);

  function dashboard(params,key) {
    if (!labels.has(key)) return;
    const {dashboard,maine} = window.POA_FINANCE.view;
    // Only release-backed combinations can supply the predicate. Keep
    // national rows separate from the states already included in them.
    const match = dashboard.find(row=>String(row.file_year)===params.get("year") &&
      row.kind===params.get("kind") && row.region===params.get("region"));
    if (!match) return;
    const {file_year:year,kind,region} = match;
    const filter = "file_year = "+year+" AND kind = '"+kind+"' AND region = '"+region+"'";
    const scope = params.get("scope");
    const name = labels.get(key);
    const gold = model(finance,"financial_dashboard");
    if (!scope) return {
      name, table:"warehouse.financial_dashboard",source:gold.source("AS "+key),
      note:region+" · "+year+" · "+(kind==="STH" ? "Short-term" : "Critical access")+
        " hospitals. All eligible summaries count, including those without an exact worksheet match.",
      sql:query([cohort(),cte("dashboard",gold.sql)],
        "SELECT "+project(key)+"\nFROM dashboard\nWHERE "+filter)
    };

    // The comparison bars and filing details exist only for the guided
    // Maine cohort. Their input SELECT lives inside the Python publisher.
    const row = maine.find(r=>r.report_id===params.get("report"));
    if (!row || region!=="ME" || year!==2022 || kind!=="STH") return;
    const detail = definition("pipeline/financial_view.py",/^    maine = records\(db, """\r?\n/m,/"""\)/);
    const rows = [
      cte("financial_lineage",model("warehouse/financial_views.sql","financial_lineage").sql),
      cte("maine_reports",detail.sql)
    ];
    const report = "report_id = '"+row.report_id+"'";
    if (scope==="selected" && ["revenue","expense","service_income"].includes(key)) return {
      name,table:"warehouse.financial_reports",source:detail.source(key),
      note:"Maine · 2022 · Report "+row.report_id+". This SQL comes from the Python briefing build.",
      sql:query(rows,"SELECT "+key+"\nFROM maine_reports\nWHERE "+report)
    };
    if (scope==="others" && key==="service_income") return {
      name,table:"warehouse.financial_dashboard",source:gold.source("AS service_income"),
      note:"Maine · 2022 · The chart subtracts report "+row.report_id+" from the cohort total in JavaScript. The final SELECT repeats that subtraction.",
      sql:query([cohort(),cte("dashboard",gold.sql),...rows],
        "-- Reproduce the chart’s subtraction using the two original model outputs.\n"+
        "SELECT d.service_income - m.service_income AS service_income\n"+
        "FROM dashboard d CROSS JOIN maine_reports m\nWHERE "+filter+"\n  AND "+report)
    };
  }

  function scenario(params,key) {
    const scenarios = new Map([["as_filed","As filed"],["count_once","Count once"],["omit_report","Omit report"]]);
    const choice = params.get("scenario");
    if (!scenarios.has(choice) || !["revenue","expense","service_income","pooled_margin","service_losses"].includes(key)) return;
    const maine = model(finance,"financial_maine");
    // This exact filing is in hcris-2022. Read its edition before the
    // source model checks both worksheet coordinates and archive members.
    const steps = [cohort(),
      cte("financial_cells","SELECT * FROM warehouse.financial_cells WHERE edition = 'hcris-2022'"),
      cte("gold_subtotal",model(finance,"gold_subtotal").sql),cte("scenarios",maine.sql)];
    const selected = "FROM scenarios\nWHERE scenario = '"+choice+"'";
    let output = "SELECT "+project(key)+"\n"+selected;
    const simulation = key==="pooled_margin" && params.get("scope")==="simulation";
    const single = key==="revenue" && params.get("scope")==="ranking";
    if (simulation || single) {
      // Match the chart's reordering of the original ten. Calculate the
      // margin first so the ranking can never multiply cohort dollars.
      steps.push(cte("selected_case","SELECT * "+selected),
        cte("adjusted",`-- Only the matched Bangor report can change.
SELECT r.label, r.atlas_id, r.atlas_id = s.report AS is_bangor,
       r.published_revenue -
         CASE WHEN s.scenario = 'count_once' AND r.atlas_id = s.report
              THEN s.repeated ELSE 0 END AS net_revenue,
       r.rank AS original_rank
FROM warehouse.financial_ranking r CROSS JOIN selected_case s
WHERE NOT (s.scenario = 'omit_report' AND r.atlas_id = s.report)`),
        cte("ranked",`SELECT *, row_number() OVER (ORDER BY net_revenue DESC, original_rank) AS place
FROM adjusted`));
    }
    if (single) {
      // Filter after the window so the selected hospital keeps its place.
      const {ranking,scenarios:cases} = window.POA_FINANCE.view;
      const row = ranking.find(h=>h.atlas_id===params.get("report"));
      if (!row || (choice==="omit_report" && cases.some(c=>c.report===row.atlas_id))) return;
      return {
        name:row.label+" · "+scenarios.get(choice),table:"warehouse.financial_maine",source:maine.source("AS reduction"),
        note:"The chart applies the same filing rule to the published list. The last SELECT keeps just this hospital.",
        sql:query(steps,"SELECT net_revenue AS revenue, label, place, original_rank\nFROM ranked\nWHERE atlas_id = '"+row.atlas_id+"'")
      };
    }
    if (simulation) {
      steps.push(cte("ranking_summary",`-- Reduce the list to one row before combining the two answers.
SELECT max(label) FILTER (WHERE place = 1) AS leader,
       max(place) FILTER (WHERE is_bangor) AS bangor_rank,
       max(net_revenue) FILTER (WHERE is_bangor) AS bangor_usd,
       count(*) AS ranked
FROM ranked`));
      output = `-- Ranked hospitals and margin reports have different populations.
SELECT round(100 * pooled_margin, 2) AS margin_pct,
       leader, bangor_rank, bangor_usd, ranked, reports
FROM selected_case CROSS JOIN ranking_summary`;
    }
    return {
      name:simulation ? "Margin and ranking" : labels.get(key),table:"warehouse.financial_maine",source:maine.source("AS "+key),
      note:"Maine · 2022 · "+scenarios.get(choice)+". The original filings stay unchanged.",
      sql:query(steps,output)
    };
  }

  function coverage(params,key) {
    const metrics = new Map([
      ["discharges","Provider stays"],["disclosed","Stays in published groups"],
      ["visible_pct","Share disclosed"],["net_gap","Gap between files"],
      ["payment_per_discharge","Medicare dollars per stay"]
    ]);
    const year = params.get("year");
    if (!metrics.has(key) || !/^(201[3-9]|202[0-4])$/.test(year)) return;
    const annual = model(history,"inpatient_year");
    // The briefing shows the share and the nearest dollar. Preserve the
    // model's two different denominators for volume and priced stays.
    const projection = key==="visible_pct" ? "round(100 * disclosed / discharges, 1) AS visible_pct" :
      key==="payment_per_discharge" ? "round(payment_per_discharge) AS payment_per_discharge" : key;
    return {
      name:metrics.get(key),table:"warehouse.inpatient_year",
      source:annual.source("AS "+(key==="visible_pct" ? "disclosed" : key)),
      note:"Calendar "+year+" · All reported stays count for volume. The payment average uses only stays with reported payments.",
      sql:query([cte("annual",annual.sql)],"SELECT "+projection+"\nFROM annual\nWHERE year = "+year)
    };
  }

  function research(params,key) {
    // Historical links predate the CY option and always meant federal FY.
    const period = params.get("period") ?? "FY", cutoff = params.get("cutoff");
    const weighting = params.get("weighting"), cohort = params.get("cohort");
    if (key!=="round_first" || !["FY","CY"].includes(period) || !["99","100"].includes(cutoff) ||
        !["hospital","stay"].includes(weighting) || !["all","aligned"].includes(cohort)) return;
    const result = model(study,"inpatient_sensitivity");
    return {
      name:"Hypothetical payment difference",table:"warehouse.inpatient_sensitivity",source:result.source("AS round_first"),
      note:period+"2014 · Equal weight per "+weighting+" · "+(cohort==="all" ? "All disclosed hospitals" : "Exact dates only")+
        ". The study rounds the gap before multiplying. This is a hypothetical difference.",
      sql:query([cte("inpatient_results",model(study,"inpatient_results").sql),cte("sensitivity",result.sql)],
        "SELECT round_first\nFROM sensitivity\nWHERE period = '"+period+"' AND cutoff = "+cutoff+
        "\n  AND cohort = '"+cohort+"' AND weighting = '"+weighting+"'")
    };
  }

  // Reapply the paper's 100-stay boundary to each edition independently.
  // The source table and partition are fixed by the reviewed releases.
  // Never inherit the optional cost-report filter or the slider setting.
  function annualStudy(params,key) {
    const period=params.get("period"), year=params.get("year");
    const fiscal=period==="FY";
    const names=new Map([
      ["hospital_gap","All hospitals · Equal hospital weights"],
      ["hospital_common","Shared states · Equal hospital weights"],
      ["hospital_mix","Same state mix · Equal hospital weights"],
      ["stay_gap","All hospitals · Equal discharge weights"],
      ["stay_common","Shared states · Equal discharge weights"],
      ["stay_mix","Same state mix · Equal discharge weights"]
    ]);
    if (params.get("from")!=="claims" || !names.has(key) || params.get("cutoff")!=="100" ||
        params.has("cohort") || params.has("weighting") ||
        !["FY","CY"].includes(period) || !(fiscal ? /^201[1-7]$/ : /^(201[3-9]|202[0-4])$/).test(year)) return;
    const table=fiscal ? "warehouse.claims_legacy_service" : "warehouse.inpatient_service";
    const partition=fiscal ? "fiscal_year" : "year";
    const output=[key,...[...names.keys()].filter(field=>field!==key)]
      .map(field=>"ROUND("+field+", 2) AS "+field).join(",\n       ");
    return {
      name:period+year+" · "+names.get(key),table,
      note:"Lower minus higher volume, Medicare dollars per stay. The cutoff is 100 disclosed stays. "+
        "Shared states have both groups. The final comparison gives both groups the same state shares.",
      sql:`WITH hospital_rows AS (
  -- One row per reporting hospital. Keep reported zeros.
  SELECT state, discharges, avg_medicare, discharges <= 100 AS low_volume
  FROM ${table}
  WHERE ${partition} = ${year} AND drg = '470' AND avg_medicare IS NOT NULL
), by_state AS (
  -- A hospital gets one vote in the paper, or one per stay in the alternative.
  SELECT state, low_volume, COUNT(*) AS hospitals, SUM(discharges) AS stays,
         SUM(avg_medicare) AS sum_means, SUM(discharges * avg_medicare) AS paid
  FROM hospital_rows
  GROUP BY state, low_volume
), national AS (
  -- Use all disclosed hospitals before checking which states have both groups.
  SELECT low_volume, SUM(hospitals) AS hospitals, SUM(stays) AS stays,
         SUM(sum_means) / SUM(hospitals) AS avg_hospital,
         SUM(paid) / SUM(stays) AS avg_stay
  FROM by_state
  GROUP BY low_volume
), shared AS (
  -- Pair one lower-volume row with one higher-volume row per state.
  SELECT l.state, l.hospitals AS low_n, h.hospitals AS high_n,
         l.stays AS low_stays, h.stays AS high_stays,
         l.sum_means AS low_sum, h.sum_means AS high_sum,
         l.paid AS low_paid, h.paid AS high_paid,
         l.sum_means / l.hospitals - h.sum_means / h.hospitals AS hospital_diff,
         l.paid / l.stays - h.paid / h.stays AS stay_diff
  FROM by_state l JOIN by_state h USING (state)
  WHERE l.low_volume AND NOT h.low_volume
), comparisons AS (
  SELECT COUNT(*) AS common_states, COUNT_IF(stay_diff > 0) AS positive_states,
         SUM(low_n + high_n) AS common_hospitals,
         SUM(low_stays + high_stays) AS common_stays,
         -- Restrict to these states, keeping each group's own distribution.
         SUM(low_sum) / SUM(low_n) - SUM(high_sum) / SUM(high_n) AS hospital_common,
         SUM(low_paid) / SUM(low_stays) - SUM(high_paid) / SUM(high_stays) AS stay_common,
         -- Give both groups the same mix using each state's combined counts.
         SUM(hospital_diff * (low_n + high_n)) / SUM(low_n + high_n) AS hospital_mix,
         SUM(stay_diff * (low_stays + high_stays)) / SUM(low_stays + high_stays) AS stay_mix
  FROM shared
), results AS (
  SELECT l.avg_hospital - h.avg_hospital AS hospital_gap,
         l.avg_stay - h.avg_stay AS stay_gap,
         l.hospitals + h.hospitals AS hospitals, l.stays + h.stays AS stays,
         (SELECT COUNT(DISTINCT state) FROM by_state) AS states, c.*
  FROM national l CROSS JOIN national h CROSS JOIN comparisons c
  WHERE l.low_volume AND NOT h.low_volume
)
SELECT ${output},
       hospitals, stays, states, common_states, common_hospitals, common_stays, positive_states
FROM results;`
    };
  }

  // The replay starts with provider-level records, not the 16 precomputed
  // results. Keep the two published cutoffs intact and add one distinct
  // slider value to the original Gold model when a reviewer requests it.
  function replay(params,key) {
    const measures = new Map([
      ["round_first",["Hypothetical difference · Round the gap first","AS round_first"]],
      ["unrounded",["Hypothetical difference · Round the total last","AS unrounded"]],
      ["low_mean",["Lower-volume mean payment","w.low_mean, w.high_mean"]],
      ["high_mean",["Higher-volume mean payment","w.low_mean, w.high_mean"]],
      ["gap",["Payment gap per stay","AS gap"]],
      ["low_cases",["Lower-volume stays","AS low_cases"]],
      ["high_cases",["Higher-volume stays","AS high_cases"]],
      ["low_hospitals",["Lower-volume hospitals","AS low_hospitals"]],
      ["high_hospitals",["Higher-volume hospitals","AS high_hospitals"]]
    ]);
    const period = params.get("period"), cutoff = Number(params.get("cutoff"));
    const weighting = params.get("weighting"), cohort = params.get("cohort");
    if (params.get("from")!=="claims" || params.get("scope")!=="replay" ||
        !["FY","CY"].includes(period) || !["hospital","stay"].includes(weighting) ||
        !["all","aligned"].includes(cohort) || !Number.isInteger(cutoff) ||
        cutoff<25 || cutoff>250 || String(cutoff)!==params.get("cutoff")) return;
    if (!measures.has(key)) {
      if (cohort==="aligned" && weighting==="stay") return stateMixQuery(false,period,cutoff,key);
      return;
    }
    const [name,needle] = measures.get(key);
    const grouped = model(study,"inpatient_results"), result = model(study,"inpatient_sensitivity");
    const published = "VALUES (99),(100)";
    if (!grouped.sql.includes(published)) throw Error("Review the published study thresholds.");
    const custom = cutoff!==99 && cutoff!==100;
    const groups = custom ? grouped.sql.replace(published,published+",("+cutoff+")") : grouped.sql;

    // Round for display only after the model has multiplied by the lower
    // group's cases. Return its two denominators beside the selected value.
    // The matched margins stay fractions. Gold leaves both NULL for 'all'.
    const details = ["low_mean","high_mean","gap","low_cases","high_cases",
      "low_hospitals","high_hospitals","low_margin","high_margin"];
    const project = field => ["unrounded","low_mean","high_mean","gap"].includes(field) ?
      "round("+field+", 2) AS "+field : field;
    const output = [key,...details.filter(field=>field!==key)].map(project).join(",\n       ");
    return {
      name,table:"warehouse.inpatient_study",source:result.source(needle),
      note:period+"2014 · "+cutoff+" stays or fewer · Equal weight per "+weighting+" · "+
        (cohort==="aligned" ? "Exact report dates only. Margins cover all payers." :
          "All disclosed hospitals. Margins require matching dates.")+" The difference is hypothetical.",
      sql:query([
        cte("inpatient_study","SELECT * FROM warehouse.inpatient_study"),
        cte("inpatient_results",(custom ? "-- Add the selected cutoff alongside 99 and 100.\n" : "")+groups),
        cte("sensitivity",result.sql)
      ],"SELECT "+output+"\nFROM sensitivity\nWHERE period = '"+period+"' AND cutoff = "+cutoff+
        "\n  AND cohort = '"+cohort+"' AND weighting = '"+weighting+"'")
    };
  }

  // Cross-check two independent claims series. Facility rows describe
  // payments. Professional submissions can include denials. Never join
  // them to estimate unique procedures or attribute a patient transfer.
  function careSettings(params,key) {
    const professional=params.get("scope")==="psps", year=params.get("year");
    const choice=params.get("scenario"), expanded=choice==="expanded";
    if (params.get("from")!=="claims" || !/^20(1[89]|2[0-4])$/.test(year) ||
        !["base","expanded"].includes(choice) || (!professional && expanded && Number(year)<2020)) return;
    // A separate geographic check excludes Maryland on both sides.
    // It keeps CY2017 fixed and applies identical state weights to
    // outpatient and inpatient mean payments in the selected year.
    const geography=["aligned_pct","adjusted_gap","lower_count"];
    if (!professional && geography.includes(key)) {
      const output=[key,...geography.filter(k=>k!==key)].join(", ");
      return {name:year+" · Same states and payment weights",table:"warehouse.joint_activity",
        note:"The gap is inpatient minus outpatient. The weights give both settings the same geography. Patient mix still differs.",
        source:["warehouse/joint_activity.sql",5,1,15],
        sql:`WITH matched AS (
  SELECT fips, SUM(units) FILTER (year=2017) AS baseline,
         SUM(units) FILTER (year=${year} AND setting='IP') AS stays,
         SUM(units) FILTER (setting='OP') AS services,
         SUM(units*unit_payment) FILTER (year=${year} AND setting='IP') / stays AS inpatient,
         SUM(units*unit_payment) FILTER (setting='OP') / services AS outpatient
  FROM warehouse.joint_activity
  WHERE geo_level='State' AND year IN (2017, ${year})
    AND code IN ('470', '27130', '27447'${expanded?", '522'":""})
  GROUP BY fips
  HAVING baseline > 0 AND stays > 0 AND services > 0
), comparison AS (
  SELECT ROUND(100.0 * SUM(services) / SUM(baseline-stays), 1) AS aligned_pct,
         ROUND(SUM((inpatient-outpatient)*(stays+services)) / SUM(stays+services), 2) AS adjusted_gap,
         COUNT_IF(outpatient < inpatient) AS lower_count
  FROM matched
)
SELECT ${output}
FROM comparison;`};
    }
    const metrics=["relative_pct","baseline","inpatient","decline","growth","outpatient",
      ...(professional?["centers"]:["base_payment","inpatient_payment","outpatient_payment","blended"])];
    if (!metrics.includes(key)) return;
    const table=professional?"warehouse.claims_psps":"warehouse.joint_activity";
    // The requested column is first so the workspace checks it against
    // the chart. Every column and filter above comes from a closed list.
    const columns=[key,...metrics.filter(k=>k!==key)].join(", ");
    const byYear=professional ?
`  -- Only disclosed submissions by orthopedic surgeons. Missing cells
  -- stay unknown. The 2017 ASC total covers disclosed knees only.
  SELECT year, SUM(submitted) FILTER (setting='IP') AS inpatient,
         SUM(submitted) FILTER (setting='OP') AS outpatient,
         SUM(submitted) FILTER (setting='ASC') AS centers
  FROM warehouse.claims_psps
  WHERE year IN (2017, ${year}) AND hcpcs IN ('27130','27447')
  GROUP BY year` :
`  -- Use national estimates. Do not add the underlying state rows.
  -- The 2017 reference predates outpatient coverage for both codes.
  SELECT year, SUM(units) FILTER (setting='IP') AS inpatient,
         SUM(units) FILTER (setting='OP') AS outpatient,
         SUM(units * unit_payment) FILTER (setting='IP') / inpatient AS ip_mean,
         SUM(units * unit_payment) FILTER (setting='OP') / outpatient AS op_mean,
         SUM(units * unit_payment) / SUM(units) AS combined_mean
  FROM warehouse.joint_activity
  WHERE geo_level='National' AND year IN (2017, ${year})
    AND code IN ('470', '27130', '27447'${expanded?", '522'":""})
  GROUP BY year`;
    const extra=professional?
`now.outpatient - base.outpatient${expanded?" + now.centers - base.centers":""} AS growth,
         now.centers`:
`now.outpatient AS growth, ROUND(base.ip_mean, 2) AS base_payment,
         ROUND(now.ip_mean, 2) AS inpatient_payment,
         ROUND(now.op_mean, 2) AS outpatient_payment,
         ROUND(now.combined_mean, 2) AS blended`;
    return {table,name:"2017 to "+year+" · "+(professional?"Surgeon submissions":"Facility bills"),
      note:professional?"Disclosed submissions only. Keep professional bills separate from facility records.":
        "The ratio compares outpatient services with the decline in stays. Payments are nominal dollars per billed unit.",
      source:professional?["pipeline/psps.py",87,87,124]:["warehouse/joint_activity.sql",5,1,15],
      sql:`WITH annual AS (
${byYear}
), comparison AS (
  SELECT base.inpatient AS baseline, now.inpatient, now.outpatient,
         base.inpatient - now.inpatient AS decline,
         ${extra}
  FROM annual base CROSS JOIN annual now
  WHERE base.year=2017 AND now.year=${year}
), relative_size AS (
  -- A ratio of volumes cannot identify individual changes of setting.
  SELECT ROUND(100.0 * growth / NULLIF(decline,0), 1) AS relative_pct, *
  FROM comparison
)
SELECT ${columns}
FROM relative_size;`};
  }

  // Reuse the exact Gold SELECT that produced each chart. No URL text
  // becomes SQL until the value has matched the finite set of choices.
  function checkMetric(params,key) {
    if (params.get("from")!=="claims") return;
    const scope=params.get("scope"), year=params.get("year"), scenario=params.get("scenario");
    let table,name,note,view,columns,where="",field=key;
    if (scope==="quality") {
      table="quality_intervals";
      // A modeled label is a sensitivity result. Never substitute the
      // archive audit or its national benchmark for this selected trial.
      // Pick scope, family, or one measure from a closed dictionary. The
      // public rows have no provider keys, so only counts of labels run here.
      if (key.startsWith("wd_")) {
        const trial=params.get("trial"), rounded=params.get("rounded");
        if (!["0","1","2"].includes(trial) || !["0","1"].includes(rounded)) return;
        const match=/^wd_([a-z0-9_]+)_(changed|labels|better|worse|lost|retained|mismatches|outside_count)$/.exec(key);
        if (!match) return;
        const [,scope,field]=match;
        const codes=["COMP_HIP_KNEE","Hybrid_HWM","MORT_30_AMI","MORT_30_CABG","MORT_30_COPD",
          "MORT_30_HF","MORT_30_PN","MORT_30_STK","READM_30_AMI","READM_30_CABG","READM_30_COPD",
          "READM_30_HF","READM_30_HIP_KNEE","READM_30_PN","EDAC_30_AMI","EDAC_30_HF","EDAC_30_PN"];
        const code=codes.find(c=>c.toLowerCase()===scope);
        const family=["days","readmission","complication","hybrid","mortality"].find(c=>c===scope);
        if (!code && !family && !["all","rates"].includes(scope)) return;
        if (trial!=="0" && (family==="hybrid" || code==="Hybrid_HWM")) return;
        const filter=code ? " AND measure = '"+code+"'" : family ? " AND family = '"+family+"'" :
          scope==="rates" ? " AND family <> 'days'" : "";
        const file="warehouse/withdrawal_replay.sql";
        const rows=model(file,"withdrawal_rows"), summary=model(file,"withdrawal_replay");
        return {table:"warehouse.quality_intervals",
          name:["May to August","April to August","Historical check"][trial]+" · "+(code||scope),
          source:summary.source(" AS "+field),
          note:"One comparison per hospital and measure. Counts reflect a scenario. "+
            (rounded==="1"?"Round endpoints to one decimal.":"Use unrounded modeled endpoints."),
          sql:query([cte("withdrawal_rows",rows.sql),cte("withdrawal_replay",summary.sql)],
            "SELECT sum("+field+")::BIGINT AS "+key+", sum(labels)::BIGINT AS comparisons,\n"+
            "       sum(better) AS new_favorable, sum(worse) AS new_adverse, sum(lost) AS now_average\n"+
            "FROM withdrawal_replay\nWHERE trial = "+trial+" AND rounded = "+rounded+filter)};
      }
      if (key.startsWith("ci_")) {
        const trial=params.get("trial"), rounded=params.get("rounded");
        if (!["0","1","2"].includes(trial) || !["0","1"].includes(rounded)) return;
        const field=key.slice(3);
        const fields=["different","hospitals","national","prior_better","prior_worse",
          "new_better","new_worse","gained_better","gained_worse","lost","retained",
          "reversals","large_changes","large_hospitals","rule_misses","train_n",
          "train_adjacent","target_adjacent"];
        if (!fields.includes(field)) return;
        const replay=model("warehouse/interval_replay.sql","interval_replay");
        const select=[field+" AS "+key,...fields.filter(k=>k!==field),"train_r2","target_r2","slope","intercept"];
        return {table:"warehouse."+table,name:["May to August · 2026","April 2025 to August 2026",
              "Historical check · May 2026"][trial],
          note:"Sensitivity only. The public data lack individual claims and fitted hospital effects. "+
            (rounded==="1"?"Round interval endpoints to 0.1 percentage point before comparing.":"Compare modeled endpoints before rounding."),
          source:replay.source(" AS "+field),
          sql:query([cte("interval_replay",replay.sql)],
            "SELECT "+select.join(", ")+"\nFROM interval_replay\nWHERE trial = "+trial+" AND rounded = "+rounded)};
      }
      // An exploratory check across differently scaled measures. Work
      // within each measure. Missing intervals stay null after suppression.
      if (key==="other_measures") {
        return {table:"warehouse.quality_intervals",name:"Did the pattern repeat?",
          source:["pipeline/benchmark.py",29,25,31],
          note:"More negative correlations mean larger caseloads tend to have narrower intervals. OP measures provide a check outside the withdrawal. Reporting windows differ.",
          sql:`-- Keep every measure, even if an entire release has no intervals.
-- Compare associations within measures, never the rates across them.
WITH signals AS (
  SELECT measure, revision, count(low_estimate) AS intervals,
         round(corr(ln(cases), ln(high_estimate / low_estimate)), 3) AS association
  FROM warehouse.quality_intervals
  WHERE revision IN ('2026-05-13','2026-08-13','2026-09-30')
    AND NOT starts_with(measure, 'EDAC_')
  GROUP BY measure, revision
)
SELECT measure,
       max(association) FILTER (revision='2026-05-13') AS may,
       max(association) FILTER (revision='2026-08-13') AS august,
       max(intervals) FILTER (revision='2026-08-13') AS august_intervals,
       max(intervals) FILTER (revision='2026-09-30') AS september_intervals
FROM signals
GROUP BY measure
ORDER BY CASE WHEN measure LIKE '%HIP_KNEE' THEN 0 ELSE 1 END, measure;`};
      }
      const width=/^(may|august)_width_(25|50|100|200|500)$/.exec(key);
      if (width) {
        view="quality_widths";
        name="Interval width by case count";
        note="Median interval width as a percentage of the rate. May and August used different reporting windows. CMS withdrew the August intervals.";
        field=width[1]+"_width";
        columns="band may_width august_width may_count august_count";
        where=" WHERE band = "+width[2];
      } else {
        view="quality_diff";
        name="What did CMS withdraw?";
        note="Matched on facility, measure, and dates before publication. August comparisons are withdrawn. Never use them to rank hospitals.";
        columns="matched benchmark unchanged changed removed labels better worse small inconsistent touching";
      }
    } else if (scope==="enrollment" && /^20(1[89]|2[0-4])$/.test(year) && /^[012]$/.test(scenario)) {
      table="medicare_enrollment";
      view="enrollment_effect";
      name=year+" · Original Medicare Part A";
      note="Compare 2017 with "+year+" using "+["the 2017 rate","the later rate","the mean of both rates"][scenario]+". This is a decomposition of DRG 470 volume.";
      columns="year scenario baseline stays decline part_a_2017 part_a rate_2017 rate_now exposure_drop rate_drop fewer share residual";
      where=" WHERE year = "+year+" AND scenario = "+scenario;
    } else if (scope==="spending" && /^20(1[4-9]|2[0-4])$/.test(year)) {
      table="medicare_geography";
      view="spending_ranks";
      name=year+" · Actual and standardized spending";
      note="All ages, by residence. Rank all 50 states and DC first. CMS standardizes payments, but health needs can still differ.";
      columns="year jurisdictions moved ca_actual fl_actual ca_standard fl_standard actual_gap standard_gap ca_before fl_before ca_after fl_after ca_stays fl_stays actual_spread standard_spread";
      where=" WHERE year = "+year;
    } else return;
    const allowed=columns.split(" ");
    if (!allowed.includes(field)) return;
    const body=model("warehouse/medicare_checks.sql",view);
    const output=[field===key ? field : field+" AS "+key,...allowed.filter(x=>x!==field)];
    return {table:"warehouse."+table,name,note,source:body.source(field),
      sql:query([cte(view,body.sql)],"SELECT "+output.join(", ")+"\nFROM "+view+where)};
  }

  // Every selectable field has a fixed model, scope, and filter shape.
  // A URL can request a number, never an expression or a file to execute.
  // Keep the original FY selection as the first CTE so the worker can
  // prove it needs only the 2011 or 2012 claims partition.
  function hospitalMetric(params, key) {
    const scope=params.get("scope"), value=params.get("scenario") || "";
    const year=params.get("year") || "";
    const isIncome=params.get("step")==="income";
    if (params.get("from")!=="claims" || isIncome!==["income","funding"].includes(scope)) return;
    let file=isIncome ? "warehouse/hospital_income.sql" : "warehouse/bayonne.sql";
    let table="inpatient_finance", fields, name, note, where, display;
    switch (scope) {
      case "groups":
        if (!/^[0-9]{3}$/.test(value)) return;
        table="claims_legacy_service";
        fields="discharges reporting_providers charge_rank total_rank medicare_rank charge_usd total_usd medicare_usd times_total times_medicare disclosed_groups first_charges first_total first_medicare high_total high_medicare";
        name="Bayonne · DRG "+value;
        note="FY2011 · Rank within each of the 100 national diagnosis groups, then select Bayonne. CMS reports groups with at least 11 stays.";
        where="drg = '"+value+"'";
        display="drg, discharges, charge_rank, total_rank, medicare_rank, charge_usd, total_usd, medicare_usd, reporting_providers, source_row";
        break;
      case "timeline":
        if (!/^20(?:1[3-9]|2[0-4])$/.test(year)) return;
        fields="ratio_rank peers_including_self charge_to_total discharges charges total_payment medicare net_patient_revenue expense service_income net_income";
        name="Bayonne · "+year;
        note="Rank Original Medicare inpatient charge-to-payment ratios before joining all-payer finances for the same dates. Each provider counts once.";
        where="year = "+year;
        display="year, ratio_rank, charge_to_total, service_income, report_id, starts, ends, worksheet_status, source_row, csv_record";
        break;
      case "filings":
        if (!["2011","2024"].includes(year)) return;
        fields="gross deductions revenue expense patient_service_income calculated_service_income calculated_revenue net_income";
        name="Bayonne · G-3 · "+year;
        table="financial_cells";
        note="Recompute income from the original G-3 amounts. These are calendar-year, all-payer figures.";
        where="file_year = "+year;
        display="report_id, revenue, expense, calculated_service_income, patient_service_income, numeric_member, source_row";
        break;
      case "forefront":
        fields="hospitals stays mean_ratio sd low high below_one below_one_medicare";
        name="Health Affairs · FY2011";
        table="claims_legacy_service";
        note="Partial reproduction. The denominator changes from total payments to Medicare’s share. Each disclosed stay has equal weight.";
        display="mean_ratio, sd, low, high, below_one, below_one_medicare, hospitals, stays";
        break;
      case "markup":
        if (!["matched","pooled","published_matched","published_pooled"].includes(value)) return;
        file="warehouse/markup_study.sql";
        table="claims_legacy_service";
        fields="leaders peers stays cells aligned charge peer_charge charge_pct medicare peer_medicare medicare_pct total peer_total total_pct";
        name=(value.startsWith("published_") ? "Published 50" : "Our 50")+" · "+(value.endsWith("matched") ? "Same mix" : "Pooled");
        note=(value.startsWith("published_") ?
          "49 of 50 hospitals from Appendix A have disclosed FY2012 stays. Texas General is absent." :
          "All 50 hospitals selected from Worksheet C have disclosed FY2012 stays.")+
          " The source lists overlap at 48 hospitals. Only eight reporting periods align with claims.";
        where="mode = '"+value+"'";
        display="mode, charge_pct, medicare_pct, total_pct, leaders, peers, stays, cells, aligned";
        break;
      case "income":
        if (!/^20(?:1[7-9]|20)$/.test(year) || !/^[01]$/.test(value)) return;
        fields="providers prior_stays stays prior_margin_pct margin_pct change_points both_declined higher_net_income share_pct";
        if (year==="2020") fields+=" same_report line_recorded positive_funding funding_at_least_increase";
        name="Hospital income · "+year+(value==="1" ? " · Exact IDs" : "");
        note="One provider, one vote. Same calendar dates for five years. The optional filter requires matching worksheet IDs in both comparison years.";
        where="year = "+year+" AND exact_only = "+value;
        display="year, providers, prior_margin_pct, margin_pct, both_declined, higher_net_income, share_pct";
        if (year==="2020") display+=", same_report, line_recorded, positive_funding, funding_at_least_increase";
        break;
      case "funding":
        if (!/^[0-9A-Z]{6}$/.test(value)) return;
        fields="prior_stays stays prior_service_income service_income prior_net_income net_income change_net_income funding";
        name="Worksheet G-3 · "+value;
        table="financial_cells";
        note="Calendar 2020 · Line 24.50 combines types of pandemic support. A NULL means no usable entry for that report.";
        where="ccn = '"+value+"'";
        display="name, ccn, change_net_income, funding, report_id, worksheet_status, source_row";
        break;
      default: return;
    }
    if (!fields.split(" ").includes(key)) return;
    const cols=[key,...display.split(", ").filter(k=>k!==key)].join(", ");
    const sourceText=window.POA_WORKSPACE.find(f=>f.path===file)?.text;
    if (!sourceText) throw Error("Missing hospital study model");
    const marker=scope==="markup" ? "" : "-- study: "+scope+"\n";
    const text=sourceText.replace(/\r\n/g,"\n");
    const start=marker ? text.indexOf(marker) : 0;
    if (start<0) throw Error("Missing study definition");
    const body=text.slice(start+marker.length).split("\n-- study: ")[0].trimEnd().replace(/;$/,"");
    const first=text.slice(0,start+marker.length).split("\n").length;
    const lines=body.split("\n");
    const alias=new RegExp("\\bAS "+key+"\\b","i");
    const column=new RegExp("\\b"+key+"\\b","i");
    let index=lines.findIndex(line=>alias.test(line));
    if (index<0) index=lines.findIndex(line=>!line.startsWith("--") && column.test(line));
    if (index<0) throw Error("Unknown source expression");
    let sql;
    if (scope==="groups" || scope==="markup") {
      const last=scope==="groups" ? "SELECT * FROM bayonne ORDER BY drg" : "SELECT * FROM comparisons";
      if (!body.endsWith(last)) throw Error("Unexpected study model");
      sql=body.slice(0,-last.length)+"SELECT "+cols+"\nFROM "+
          (scope==="groups" ? "bayonne" : "comparisons")+"\nWHERE "+where+";";
    } else {
      sql=query([cte("study_result",body)],"SELECT "+cols+"\nFROM study_result"+(where ? "\nWHERE "+where : ""));
    }
    return {name:name+" · "+key.replaceAll("_"," "),table:"warehouse."+table,sql,note,
      source:[file,first+index,first,first+lines.length-1]};
  }

  function metric(params) {
    const key = params.get("metric");
    if (!key || params.get("from")==="national") return;
    switch (params.get("step")) {
      case "bayonne":
      case "income": return hospitalMetric(params,key);
      case "dashboard": return dashboard(params,key);
      case "decision": return scenario(params,key);
      case "coverage": return coverage(params,key);
      case "checks": return checkMetric(params,key);
      case "research":
        if (["psps","settings"].includes(params.get("scope"))) return careSettings(params,key);
        if (params.get("scope")==="years") return annualStudy(params,key);
        return params.has("scope") ? replay(params,key) : research(params,key);
    }
  }
  // The worker installs this exact, trusted declaration once before
  // accepting any visitor queries. The editor only issues read-only SQL.
  metric.marginMacro = ()=>definition(finance,/^(?=CREATE TEMP MACRO gold_margin\()/m).sql+";";
  return metric;
})();
