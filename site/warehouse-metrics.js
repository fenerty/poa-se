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

  function metric(params) {
    const key = params.get("metric");
    if (!key || params.get("from")==="national") return;
    switch (params.get("step")) {
      case "dashboard": return dashboard(params,key);
      case "decision": return scenario(params,key);
      case "coverage": return coverage(params,key);
      case "research": return params.has("scope") ? replay(params,key) : research(params,key);
    }
  }
  // The worker installs this exact, trusted declaration once before
  // accepting any visitor queries. The editor only issues read-only SQL.
  metric.marginMacro = ()=>definition(finance,/^(?=CREATE TEMP MACRO gold_margin\()/m).sql+";";
  return metric;
})();
