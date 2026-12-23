/* Routes contain metric identifiers and release keys, never SQL text. Use
   the actual DuckDB model as the source of record. The editable SQLite
   replay narrows the same calculation to one selected cohort and metric. */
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
  if (key === "round_first" && step === "research") {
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
