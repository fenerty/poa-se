/* The SQL editor is a consumer of the selected warehouse release. Keep
   identifiers and drafts local. Never accept executable SQL from a URL. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  const make = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  };
  const fmt = n => n.toLocaleString("en-US");
  const button = (text, click, cls) => {
    const el = make("button", text, cls);
    el.onclick = click;
    return el;
  };
  const full = t => t.schema + "." + t.name;
  const editor = $("sql");
  const back = $("return");
  // The local server supplies metadata only on loopback. Public parameters
  // cannot select an endpoint or change the query engine.
  const local = location.hostname === "127.0.0.1" && !!window.POA_LOCAL;
  const catalog = local ? window.POA_LOCAL : window.POA_CATALOG;
  $("about").onclick = () => $("helpTitle").closest("dialog").showModal();

  // Allow only known destinations, even in a link shared outside the site.
  const from = params.get("from");
  const chapters = from === "claims" ? ["coverage","mix","hospital","payment","lineage","research"] :
    ["start","dashboard","ranking","filing","decision","lineage","further","research","california"];
  if (from === "financial" || from === "claims") {
    const step = params.get("step");
    const origin = params.get("origin");
    const dest = new URL(from + ".html", location.href);
    if (chapters.includes(step)) dest.hash = step;
    if (from === "claims" && ["start","further","cases","library","guide","tracker"].includes(origin)) {
      dest.searchParams.set("from", origin);
    }
    const token = params.get("resume");
    if (token && /^[a-z0-9.]{1,96}$/i.test(token)) dest.searchParams.set("resume", token);
    back.href = dest.href;
    back.textContent = from === "claims" ? "← Medicare" : "← Briefing";
  } else if (from === "national") {
    const selection = new URLSearchParams({state:params.get("region"),year:params.get("year"),
      type:params.get("kind"),screen:params.get("screen")});
    back.href = "dashboard.html?" + selection;
    back.textContent = "← National dashboard";
  } else if (["guide","tracker","library"].includes(from)) {
    back.href = from + ".html" + (from === "library" ? "?topic=engineering" : "#claims");
    back.textContent = "← " + ({guide:"Methods",tracker:"Sources",library:"Library"})[from];
  }
  if (local) {
    document.body.classList.add("privateMode");
    document.querySelector("h1").textContent = "Local warehouse";
    document.querySelector("footer span").textContent = "DuckDB · Full local snapshot · Read-only";
    $("engine").textContent = "DuckDB · One SELECT or WITH query";
    back.textContent = "← Public briefing";
    for (const link of [back,document.querySelector(".brand")]) {
      link.href = "https://apf.fyi/poa-se/";
      link.referrerPolicy = "no-referrer";
    }
    const help = $("helpTitle").closest("dialog");
    help.querySelectorAll("p").forEach(p => p.remove());
    help.querySelector("a").before(make("p","All 44 tables from the selected financial, claims, and inpatient releases are available in a private DuckDB session. Use the warehouse schema. Queries run on this computer. Stopping the local server closes the session and removes the temporary database."));
  }
  if (!catalog?.tables?.length) {
    $("connection").textContent = "Missing snapshot";
    $("results").textContent = "Reload the page or extract the whole review package before opening the catalog.";
    return;
  }
  const tables = new Map(catalog.tables.map(t => [full(t),t]));
  const requestedYear = Number(params.get("year"));
  const year = Number.isInteger(requestedYear) && requestedYear >= 2013 && requestedYear <= 2024 ? requestedYear : 2024;

  // Each starter answers one question, leaves the population visible in SQL,
  // and can also be used as the starting point for a completely new query.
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
  const replay = local ? null : metricQuery(params,tables);
  if (local) {
    examples.clear();
    examples.set("totals", {name:"Where does the diagnosis detail stop?",table:"warehouse.inpatient_year",
      note:"Compare 12 calendar years in the complete local release. Do not add overlapping counts.",
      sql:"SELECT year, providers, discharges, disclosed, net_gap\nFROM warehouse.inpatient_year\nORDER BY year DESC;"});
    examples.set("periods", {name:"Which reports match the same year?",table:"warehouse.inpatient_finance",
      note:"The all-payer margin includes only exact matches.",
      sql:`SELECT year, count(*) AS providers,
       count_if(fiscal_status = 'aligned') AS matched,
       round(100 * sum(service_income) FILTER (WHERE fiscal_status = 'aligned')
             / sum(net_patient_revenue) FILTER (WHERE fiscal_status = 'aligned'), 2) AS margin_pct
FROM warehouse.inpatient_finance
GROUP BY year ORDER BY year;`});
    examples.set("hospitals", {name:"What was the reported margin?",table:"warehouse.financial_dashboard",
      note:"Filter national and regional results separately. The US row already includes the states.",
      sql:`SELECT file_year, reports, service_losses,
       round(100 * pooled_margin, 2) AS margin_pct
FROM warehouse.financial_dashboard
WHERE region = 'ME' AND kind = 'STH'
ORDER BY file_year DESC;`});
  } else {
    examples.set("finance", {name:"What did hospitals report nationally?",table:"silver.financial_reports",
      note:"Eligible short-term hospital summaries. Group by CMS file year. Fiscal dates can vary.",
      sql:`SELECT file_year, COUNT(*) AS reports,
       SUM(service_income < 0) AS losses,
       ROUND(100.0 * SUM(service_income) / NULLIF(SUM(revenue), 0), 2) AS margin_pct
FROM silver.financial_reports
WHERE disposition = 'Included' AND kind = 'STH'
GROUP BY file_year ORDER BY file_year DESC;`});
    if (replay) examples.set("dashboard",replay);
  }
  for (const [key, ex] of examples) $("examples").add(new Option(ex.name, key));

  // Keep the open query independent from the table under inspection. A user
  // can look up join keys, then come back to the same editor and result.
  let selected, active, latest;
  const saved = new Map();
  const tabs = document.querySelectorAll("[data-panel]");
  const layerText = local ? {warehouse:"All selected local products"} : {bronze:"Source cells", silver:"Standardized records", gold:"Analysis tables"};
  const openLayers = new Set(Object.keys(layerText));
  function toggleTree(open) {
    $("browse").setAttribute("aria-expanded", String(open));
    $("browse").textContent = open ? "Hide tables" : "Browse tables";
  }
  $("browse").onclick = () => toggleTree($("browse").getAttribute("aria-expanded") !== "true");
  $("find").oninput = drawTree;
  function drawTree() {
    const filter = $("find").value.trim().toLowerCase();
    const tree = $("tree");
    tree.replaceChildren(make("div", "poa_se", "catalogName"));
    let count = 0;
    for (const schema of Object.keys(layerText)) {
      const matches = catalog.tables.filter(t => t.schema === schema &&
        (full(t).includes(filter) || t.columns.some(([col]) => col.includes(filter))));
      if (!matches.length) continue;
      const layer = make("details", null, schema);
      layer.open = !!filter || openLayers.has(schema);
      layer.ontoggle = () => {
        if (tree.contains(layer) && !filter) {
          if (layer.open) openLayers.add(schema);
          else openLayers.delete(schema);
        }
      };
      const title = make("summary", schema);
      title.title = layerText[schema];
      title.append(make("span", matches.length));
      layer.append(title);
      for (const t of matches) {
        const item = button(t.name, () => {
          choose(t);
          showPanel("columns");
          toggleTree(false);
          $("queryTable").focus({preventScroll:true});
        });
        if (filter && !full(t).includes(filter)) {
          item.append(make("small", t.columns.filter(([c]) => c.includes(filter)).map(([c]) => c).join(", ")));
        }
        item.dataset.table = full(t);
        if (selected === t) item.setAttribute("aria-current", "true");
        layer.append(item);
        count++;
      }
      tree.append(layer);
    }
    if (!count) tree.append(make("p", "No matching tables or columns."));
    $("count").textContent = count + (count === 1 ? " table" : " tables");
  }
  function choose(t) {
    selected = t;
    openLayers.add(t.schema);
    $("path").replaceChildren(make("span","poa_se"), make("span",t.schema), make("strong",t.name));
    drawTree();
  }
  function showPanel(name, file, line) {
    for (const tab of tabs) tab.setAttribute("aria-pressed", String(tab.dataset.panel === name));
    $("editor").hidden = name !== "editor";
    $("inspect").hidden = name === "editor" || name === "files";
    $("workfiles").hidden = name !== "files";
    document.querySelector(".workbench").classList.toggle("filesOpen",name === "files");
    if (name === "files") {
      window.openProjectFiles(file,line);
      return;
    }
    if (name === "editor") return;
    const t = selected;
    const section = $("inspect");
    section.replaceChildren(make("h2", full(t)), make("p", t.description),
      make("p", fmt(t.count ?? t.rows.length) + " rows · " + t.columns.length + " columns · " + t.grain, "summary"));
    if (name === "columns") {
      section.append(grid(["Column", "Type", "Description"], t.columns, "dictionary"));
    } else if (name === "sample") {
      section.append(make("h3","First " + Math.min(t.rows.length,10) + " rows"),
        grid(t.columns.map(c => c[0]), t.rows.slice(0,10)));
    } else {
      const flow = make("div", null, "flow");
      // Relationships are curated for this extract. A link can represent
      // evidence or cohort selection as well as a materialized SQL input.
      const related = (label, keys, fallback) => {
        const side = make("div");
        side.append(make("h3", label));
        if (!keys.length) side.append(make("p",fallback));
        for (const k of keys) side.append(button(k, () => {
          choose(tables.get(k));
          showPanel("lineage");
          $("inspect").querySelector("h2").focus();
        }, "node"));
        return side;
      };
      const children = catalog.tables.filter(other => other.parents.includes(full(t))).map(full);
      const here = make("div");
      here.append(make("h3","Selected table"), make("strong",full(t),"node current"));
      flow.append(related("Upstream", t.parents, "See source below"), here,
        related("Downstream", children, "No further published tables"));
      section.append(flow, make("p","Follow a table to inspect its connections. Arrows include evidence links and cohort filters." + (local ? "" : " Some source tables stay in the local warehouse.")));
      section.firstChild.tabIndex = -1;
    }
    const source = make("a","Source notes ↗");
    source.href = t.href;
    source.target = "_blank";
    source.rel = "noopener";
    const note = make("div",t.source,"source");
    note.append(source);
    section.append(note);
  }
  for (const tab of tabs) tab.onclick = () => showPanel(tab.dataset.panel);
  $("release").textContent = "Snapshot " + catalog.release;
  $("queryTable").onclick = () => {
    const key = full(selected);
    if (!examples.has(key)) {
      examples.set(key, {table:key, name:key, note:selected.description, sql:"SELECT *\nFROM " + key + "\nLIMIT 25;"});
      $("examples").add(new Option(key,key));
    }
    openQuery(key);
  };

  // Overlay syntax color on a native text area. Always render input and
  // result values as text nodes, including column aliases supplied by SQL.
  function paint() {
    const text = editor.value;
    $("lines").textContent = text.split("\n").map((_, i) => i + 1).join("\n");
    const code = $("paint");
    code.replaceChildren();
    const tokens = /--[^\n]*|\/\*[\s\S]*?\*\/|'(?:''|[^'])*'|"(?:""|[^"])*"|\b(?:select|where|from|like|group|order|by|join|left|inner|right|on|case|when|then|else|end|distinct|as|asc|desc|and|or|not|is|null|in|limit|offset|sum|avg|count|min|max|cast|round|nullif|coalesce|using|with|over|partition|between|having|union|all)\b|\b\d+\.?\d*\b/gi;
    let index = 0;
    for (const token of text.matchAll(tokens)) {
      const s = token[0];
      const cls = /^[-/]/.test(s) ? "comment" : /^['"]/.test(s) ? "literal" : /^\d/.test(s) ? "number" : "keyword";
      code.append(text.slice(index,token.index), make("span",s,cls));
      index = token.index + s.length;
    }
    code.append(text.slice(index) + "\n");
    syncScroll();
  }
  function syncScroll() {
    $("paint").scrollTop = $("lines").scrollTop = editor.scrollTop;
    $("paint").scrollLeft = editor.scrollLeft;
  }
  editor.onscroll = syncScroll;
  editor.oninput = () => {
    paint();
    if (!busy) clearResult("Edited · Run to refresh");
    $("context").textContent = editor.value === examples.get(active).sql ? examples.get(active).note :
      "Custom query · Check the dates, units, and scope of each table before combining rows.";
  };
  editor.onkeydown = e => {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
      e.preventDefault();
      if (!busy) execute();
    }
  };
  if (/Mac|iPhone|iPad/.test(navigator.platform)) $("shortcut").textContent = "⌘ + Enter to run";
  $("copy").onclick = async () => {
    try {
      await navigator.clipboard.writeText(editor.value);
      $("copy").textContent = "Copied";
    } catch {
      editor.select();
      $("copy").textContent = "Use Ctrl/Cmd + C";
    }
    setTimeout(() => { $("copy").textContent = "Copy SQL"; },1800);
  };
  $("examples").onchange = () => openQuery($("examples").value);
  $("reset").onclick = () => openQuery(active,true);
  function openQuery(key, reset = false) {
    if (active) saved.set(active,editor.value);
    if (reset) saved.delete(key);
    const ex = examples.get(key);
    active = key;
    $("examples").value = key;
    $("find").value = "";
    choose(tables.get(ex.table));
    showPanel("editor");
    $("sourceRoute").hidden = $("original").hidden = !ex.source;
    if (ex.source) {
      const [file,line,first,last] = ex.source;
      const original = window.POA_WORKSPACE.find(f=>f.path===file);
      // Preserve the exact production SQL, including DuckDB-specific casts.
      const python = file.endsWith(".py");
      $("sourceSQL").textContent = python ? "View original Python ↗" : "View original SQL ↗";
      $("original").querySelector("h3").textContent = (python ? "Original Python" : "Original DuckDB SQL") + " · " + file + " · Lines " + first + "–" + last;
      $("original").querySelector("pre").textContent = original.text.split(/\r?\n/).slice(first-1,last).join("\n");
      $("sourceSQL").onclick = () => showPanel("files",file,line);
    }
    editor.value = saved.get(key) ?? ex.sql;
    editor.scrollTop = editor.scrollLeft = 0;
    editor.oninput();
    // Only reviewed examples auto-run. A draft might be incomplete or slow.
    if (editor.value === ex.sql) execute();
  }

  // The console never needs a server. Stop cancels even a recursive CTE by
  // discarding this worker. A subsequent Run rebuilds the clean snapshot.
  let worker, busy = false, timer, submitted;
  function clearResult(message) {
    latest = null;
    $("metrics").textContent = message;
    $("results").replaceChildren();
    $("resultTools").hidden = true;
  }
  function setBusy(value) {
    busy = value;
    $("run").disabled = false;
    $("run").textContent = value ? "Stop" : "Run";
    $("run").classList.toggle("stop", value);
    for (const id of ["reset","examples","queryTable"]) $(id).disabled = value;
  }
  function stop(message) {
    clearTimeout(timer);
    worker?.terminate();
    worker = null;
    setBusy(false);
    $("connection").textContent = "Reconnect on Run";
    $("connection").className = "";
    clearResult(message);
  }
  function fail(message) {
    clearResult("Query error");
    $("results").append(make("p", message, "warning"));
  }
  function receive({data}) {
    if (this !== worker) return;
    clearTimeout(timer);
    if (data.ready) {
      $("connection").textContent = "Read-only · In browser";
      $("connection").className = "ready";
      return send();
    }
    if (data.startup) {
      stop("Snapshot unavailable");
      return fail(data.error);
    }
    setBusy(false);
    if (submitted !== editor.value) return clearResult("Edited · Run to refresh");
    if (data.error) return fail(data.error);
    latest = data;
    const n = data.rows.length;
    $("metrics").textContent = (data.more ? "First 200 rows" : n + (n === 1 ? " row" : " rows")) + " · " + data.ms + " ms";
    $("resultTools").hidden = n === 0;
    $("chart").hidden = !chartMeasures(data).length;
    showTable();
  }
  function send() {
    $("metrics").textContent = "Running…";
    timer = setTimeout(() => stop("Stopped after 5 seconds · Narrow your query"),5000);
    worker.postMessage({sql: submitted});
  }
  function execute() {
    if (busy) return;
    submitted = editor.value;
    setBusy(true);
    clearResult("Opening snapshot…");
    if (local) {
      // The server independently enforces its own five-second limit. Stop
      // drops pending responses without waiting for that deadline.
      const controller = new AbortController();
      const request = {terminate:()=>controller.abort()};
      worker = request;
      $("connection").textContent = "Read-only · Local DuckDB";
      $("connection").className = "ready";
      $("metrics").textContent = "Running…";
      timer = setTimeout(() => stop("Request timed out"),9000);
      fetch("query",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({sql:submitted}),signal:controller.signal,mode:"same-origin"})
        .then(r=>r.ok ? r.json() : {error:r.status === 429 ? "Previous query still closing. Retry in a moment." : "Local query unavailable."})
        .then(data=>receive.call(request,{data}))
        .catch(()=>{ if (request===worker) stop("Local connection unavailable. Check the server."); });
      return;
    }
    if (worker) return send();
    try {
      worker = catalogWorker();
      worker.onmessage = receive;
      worker.onerror = () => stop("Couldn’t open SQLite · Reload or retry Run");
      timer = setTimeout(() => stop("Load timed out · Retry Run"),20000);
      worker.postMessage({tables:catalog.tables});
    } catch {
      stop("This editor needs WebAssembly, workers, and the full review package.");
    }
  }
  $("run").onclick = () => busy ? stop("Stopped · Run to reconnect") : execute();

  // Identifiers (including leading zeros) remain text. Use grouping only
  // for numeric values, preserve full precision in the CSV, and mark NULLs.
  const display = (v, field) => {
    if (v === null) return "NULL";
    if (typeof v !== "number" || /(^|_)year$/i.test(field)) return String(v);
    return v.toLocaleString("en-US",{maximumSignificantDigits:17});
  };
  function grid(fields, rows, cls) {
    const wrap = make("div", null, "grid");
    // Short comparisons fit a phone better as label/value records. Keep
    // column headers in the table for assistive technology at every width.
    const stack = !cls && rows.length > 0 && rows.length <= 5 && fields.length <= 8;
    if (stack) wrap.classList.add("short");
    wrap.tabIndex = 0;
    const table = make("table", null, cls);
    const tr = table.createTHead().insertRow();
    fields.forEach((field,i) => {
      const th = make("th",field);
      if (rows.some(r => typeof r[i] === "number")) th.className = "numeric";
      th.scope = "col";
      tr.append(th);
    });
    const body = table.createTBody();
    for (const row of rows) {
      const record = body.insertRow();
      row.forEach((v,i) => {
        const cell = record.insertCell();
        if (stack) cell.dataset.field = fields[i];
        if (v === null) cell.className = "null";
        else if (typeof v === "number") cell.className = "numeric";
        cell.textContent = display(v,fields[i]);
      });
    }
    wrap.append(table);
    return wrap;
  }
  function showTable() {
    $("chart").setAttribute("aria-pressed","false");
    $("chart").textContent = "Chart";
    $("results").replaceChildren(grid(latest.fields,latest.rows));
    if (!latest.rows.length) $("results").append(make("p","No rows matched. Check the filters and period."));
  }
  // Keep the chart an optional view of these exact rows. Pick a single
  // numeric measure so that charges and volume never share a scale.
  function chartMeasures(data) {
    return data.fields.map((_,i)=>i).filter(i => i > 0 &&
      data.rows.some(r => typeof r[i] === "number") &&
      data.rows.every(r => r[i] === null || Number.isFinite(r[i])));
  }
  $("chart").onclick = () => {
    if ($("chart").getAttribute("aria-pressed") === "true") return showTable();
    $("chart").setAttribute("aria-pressed","true");
    $("chart").textContent = "Table";
    const controls = make("label", "Plot by " + latest.fields[0], "measure");
    const metrics = make("select");
    metrics.setAttribute("aria-label","Chart measure");
    for (const i of chartMeasures(latest)) metrics.add(new Option(latest.fields[i],i));
    const preferred = {study:"hypothetical_usd", margin:"margin_pct", volume:"stays", provider:"stays", review:"excess_stays"};
    const index = latest.fields.indexOf(preferred[active]);
    if (chartMeasures(latest).includes(index)) metrics.value = String(index);
    controls.append(metrics);
    const chart = make("div",null,"bars");
    $("results").replaceChildren(controls,chart);
    metrics.onchange = () => {
      const i = Number(metrics.value);
      const amounts = latest.rows.map(r => r[i] ?? 0);
      const low = Math.min(0,...amounts);
      const high = Math.max(0,...amounts);
      const span = high - low || 1;
      chart.replaceChildren();
      for (const r of latest.rows) {
        const row = make("div",null,"bar");
        const track = make("span");
        const bar = make("i",null,r[i] < 0 ? "loss" : "");
        bar.style.left = (Math.min(0,r[i]) - low) / span * 100 + "%";
        bar.style.width = Math.abs(r[i]) / span * 100 + "%";
        track.append(bar);
        row.append(make("span",display(r[0],latest.fields[0])),track,make("b",display(r[i],latest.fields[i])));
        chart.append(row);
      }
    };
    metrics.onchange();
  };
  $("download").onclick = () => {
    // Prefix formula-like text (also aliases) when opened in a spreadsheet.
    // Numeric negatives are numbers, so they do not need this protection.
    const csvCell = v => {
      if (v == null) return "";
      if (typeof v === "number") return String(v);
      const safe = /^[\s\u0000]*[=+@-]/.test(v) ? "'" + v : v;
      return '"' + safe.replaceAll('"','""') + '"';
    };
    const csv = [latest.fields,...latest.rows].map(row => row.map(csvCell).join(",")).join("\r\n");
    const link = make("a");
    link.download = "poa-se-" + catalog.release + (latest.more ? "-first200" : "") + ".csv";
    link.href = URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href),1000);
  };
  const initial = params.get("example");
  openQuery(replay ? "dashboard" : examples.has(initial) ? initial : examples.keys().next().value);
  const panel = params.get("panel");
  if (panel === "dbt") showPanel("files","dbt/tests/maine_worksheet.sql",1);
  else if (["columns","lineage","sample","files"].includes(panel)) showPanel(panel);
})();
