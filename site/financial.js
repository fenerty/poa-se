/* Present on Admission: Standard Error — one guided path over a release.
 *
 * This file formats the signed-off export. DuckDB owns cohort definitions,
 * source joins, scenario membership, and research calculations. Amounts stay
 * in whole dollars until formatting. No original files are fetched here.
 */
(() => {
  "use strict";
  const main = document.querySelector("#story");
  const nav = document.querySelector("#steps");
  if (!window.POA_FINANCE) {
    main.textContent = "The financial release is missing. Open a complete review edition.";
    return;
  }
  const {id, manifest, view} = window.POA_FINANCE;
  const {dashboard, maine, ranking, scenarios, cells, editions, exhibit, sql} = view;
  const {gold, silver} = manifest.checks;
  const baseline = scenarios.find(s => s.scenario === "as_filed");
  const bangor = maine.find(r => r.report_id === baseline.report);
  const first = {year:2022, kind:"STH", region:"ME"};
  const selection = {...first, report:bangor.report_id, source:0, scenario:1, layer:0, edition:3, row:1};
  const chapters = ["start","dashboard","ranking","filing","decision","lineage","further"];
  const labels = [null,"Check the ranking","Inspect the filing","Test the dashboard",
                  "Trace the numbers","Continue","Explore Medicare claims"];
  const treatments = ["as_filed","count_once","omit_report"];
  const kinds = {STH:"Short-term", CAH:"Critical access"};

  // A short return token keeps the visitor's controls intact across a trip
  // to the SQL editor, including in an extracted offline edition. Resolve
  // each token against this release before using it as a key or an index.
  const controls = {
    year:[...new Set(dashboard.map(d=>d.file_year))].sort((a,b)=>b-a), kind:Object.keys(kinds),
    region:[...new Set(dashboard.map(d=>d.region))].sort(), report:maine.map(r=>r.report_id),
    source:[0,1], scenario:treatments.map((_,i)=>i), layer:[0,1,2],
    edition:editions.map((_,i)=>i), row:[...new Set(exhibit.map(r=>r.exhibit_row))]
  };
  const snapshot = ()=>Object.keys(controls).map(key=>selection[key]).join(".");
  const defaults = snapshot();
  let closePreview;
  const resume = new URLSearchParams(location.search).get("resume")?.split(".");
  if (resume?.length===Object.keys(controls).length) {
    Object.entries(controls).forEach(([key,options],i)=>{
      selection[key] = options.find(value=>String(value)===resume[i]) ?? selection[key];
    });
  }
  function catalogLinks(step) {
    const example = step==="filing" ? "cells" : step==="decision" ? "margin" : "maine";
    const params = new URLSearchParams({from:"financial",step,example});
    if (snapshot()!==defaults) params.set("resume",snapshot());
    for (const link of document.querySelectorAll("[data-catalog]")) {
      const route = new URLSearchParams(params);
      if (step==="start") route.set("mode","warehouse");
      if (link.dataset.panel) route.set("panel",link.dataset.panel);
      if (link.dataset.metric) {
        route.set("metric",link.dataset.metric);
        for (const key of ["kind","year","region","report"]) route.set(key,selection[key]);
        if (step==="decision") route.set("scenario",treatments[selection.scenario]);
        if (link.dataset.scope) route.set("scope",link.dataset.scope);
        if (link.dataset.year) route.set("year",link.dataset.year);
        // The briefing's independent, signed-off projection is the reference
        // value. Keep exact dollars and counts out of the URL. The SQL
        // projection returns margins in percentage points to two decimals.
        const key = link.dataset.metric;
        let row = step==="decision" ? scenarios.find(s=>s.scenario===treatments[selection.scenario]) :
          dashboard.find(d=>d.file_year===Number(route.get("year")) &&
            d.region===selection.region && d.kind===selection.kind);
        const selected = maine.find(r=>r.report_id===selection.report);
        if (link.dataset.scope==="selected") row=selected;
        let expected = row?.[key];
        if (link.dataset.scope==="others") expected-=selected?.[key];
        if (Number.isFinite(expected)) {
          link.dataset.expected = key==="pooled_margin" ? (100*expected).toFixed(2) : String(expected);
        }
      }
      link.href="catalog.html?"+route;
    }
  }
  const whole = n => n.toLocaleString("en-US");
  const sign = n => n < 0 ? "−" : "+";
  const money = n => (n < 0 ? "−" : "") + "$" + whole(Math.abs(n));
  const pct = r => sign(r) + Math.abs(r * 100).toFixed(2) + "%";
  const color = n => n < 0 ? "negative" : "positive";
  const millions = n => "$" + (n / 1e6).toFixed(1) + "M";
  function compact(n, signed=false) {
    const amount = Math.abs(n);
    return (n < 0 || signed ? sign(n) : "") + (amount >= 1e9 ?
      "$" + (amount / 1e9).toFixed(3) + "B" : millions(amount));
  }

  // Escape any label or filename derived from a publisher. Only trusted
  // templates create markup. Hash navigation accepts known chapter names.
  const esc = s => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;")
    .replaceAll(">","&gt;").replaceAll('"',"&quot;");
  const name = r => r.hospital.toLowerCase().replace(/\b\w/g, s => s.toUpperCase())
    .replace("Mainegeneral","MaineGeneral");
  const number = n => '<strong class="major">'+n+'</strong>';
  const caption = s => '<p class="caption space">'+s+'</p>';
  // Overlap short alternatives so the tallest one sets the height. Only the
  // active text is visible or available to assistive technology.
  const note = (i,options) => '<p class="caption space switch-note">'+options.map((text,j)=>
    '<span aria-hidden="'+(i!==j)+'">'+esc(text)+'</span>').join("")+'</p>';
  const heading = (label,title) => '<p class="eyebrow">'+label+'</p><h1>'+title+'</h1>';
  const line = (key,value) => '<div class="spread"><span>'+key+'</span><b>'+value+'</b></div>';
  const detail = (label,content) => '<details><summary>'+label+'</summary>'+content+'</details>';
  const code = key => detail("Inspect the tested SQL",'<pre><code>'+esc(sql[key])+'</code></pre>');
  function tabs(key, names, description) {
    return '<div class="tabs block" role="group" aria-label="'+description+'">'+names.map((title,i)=>
      '<button data-set="'+key+'" value="'+i+'" aria-pressed="'+(selection[key]===i)+'">'+esc(title)+'</button>'
    ).join("")+'</div>';
  }
  function picker(key, title, options) {
    return '<label>'+title+'<select id="'+key+'">'+options.map(([value,label])=>
      '<option value="'+esc(value)+'" '+(selection[key]===value?'selected':'')+'>'+esc(label)+'</option>'
    ).join("")+'</select></label>';
  }
  // Carry only selection keys. The hosted editor takes the actual SELECT
  // from the reviewed DuckDB build and applies these dashboard filters.
  const metric = (key,value,label,scope="",year="") =>
    '<a class="metric" data-catalog data-metric="'+key+'" data-scope="'+scope+'" data-year="'+year+
    '" href="catalog.html" title="See the SQL for '+esc(label)+'">'+value+'</a>';
  function metrics(row) {
    const values = [["Net patient revenue",compact(row.revenue)],["Operating expenses",compact(row.expense)],
      ["Service income",compact(row.service_income,true),color(row.service_income)],
      ["Combined margin",pct(row.pooled_margin),color(row.pooled_margin)]];
    const keys = ["revenue","expense","service_income","pooled_margin"];
    return '<div class="kpis" aria-live="polite">'+values.map(([k,v,c],i)=>
      '<div><span class="caption">'+k+'</span><b class="'+(c||"")+'">'+metric(keys[i],v,k)+'</b></div>'
    ).join("")+'</div>';
  }
  function bar(label,amount,signed=true,tone=color(amount),scope="") {
    // Compare the report with the remaining cohort around a shared zero.
    // Ranking figures are nonnegative, with one scale across both sources.
    const width = Math.abs(amount) / (signed ? 2e9 : 2.1e9) * 100;
    const left = signed ? (amount<0 ? 50-width : 50) : 0;
    const value = compact(amount,signed);
    return '<div class="spread">'+label+'<b class="'+tone+'">'+(scope?metric("service_income",value,label,scope):value)+'</b></div>'+
      '<div class="ruler '+(signed?'signed':'')+'" aria-hidden="true"><i class="'+tone+
      '" style="width:'+width+'%;left:'+left+'%"></i></div>';
  }

  // The paired player owns the two working documents, their scroll positions,
  // and the query worker. Resizing or hiding this introduction must never
  // replace the player. Keep the compact launchpad for phones and for
  // same-tab ranking drafts returning from the standalone workspace.
  function mountHome() {
    const screen = matchMedia("(min-width:1100px)");
    const params = new URLSearchParams(location.search);
    const compact = window!==parent || params.get("view")==="compact" || params.has("preview");
    const launchpad = main.querySelector(".launchpad");
    let release, touched=false;
    const markUsed = ()=>{ touched=true; };
    const activate = ()=>{
      if (compact || touched || !screen.matches) return;
      screen.removeEventListener("change",activate);
      release?.();
      launchpad.remove();
      document.body.classList.add("presenting");
      const frame = document.createElement("iframe");
      frame.id = "presentation";
      frame.title = "datavibes and the dashboard";
      const local = location.protocol==="file:";
      const send = data=>frame.contentWindow?.postMessage(data,local ? "*" : location.origin);
      const toggle = document.getElementById("toggleIntro");
      const brand = document.querySelector("header .brand");
      const overview = main.querySelector("#overview");
      const buttons = document.querySelectorAll("#homeModes [data-layout]");
      const state = ()=>send({type:"poa:home-state",intro:!overview.hidden,theme:document.documentElement.dataset.theme});
      const theme = new MutationObserver(state);
      theme.observe(document.documentElement,{attributes:true,attributeFilter:["data-theme"]});
      function introduce(visible) {
        overview.hidden = !visible;
        toggle.setAttribute("aria-expanded",String(visible));
        toggle.textContent = visible ? "Hide intro" : "Show intro";
        state();
      }
      function receive({source,origin,data}) {
        if (source!==frame.contentWindow || origin!==(local ? "null" : location.origin) || !data) return;
        if (data.type==="poa:player-ready") state();
        if (data.type==="poa:exit") location.assign(new URL("financial.html?view=compact#start",document.baseURI));
        if (data.type==="poa:intro") introduce(data.visible===true);
        if (data.type==="poa:mode") {
          for (const b of buttons) b.setAttribute("aria-pressed",String(b.dataset.layout===data.mode));
        }
      }
      window.addEventListener("message",receive);
      brand.onclick = e=>{ e.preventDefault(); introduce(true); };
      toggle.onclick = ()=>introduce(overview.hidden);
      for (const b of buttons) b.onclick = ()=>send({type:"poa:layout",mode:b.dataset.layout});
      if (document.querySelector('meta[name="poa-warehouse"]')) {
        main.querySelector("#stackSummary span").textContent =
          "DuckDB runs real SQL in your browser, joining hospital records from Parquet files on demand.";
      }
      main.querySelector("#compareStack").onclick = ()=>send({type:"poa:stack"});
      frame.src = "paired.html?embed=1";
      main.append(frame);
      release = ()=>{
        theme.disconnect();
        window.removeEventListener("message",receive);
        document.body.classList.remove("presenting");
        toggle.onclick = brand.onclick = null;
        for (const b of buttons) b.onclick = null;
        frame.remove();
      };
    };
    if (!compact && screen.matches) activate();
    else {
      release=mountRanking(ranking);
      // Keep any edited preview in place when rotating a tablet.
      if (!compact) {
        launchpad.addEventListener("input",markUsed);
        launchpad.addEventListener("click",markUsed);
        screen.addEventListener("change",activate);
      }
    }
    return ()=>{ screen.removeEventListener("change",activate); release?.(); };
  }

  function start() {
    main.replaceChildren(document.querySelector("#intro").content.cloneNode(true));
    // Pages serves the briefing at the project root with a base pointing
    // into site/. Keep SVG references inside this document on both routes.
    if (document.querySelector("base")) {
      main.querySelectorAll("use").forEach(shape=>{
        shape.setAttribute("href",new URL(shape.getAttribute("href"),location.href).href);
      });
    }
    main.querySelector("#scale").innerHTML = '<b>'+whole(silver.reports)+'</b> CMS summary reports · 2011–24';
    closePreview = mountHome();
  }

  function executive() {
    const {year,kind,region,report} = selection;
    const d = dashboard.find(r=>r.file_year===year && r.kind===kind && r.region===region);
    const local = region==="ME" && year===2022 && kind==="STH";
    let html = heading("Executive dashboard  /  Patient services",local ?
      "16 of 17 hospitals lost money on care. Why a surplus?" : "Did patient revenue cover operating expenses?");
    html += '<div class="controls block">'+picker("region","Region",controls.region.map(s=>[s,s==="US"?"United States":s]))+
      picker("year","CMS file year",controls.year.map(y=>[y,y]))+picker("kind","Hospital type",Object.entries(kinds))+
      (local?'':'<button id="reset">Return to Maine</button>')+'</div>';
    if (!d) return html+'<p class="well block" role="status">No reports qualify for this selection. Try another year, region, or hospital type.</p>';
    html += '<p class="metricHint">Select a figure to run the SQL behind it.</p>'+metrics(d);
    if (local) {
      const r = maine.find(row=>row.report_id===report);
      html += '<div class="split"><div><h2>Which hospital tips the balance?</h2><div class="space">'+
        picker("report","Compare one hospital with the rest",maine.map(a=>[a.report_id,name(a)]))+'</div><div class="space">'+
        bar("Selected hospital",r.service_income,true,color(r.service_income),"selected")+
        bar("Other 16 combined",d.service_income-r.service_income,true,color(d.service_income-r.service_income),"others")+'</div></div>'+
        '<div class="well" aria-live="polite"><h2>'+esc(name(r))+'</h2>'+caption(r.starts+" – "+r.ends+" · Report "+r.report_id)+
        '<div class="ledger space">'+line("Net patient revenue",metric("revenue",money(r.revenue),"net patient revenue","selected"))+
        line("Operating expenses",metric("expense",money(r.expense),"expenses","selected"))+
        line("Service income",metric("service_income",money(r.service_income),"service income","selected"))+
        '</div><a href="#lineage">Trace this report</a></div></div>';
      html += caption("Eastern Maine’s reported surplus covers all 16 losses with "+metric("service_income",compact(d.service_income),"service income")+" to spare.");
    } else {
      const history = dashboard.filter(r=>r.region===region && r.kind===kind).sort((a,b)=>b.file_year-a.file_year);
      html += '<div class="split"><div>'+number(metric("service_losses",whole(d.service_losses)+" of "+whole(d.reports),"losses"))+
        '<h2>reported a patient-service loss.</h2></div><div class="well"><h2>With other income and expenses</h2>'+
        '<p class="space">'+metric("net_losses",whole(d.net_losses),"net losses")+' reported a net loss. Combined net income was '+
        metric("net_income",compact(d.net_income),"net income")+'.</p></div></div>'+
        detail("Compare available file years",'<table><thead><tr><th>Year</th><th>Reports</th><th>Losses</th><th>Margin</th></tr></thead><tbody>'+
        history.map(h=>'<tr><td>'+h.file_year+'</td><td>'+metric("reports",h.reports,"reports","",h.file_year)+
          '</td><td>'+metric("service_losses",h.service_losses,"losses","",h.file_year)+'</td><td>'+
          metric("pooled_margin",pct(h.pooled_margin),"margin","",h.file_year)+'</td></tr>').join("")+'</tbody></table>');
    }
    const count = whole(d.reports);
    const coverage = d.different_id ?
      'I can trace '+whole(d.same_id)+' of the '+count+' summaries to their worksheets. For the other '+
      (d.different_id===1?'one':whole(d.different_id))+
      ', the hospital and dates match, but the report number differs. I keep the summary figures and leave out the uncertain worksheet links.' :
      'I can trace each summary to its worksheet using the hospital, dates, and report number.';
    const perHundred = '$'+(Math.abs(d.pooled_margin)*100).toFixed(2);
    return html+detail("How did I calculate the margin?",
      '<p><b>For every $100 in net patient revenue,</b> the hospitals '+(d.pooled_margin<0?
      'fell '+perHundred+' short of covering operating expenses.':'had '+perHundred+' left after operating expenses.')+'</p>'+
      '<p>I divide total service income by total net patient revenue. Hospitals with more revenue have more influence. All '+count+' summaries count, even if their fiscal years end on different dates.</p>'+
      '<p>'+coverage+'</p>');
  }

  function compare() {
    const [east,portland] = ranking;
    const field = selection.source ? "state_revenue" : "published_revenue";
    const lead = east[field] - portland[field];
    return heading("Maine  /  Net patient revenue","Which hospital came first?")+
      '<p class="intro">Switch sources and the two leaders trade places. The lead swings by nearly $1&nbsp;billion.</p>'+
      tabs("source",["Published ranking","State accounts"],"Revenue source")+
      '<div class="split block"><div>'+bar("Eastern Maine · Bangor",east[field],false,"blue")+
      bar("Maine Medical · Portland",portland[field],false,"positive")+
      note(selection.source,["Definitive Healthcare · June 2024 · Figure 1","Maine Health Data Organization · FY2022"])+
      '</div><div class="well" aria-live="polite"><h2>'+(lead>0?"Bangor":"Portland")+' leads by</h2>'+
      '<p class="major '+(lead>0?'blue':'positive')+'">$'+Math.round(Math.abs(lead)/1e6)+' million</p>'+
      note(selection.source,["Does the lead hold up in the state’s hospital accounts?",
        "Why does the ranking show more than twice as much revenue for Bangor?"])+'</div></div>'+
      caption("I matched all ten published amounts to CMS’s 2022 file. The ranking omits fiscal dates, so I can’t confirm which records the publisher used.")+
      detail("How did the lead change?",'<p>For the two leaders, the ranking exceeds the state’s figures by different amounts.</p>'+
        '<div class="ledger">'+line("Bangor",money(east.published_revenue-east.state_revenue))+
        line("Portland",money(portland.published_revenue-portland.state_revenue))+line("Change in the lead",money(gold.lead_swing))+
        '</div>'+caption('The gap measures disagreement between sources. It says nothing about money lost. '+
        '<a href="trace.html#rankMatches">Archive · All ten matches</a>'));
  }

  function filing() {
    const once = bangor.revenue - baseline.repeated;
    const portland = ranking[1];
    const difference = ((portland.published_revenue-portland.state_revenue)/1e6).toFixed(1);
    return heading("Eastern Maine Medical Center  /  Bangor · Report "+bangor.report_id,"The same $1.18 billion appears twice.")+
      '<p class="intro">Bangor’s report adds both entries to inpatient revenue. I counted the amount once and left all deductions unchanged.</p>'+
      '<div class="split block"><div><h2>Worksheet G-2 · Column 1</h2><div class="ledger space">'+
      cells.map((c,i)=>line("Line "+(i?"27.02":"18")+" · Row "+whole(c.source_row),money(c.amount))).join("")+
      '</div>'+caption(esc(cells[0].member)+" · "+bangor.starts+" – "+bangor.ends)+'</div>'+
      '<div class="well"><h2>Net patient revenue</h2><div class="ledger space">'+line("As filed",money(bangor.revenue))+
      line("Count once",money(once))+line("State accounts",money(ranking[0].state_revenue))+
      '</div><b class="positive">Counting once comes within $1 of the state figure.</b></div></div>'+
      '<p class="block"><b>I wouldn’t rely on this ranking yet.</b> Counting once puts Portland ahead. The ranking also gives Portland $'+
      difference+' million more revenue than the state does. I still can’t explain that gap.</p>'+
      detail("Run the same check in dbt",
        '<p>The numbers add up. My dbt test verifies that both entries feed the inpatient total. For all 15 matching reports, gross revenue minus deductions equals net revenue.</p>'+
        '<p>That arithmetic still works if a hospital counts an amount twice. I needed the state accounts to check whether the amount belonged there twice.</p>'+
        caption('<a data-catalog data-panel="dbt" href="catalog.html">Open the dbt test in the workspace</a> · <a href="../dbt/README.md">Run it with DuckDB</a>'))+
      detail("How close are the other figures?",
        '<p>Counting once also matches Maine’s gross patient revenue exactly and comes within $3 of its overall deficit for Eastern Maine. I can’t tell why the amount appeared twice. The original filing stays unchanged.</p>'+
        caption('<a href="../docs/eastern-maine.md">Compare the filing, state accounts, and tax return</a>'))+
      code("cells");
  }

  function decision() {
    const mode = selection.scenario;
    const r = scenarios.find(s=>s.scenario===treatments[mode]);
    const notes = ["Bangor counts both entries. Its reported surplus covers the other 16 hospitals’ losses.",
      "Keep all 17 hospitals. Subtract one copy of Bangor’s $1.18 billion and leave expenses unchanged.",
      "Remove Bangor’s revenue and expenses. Only the other 16 hospitals remain."];
    return heading("Back to the dashboard  /  Maine · 2022","Would you still report a surplus?")+
      tabs("scenario",["As filed","Count once","Omit report"],"Scenario")+note(mode,notes)+metrics(r)+
      '<div class="split"><div>'+number(metric("service_losses",r.service_losses+" of "+r.reports,"losses"))+'<h2>hospitals show a loss on patient care.</h2></div>'+
      '<div class="well"><h2>As filed · '+pct(baseline.pooled_margin)+'</h2><p class="space">Both tests turn the surplus into a loss. I’d verify Bangor’s figures before using this margin in a budget.</p>'+
      caption("These are what-if calculations. The original reports stay unchanged.")+'</div></div>'+code("margin");
  }

  // The trace is deliberately keyed by report, never hospital name. A different
  // ID on the same dates is useful evidence only for a comparison.
  function lineage() {
    const r = maine.find(a=>a.report_id===selection.report);
    const g3 = view.net_rows.find(c=>c.report_id===r.report_id);
    const csv = manifest.sources.find(s=>s.year===2022 && s.path.endsWith(".csv"));
    const zip = manifest.sources.find(s=>s.id===r.candidate_edition);
    const inRanking = ranking.find(h=>h.atlas_id===r.report_id);
    const linked = r.decision==="exact";
    const reuse = r===bangor ? detail("Where else does this filing appear?",
      '<div class="ledger">'+view.uses.map(u=>line(esc(u.family)+" · "+esc(u.edition),
        esc(u.product)+" / "+esc(u.output_key))).join("")+'</div>'+
      caption("These results reuse the same filing. Adding them together would count the hospital more than once.")) : "";
    const location = linked ?
      '<p class="space">'+esc(r.rpt_member)+' · Row '+whole(r.rpt_row)+'</p>'+
      caption(esc(g3.member)+" · G-3 line 3, column 1 · Row "+whole(g3.source_row)+" · "+money(g3.amount)) :
      '<p class="space">Report '+esc(r.candidate_id)+' covers the same dates but has a different number. I count the summary in the totals and withhold the worksheet link.</p>';
    const layers = [
      ["Preserve the original files",
        "I found "+money(r.revenue)+" on row "+whole(r.csv_row)+
        " of the summary file, counting the header. I keep both the original CSV and the ZIP of Medicare worksheets.",
        "Keep the original downloads in object storage. Record each file’s checksum, capture date, and path in a Bronze Delta table.",
        detail("Inspect both source receipts",[csv,zip].map(s=>'<p class="space"><b>'+esc(s.id)+'</b> · '+whole(s.bytes)+' bytes</p>'+
          '<p>Captured '+esc(s.captured_at)+'</p><code>SHA-256 '+esc(s.sha256)+'</code><p>'+esc(s.url)+'</p>').join(""))],
      [linked?"An exact filing match":"Same dates, different filing",
        "I match the file year, provider number, fiscal dates, and report number. Then I verify the report header and check that the join preserves total revenue.",
        "Store reports and worksheet cells in separate Delta tables. Set aside uncertain matches and stop the job if the join changes total revenue.",location],
      ["Count each report once",
        "This hospital contributes "+money(r.service_income)+" in service income to the Maine total and to the national total for short-term hospitals."+
        (inRanking?" It ranked #"+inRanking.rank+" by revenue on the published list.":" It fell outside the published top ten."),
        "Publish the measures with Databricks SQL. Use Unity Catalog to trace tables and columns. Keep file names and row numbers for each amount.",
        caption("A separate research measure adds government appropriations to service income. The dashboard keeps them separate.")]
    ];
    const [title,description,cloud,extra] = layers[selection.layer];
    const stages = [["Bronze","Source files"],["Silver","Report links"],["Gold","Measures"]];
    const trace = stages.map(([label,verb],i)=>
      '<button data-set="layer" value="'+i+'" aria-pressed="'+(i===selection.layer)+'">'+
      (i===2?"":'<b aria-hidden="true">→</b>')+label+'<span>'+verb+'</span></button>').join("");
    return heading("Medallion architecture  /  Maine · 2022","Follow a number through the warehouse.")+
      '<div class="controls block">'+picker("report","Hospital",maine.map(a=>[a.report_id,name(a)]))+
      '<div><b>'+money(r.revenue)+' net patient revenue</b>'+
      caption("CCN "+r.ccn+" · Report "+r.report_id+" · "+r.starts+" – "+r.ends)+'</div>'+
      '<a class="query-link" data-catalog href="catalog.html">Query the Maine ranking in SQL</a></div>'+
      '<div class="layers" role="group" aria-label="Medallion layer">'+trace+'</div>'+
      '<div class="split block" aria-live="polite"><div><p class="eyebrow">Local  /  Python · DuckDB · Parquet</p><h2>'+title+'</h2>'+
      '<p class="space">'+description+'</p>'+extra+'</div><div class="well"><p class="eyebrow">Databricks  /  Proposed design</p>'+
      '<p>'+cloud+'</p>'+caption("Lakeflow Jobs could run these checks before each release.")+'</div></div>'+
      detail("How many reports match nationwide?",'<div class="ledger">'+
        line("Same report number",whole(silver.pairing.same_id))+line("Same dates, different number",whole(silver.pairing.different_id))+
        line("Summary only",silver.pairing.atlas_only)+line("Statement only",silver.pairing.statement_only)+
        Object.entries(manifest.parents).map(([k,v])=>line(esc(k),'<code>'+esc(v)+'</code>')).join("")+'</div>'+
        caption("These counts cover all CMS files from 2011 through 2024. The codes identify the three source releases."))+
      reuse+code("margin")+
      detail("Rebuild the warehouse and review source checks",
        '<a href="../docs/financial.md">Engineering notes</a> · <a href="../warehouse/financial_gold.sql">Gold SQL</a>'+
        caption('Archive · <a href="guide.html#milestones">Methods</a> · <a href="tracker.html#milestones">Source checks</a>'));
  }

  function further() {
    return heading("Next  /  Medicare claims","Do the same hospitals get paid differently?")+
      '<p class="intro">Next I’ll compare Medicare payments in Bangor and Portland. You can give both hospitals the same mix of cases and see how much of the gap remains.</p>'+
      '<div class="block"><h2>More investigations</h2><div class="space">'+
      '<a class="route" href="#research">Why did three published profit figures stop matching?</a>'+
      '<a class="route" href="#california">How did one filing turn California’s surplus into a loss?</a>'+
      '<a class="route" href="claims.html?from=cases#research">How does a $70.5 million estimate become $57.2 million?</a></div></div>'+
      detail("Archive and source notes",'<p>These links open the earlier site.</p>'+
        caption('<a href="library.html">Study archive</a> · <a href="tracker.html#milestones">Source checks</a>'));
  }

  function california() {
    const ca = view.reversal;
    const result = (label,source) => '<div class="well"><h2>'+label+'</h2>'+
      '<p class="major '+color(ca[source+"_margin"])+'">'+pct(ca[source+"_margin"])+'</p>'+
      '<div class="ledger">'+line("Net patient revenue",compact(ca[source+"_revenue"]))+
      line("Service income",compact(ca[source+"_service_income"],true))+'</div></div>';
    return heading("California  /  CMS file year "+ca.file_year,"One filing changes a surplus into a loss.")+
      '<p class="intro">I compared '+ca.reports+' short-term hospital reports in two Medicare files, keeping the hospitals and dates the same. Only one hospital’s patient care figures changed.</p>'+
      '<div class="split block">'+result("Summary file","atlas")+result("Worksheet file","statement")+'</div>'+
      '<p class="block">The difference comes from one Los Angeles hospital. I’d check which version a comparison uses before relying on the statewide margin.</p>'+
      detail("How many reports changed?",'<p>Report numbers differed for '+ca.different_id+' periods. Net patient revenue or operating expenses differed for just one.</p>'+
        caption('Only one of '+whole(gold.state_groups)+' groups by state, hospital type, and year crossed zero. '+
        '<a href="california.html">Archive · Inspect the Los Angeles filing</a>'));
  }

  function research() {
    // Each edition has a separate report identity. Keep the exhibit position
    // fixed while changing dates so the selected hospital does not jump.
    const edition = editions[selection.edition];
    const rows = exhibit.filter(r=>r.edition===edition.edition);
    const row = rows.find(r=>r.exhibit_row===selection.row);
    const labels = editions.map(e=>new Date(e.modified+"T00:00:00Z").toLocaleDateString("en-US",
      {month:"short", year:"numeric", timeZone:"UTC"}));
    return heading("Health Affairs  /  Bai and Anderson · 2016","Same study year. Different answers.")+
      '<p class="intro">I rebuilt the patient-care profit column of Exhibit 3. Change the archive date while holding the ten hospital periods fixed.</p>'+
      tabs("edition",labels,"FY2013 archive modification date")+
      '<div class="split block" aria-live="polite"><div>'+number(rows.filter(r=>r.matches).length+" of 10")+
      '<h2>match to the nearest $100,000.</h2><div class="block">'+
      picker("row","Exhibit 3 hospital",rows.map(r=>[r.exhibit_row,r.name]))+'</div></div>'+
      '<div class="well ledger">'+line("Published profit",millions(row.published_dollars))+line("Reproduced",millions(row.profit))+
      line("Net patient revenue",money(row.net))+line("Operating expense",money(row.expenses))+
      line("Government appropriations",row.appropriations===null?"Absent · add $0":money(row.appropriations))+'</div></div>'+
      '<p class="block">The July 2015 edition reproduces all ten. A later mismatch alone doesn’t show that the paper was wrong.</p>'+
      detail("Trace this result",'<p>CCN '+row.ccn+' · '+row.period_start+' – '+row.period_end+' · Report '+row.report+'</p>'+
        caption(esc(edition.rpt_member)+" · Row "+whole(row.rpt_row))+
        caption(esc(edition.nmrc_member)+" · G-3 line 3 at row "+whole(row.net_row)+", line 4 at row "+whole(row.expenses_row)+
        (row.appropriations_row!==null?", line 23 at row "+whole(row.appropriations_row):", no line 23 value"))+
        caption("These records establish one column. The authors’ exact download and full sample remain unconfirmed.")+
        '<a href="profitability.html">Archive · Full replication notes</a>')+
      detail("Inspect the first hospital across editions",'<pre><code>'+esc(sql.exhibit)+'</code></pre>');
  }

  // Hash routes support the browser's Back button and direct chapter links
  // under both file and HTTPS URLs. Controls change only the current chapter.
  const views = {dashboard:executive, ranking:compare, filing, decision, lineage, further, research, california};
  function render(changedPage=false) {
    closePreview?.();
    closePreview = undefined;
    const hash = location.hash.slice(1);
    const page = Object.hasOwn(views,hash) ? hash : "start";
    const i = chapters.indexOf(page);
    const opened = new Set(changedPage ? [] : Array.from(main.querySelectorAll("details[open] summary"),s=>s.textContent));
    main.className = page;
    if (!i) start();
    else main.innerHTML = "<section>"+views[page]()+"</section>";
    catalogLinks(page);
    main.querySelectorAll("details summary").forEach(s=>{
      if (opened.has(s.textContent)) s.parentElement.open=true;
    });
    // The front page belongs to both paths. Count only the guided screens,
    // keeping #start as a real destination for Back and shared links.
    const total = chapters.length - 1;
    nav.hidden = i===0;
    document.querySelector("#progress").style.width = (i<0 ? 100 : i*100/total)+"%";

    const back = i>0 ? '<a href="#'+chapters[i-1]+'">← Back</a>' : "";
    const compareNext = page==="ranking" && selection.source===0;
    const next = i<0 ? "#further" : chapters[i+1] ? "#"+chapters[i+1] : "claims.html?from=further";
    const forward = compareNext ? '<button class="next" data-set="source" value="1">Compare sources</button>' :
      '<a class="next" href="'+next+'">'+(i<0?"More investigations":labels[i])+'</a>';
    nav.innerHTML = i===0 ? "" : back+'<span class="caption">'+(i<0 ? (page==="research"?"Research replication":"California comparison") :
      "0"+i+" / 0"+total)+'</span>'+forward;
    if (changedPage) {
      const headline = main.querySelector("h1");
      headline.tabIndex = -1;
      headline.focus({preventScroll:true});
      window.scrollTo(0,0);
    }
  }
  document.addEventListener("change", event=>{
    const target = event.target;
    if (!target.matches("select")) return;
    selection[target.id] = ["year","row"].includes(target.id) ? Number(target.value) : target.value;
    render();
    main.querySelector("#"+target.id).focus({preventScroll:true});
  });
  document.addEventListener("click", event=>{
    const button = event.target.closest("button");
    if (button?.id==="reset") {
      Object.assign(selection,first);
      render();
      main.querySelector("#region").focus();
    } else if (button?.dataset.set) {
      const key = button.dataset.set;
      selection[key] = Number(button.value);
      render();
      main.querySelector('[data-set="'+key+'"][aria-pressed="true"]').focus({preventScroll:true});
    }
    // The guided path resumes at Eastern Maine, regardless of which hospital
    // the visitor inspected while exploring the dashboard.
    if (event.target.closest('a[href="#lineage"]') && main.className==="decision") {
      selection.report = bangor.report_id;
    }
    if (event.target.closest('a[href="#start"]')) {
      Object.assign(selection, first, {report:bangor.report_id, source:0, scenario:1, layer:0});
    }
  });
  window.addEventListener("hashchange",()=>render(true));
  document.querySelector("#version").textContent = "Financial release · "+id;
  render();
})();
