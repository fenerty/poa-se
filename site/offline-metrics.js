/* Offline ZIP only. Pages excludes this file and its SQLite snapshot.
   The smaller review edition preserves a self-contained dashboard exercise
   without fetching the warehouse. Never read executable text from a URL. */
function metricQuery(params, tables) {
  const key = params.get("metric");
  const step = params.get("step");
  if (!key) return;
  const year = Number(params.get("year"));
  const finance = "warehouse/financial_gold.sql";
  const history = "warehouse/inpatient_history.sql";

  // Only listed expressions may enter a query. Payment denominators exclude
  // the stays of providers for which the payment amount is absent.
  const claims = new Map([
    ["discharges", ["Provider stays", "SUM(discharges)", 45]],
    ["disclosed", ["Stays in published groups", "SUM(visible_cases)", 46]],
    ["visible_pct", ["Share disclosed", "ROUND(100.0 * SUM(visible_cases) / SUM(discharges), 1)", 46]],
    ["net_gap", ["Gap between files", "SUM(discharges) - SUM(visible_cases)", 46]],
    ["payment_per_discharge", ["Medicare dollars per stay",
      "ROUND(1.0 * SUM(medicare) /\n       SUM(CASE WHEN medicare IS NOT NULL THEN discharges END))", 50]]
  ]);
  if (step === "coverage" && claims.has(key) && Number.isInteger(year) && year >= 2013 && year <= 2024) {
    const [name, expression, line] = claims.get(key);
    return {name, table:"silver.inpatient_provider", source:[history,line,44,55],
      note:"Calendar " + year + " · Hospital totals include repeat stays. Disclosed diagnosis counts overlap those totals.",
      sql:`SELECT ${expression} AS ${key}
FROM silver.inpatient_provider
WHERE year = ${year};`};
  }
  if (step === "research" && params.has("scope")) return offlineStudyReplay(params,key);
  if (key === "round_first" && step === "research" && params.get("period")!=="CY") {
    const cutoff = params.get("cutoff") === "99" ? 99 : 100;
    const stay = params.get("weighting") === "stay";
    const matched = params.get("cohort") === "aligned";
    const mean = stay ? "SUM(discharges * avg_medicare) / SUM(discharges)" : "AVG(avg_medicare)";
    return {name:"Hypothetical payment difference", table:"silver.inpatient_study",
      source:["warehouse/inpatient_research.sql",50,39,51],
      note:`FY2014 · Equal weight per ${stay?"stay":"hospital"} · ${matched?"Exact report matches":"All disclosed hospitals"}. Round the gap before multiplying.`,
      sql:`WITH cohorts AS (
  SELECT discharges <= ${cutoff} AS low, SUM(discharges) AS stays,
         ${mean} AS payment
  FROM silver.inpatient_study${matched?"\n  WHERE report_id IS NOT NULL":""}
  GROUP BY low
)
SELECT ROUND(l.payment - h.payment) * l.stays AS round_first
FROM cohorts l CROSS JOIN cohorts h
WHERE l.low = 1 AND h.low = 0;`};
  }

  const financial = new Map([
    ["revenue",["Net patient revenue","SUM(revenue)",25,74]],
    ["expense",["Operating expenses","SUM(expense)",25,75]],
    ["service_income",["Service income","SUM(service_income)",26,75]],
    ["pooled_margin",["Combined margin","ROUND(100.0 * SUM(service_income) / NULLIF(SUM(revenue), 0), 2)",27,77]],
    ["reports",["Reports","COUNT(*)",21]],
    ["loss_rate",["Hospitals losing money","ROUND(100.0 * SUM(service_income < 0) / COUNT(*), 1)",23]],
    ["service_losses",["Patient-service losses","SUM(service_income < 0)",23,76]],
    ["net_losses",["Net losses","SUM(net_income < 0)",24]],
    ["net_income",["Net income","SUM(net_income)",26]]
  ]);
  if (!financial.has(key)) return;
  const [name,expression,line,scenarioLine] = financial.get(key);
  const select = "SELECT " + expression + " AS " + (key === "pooled_margin" ? "margin_pct" : key) +
    (key === "service_losses" ? ", COUNT(*) AS reports" : "");

  if (step === "decision" && scenarioLine) {
    const scenario = params.get("scenario");
    const scenarios = new Map([["as_filed","As filed"],["count_once","Count once"],["omit_report","Omit report"]]);
    if (!scenarios.has(scenario)) return;
    if (key==="revenue" && params.get("scope")==="ranking") {
      // The ZIP keeps the ten published figures and all three case rules.
      // Select the hospital only after ordering the remaining list.
      const row = tables.get("gold.financial_ranking").rows.find(r=>r[5]===params.get("report"));
      if (!row || (scenario==="omit_report" && row[5]==="800403")) return;
      const sql = `WITH adjusted AS (
  SELECT r.report_id, r.label, r.rank AS original_rank,
         r.published_revenue - CASE
           WHEN s.scenario = 'count_once' AND r.report_id = s.report_id
           THEN s.repeated ELSE 0 END AS revenue
  FROM gold.financial_ranking r CROSS JOIN gold.financial_maine s
  WHERE s.scenario = '${scenario}'
    AND NOT (s.scenario = 'omit_report' AND r.report_id = s.report_id)
), ranked AS (
  SELECT *, ROW_NUMBER() OVER (ORDER BY revenue DESC, original_rank) AS place
  FROM adjusted
)
SELECT revenue, label, place, original_rank
FROM ranked WHERE report_id = '${row[5]}';`;
      return {name:row[2]+" · "+scenarios.get(scenario),sql,table:"gold.financial_ranking",
        source:[finance,68,64,79],note:"The ZIP reapplies Bangor’s scenario to the published list."};
    }
    // The verification step checks that both G-2 coordinates are present
    // and identical. A missing cell should never silently become zero.
    const sql = scenario === "count_once" ?
      `WITH cell AS (
  SELECT report_id, MIN(amount) AS reduction
  FROM bronze.worksheet_cells
  WHERE report_id = '800403' AND worksheet = 'G2'
    AND line IN ('01800','02702') AND col = '001'
  GROUP BY report_id
  HAVING COUNT(*) = 2 AND MIN(amount) = MAX(amount)
), adjusted AS (
  SELECT revenue - COALESCE(reduction, 0) AS revenue,
         service_income - COALESCE(reduction, 0) AS service_income,
         expense
  FROM silver.maine_reports LEFT JOIN cell USING (report_id)
  WHERE EXISTS (SELECT 1 FROM cell)
)
${select}
FROM adjusted;` :
      select + "\nFROM silver.maine_reports" + (scenario === "omit_report" ? "\nWHERE report_id <> '800403'" : "") + ";";
    return {name, sql, table:"gold.financial_maine", source:[finance,scenarioLine,64,79],
      note:"Maine · 2022 · " + scenarios.get(scenario) + ". The filing stays unchanged."};
  }
  const kind = params.get("kind"), region = params.get("region");
  // Validate the combination against this edition, including the national
  // roll-up. Never sum the state and national rows of a Gold table.
  if (step !== "dashboard" || !tables.get("gold.financial_dashboard").rows.some(
    row => row[0] === year && row[1] === kind && row[2] === region)) return;
  const scope = params.get("scope"), report = params.get("report");
  const narrow = (scope === "selected" || scope === "others") && region === "ME" && year === 2022 && kind === "STH" &&
    tables.get("silver.maine_reports").rows.some(row => row[0] === report);
  const filters = ["disposition = 'Included'", "file_year = " + year, "kind = '" + kind + "'"];
  if (region !== "US") filters.push("state = '" + region + "'");
  if (params.get("from") === "national") {
    const screen = params.get("screen");
    if (screen === "5") filters.push("screen_flag <> 'focus'");
    if (screen === "6") filters.push("screen_flag = 'none'");
    const label = screen === "5" ? "Omit focused flags" : screen === "6" ? "Omit all flags" : "All eligible as filed";
    return {name,table:"silver.financial_reports",source:["pipeline/national.py",screen==="6"?126:screen==="5"?125:123,105,133],
      note:`${region} · ${year} · ${kind} · ${label}. The original dashboard uses Python. This query reproduces its arithmetic.`,
      sql:select+"\nFROM silver.financial_reports\nWHERE "+filters.join("\n  AND ")+";"};
  }
  if (narrow) filters.push("report_id " + (scope === "selected" ? "=" : "<>") + " '" + report + "'");
  return {name, table:"silver.financial_reports", source:[finance,line,16,29],
    note:`${region} · ${year} · ${kind === "STH" ? "Short-term" : "Critical access"} hospitals${narrow ?
      (scope === "selected" ? " · Report " : " · Excluding report ") + report : ""}. ${key === "pooled_margin" ?
      "Divide total service income by total net patient revenue." : "Includes eligible summaries even when worksheet IDs differ."}`,
    sql:select + "\nFROM silver.financial_reports\nWHERE " + filters.join("\n  AND ") + ";"};
}

// The portable snapshot has FY2014 only. Each provider already has its
// exact-date report ID or NULL, so filtering this one table preserves the
// original population and never duplicates stays or all-payer revenue.
function offlineStudyReplay(params,key) {
  const measures = new Map([
    ["round_first",["Hypothetical difference · Round the gap first",50]],
    ["unrounded",["Hypothetical difference · Round the total last",50]],
    ["low_mean",["Lower-volume mean payment",43]],
    ["high_mean",["Higher-volume mean payment",43]],
    ["gap",["Payment gap per stay",44]],
    ["low_cases",["Lower-volume stays",42]],
    ["high_cases",["Higher-volume stays",42]],
    ["low_hospitals",["Lower-volume hospitals",41]],
    ["high_hospitals",["Higher-volume hospitals",41]]
  ]);
  const cohort = params.get("cohort"), weighting = params.get("weighting");
  const cutoff = Number(params.get("cutoff"));
  if (params.get("from")!=="claims" || params.get("scope")!=="replay" ||
      params.get("period")!=="FY" || !["hospital","stay"].includes(weighting) ||
      !["all","aligned"].includes(cohort) || !Number.isInteger(cutoff) ||
      cutoff<25 || cutoff>250 || String(cutoff)!==params.get("cutoff")) return;
  if (!measures.has(key)) {
    if (cohort==="aligned" && weighting==="stay") return stateMixQuery(true,"FY",cutoff,key);
    return;
  }
  const [name,line] = measures.get(key);
  const matched = cohort==="aligned";
  const mean = weighting==="stay" ? "SUM(discharges * avg_medicare) / SUM(discharges)" : "AVG(avg_medicare)";
  const margin = matched ? "1.0 * SUM(service_income) / NULLIF(SUM(revenue), 0)" : "NULL";
  const details = ["low_mean","high_mean","gap","low_cases","high_cases",
    "low_hospitals","high_hospitals","low_margin","high_margin"];
  // Keep both payment means at full precision until the final projection.
  const output = [key,...details.filter(field=>field!==key)].map(field=>{
    if (field==="round_first") return "ROUND(gap) * low_cases AS round_first";
    if (field==="unrounded") return "ROUND(gap * low_cases, 2) AS unrounded";
    if (["low_mean","high_mean","gap"].includes(field)) return "ROUND("+field+", 2) AS "+field;
    return field;
  }).join(",\n       ");
  return {
    name, table:"silver.inpatient_study", source:["warehouse/inpatient_research.sql",line,39,51],
    note:"FY2014 · "+cutoff+" stays or fewer · Equal weight per "+weighting+" · "+
      (matched ? "Exact report dates only. Margins cover all payers." :
        "All disclosed hospitals. Margins require matching dates.")+" The difference is hypothetical.",
    sql:`WITH cohorts AS (
  SELECT discharges <= ${cutoff} AS low, COUNT(*) AS hospitals,
         SUM(discharges) AS stays, ${mean} AS payment,
         ${margin} AS service_margin
  FROM silver.inpatient_study${matched ? "\n  WHERE report_id IS NOT NULL" : ""}
  GROUP BY low
), differences AS (
  SELECT l.payment AS low_mean, h.payment AS high_mean, l.payment - h.payment AS gap,
         l.stays AS low_cases, h.stays AS high_cases,
         l.hospitals AS low_hospitals, h.hospitals AS high_hospitals,
         l.service_margin AS low_margin, h.service_margin AS high_margin
  FROM cohorts l CROSS JOIN cohorts h
  WHERE l.low = 1 AND h.low = 0
)
SELECT ${output}
FROM differences;`
  };
}

// The offline sample has a separate schema and never needs the network.
function offlineExamples(year) {
  const examples = new Map([
    ["maine", {
      name: "Who ranks first in Maine?", table: "gold.financial_ranking",
      note: "Compare net patient revenue for the two leaders. Change the last line to ORDER BY published_usd DESC.",
      sql: `SELECT label AS hospital,
       published_revenue AS published_usd,
       state_revenue AS state_usd,
       published_revenue - state_revenue AS gap_usd
FROM gold.financial_ranking
WHERE state_revenue IS NOT NULL
ORDER BY state_usd DESC;`
    }],
    ["cells", {
      name: "Where does $1.18 billion repeat?", table: "bronze.worksheet_cells",
      note: "Two inpatient cells carry the same amount in Bangor. Use their source rows to inspect the filing.",
      sql: `SELECT report_id, worksheet, line, col, amount, source_row
FROM bronze.worksheet_cells
WHERE report_id = '800403'
  AND worksheet = 'G2' AND col = '001'
  AND line IN ('01800', '02702')
ORDER BY line;`
    }],
    ["margin", {
      name: "Does Maine still have a surplus?", table: "gold.financial_maine",
      note: "Only the first row is the filed result. The other two test counting the subtotal once or excluding the filing.",
      sql: `SELECT scenario, reports, service_losses,
       service_income AS income_usd,
       ROUND(100.0 * pooled_margin, 2) AS margin_pct
FROM gold.financial_maine
ORDER BY scenario;`
    }],
    ["volume", {
      name: "How many stays are disclosed?", table: "silver.inpatient_provider",
      note: "Each row below is a calendar year. Published diagnosis groups overlap hospital totals. Never add the two.",
      sql: `SELECT year, COUNT(*) AS hospitals,
       SUM(discharges) AS stays,
       SUM(visible_cases) AS disclosed_stays,
       COUNT(report_id) AS matched_reports
FROM silver.inpatient_provider
WHERE year BETWEEN 2013 AND ${year}
GROUP BY year
ORDER BY year DESC;`
    }],
    ["bridge", {
      name: "Which stays line up with cost reports?", table: "silver.aligned_reports",
      note: "Same provider, state, and dates. Stays are Original Medicare only. The margin covers all payers at matched hospitals.",
      sql: `SELECT p.year, COUNT(*) AS providers,
       COUNT(f.report_id) AS matched,
       SUM(CASE WHEN f.report_id IS NOT NULL
                THEN p.discharges END) AS matched_stays,
       ROUND(100.0 * SUM(f.service_income)
             / NULLIF(SUM(f.revenue), 0), 2) AS margin_pct
FROM silver.inpatient_provider p
LEFT JOIN silver.aligned_reports f USING (year, ccn, report_id)
WHERE p.year = ${year}
GROUP BY p.year;`
    }],
    ["study", {
      name: "What changes the $70.5M estimate?", table: "gold.inpatient_sensitivity",
      note: "FY2014 joint replacements. Weight hospitals or stays equally. Try cutoff = 99 to move hospitals with exactly 100 stays.",
      sql: `SELECT weighting, low_cases,
       ROUND(gap) AS gap_per_stay_usd,
       round_first AS hypothetical_usd
FROM gold.inpatient_sensitivity
WHERE cohort = 'all' AND cutoff = 100
ORDER BY weighting;`
    }],
    ["rebuild", {
      name: "Rebuild the study from hospital rows", table: "silver.inpatient_study",
      note: "Set any volume cutoff for FY2014 joint replacements. Compare average payments per hospital and per stay in each group.",
      sql: `WITH groups AS (
  SELECT CASE WHEN discharges <= 100 THEN 'Low' ELSE 'High' END AS volume,
         discharges, avg_medicare
  FROM silver.inpatient_study
)
SELECT volume, SUM(discharges) AS stays,
       ROUND(AVG(avg_medicare), 2) AS by_hospital_usd,
       ROUND(SUM(discharges * avg_medicare)
             / SUM(discharges), 2) AS by_stay_usd
FROM groups
GROUP BY volume;`
    }],
    ["provider", {
      name: "Follow one hospital over time", table: "silver.inpatient_provider",
      note: "Bangor’s provider name changes. The CMS number connects its calendar years. Try '200009' for Portland.",
      sql: `SELECT year, hospital, discharges AS stays,
       ROUND(1.0 * medicare / NULLIF(discharges, 0), 2)
         AS paid_per_stay_usd
FROM silver.inpatient_provider
WHERE ccn = '200033'
ORDER BY year;`
    }],
    ["review", {
      name: "When does detail exceed the total?", table: "silver.inpatient_provider",
      note: "These records warrant a closer look. A difference alone cannot tell us which source needs correction.",
      sql: `SELECT year, ccn, state, discharges, visible_cases,
       visible_cases - discharges AS excess_stays
FROM silver.inpatient_provider
WHERE visible_cases > discharges
ORDER BY year;`
    }]
  ]);
    examples.set("finance", {name:"What did hospitals report nationally?",table:"silver.financial_reports",
      note:"Eligible short-term hospital summaries. Group by CMS file year. Fiscal dates can vary.",
      sql:`SELECT file_year, COUNT(*) AS reports,
       SUM(service_income < 0) AS losses,
       ROUND(100.0 * SUM(service_income) / NULLIF(SUM(revenue), 0), 2) AS margin_pct
FROM silver.financial_reports
WHERE disposition = 'Included' AND kind = 'STH'
GROUP BY file_year ORDER BY file_year DESC;`});
  return examples;
}
