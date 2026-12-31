/* The SQL editor is a consumer of the selected warehouse release. Keep
   identifiers and drafts local. Never accept executable SQL from a URL. */
(async () => {
  "use strict";
  const {$,node:make,button,paint,createQueryPlan} = window.datavibes;
  const params = new URLSearchParams(location.search);
  const fmt = n => n.toLocaleString("en-US");
  const full = t => t.schema + "." + t.name;
  const editor = $("sql");
  const back = $("return");
  // Only the Pages builder supplies this capability marker. A file:// ZIP
  // and a private loopback session never depend on public network requests.
  const local = location.hostname === "127.0.0.1" && !!window.POA_LOCAL;
  const warehouse = !local && !!document.querySelector('meta[name="poa-warehouse"]');
  const duck = local || warehouse;
  // The private loopback server cannot be embedded. A copied iframe URL
  // still opens the complete, independent editor in a normal browser tab.
  const paired = !local && window.parent!==window && params.get("paired")==="1";
  // Chromium reports a file document's location as file:// but labels its
  // postMessage origin "null". Check the exact parent window in both cases.
  const fileMode = location.protocol==="file:";
  const parentOrigin = fileMode ? "*" : location.origin;
  if (paired) {
    document.body.classList.add("pairedCatalog");
    for (const link of document.querySelectorAll(".brand,.destinations a")) link.target = "_top";
    const expand = button("",()=>parent.postMessage({type:"poa:expand"},parentOrigin));
    expand.id = "expandCatalog";
    expand.hidden = true;
    expand.innerHTML = '<svg viewBox="0 0 20 20" aria-hidden="true"><path/></svg>';
    document.querySelector(".utilities").append(expand);
    showExpanded(false);
  }
  function showExpanded(expanded) {
    const expand = $("expandCatalog");
    expand.title = expanded ? "Restore split view" : "Expand datavibes";
    expand.setAttribute("aria-label",expand.title);
    expand.querySelector("path").setAttribute("d",expanded ?
      "M3 7h4V3m6 0v4h4M3 13h4v4m6 0v-4h4" : "M3 7V3h4m6 0h4v4M3 13v4h4m6 0h4v-4");
  }
  const size = n => n<1e6 ? Math.ceil(n/1000)+" KB" : (n/1e6).toFixed(1)+" MB";

  // A paired editor delegates to the page that owns the whole viewport.
  const stackGuide = paired ? null : createStackGuide(openStackPanel, local);
  if (paired) $("about").removeAttribute("aria-controls");
  function openStackGuide() {
    $("finder").close();
    $("queryGuide").close();
    $("planGuide").close();
    if (paired) parent.postMessage({type:"poa:stack-open"},parentOrigin);
    else stackGuide.open();
  }
  window.openStackGuide = openStackGuide;
  $("about").onclick = openStackGuide;
  // Documentation must never replace the editor inside the paired frame.
  if (paired) for (const link of document.querySelectorAll("dialog a[href]")) {
    link.target = "_blank";
    link.rel = "noopener";
  }

  // Allow only known destinations, even in a link shared outside the site.
  const from = params.get("from");
  // Only the direct route from the landing preview can supply a draft.
  // A metric, Project files, or any other shortcut keeps its own selection.
  const preview = !local && from==="financial" && params.get("step")==="start" &&
    !params.has("metric") && !params.has("panel") && !params.has("example") &&
    rankingPreview.receive(params);
  const chapters = from === "claims" ? ["coverage","mix","hospital","payment","lineage","research","bayonne","income","checks"] :
    ["start","dashboard","ranking","filing","decision","lineage","further","research","california"];
  if (from === "financial" || from === "claims") {
    const step = params.get("step");
    const origin = params.get("origin");
    const dest = new URL(from + ".html", location.href);
    if (chapters.includes(step)) dest.hash = step;
    if (from === "claims" && ["start","further","cases","bayonne","income","checks","library","guide","tracker"].includes(origin)) {
      dest.searchParams.set("from", origin);
    }
    const token = params.get("resume");
    if (token && /^[a-z0-9.]{1,256}$/i.test(token)) dest.searchParams.set("resume", token);
    back.href = dest.href;
    back.textContent = from === "claims" ? "← Medicare" : step==="start" ? "← Home" : "← Dashboard";
  } else if (from === "national") {
    const selection = new URLSearchParams({state:params.get("region"),year:params.get("year"),
      type:params.get("kind"),screen:params.get("screen")});
    back.href = "dashboard.html?" + selection;
    back.textContent = "← National dashboard";
  } else if (["guide","tracker","library"].includes(from)) {
    back.href = from + ".html" + (from === "library" ? "?topic=engineering" : "#claims");
    back.textContent = "← " + ({guide:"Methods",tracker:"Sources",library:"Library"})[from];
  }
  let catalog;
  if (warehouse) {
    try {
      $("connection").textContent = "Opening catalog…";
      catalog = await warehouseClient.catalog();
    } catch (error) {
      $("connection").textContent = "Download unavailable";
      $("results").textContent = "Could not open this warehouse release. Refresh to try again. "+error.message;
      return;
    }
    document.body.classList.add("publicMode");
    document.querySelector("footer span").textContent = "Public records · Reviewed fields · Read-only";
    $("engine").textContent = "DuckDB-Wasm · SELECT or WITH · 200 rows shown";
  } else catalog = local ? window.POA_LOCAL : window.POA_CATALOG;
  if (!duck) $("engine").textContent = "SQLite · Offline · 200 rows shown";
  if (local) {
    document.body.classList.add("privateMode");
    document.querySelector("h1").textContent = "Local warehouse";
    document.querySelector("footer span").textContent = "DuckDB · Full local snapshot · Read-only";
    $("engine").textContent = "DuckDB · One SELECT or WITH query";
    back.textContent = "← Public dashboard";
    for (const link of [back,document.querySelector(".brand"),document.querySelector(".poa")]) {
      link.href = "https://apf.fyi/poa-se/";
      link.referrerPolicy = "no-referrer";
    }
    for (const link of document.querySelectorAll(".destinations a")) {
      link.href = new URL(link.getAttribute("href"),"https://apf.fyi/poa-se/site/");
      link.referrerPolicy = "no-referrer";
    }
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
  const examples = duck ? new Map() : offlineExamples(year);
  function resolveMetric(route) {
    // Reuse the selected-report model, leaving the original route intact
    // so Back returns to this exact filing and medallion layer.
    if (route.get("from")==="financial" && route.get("step")==="lineage") {
      if (route.get("metric")!=="revenue" || route.get("scope")!=="selected") return;
      route=new URLSearchParams(route);
      route.set("step","dashboard");
    }
    return !warehouse ? metricQuery(route,tables) :
      route.get("from")==="national" ? nationalMetric(route) : warehouseMetric(route);
  }
  let metric, routeError;
  // Only reviewed route keys can select a model. A failed edition or
  // invalid selection must never silently run the unrelated Maine example.
  if (params.has("metric") && !local) {
    try {
      metric = await resolveMetric(params);
      if (!metric) routeError = "This metric or filter is unavailable in this edition. Return to the dashboard to choose another.";
    } catch (error) {
      routeError = "Could not verify this calculation. "+error.message;
    }
  }
  if (duck) {
    if (warehouse) examples.set("maine",{
      name:"Who ranks first in Maine?",table:"warehouse.financial_ranking",
      note:"Compare net patient revenue for the two leaders. Change the last line to ORDER BY published_usd DESC.",
      sql:`SELECT label AS hospital, published_revenue AS published_usd,
       state_revenue AS state_usd,
       published_revenue - state_revenue AS gap_usd
FROM warehouse.financial_ranking
WHERE state_revenue IS NOT NULL
ORDER BY state_usd DESC;`});
    examples.set("totals", {name:"Where does the diagnosis detail stop?",table:"warehouse.inpatient_year",
      note:"Compare 12 calendar years of hospital totals and disclosed diagnoses. The counts overlap.",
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
    if (warehouse) {
      examples.set("diagnoses",{name:"What drives Medicare volume in Maine?",table:"warehouse.inpatient_service",
        note:"Disclosed stays by diagnosis group. Change ME or the calendar year. A single year loads one Parquet file.",
        forYear:year=>`SELECT drg, drg_desc AS diagnosis, sum(discharges) AS stays,
       round(sum(avg_medicare * discharges)
             / sum(discharges), 2) AS paid_per_stay_usd
FROM warehouse.inpatient_service
WHERE year = ${year} AND state = 'ME'
GROUP BY drg, drg_desc
ORDER BY stays DESC, drg LIMIT 10;`});
      examples.set("cells",{name:"Where does $1.18 billion repeat?",table:"warehouse.financial_cells",
        note:"Two G-2 cells carry the same amount. Keep the original edition and row when tracing the filing.",
        sql:`SELECT report, worksheet, line, col, amount, source_row
FROM warehouse.financial_cells
WHERE edition = 'hcris-2022' AND report = '800403'
  AND worksheet = 'G2' AND col = '001'
  AND line IN ('01800', '02702')
ORDER BY line;`});
      examples.set("join",{name:"Can we link stays to the same fiscal year?",table:"warehouse.inpatient_finance",
        note:"Match the provider, state, and reporting dates. Hospital revenue covers all payers. Stays cover Original Medicare.",
        sql:`SELECT p.year, count(*) AS hospitals, sum(p.discharges) AS stays,
       round(100 * sum(f.service_income) / sum(f.revenue), 2) AS margin_pct
FROM warehouse.inpatient_finance p
JOIN warehouse.financial_reports f USING (ccn, report_id, state, starts, ends)
WHERE p.year = f.file_year AND p.fiscal_status = 'aligned'
  AND f.disposition = 'Included' AND f.kind = 'STH'
GROUP BY p.year ORDER BY p.year DESC;`});
      // Preserve shared links to earlier examples using the physical tables.
      examples.set("margin",{name:"Does Maine still have a surplus?",table:"warehouse.financial_maine",
        note:"Only as_filed is the reported cohort. The other two rows test different assumptions.",
        sql:`SELECT scenario, reports, service_losses, service_income,
       round(100 * pooled_margin, 2) AS margin_pct
FROM warehouse.financial_maine ORDER BY scenario;`});
      examples.set("study",{name:"What changes the $70.5M estimate?",table:"warehouse.inpatient_sensitivity",
        note:"FY2014 joint replacements. Change the cutoff to 99 or compare the CY population.",
        sql:`SELECT weighting, low_cases, round(gap) AS gap_per_stay_usd,
       round_first AS hypothetical_usd
FROM warehouse.inpatient_sensitivity
WHERE period = 'FY' AND cohort = 'all' AND cutoff = 100
ORDER BY weighting;`});
      examples.set("bridge",{name:"Which stays line up with cost reports?",table:"warehouse.inpatient_finance",
        note:"Compare every provider with the subset that has an eligible report for exactly the same dates.",
        forYear:year=>`SELECT year, count(*) AS providers,
       count_if(fiscal_status = 'aligned') AS matched,
       sum(discharges) FILTER (WHERE fiscal_status = 'aligned') AS matched_stays
FROM warehouse.inpatient_finance
WHERE year = ${year}
GROUP BY year;`});
      for (const ex of examples.values()) if (ex.forYear) ex.sql = ex.forYear(year);
    }
  }
  const starterKeys = new Set(examples.keys());
  // Offer the compiled check only on the public warehouse it was built for.
  // The source viewer works in every edition. Never run the displayed Jinja.
  const dbt = warehouse && window.POA_DBT?.release===catalog.financial ? window.POA_DBT : null;
  const testPath = "dbt/tests/maine_worksheet.sql";
  let testDrafts = 0;
  function replayTest() {
    if (!dbt || busy) return;
    const key = "maine-dbt";
    if (!examples.has(key)) {
      const name = "Maine · dbt worksheet test";
      const lines = window.POA_WORKSPACE.find(f=>f.path===testPath).text.trimEnd().split("\n");
      const amount = lines.findIndex(line=>line.includes("sum(revenue) <>")) + 1;
      examples.set(key, {name,table:"warehouse.financial_reports",sql:dbt.sql,source:[testPath,amount,1,lines.length],
        note:"Each row is a failed check. Change the expected revenue from 6783996949 to 6783996950 and select Run. Reset restores the compiled test."});
      $("examples").add(new Option(name,key));
    }
    // Replay always means the verified statement. Keep a visitor's edited
    // SQL as a separate draft, and never execute it on their behalf.
    const draft = active===key ? editor.value : saved.get(key);
    if (draft!=null && draft!==dbt.sql) {
      const id = "dbt-draft-"+(++testDrafts), name = "Maine · Edited test "+testDrafts;
      examples.set(id,{...examples.get(key),name});
      saved.set(id,draft);
      $("examples").add(new Option(name,id));
    }
    openQuery(key,true);
    editor.focus({preventScroll:true});
  }
  if (metric) examples.set("dashboard",metric);
  if (preview) examples.set("preview",{
    name:preview.state ? "Maine · State accounts" : "Maine · Published ranking",
    table:rankingPreview.table,sql:rankingPreview.preset(preview.state),
    note:"Two Maine hospitals with both revenue figures. Choose “Who ranks first in Maine?” to compare both sources."
  });
  for (const [key, ex] of examples) $("examples").add(new Option(ex.name, key));

  // Keep the open query independent from the table under inspection. A user
  // can look up join keys, then come back to the same editor and result.
  let selected, active, latest;
  const saved = new Map();
  if (preview) {
    if (preview.draft) saved.set("preview",preview.sql);
  }
  const tabs = document.querySelectorAll("[data-panel]");
  // The public folders organize releases. Every public table still
  // uses the warehouse schema, so the breadcrumb is the actual SQL name.
  const releases = warehouse ? {claims:"Medicare claims",inpatient:"Inpatient history",settings:"Care settings",evidence:"Medicare evidence",financial:"Hospital finance"} :
    local ? {warehouse:"All selected local products"} : {bronze:"Source cells", silver:"Standardized records", gold:"Analysis tables"};
  const layers = {bronze:"Bronze",silver:"Silver",gold:"Gold"};
  const role = t => duck ? medallion.layer(t.name) : t.schema;
  const describe = layer => !duck && layer==="bronze" ? "Selected worksheet values retain their source coordinates." :
    medallion.description(layer);
  let byLayer = duck && params.get("group")==="medallion";
  // Two claims_legacy tables arrived with inpatient history. Classify them
  // by their actual build receipt, independent of the physical name.
  const group = t => byLayer ? role(t) : !warehouse ? t.schema :
    t.release===catalog.financial ? "financial" : t.release===catalog.claims ? "claims" : t.release===catalog.settings ? "settings" : t.release===catalog.evidence ? "evidence" : "inpatient";
  const openLayers = new Set(warehouse ? [] : Object.keys(releases));
  document.querySelector(".grouping").hidden = !duck;
  function regroup(next) {
    byLayer = next;
    choose(selected);
  }
  $("byLayer").onclick = () => regroup(true);
  $("byRelease").onclick = () => regroup(false);
  $("layerBadge").onclick = () => {
    if (duck) regroup(true);
    showPanel("lineage");
  };
  function toggleTree(open) {
    $("browse").setAttribute("aria-expanded", String(open));
    $("browse").textContent = open ? "Hide tables" : "Browse tables";
  }
  $("browse").onclick = () => toggleTree($("browse").getAttribute("aria-expanded") !== "true");
  $("find").oninput = drawTree;
  function drawTree() {
    $("byRelease").setAttribute("aria-pressed",String(!byLayer));
    $("byLayer").setAttribute("aria-pressed",String(byLayer));
    const layerText = byLayer ? layers : releases;
    const filter = $("find").value.trim().toLowerCase();
    const tree = $("tree");
    tree.replaceChildren();
    if (!byLayer) tree.append(make("div", duck ? "poa_se / warehouse" : "poa_se", "catalogName"));
    let count = 0;
    for (const schema of Object.keys(layerText)) {
      const matches = catalog.tables.filter(t => group(t) === schema &&
        (full(t).includes(filter) || t.columns.some(([col]) => col.includes(filter))));
      // Bronze has no downloadable table in the hosted edition. Show the
      // capture boundary explicitly, without adding a fictitious table.
      const archive = byLayer && schema==="bronze" && !filter;
      if (!matches.length && !archive) continue;
      const layer = make("details", null, byLayer || !duck ? schema : "warehouse");
      layer.open = !!filter || openLayers.has(schema);
      layer.ontoggle = () => {
        if (tree.contains(layer) && !filter) {
          if (layer.open) openLayers.add(schema);
          else openLayers.delete(schema);
        }
      };
      const title = make("summary", byLayer || warehouse ? layerText[schema] : schema);
      title.title = byLayer ? describe(schema) : layerText[schema];
      title.append(make("span", archive ? "Local archive" : matches.length));
      layer.append(title);
      if (byLayer) layer.append(make("p",describe(schema),"layerHint"));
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
    openLayers.add(group(t));
    $("path").replaceChildren(make("span","poa_se"), make("span",t.schema), make("strong",t.name));
    const badge = $("layerBadge");
    badge.hidden = !role(t);
    badge.className = role(t) || "";
    badge.textContent = layers[role(t)];
    badge.title = "Medallion architecture · "+describe(role(t))+" Open lineage";
    drawTree();
    if (duck) {
      const tree = $("tree"), item = tree.querySelector("[aria-current]");
      if (item) tree.scrollTop = Math.max(0,item.offsetTop+item.offsetHeight-tree.clientHeight);
    }
  }
  function showPanel(name, file, line) {
    toggleTree(false);
    const nav = document.querySelector(".workbench");
    // Keep the same controls in reach after scrolling a long query or file.
    if (nav.getBoundingClientRect().top < 0) nav.scrollIntoView({block:"start"});
    for (const tab of tabs) tab.setAttribute("aria-pressed", String(tab.dataset.panel === name));
    $("editor").hidden = name !== "editor";
    $("inspect").hidden = name === "editor" || name === "files" || name === "job";
    $("workfiles").hidden = name !== "files";
    $("maineJob").hidden = name !== "job";
    nav.classList.toggle("filesOpen",name === "files");
    nav.classList.toggle("jobOpen",name === "job");
    if (name === "job") return;
    if (name === "files") {
      if (!file && !$("workfiles").dataset.path && examples.get(active)?.source)
        [file,line] = examples.get(active).source;
      window.openProjectFiles(file,line,dbt ? replayTest : null);
      return;
    }
    if (name === "editor") return;
    const t = selected;
    const section = $("inspect");
    section.replaceChildren(make("h2", full(t)));
    if (t.description !== t.grain+".") section.append(make("p",t.description));
    section.append(make("p", fmt(t.count ?? t.rows.length) + " rows · " + t.columns.length + " columns · " + t.grain, "summary"));
    if (warehouse) section.append(make("p",size(t.bytes)+" of Parquet"+
      (t.partition ? " across "+t.files.length+" files. Filter on "+t.partition+" to load one edition." :
        " · One file, loaded when you query this table."),"storage"));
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
      const steps = make("div",null,"stages");
      for (const [key,name] of Object.entries(layers)) {
        const step = make("div",null,key);
        if (key===role(t)) step.setAttribute("aria-current","step");
        step.append(make("strong",name),make("span",describe(key)));
        steps.append(step);
      }
      section.append(make("h3","Medallion architecture"),steps,flow,
        make("p","Follow a table to inspect its connections. Arrows include evidence links and cohort filters." + (duck ? "" : " Switch to the hosted warehouse to see the full catalog.")));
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
  let deferredMetric;
  for (const tab of tabs) tab.onclick = () => {
    showPanel(tab.dataset.panel);
    if (tab.id==="sqlTab" && deferredMetric===active && !busy &&
        editor.value===examples.get(active)?.sql) execute();
  };
  // Both shortcuts inspect the current workbench without running a query.
  function openStackPanel(action) {
    if (action==="lineage") {
      $("layerBadge").click();
      $("inspect").querySelector("h2").focus();
    } else if (action==="dbt") {
      showPanel("files",testPath,1);
      document.querySelector('[data-panel="files"]').focus();
    }
  }
  $("release").textContent = "Snapshot " + catalog.release;
  // Drafts have their own entry. Opening a fresh editor never overwrites
  // another draft, reruns visitor SQL, or changes the warehouse.
  let untitled = 0;
  $("newQuery").onclick = () => {
    const key = "draft-"+(++untitled), name = "Untitled query "+untitled;
    examples.set(key,{name,table:full(selected),sql:"",note:"Write a SELECT or WITH query. Use Query table for a preview."});
    $("examples").add(new Option(name,key));
    openQuery(key,false,false);
    editor.focus();
  };

  // Search the verified catalog and file names in memory. Search terms
  // never become SQL and no table data downloads until a query runs.
  const finder = $("finder"), lookup = $("lookup");
  function search() {
    const term = lookup.value.trim().toLowerCase();
    const matches = $("matches");
    matches.replaceChildren();
    const result = (label,kind,open) => {
      const row = button(label,()=>{ finder.close(); open(); });
      row.append(make("small",kind));
      matches.append(row);
    };
    for (const t of catalog.tables) {
      const direct = full(t).includes(term);
      const field = !direct && t.columns.find(([c])=>c.toLowerCase().includes(term));
      if (!direct && !field) continue;
      result(full(t),field ? "Column · "+field[0] : layers[role(t)]+" table",()=>{
        $("find").value = "";
        choose(t);
        showPanel("columns");
        $("queryTable").focus({preventScroll:true});
      });
    }
    for (const {path} of window.POA_WORKSPACE || []) {
      if (path.toLowerCase().includes(term)) result(path,"Project file",()=>showPanel("files",path));
    }
    if (!matches.childElementCount) matches.append(make("p","No matching tables, columns, or files."));
    matches.scrollTop = 0;
  }
  $("searchAll").disabled = false;
  $("searchAll").onclick = () => { lookup.value=""; search(); finder.showModal(); lookup.focus(); };
  lookup.oninput = search;
  lookup.onkeydown = e => {
    const first = $("matches").querySelector("button");
    // Closing a dialog restores the previous focus. Consume Enter here
    // so it cannot also activate the button that just regained focus.
    if (e.key==="Enter") { e.preventDefault(); first?.click(); }
    if (e.key==="ArrowDown") { e.preventDefault(); first?.focus(); }
  };
  if (/Mac|iPhone|iPad/.test(navigator.platform)) $("searchAll").querySelector("kbd").textContent = "⌘ K";
  document.addEventListener("keydown",e=>{
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase()==="k" && !document.querySelector("dialog[open]")) {
      e.preventDefault();
      $("searchAll").click();
    }
  });
  $("queryTable").onclick = () => {
    const key = full(selected);
    if (!examples.has(key)) {
      let where = "", note = selected.description;
      if (warehouse && selected.partition) {
        // Begin with the latest complete partition. Removing this visible
        // filter requests the whole table, never an undisclosed sample.
        const part = selected.files.at(-1);
        where = "\nWHERE "+selected.partition+" = "+(typeof part.value==="string" ? "'"+part.value+"'" : part.value);
        note += " "+size(part.bytes)+" for this edition. Remove the filter for all "+size(selected.bytes)+".";
      }
      examples.set(key, {table:key, name:key, note, sql:"SELECT *\nFROM " + key + where + "\nLIMIT 25;"});
      $("examples").add(new Option(key,key));
    }
    openQuery(key);
  };

  editor.oninput = () => {
    paint();
    $("paint").classList.remove("showCalculation");
    if (busy && !jobActive) updateMetricCheck();
    else clearResult("Edited · Run to refresh");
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
  $("examples").onchange = () => openQuery($("examples").value);
  $("reset").onclick = () => openQuery(active,true);
  function openQuery(key, reset = false, autorun = true) {
    deferredMetric = null;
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
      if (warehouse) {
        $("sourceRoute").querySelector("span").textContent = file.split("/").pop()+" · Line "+line;
        // The live editor already shows the model SELECT. Keep the original
        // Python aggregation beside its SQL translation for comparison.
        $("original").hidden = !python;
      }
      $("sourceSQL").textContent = file===testPath ? "View dbt test ↗" : python ? "View original Python ↗" : "View original SQL ↗";
      $("original").querySelector("h3").textContent = (python ? "Original Python" : "Original DuckDB SQL") + " · " + file + " · Lines " + first + "–" + last;
      $("original").querySelector("pre").textContent = original.text.split(/\r?\n/).slice(first-1,last).join("\n");
      $("sourceSQL").onclick = () => showPanel("files",file,line);
    }
    editor.value = saved.get(key) ?? ex.sql;
    editor.scrollTop = editor.scrollLeft = 0;
    editor.oninput();
    // A model can span several screens. Start on the source expression
    // that produced the selected value, with its surrounding SQL editable.
    // Once the draft changes, its line positions no longer match the model.
    if (warehouse && ex.source && editor.value===ex.sql) {
      const [path,line] = ex.source;
      const source = window.POA_WORKSPACE.find(f=>f.path===path).text.split(/\r?\n/)[line-1].trim();
      const index = ex.sql.split("\n").findIndex(row=>row.trim()===source);
      if (index>=0) {
        const style = getComputedStyle(editor);
        const top = parseFloat(style.paddingTop)+index*parseFloat(style.lineHeight);
        $("paint").style.setProperty("--expression-top",top+"px");
        $("paint").classList.add("showCalculation");
        editor.scrollTop = Math.max(0,top-editor.clientHeight/2);
        editor.onscroll();
      }
    }
    // Only reviewed examples auto-run. A draft might be incomplete or slow.
    if (!autorun) {
      setBusy(false);
      if (!worker) {
        $("connection").textContent = "Catalog ready";
        $("connection").className = "ready";
      }
      clearResult("Run your query to see results");
    } else if (editor.value === ex.sql) execute();
  }

  // The console never needs a server. Stop cancels even a recursive CTE by
  // discarding this worker. A subsequent Run rebuilds the clean snapshot.
  let worker, busy = false, timer, submitted, waitingEvidence;
  let jobRequest, jobActive = false, jobView, jobEngine, stalePlan = false;
  // A profile is a second, explicit execution. Keep its completion path
  // separate so it can never overwrite the result, chart, or input receipt.
  const planButton = $("queryPlan");
  const planView = warehouse ? createQueryPlan() : null;
  let analyzing = false;
  function syncPlanButton() {
    if (!warehouse) return;
    planButton.hidden = false;
    planButton.disabled = busy || !worker || !latest || stalePlan || submitted!==editor.value;
    planButton.title = planButton.disabled ? "Run the query first to enable profiling" :
      "Rerun this query in DuckDB to measure each step";
  }
  planButton.onclick = () => {
    if (!planView || busy || !worker || !latest || stalePlan || submitted!==editor.value) return;
    planView.open();
    analyzing = true;
    setBusy(true);
    send();
  };
  $("planGuide").onclose = () => {
    if ($("planGuide").open) return;
    if (analyzing) stop("Query plan stopped");
    planView?.clear();
  };
  // The briefing supplies its displayed figure independently of this SQL.
  // Check the returned scalar only for that exact, unedited model. Equality
  // means the two outputs agree, not that the source filing was correct.
  let comparison;
  function updateMetricCheck() {
    const badge = $("metricCheck");
    badge.hidden = true;
    badge.textContent = "";
    delete badge.dataset.state;
    if (dbt && active==="maine-dbt") {
      if (editor.value!==dbt.sql) badge.textContent = "Edited SQL · Original test paused";
      else if (latest && submitted===dbt.sql) {
        const failed = latest.rows.length;
        badge.dataset.state = failed || latest.more ? "difference" : "match";
        badge.textContent = failed ? "Failed · "+failed+(latest.more ? "+" : "")+" failing "+(failed===1 ? "row" : "rows") :
          "Passed · 0 failing rows";
      }
      badge.hidden = !badge.textContent;
      return;
    }
    if (!comparison || comparison.id!==active) return;
    const {field,value,label} = comparison;
    if (editor.value!==examples.get(active).sql) {
      badge.textContent = "Edited · Comparison paused";
    } else if (latest && submitted===editor.value) {
      const actual = latest.rows[0]?.[0];
      if (latest.more || latest.rows.length!==1 || latest.fields[0]!==field || !Number.isFinite(actual)) {
        badge.textContent = "No comparable result";
      } else {
        const same = actual===value;
        badge.dataset.state = same ? "match" : "difference";
        badge.textContent = (same ? "Matches " : "Differs from ")+label;
      }
    }
    badge.hidden = !badge.textContent;
  }
  function clearResult(message) {
    latest = null;
    $("planGuide").close();
    syncPlanButton();
    $("queryDetails").hidden=true;
    updateMetricCheck();
    $("metrics").textContent = message;
    $("results").replaceChildren();
    $("resultTools").hidden = true;
  }
  function setBusy(value) {
    busy = value;
    jobView?.busy(value);
    syncPlanButton();
    $("run").disabled = false;
    $("run").textContent = value ? "Stop" : "Run";
    $("run").classList.toggle("stop", value);
    for (const id of ["reset","examples","queryTable","newQuery"]) $(id).disabled = value;
    if ($("ws-replay")) $("ws-replay").disabled = value;
    // Coalesce clicks while the engine starts or a preset is running. Let
    // the existing worker finish once, then use its verified data buffers.
    if (!busy && waitingEvidence) {
      queueMicrotask(waitingEvidence);
      waitingEvidence = null;
    }
  }
  function stop(message) {
    clearTimeout(timer);
    worker?.terminate();
    worker = null;
    jobEngine = null;
    if (jobRequest) {
      const pending = jobRequest;
      jobRequest = null;
      pending.reject(Error(message));
      return;
    }
    setBusy(false);
    $("connection").textContent = "Reconnect on Run";
    $("connection").className = "";
    if (analyzing) {
      analyzing = false;
      if (submitted!==editor.value) return clearResult("Edited · Run to refresh");
      planView.error(message+". Run the SQL again before opening another plan.");
    } else clearResult(message);
  }
  function fail(message) {
    clearResult("Query error");
    $("results").append(make("p", message, "warning"));
  }

  // Show the files the worker actually mounted, including any it reused.
  // A file's row count describes the input available to DuckDB. A filter
  // or optimizer shortcut can make the number of rows read much smaller.
  function queryDetails(data) {
    if (!warehouse || !Array.isArray(data.inputs)) return;
    const count = data.inputs.reduce((n,input)=>n+input.files.length,0);
    const button = $("queryDetails");
    button.hidden=false;
    button.textContent = (count ? count+" Parquet file"+(count===1 ? "" : "s") : "No files")+" · "+data.ms+" ms ↗";
    button.title = "Query details · See which tables and files DuckDB used";
  }
  $("queryDetails").onclick = ()=>{
    if (!latest?.inputs) return;
    const {inputs,rows,more,loaded,ms}=latest;
    const pane = $("inputFiles");
    pane.replaceChildren();
    $("runSummary").textContent = "DuckDB-Wasm · "+ms+" ms · "+
      (more ? "First 200 rows shown" : rows.length+(rows.length===1?" row":" rows")+" returned")+
      " · "+(loaded ? size(loaded)+" newly loaded" : inputs.length ? "Reused files in memory" : "No Parquet input");
    for (const input of inputs) {
      const table = tables.get("warehouse."+input.table);
      const parts=table.files.filter(f=>input.files.includes(f.name));
      const block=make("details");
      const label=make("summary",input.table);
      label.append(make("small",fmt(parts.reduce((n,f)=>n+f.rows,0))+" rows in "+
        parts.length+(parts.length===1?" file":" files")));
      block.append(label,make("p",table.description));
      for (const f of parts) block.append(make("code",f.name+" · "+size(f.bytes)));
      pane.append(block);
    }
    $("runNote").textContent = inputs.length ?
      "Expand a table to see its verified files. Counts describe the contents of each file. DuckDB can skip rows when it applies filters." :
      "This query needed no Parquet files. Try a warehouse table to inspect its inputs.";
    $("queryGuide").showModal();
    $("queryGuide").scrollTop=0;
  };
  // The warehouse's pinned DuckDB reports these measurements under the
  // 1.x keys. The datavibes viewer expects DuckDB 2.x field names.
  function planNode(node) {
    return {name:node.operator_name,type:node.operator_type,extra_info:node.extra_info,
      timing:node.operator_timing,intermediate_rows:node.operator_cardinality,
      rows_scanned:node.operator_rows_scanned,children:node.children?.map(planNode)};
  }
  function receive({data}) {
    if (this !== worker) return;
    if (jobRequest) {
      if (data.progress) return;
      if (data.startup) return stop(data.error);
      if (data.ready) return worker.postMessage(jobRequest.message);
      clearTimeout(timer);
      const pending = jobRequest;
      jobRequest = null;
      if (data.error) pending.reject(Error(data.error));
      else pending.resolve(data);
      return;
    }
    if (analyzing) {
      if (data.progress) return planView.progress(data.progress);
      if (data.startup) return stop(data.error);
      clearTimeout(timer);
      analyzing = false;
      setBusy(false);
      if (submitted!==editor.value) return clearResult("Edited · Run to refresh");
      if (data.error) return planView.error(data.error);
      return planView.render({...data,plan:planNode(data.plan)});
    }
    if (data.progress) {
      $("metrics").textContent = data.progress;
      if (warehouse) $("connection").textContent=data.progress;
      return;
    }
    clearTimeout(timer);
    if (data.ready) {
      $("connection").textContent = warehouse ? "DuckDB-Wasm · In browser" : "Read-only · In browser";
      $("connection").className = "ready";
      return send();
    }
    if (data.startup) {
      stop("Snapshot unavailable");
      return fail(data.error);
    }
    setBusy(false);
    if (warehouse) $("connection").textContent="DuckDB-Wasm · In browser";
    if (submitted !== editor.value) return clearResult("Edited · Run to refresh");
    if (data.error) return fail(data.error);
    // The POA:SE workers return values rather than DuckDB type names.
    // Never infer numeric data from text (including a CCN with leading zeros).
    stalePlan = false;
    latest = {...data,types:columnTypes(data.fields,data.rows)};
    syncPlanButton();
    queryDetails(data);
    updateMetricCheck();
    const n = data.rows.length;
    $("metrics").textContent = (data.more ? "First 200 rows" : n + (n === 1 ? " row" : " rows")) + " · " + data.ms + " ms"+
      (warehouse ? data.loaded ? " · "+size(data.loaded)+" loaded" : " · No new files" : "");
    $("resultTools").hidden = n === 0;
    $("chart").hidden = !datavibes.measures(latest).length;
    showTable();
  }
  function send() {
    if (!analyzing) $("metrics").textContent = "Running…";
    const seconds = warehouse ? 60 : 5;
    timer = setTimeout(() => stop("Stopped after "+seconds+" seconds · Narrow your query"),seconds*1000);
    // Only this verified, unchanged filing model fixes the 2022 edition in
    // its first CTE. A visitor edit restores ordinary DuckDB scan planning.
    const model = examples.get(active);
    const maineEdition = warehouse && model.table==="warehouse.financial_maine" &&
      !!model.source && submitted===model.sql;
    worker.postMessage({sql:submitted, maineEdition, analyze:analyzing});
  }
  function execute() {
    if (busy) return;
    deferredMetric = null;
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
      timer = setTimeout(() => stop("Load timed out · Retry Run"),warehouse ? 60000 : 20000);
      startWorker();
    } catch {
      stop("This editor needs WebAssembly, workers, and the full review package.");
    }
  }
  $("run").onclick = () => busy ? stop("Stopped · Run to reconnect") : execute();

  function startWorker() {
    worker = warehouse ? warehouseClient.worker() : catalogWorker();
    worker.onmessage = receive;
    worker.onerror = () => stop("Couldn’t open "+(warehouse ? "DuckDB" : "SQLite")+" · Reload or retry Run");
    worker.postMessage({tables:catalog.tables,
      marginMacro:warehouse ? warehouseMetric.marginMacro() : undefined});
  }
  // Only reviewed job statements may request the single-edition shortcut.
  // A job takes the same exclusive turn as an editor query. Keep its result
  // separate from the draft, the result grid, and the previous query plan.
  function jobQuery(sql,maineEdition) {
    return new Promise((resolve,reject)=>{
      const message = {sql,maineEdition};
      jobRequest = {resolve,reject,message};
      timer = setTimeout(()=>stop("Timed out while checking Maine. Try a full run."),60000);
      try {
        if (worker) worker.postMessage(message);
        else startWorker();
      } catch { stop("Could not open the browser warehouse."); }
    });
  }
  const engine = ()=> jobEngine ||= createMaineJob(catalog,dbt,jobQuery);
  async function validateMaine(mode, progress) {
    if (busy || !dbt) throw Error("The warehouse is unavailable.");
    stalePlan = jobActive = true;
    setBusy(true);
    try {
      return await engine().run(mode,progress);
    } finally {
      jobActive = false;
      const queued = !!waitingEvidence;
      setBusy(false);
      $("connection").textContent = worker ? "DuckDB-Wasm · In browser" : "Reconnect on Run";
      $("connection").className = worker ? "ready" : "";
      if (!queued && deferredMetric===active && !$("editor").hidden && editor.value===examples.get(active).sql) execute();
    }
  }
  function taskSQL(mode,index,title) {
    if (busy || !dbt) return;
    const key = "job-"+mode+"-"+index;
    if (!examples.has(key)) {
      const table = ["financial_reports","financial_pairs","financial_cells"][index] || "financial_reports";
      const name = "Maine · "+title+(mode==="duplicate" ? " · Duplicate" : "");
      examples.set(key,{name,table:"warehouse."+table,sql:engine().sql(mode)[index],
        note:"Task SQL from the Maine exercise. Edits here leave the job unchanged."});
      $("examples").add(new Option(name,key));
    }
    openQuery(key,false,false);
    editor.focus({preventScroll:true});
  }
  jobView = createMaineView({
    live:!!dbt,run:validateMaine,canRepair:()=>!!jobEngine?.canRepair(),taskSQL,
    stop:()=>{ if (jobActive) stop("Stopped. Run again to check all six tasks."); },
    source:path=>showPanel("files",path,1),
    lineage:()=>{
      const input = tables.get(warehouse || local ? "warehouse.financial_cells" : "bronze.worksheet_cells");
      if (input) choose(input);
      showPanel("lineage");
    }
  });

  // Identifiers (including leading zeros) remain text. Use grouping only
  // for numeric values, preserve full precision in the CSV, and mark NULLs.
  const display = (v, field) => {
    if (v === null) return "NULL";
    if (typeof v !== "number" || /(^|_)year$/i.test(field)) return String(v);
    return v.toLocaleString("en-US",{maximumSignificantDigits:17});
  };
  function columnTypes(fields,rows) {
    return fields.map((_,i)=>rows.some(r=>Number.isFinite(r[i])) &&
      rows.every(r=>r[i]==null || Number.isFinite(r[i])) ? "DOUBLE" : "VARCHAR");
  }
  function grid(fields,rows,cls) {
    const values = rows.map(row=>row.map((v,i)=>v==null ? null : display(v,fields[i])));
    const wrap = datavibes.grid(fields,values,columnTypes(fields,rows));
    // Numeric alignment is a display hint. The catalog owns declared types.
    for (const header of wrap.querySelectorAll("th")) header.removeAttribute("title");
    if (cls) wrap.querySelector("table").classList.add(cls);
    // On narrow screens, a short comparison becomes label/value records.
    if (!cls && rows.length && rows.length<=5 && fields.length<=8) {
      wrap.classList.add("short");
      for (const cell of wrap.querySelectorAll("td")) cell.dataset.field = fields[cell.cellIndex];
    }
    return wrap;
  }
  function showTable() {
    $("chart").setAttribute("aria-pressed","false");
    $("chart").textContent = "Chart";
    $("results").replaceChildren(grid(latest.fields,latest.rows));
    if (!latest.rows.length) $("results").append(make("p",active==="maine-dbt" && submitted===dbt.sql ?
      "All 17 reports are accounted for. The 15 matching worksheets balance. Two report IDs differ, so their worksheet values stay out." :
      "No rows matched. Check the filters and period."));
  }
  $("chart").onclick = () => {
    if ($("chart").getAttribute("aria-pressed")==="true") return showTable();
    $("chart").setAttribute("aria-pressed","true");
    $("chart").textContent = "Table";
    const panel = datavibes.chart(latest);
    const series = panel.querySelector("select");
    series.setAttribute("aria-label","Chart measure");
    const preferred = {study:"hypothetical_usd", margin:"margin_pct", volume:"stays", provider:"stays", review:"excess_stays"};
    const index = latest.fields.indexOf(preferred[active]);
    if (datavibes.measures(latest).includes(index)) series.value = String(index);
    // Keep the original values for bar lengths and format only the labels.
    const format = () => {
      const i = Number(series.value);
      panel.querySelectorAll(".bar").forEach((bar,j)=>{
        bar.firstChild.textContent = display(latest.rows[j][0],latest.fields[0]);
        bar.lastChild.textContent = display(latest.rows[j][i],latest.fields[i]);
      });
    };
    series.addEventListener("change",format);
    series.onchange();
    format();
    $("results").replaceChildren(panel);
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
  const requested = params.get("example");
  const aliases = new Map([["volume","totals"],["rebuild","study"],["finance","hospitals"]]);
  const initial = warehouse ? aliases.get(requested) || requested : requested;
  const panel = params.get("panel");
  // Also support a source link opened outside the paired workspace. Only
  // navigate to a chapter’s own bundled files and an existing source line.
  const hospitalFiles = new Map([
    ["bayonne",["warehouse/bayonne.sql","warehouse/markup_study.sql","pipeline/markup_study.py"]],
    ["income",["warehouse/hospital_income.sql"]]
  ]);
  const hospitalFile = panel==="files" && params.get("from")==="claims" &&
    hospitalFiles.get(params.get("step"))?.includes(params.get("file")) &&
    window.POA_WORKSPACE.find(f=>f.path===params.get("file"));
  const targetLine = Number(params.get("line"));
  const hospitalSource = hospitalFile && Number.isInteger(targetLine) && targetLine>=1 &&
    targetLine<=hospitalFile.text.trimEnd().split("\n").length;
  // In the ZIP, open a study source without running an unrelated query.
  const studySource = !warehouse && panel==="files" && params.get("from")==="claims" &&
    (params.get("step")==="checks" && ["warehouse/medicare_checks.sql","warehouse/interval_replay.sql","pipeline/interval_order.py","warehouse/withdrawal_replay.sql","pipeline/withdrawal.py","pipeline/withdrawal_order.py"].includes(params.get("file")) ||
    params.get("step")==="research" && ["warehouse/inpatient_research.sql","pipeline/study_years.py","warehouse/joint_activity.sql","pipeline/psps.py"].includes(params.get("file")));
  const inspectOnly = panel==="job" || hospitalSource || studySource || (warehouse || paired) && ["columns","lineage","sample","files","dbt"].includes(panel);
  const firstQuery = preview ? "preview" : metric ? "dashboard" : examples.has(initial) ? initial : examples.keys().next().value;
  openQuery(firstQuery,false,!inspectOnly && !routeError && !preview?.draft);
  stackGuide?.ready();
  if (preview?.draft) $("context").textContent = preview.missing
    ? "Draft unavailable. Paste your SQL here, or select Reset to load the ranking."
    : "Draft from the homepage. Check the SQL and select Run to see results.";
  if (routeError) {
    editor.value = "";
    paint();
    $("context").textContent = "Choose a query above or return to your dashboard.";
    fail(routeError);
  }
  if (panel === "dbt") showPanel("files",testPath,1);
  else if (hospitalSource) showPanel("files",hospitalFile.path,targetLine);
  else if (studySource) showPanel("files",params.get("file"),({"pipeline/study_years.py":55,"pipeline/psps.py":87,"warehouse/medicare_checks.sql":1,"warehouse/interval_replay.sql":1,"pipeline/interval_order.py":53,"warehouse/withdrawal_replay.sql":1,"pipeline/withdrawal.py":51,"pipeline/withdrawal_order.py":86,"warehouse/joint_activity.sql":1})[params.get("file")] || 39);
  else if (["columns","lineage","sample","files","job"].includes(panel)) showPanel(panel);

  if (!paired) return;
  // The parent sends ordinary briefing selection keys, never SQL. A file
  // target must also belong to this release's verified source bundle.
  const fields = new Set(("from step example panel group mode year kind region report scenario scope metric "+
    "period cutoff cohort weighting origin resume screen file line source ccn trial rounded").split(" "));
  const panels = new Set(["editor","columns","lineage","sample","files","dbt","job"]);
  // The live Gold row retains offset reports with their actual dates.
  // The ZIP carries only aligned financials, so keep all provider rows
  // with a LEFT JOIN. Do not compare periods or infer missing counts.
  function providerQuery(year,ccn) {
    if (!Number.isInteger(year) || year<2013 || year>2024 || !/^[0-9A-Z]{6}$/.test(ccn)) return;
    const table = warehouse ? "warehouse.inpatient_finance" : "silver.inpatient_provider";
    const fields = warehouse ? "report_id, starts, ends, title_xviii, net_patient_revenue" :
      "p.report_id, r.starts, r.ends, r.title_xviii, r.revenue";
    const join = warehouse ? "" : "\nLEFT JOIN silver.aligned_reports r USING (year, ccn, report_id)";
    return {
      name:"Medicare · "+ccn+" · "+year,table,
      note:warehouse ? "Check the fiscal dates before comparing discharges. The two sources use different definitions." :
        "The offline edition shows cost reports only when the dates match exactly.",
      sql:`SELECT p.year, p.ccn, p.discharges, p.visible_cases, p.detail_status,
       p.source_row, p.medicare, p.fiscal_status,
       ${fields}
FROM ${table} p${join}
WHERE p.year = ${year} AND p.ccn = '${ccn}';`
    };
  }
  async function evidence(raw,expected) {
    if (typeof raw!=="string" || raw.length>2048 || !/^[a-z]+=/.test(raw)) return;
    const route = new URLSearchParams(raw);
    for (const [key,value] of route) {
      if (!fields.has(key) || route.getAll(key).length!==1 || !/^[a-zA-Z0-9._/-]+$/.test(value)) return;
    }
    const panel = route.get("panel") || "editor";
    if (panel==="job" && !route.has("metric")) return {panel};
    const file = route.get("file");
    const line = Number(route.get("line"));
    const group = route.get("group");
    const source = route.get("source");
    const sourcePage = route.get("from");
    if (!panels.has(panel) || (group && !["medallion","release"].includes(group))) return;
    if (sourcePage && !["financial","claims","national","guide","tracker","library"].includes(sourcePage)) return;
    if (file) {
      const item = window.POA_WORKSPACE.find(item=>item.path===file);
      if (panel!=="files" || !item) return;
      if (route.has("line") && (!Number.isInteger(line) || line<1 || line>item.text.trimEnd().split("\n").length)) return;
    } else if (route.has("line")) return;
    const requested = route.get("example");
    const key = warehouse ? aliases.get(requested) || requested : requested;
    if (key && !starterKeys.has(key)) return;
    if (source && (key!=="maine" || !["state","published"].includes(source))) return;
    let query,check;
    if (route.has("ccn")) {
      if (sourcePage!=="claims" || !["hospital","lineage"].includes(route.get("step")) ||
          key || route.has("metric") || panel!=="editor") return;
      query = providerQuery(Number(route.get("year")),route.get("ccn"));
      if (!query) return;
    } else if (route.has("metric")) {
      query = await resolveMetric(route);
      if (!query) return;
      const financeCheck = sourcePage==="financial" && ["dashboard","decision","lineage"].includes(route.get("step"));
      const studyCheck = sourcePage==="claims" && (
        route.get("step")==="research" && ["replay","years","settings","psps"].includes(route.get("scope")) ||
        ["income","bayonne"].includes(route.get("step")) ||
        route.get("step")==="checks" && ["quality","enrollment","spending"].includes(route.get("scope")));
      if ((financeCheck || studyCheck) &&
          (panel==="editor" || panel==="job") && Number.isFinite(expected?.value) &&
          typeof expected.label==="string" && expected.label.trim() && expected.label.length<=40) {
        const key = route.get("metric");
        // SQL returns margins in percentage points. The loss query returns
        // a second field for the cohort size, but only the count is checked.
        const field = key==="pooled_margin" ? "margin_pct" : key;
        const label = key==="service_losses" ? fmt(expected.value)+(expected.value===1 ? " loss" : " losses") : expected.label;
        check = {field,value:expected.value,label};
      }
    } else if (key) {
      query = examples.get(key);
      if (route.has("year")) {
        const yr = Number(route.get("year"));
        if (!Number.isInteger(yr) || yr<2013 || yr>2024) return;
        if (!warehouse) query = offlineExamples(yr).get(key);
        else if (query.forYear) query = {...query,sql:query.forYear(yr)};
      }
      if (source==="published") query = {...query,name:"Maine · Published order",
        note:"The published revenue puts Eastern Maine first. Order by state_usd to compare the state accounts.",
        sql:query.sql.replace("ORDER BY state_usd DESC","ORDER BY published_usd DESC")};
    } else if (!route.has("panel")) return;
    return {query,panel,file,line,group,check,replay:["replay","years","settings","psps","groups","timeline","filings","forefront","markup","income","funding"].includes(route.get("scope"))};
  }

  // Distinct filters may select the same measure. Use the verified model
  // text to give each query its own draft, independent of a card's label.
  const evidenceKeys = new Map(Array.from(examples,([id,ex])=>[ex.sql,id]));
  let nextEvidence = 0, previousReplay;
  function showEvidence(selection) {
    window.scrollTo(0,0);
    if (selection?.panel!=="job" || selection.query) {
      comparison = null;
      updateMetricCheck();
    }
    if (!selection) {
      showPanel("editor");
      fail("This selection is unavailable in this release. The editor retains your previous query.");
      return;
    }
    const {query,panel,file,line,group} = selection;
    if (group && duck) regroup(group==="medallion");
    if (query) {
      let id = evidenceKeys.get(query.sql);
      if (!id) {
        id = "evidence-"+nextEvidence++;
        evidenceKeys.set(query.sql,id);
        examples.set(id,query);
        $("examples").add(new Option(query.name,id));
      }
      if (selection.check) comparison = {...selection.check,id};
      openQuery(id,false,panel==="editor");
      if (panel==="job") deferredMetric=id;
      // A slider can generate hundreds of comparisons. Keep the latest
      // one and any edited drafts. openQuery has just saved the prior text.
      if (selection.replay) {
        const prior = examples.get(previousReplay);
        if (prior && previousReplay!==id && !starterKeys.has(previousReplay) &&
            saved.get(previousReplay)===prior.sql) {
          evidenceKeys.delete(prior.sql);
          examples.delete(previousReplay);
          saved.delete(previousReplay);
          $("examples").querySelector('option[value="'+previousReplay+'"]')?.remove();
        }
        previousReplay = id;
      }
      if (panel==="editor" && editor.value!==query.sql)
        $("context").textContent = "Draft restored. Run your edits or select Reset to run the original calculation.";
    }
    if (panel==="dbt") showPanel("files",testPath,1);
    else if (panel!=="editor" || !query) showPanel(panel,file,line);
  }
  let sequence = 0;
  window.addEventListener("message",async event=>{
    if (event.source!==parent || event.origin!==(fileMode ? "null" : location.origin)) return;
    const data = event.data;
    if (data?.type==="poa:theme" && ["dark","light"].includes(data.theme))
      document.documentElement.dataset.theme = data.theme;
    if (paired && data?.type==="poa:expanded" && typeof data.expanded==="boolean") {
      $("expandCatalog").hidden = data.canExpand===false;
      showExpanded(data.expanded);
    }
    if (data?.type==="poa:stack-action") return openStackPanel(data.action);
    if (data?.type!=="poa:evidence") return;
    // Close only a dialog that predates navigation. A delayed model fetch
    // must leave a guide opened while that query was loading on screen.
    document.querySelector("dialog[open]")?.close();
    const current = ++sequence;
    let selection;
    try { selection = await evidence(data.route,data.expected); } catch { selection = null; }
    const open = ()=>{ if (current===sequence) showEvidence(selection); };
    if (current!==sequence) return;
    if (busy) waitingEvidence = open;
    else open();
  });
  parent.postMessage({type:"poa:catalog-ready"},parentOrigin);
})();
