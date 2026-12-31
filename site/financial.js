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
  // A fresh masthead can otherwise embed yesterday's layout from the
  // browser cache. Read the UI revision once, while this script executes.
  const uiRevision = new URL(document.currentScript.src).searchParams.get("v");
  function presentationURL(path) {
    const url = new URL(path,document.baseURI);
    url.searchParams.set("v",uiRevision);
    return url.href;
  }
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
  const labels = [null,"Check the ranking","Inspect the filing","Try the simulator",
                  "Trace the filing","Medicare preview","Explore Medicare claims"];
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
  let unmountHome;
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
        // The trace always describes Maine's original 2022 cohort, even
        // when the visitor previously explored a different state or year.
        if (step==="lineage" || step==="decision") {
          for (const [key,value] of Object.entries(first)) route.set(key,value);
        }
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
        if (step==="decision" && link.dataset.scope==="ranking") {
          const report = link.closest("[data-rank-id]").dataset.rankId;
          route.set("report",report);
          expected = simulateRanking(row).find(item=>item.atlas_id===report)?.amount;
        }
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
  // and the query worker. Tabs, resizing, and the intro share one player.
  function mountHome() {
    // The paired story bridge delegates #start to the outer document.
    // Never mount a second player inside the story frame.
    if (window!==parent && new URLSearchParams(location.search).get("paired")==="1") return;
    const url=new URL(location.href);
    if (url.searchParams.get("view")==="compact") {
      url.searchParams.delete("view");
      try { history.replaceState(history.state,"",url.href); } catch {}
    }
    document.body.classList.add("presenting");
    const frame = document.createElement("iframe");
    frame.id = "presentation";
    frame.title = "datavibes and the dashboard";
    const local = location.protocol==="file:";
    const send = data=>frame.contentWindow?.postMessage(data,local ? "*" : location.origin);
    const stack = createStackGuide(action=>send({type:"poa:stack-action",action}));
    const toggle = document.getElementById("toggleIntro");
    const brand = document.querySelector("header .brand");
    const overview = main.querySelector("#overview");
    if (document.querySelector('meta[name="poa-warehouse"]'))
      overview.querySelector("#stackSummary").textContent =
        "Run the Maine job. Introduce a duplicate, find the failed check, and verify the repair.";
    const buttons = document.querySelectorAll("#homeModes [data-layout]");
    // The masthead is interactive before the player has even downloaded.
    // A tap belongs to this visit, even if the first frame is still blank.
    let ready = false, pendingMode;
    function markMode(mode) {
      document.body.dataset.pane=mode;
      for (const b of buttons) b.setAttribute("aria-pressed",String(b.dataset.layout===mode));
    }
    function selectMode(mode) {
      markMode(mode);
      if (!ready) {
        pendingMode=mode;
        return;
      }
      send({type:"poa:layout",mode});
    }
    markMode(matchMedia("(max-width:1099px)").matches ? "story" : "both");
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
      if (data.type==="poa:player-ready") {
        ready=true;
        if (pendingMode) {
          selectMode(pendingMode);
          pendingMode=undefined;
        }
        state();
      }
      if (data.type==="poa:stack-ready") stack.ready();
      if (data.type==="poa:stack-open") stack.open();

      if (data.type==="poa:intro") introduce(data.visible===true);
      if (data.type==="poa:mode" && !pendingMode) markMode(data.pane);
    }
    window.addEventListener("message",receive);
    brand.onclick = e=>{ e.preventDefault(); introduce(true); };
    toggle.onclick = ()=>introduce(overview.hidden);
    for (const b of buttons) b.onclick = ()=>selectMode(b.dataset.layout);
    main.querySelector("#compareStack").onclick = stack.open;
    // Explain the opening cohort, even when the visitor has changed the
    // filters. Opening and closing this guide never navigates either pane.
    const guide=main.querySelector("#marginGuide");
    main.querySelector("#readMargin").onclick = ()=>{
      const d=dashboard.find(r=>r.file_year===first.year && r.kind===first.kind && r.region===first.region);
      guide.querySelector("#lossCount").textContent=d.service_losses+" of "+d.reports+" lost money";
      guide.querySelector("#hospitalMarks").replaceChildren(...maine.map(row=>{
        const mark=document.createElement("i");
        mark.className=color(row.service_income);
        return mark;
      }));
      guide.querySelector("#openingMargin").textContent=pct(d.pooled_margin);
      guide.querySelector("#marginMath").textContent="The hospitals reported "+compact(d.service_income)+
        " left after expenses on "+compact(d.revenue)+" in net patient revenue. That’s about $"+
        (100*d.service_income/d.revenue).toFixed(2)+" per $100.";
      guide.showModal();
      guide.scrollTop=0;
    };
    frame.src = presentationURL("paired.html?embed=1");
    main.append(frame);
    return ()=>{
      theme.disconnect();
      stack.remove();
      window.removeEventListener("message",receive);
      document.body.classList.remove("presenting");
      toggle.onclick = brand.onclick = null;
      for (const b of buttons) b.onclick = null;
      frame.remove();
    };
  }

  function start() {
    main.replaceChildren(document.querySelector("#intro").content.cloneNode(true));
    unmountHome = mountHome();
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
    html += '<p class="metricHint">'+(local ?
      '<a data-catalog data-panel="job" href="catalog.html">Inspect the Maine job</a> or select a figure to run its SQL.' :
      'Select a figure to run the SQL behind it.')+'</p>'+metrics(d);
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
      html += caption("Eastern Maine’s reported surplus covers all 16 losses with "+metric("service_income",compact(d.service_income),"service income")+" to spare. "+
        '<a href="#decision">Try the Maine simulator</a>.');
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
      '<p class="intro">Both lines feed Bangor’s inpatient revenue. Here’s what caught my eye when I counted the amount once and kept the deductions the same.</p>'+
      '<div class="split block"><div><h2>Worksheet G-2 · Column 1</h2><div class="ledger space">'+
      cells.map((c,i)=>line("Line "+(i?"27.02":"18")+" · Row "+whole(c.source_row),money(c.amount))).join("")+
      '</div>'+caption(esc(cells[0].member)+" · "+bangor.starts+" – "+bangor.ends)+'</div>'+
      '<div class="well"><h2>Net patient revenue</h2><div class="ledger space">'+line("As filed",money(bangor.revenue))+
      line("Count once",money(once))+line("State accounts",money(ranking[0].state_revenue))+
      '</div><b class="positive">Counting once comes within $1 of the state figure.</b></div></div>'+
      '<p class="block"><b>I’d call both hospitals before publishing a ranking.</b> Portland’s figure is $'+
      difference+' million higher on the list than in the state accounts, and I haven’t explained that gap yet.</p>'+
      detail("Run the same check in dbt",
        '<p>The numbers add up. My dbt test verifies that both entries feed the inpatient total. For all 15 matching reports, gross revenue minus deductions equals net revenue.</p>'+
        '<p>That arithmetic still works if a hospital counts an amount twice. I needed the state accounts to check whether the amount belonged there twice.</p>'+
        caption('<a data-catalog data-panel="dbt" href="catalog.html">Open the dbt test in the workspace</a> · <a href="../dbt/README.md">Run it with DuckDB</a>'))+
      detail("How close are the other figures?",
        '<p>Counting once also matches Maine’s gross patient revenue exactly and comes within $3 of its overall deficit for Eastern Maine. I can’t tell why the amount appeared twice. The original filing stays unchanged.</p>'+
        caption('<a href="../docs/eastern-maine.md">Compare the filing, state accounts, and tax return</a>'))+
      code("cells");
  }

  // Keep the two denominators independent. The ranking is the publisher’s
  // original ten hospitals. The statewide measure comes from the Gold model
  // for short-term hospitals. Only Bangor's report ID connects these tests.
  function simulateRanking(scenario) {
    return ranking.filter(row=>scenario.scenario!=="omit_report" || row.atlas_id!==scenario.report)
      .map(row=>({
        ...row,
        amount:row.published_revenue -
          (scenario.scenario==="count_once" && row.atlas_id===scenario.report ? scenario.repeated : 0)
      }))
      .sort((a,b)=>b.amount-a.amount || a.rank-b.rank);
  }

  function decision() {
    const mode = selection.scenario;
    const r = scenarios.find(s=>s.scenario===treatments[mode]);
    const order = simulateRanking(r);
    const leader = order[0];
    const notes = [
      "Keep both entries. Bangor’s surplus covers the losses at the other 16 hospitals.",
      "Subtract one entry from Bangor’s revenue. Keep deductions and expenses the same.",
      "Leave Bangor out of both comparisons. We lose its expenses as well as its revenue."
    ];
    const city = row=>row.atlas_id===r.report ? "Bangor" : row.atlas_id===ranking[1].atlas_id ? "Portland" : "";
    // Use a fixed scale across all three views, even when the leader changes.
    const race = order.slice(0,3).map((row,i)=>{
      const label = city(row) || row.label;
      const tone = row.atlas_id===r.report ? "blue" : i===0 || city(row) ? "positive" : "";
      return '<li data-rank-id="'+esc(row.atlas_id)+'" class="'+tone+'">'+
        '<span class="place">'+(i+1)+'</span><span>'+esc(label)+'</span>'+
        '<strong>'+metric("revenue",compact(row.amount),row.label+" · "+money(row.amount),"ranking")+'</strong>'+
        '<span class="raceTrack"><i style="width:'+(100*row.amount/ranking[0].published_revenue)+'%"></i></span></li>';
    }).join("");
    const full = '<table><thead><tr><th>Hospital</th><th>Rank</th><th>Net revenue</th></tr></thead><tbody>'+
      order.map((row,i)=>'<tr data-rank-id="'+esc(row.atlas_id)+'"><td>'+esc(row.label)+'</td><td>'+(i+1)+'</td><td>'+
        metric("revenue",money(row.amount),row.label,"ranking")+'</td></tr>').join("")+
      '</tbody></table>';
    // The diverging bar is anchored at zero. Each side spans 25 percentage
    // points, with a persistent reference mark at the filed margin.
    const margin = r.pooled_margin;
    const move = 100*(margin-baseline.pooled_margin);
    const baselineLabel = mode ? pct(baseline.pooled_margin)+" as filed · "+Math.abs(move).toFixed(2)+" points lower" :
      "All "+r.reports+" reports as filed";
    return heading("Data quality simulator  /  Maine · 2022","Can one entry turn a surplus into a loss?")+
      '<p class="intro">Bangor’s cost report includes the same $1.18 billion twice. How would you handle it?</p>'+
      tabs("scenario",["As filed","Count once","Omit report"],"How should we treat the repeated amount?")+
      note(mode,notes)+
      '<div class="impact kpis"><section><h2>Net patient revenue</h2>'+
      '<p class="caption">Top 3 of '+order.length+(mode===2?' · Bangor omitted':' · Published list')+'</p>'+
      '<ol class="race" aria-label="Simulated ranking">'+race+'</ol></section>'+
      '<section><h2>Maine’s combined margin</h2><p class="caption">'+r.reports+' short-term hospitals · Patient care</p>'+
      '<div class="impactValue '+color(margin)+'">'+metric("pooled_margin",pct(margin),"margin and ranking","simulation")+
      '<span>'+(margin<0?"Loss":"Surplus")+'</span></div>'+
      '<div class="marginTrack '+color(margin)+'" aria-hidden="true"><i style="left:'+(50+Math.min(0,200*margin))+
      '%;width:'+Math.abs(200*margin)+'%"></i><u style="left:'+(50+200*baseline.pooled_margin)+'%"></u></div>'+
      '<div class="scaleLabels" aria-hidden="true"><span>−25%</span><span>0</span><span>+25%</span></div>'+
      '<p class="caption">'+baselineLabel+'</p></section>'+
      '<div class="impactTotals">'+[
        ["Net patient revenue","revenue",compact(r.revenue)],["Operating expenses","expense",compact(r.expense)],
        ["Service income","service_income",compact(r.service_income,true)],["Hospitals with losses","service_losses",r.service_losses+" of "+r.reports]
      ].map(([label,key,value])=>'<div><span class="caption">'+label+'</span><strong>'+metric(key,value,label)+'</strong></div>').join("")+
      '</div></div>'+
      '<p class="takeaway"><strong>'+esc(city(leader))+' leads by $'+Math.round((leader.amount-order[1].amount)/1e6)+
      ' million.</strong> '+["I’d check that second entry before putting a surplus in the budget.",
        "Bangor falls to second. Its revenue now comes within $1 of the state figure. I’d still ask about those two lines and Portland’s separate $179.5 million gap.",
        "Even without Bangor, expenses exceed patient revenue. We can only rank the nine hospitals left on the list."][mode]+'</p>'+
      caption('This is a what-if test. The filings stay unchanged. <a href="#filing">See the two worksheet entries</a>.')+
      detail("Compare the full ranking and check the math",
        '<p>I started with the ten net revenue figures Definitive Healthcare published in June 2024. All ten match CMS’s 2022 summaries. The article doesn’t give fiscal dates. Only Bangor’s entry can change here. Portland’s published figure still exceeds the state’s by $179.5 million.</p>'+
        full+'<p class="space">For the margin, I divide total patient service income by total net patient revenue across Maine’s eligible short-term hospital reports. Fiscal dates vary. The published list and the statewide group cover different hospitals.</p>'+
        '<div class="ledger space">'+line("Net patient revenue",money(r.revenue))+line("Operating expenses",money(r.expense))+
        line("Service income",money(r.service_income))+'</div>')+code("margin");
  }

  // Capture actual, possibly mid-animation positions before replacing the
  // chapter. The numbers update immediately. Only the marks move, and only
  // on a deliberate change. No in-between amount becomes a data point.
  function chartPositions() {
    const tracks = new Map();
    for (const row of main.querySelectorAll(".race li")) {
      tracks.set(row.dataset.rankId,{top:row.getBoundingClientRect().top, width:row.querySelector("i").getBoundingClientRect().width});
    }
    return {tracks,margin:main.querySelector(".marginTrack i").getBoundingClientRect()};
  }
  function moveCharts(before) {
    const timing = {duration:420,easing:"cubic-bezier(.2,.7,.2,1)"};
    for (const row of main.querySelectorAll(".race li")) {
      const old = before.tracks.get(row.dataset.rankId);
      if (!old) { row.animate([{opacity:0},{opacity:1}],timing); continue; }
      const dy = old.top-row.getBoundingClientRect().top;
      row.animate([{transform:"translateY("+dy+"px)"},{transform:"none"}],timing);
      row.querySelector("i").animate([{width:old.width+"px"},{}],timing);
    }
    const mark = main.querySelector(".marginTrack i");
    const left = before.margin.left-mark.parentElement.getBoundingClientRect().left;
    mark.animate([{left:left+"px",width:before.margin.width+"px"},{}],timing);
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
    const receipts = [csv,zip].filter(Boolean).map(s=>'<p class="space"><b>'+esc(s.id)+'</b> · '+whole(s.bytes)+' bytes</p>'+
      '<p>Captured '+esc(s.captured_at)+'</p><code>SHA-256 '+esc(s.sha256)+'</code><p>'+esc(s.url)+'</p>').join("");
    return heading("Medallion architecture  /  Maine · 2022","How did this number get here?")+
      '<div class="controls block">'+picker("report","Hospital",maine.map(a=>[a.report_id,name(a)]))+
      '<div>'+caption("CCN "+r.ccn+" · Report "+r.report_id+" · "+r.starts+" – "+r.ends)+'</div></div>'+
      filingTrace({r,g3,csv,zip,inRanking,bangor,view,layer:selection.layer,metric})+
      caption('Select the amount to run its SQL. <a href="#decision">Try the Maine simulator</a>.')+
      detail("How would I build this in Databricks?",
        '<p><b>Bronze.</b> I’d save the original downloads in object storage and log each file’s checksum, capture date, and path in a Delta table.</p>'+
        '<p class="space"><b>Silver.</b> I’d keep reports and cells in separate tables, set aside uncertain links, and stop the job if a join changed total revenue.</p>'+
        '<p class="space"><b>Gold.</b> I’d publish the measures through Databricks SQL and trace columns in Unity Catalog. I’d keep the source rows, too. That’s how I got back to Bangor’s two entries.</p>'+
        caption("This warehouse uses Python, DuckDB, and Parquet. Lakeflow Jobs could coordinate the same checks in Databricks."))+
      detail("Check the source files and receipts",
        (linked ? '<p>Report header · '+esc(r.rpt_member)+' · Row '+whole(r.rpt_row)+'</p>' : '')+receipts+
        caption("This report contributes "+money(r.service_income)+" in service income. The separate research measure adds government appropriations."))+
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
      '<div class="block"><h2>Skip ahead to an investigation</h2><div class="space">'+
      '<a class="route" href="claims.html?from=cases#research">Would you budget for $70.5 million in Medicare savings?</a>'+
      '<a class="route" href="claims.html?from=bayonne#bayonne">Did the hospital with the highest charges get paid the most?</a>'+
      '<a class="route" href="claims.html?from=income#income">How did hospital income rise as Medicare stays fell?</a>'+
      '<a class="route" href="claims.html?from=checks#checks">What went wrong with the hip and knee complication benchmarks?</a>'+
      '<a class="route" href="#research">Why did three published profit figures stop matching?</a>'+
      '<a class="route" href="#california">How did one filing turn California’s surplus into a loss?</a></div></div>'+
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
  // The six investigations form a single sequence across two files.
  // Preserve the Medicare controls on Back, but never follow a URL received
  // from the query string. The claims renderer checks each selection again.
  function previousStudy() {
    const params = new URLSearchParams(location.search);
    const link = new URL("claims.html#checks",document.baseURI);
    const from = params.get("studyFrom"), token = params.get("studyResume");
    if (["start","further","cases","bayonne","income","checks","library","guide","tracker"].includes(from)) link.searchParams.set("from",from);
    if (token && /^[a-z0-9.]{1,256}$/i.test(token)) link.searchParams.set("resume",token);
    return link.href;
  }
  const investigations = new Map([
    ["research", {number:5,previous:previousStudy(),next:"#california",label:"California surplus"}],
    ["california", {number:6,previous:"#research",next:"financial.html#start",label:"Return to start"}]
  ]);
  // Back retraces a shortcut from the Medicare preview. A direct link or
  // chapter selection follows the normal order of the investigations.
  let shortcut;
  // Keep the live region mounted while the rest of the chapter is replaced.
  const announcement = document.createElement("div");
  announcement.className="changeSummary";
  announcement.setAttribute("role","status");
  main.after(announcement);
  function render(changedPage=false) {
    unmountHome?.();
    unmountHome = undefined;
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
    const investigation = investigations.get(page);
    if (!investigation || (page==="research" && shortcut==="california")) shortcut=undefined;
    const total = investigation ? 6 : chapters.length - 1;
    const position = investigation?.number ?? i;
    nav.hidden = i===0;
    document.querySelector("#progress").style.width = position*100/total+"%";

    const previous = shortcut===page ? "#further" : investigation?.previous ?? "#"+chapters[i-1];
    const compareNext = page==="ranking" && selection.source===0;
    const next = investigation?.next ?? (chapters[i+1] ? "#"+chapters[i+1] : "claims.html?from=further");
    const forward = compareNext ? '<button class="next" data-set="source" value="1">Compare sources</button>' :
      '<a class="next" href="'+next+'">'+(investigation?.label ?? labels[i])+'</a>';
    nav.innerHTML = i===0 ? "" : '<a href="'+esc(previous)+'">← Back</a><span class="caption">0'+position+' / 0'+total+'</span>'+forward;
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
    const link = event.target.closest("a.route");
    if (main.className==="further" && link?.getAttribute("href").startsWith("#")) shortcut=link.hash.slice(1);
    if (button?.id==="reset") {
      Object.assign(selection,first);
      render();
      main.querySelector("#region").focus();
    } else if (button?.dataset.set) {
      const key = button.dataset.set;
      const before = key==="scenario" && !matchMedia("(prefers-reduced-motion: reduce)").matches &&
        main.animate ? chartPositions() : null;
      selection[key] = Number(button.value);
      render();
      if (before) moveCharts(before);
      if (key==="scenario") {
        announcement.textContent=main.querySelector(".takeaway").textContent+" Maine margin "+
          main.querySelector(".impactValue a").textContent+".";
      }
      main.querySelector('[data-set="'+key+'"][aria-pressed="true"]').focus({preventScroll:true});
    }
    // The guided path resumes at Eastern Maine, regardless of which hospital
    // the visitor inspected while exploring the dashboard.
    if (event.target.closest('a[href="#lineage"]') && main.className==="decision") {
      selection.report = bangor.report_id;
      selection.layer = 0;
    }
    if (event.target.closest('a[href="#start"]')) {
      Object.assign(selection, first, {report:bangor.report_id, source:0, scenario:1, layer:0});
    }
  });
  window.addEventListener("hashchange",()=>render(true));
  document.querySelector("#version").textContent = "Financial release · "+id;
  render();
})();
