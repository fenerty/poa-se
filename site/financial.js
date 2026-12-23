/* Present on Admission: Standard Error — one guided path over a release.
 *
 * This file formats the signed-off export. DuckDB owns cohort definitions,
 * source joins, scenario membership and research calculations. Amounts stay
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
  const labels = ["See it at work","Check the ranking","Inspect the filing","Test the dashboard",
                  "Trace the numbers","Explore other cases","Explore Medicare claims"];
  const treatments = ["as_filed","count_once","omit_report"];
  const kinds = {STH:"Short-term", CAH:"Critical access"};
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
  function metrics(row) {
    const values = [["Net patient revenue",compact(row.revenue)],["Operating expense",compact(row.expense)],
      ["Service income",compact(row.service_income,true),color(row.service_income)],
      ["Pooled margin",pct(row.pooled_margin),color(row.pooled_margin)]];
    return '<div class="kpis" aria-live="polite">'+values.map(([k,v,c])=>
      '<div><span class="caption">'+k+'</span><b class="'+(c||"")+'">'+v+'</b></div>'
    ).join("")+'</div>';
  }
  function bar(label,amount,signed=true,tone=color(amount)) {
    // Compare the report with the remaining cohort around a shared zero.
    // Ranking figures are nonnegative, with one scale across both sources.
    const width = Math.abs(amount) / (signed ? 2e9 : 2.1e9) * 100;
    const left = signed ? (amount<0 ? 50-width : 50) : 0;
    return '<div class="spread">'+label+'<b class="'+tone+'">'+compact(amount,signed)+'</b></div>'+
      '<div class="ruler '+(signed?'signed':'')+'" aria-hidden="true"><i class="'+tone+
      '" style="width:'+width+'%;left:'+left+'%"></i></div>';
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
  }

  function executive() {
    const {year,kind,region,report} = selection;
    const years = [...new Set(dashboard.map(d=>d.file_year))].sort((a,b)=>b-a);
    const regions = [...new Set(dashboard.map(d=>d.region))].sort();
    const d = dashboard.find(r=>r.file_year===year && r.kind===kind && r.region===region);
    const local = region==="ME" && year===2022 && kind==="STH";
    let html = heading("Executive dashboard  /  Patient services",local ?
      "16 of 17 lost money on care. Why is the total positive?" : "Did patient revenue cover operating expenses?");
    html += '<div class="controls block">'+picker("region","Region",regions.map(s=>[s,s==="US"?"United States":s]))+
      picker("year","CMS file year",years.map(y=>[y,y]))+picker("kind","Hospital type",Object.entries(kinds))+
      (local?'':'<button id="reset">Return to Maine</button>')+'</div>';
    if (!d) return html+'<p class="well block" role="status">No eligible reports in this group. A missing result cannot be interpreted as zero.</p>';
    html += metrics(d);
    if (local) {
      const r = maine.find(row=>row.report_id===report);
      html += '<div class="split"><div><h2>Who drives service income?</h2><div class="space">'+
        picker("report","Select a report",maine.map(a=>[a.report_id,name(a)]))+'</div><div class="block">'+
        bar("Selected report",r.service_income)+bar("Other 16 combined",d.service_income-r.service_income)+'</div></div>'+
        '<div class="well" aria-live="polite"><h2>'+esc(name(r))+'</h2>'+caption(r.starts+" – "+r.ends+" · Report "+r.report_id)+
        '<div class="ledger space">'+line("Net patient revenue",money(r.revenue))+line("Operating expense",money(r.expense))+
        line("Service income",money(r.service_income))+'</div><a href="#lineage">Trace this report</a></div></div>';
      html += caption("Eastern Maine alone reports a surplus. Its revenue also puts it first in a published ranking.");
    } else {
      const history = dashboard.filter(r=>r.region===region && r.kind===kind).sort((a,b)=>b.file_year-a.file_year);
      html += '<div class="split"><div>'+number(whole(d.service_losses)+" of "+whole(d.reports))+
        '<h2>reported a patient-service loss.</h2></div><div class="well"><h2>With other income and expenses</h2>'+
        '<p class="space">'+whole(d.net_losses)+' reported a net loss. Combined net income was '+compact(d.net_income)+'.</p></div></div>'+
        detail("Compare available file years",'<table><thead><tr><th>Year</th><th>Reports</th><th>Losses</th><th>Margin</th></tr></thead><tbody>'+
        history.map(h=>'<tr><td>'+h.file_year+'</td><td>'+h.reports+'</td><td>'+h.service_losses+'</td><td>'+pct(h.pooled_margin)+'</td></tr>').join("")+'</tbody></table>');
    }
    return html+detail("Check coverage and weighting",'<p>'+whole(d.same_id)+' of '+whole(d.reports)+
      ' reports have exact worksheet matches. '+whole(d.different_id)+' have a different report ID for the period. All eligible summaries contribute. Fiscal dates vary.</p>'+
      caption("The pooled margin divides total service income by total net patient revenue. A large hospital carries more weight. Only the guided Maine cohort includes individual records here."));
  }

  function compare() {
    const [east,portland] = ranking;
    const field = selection.source ? "state_revenue" : "published_revenue";
    const lead = east[field] - portland[field];
    return heading("Investigation  /  Net patient revenue","Which Maine hospital really came first?")+
      '<p class="intro">The lead swings by nearly $1 billion when I check the published ranking against state accounts.</p>'+
      tabs("source",["Published ranking","State accounts"],"Revenue source")+
      '<div class="split block"><div>'+bar("Eastern Maine · Bangor",east[field],false,"blue")+
      bar("Maine Medical · Portland",portland[field],false,"positive")+
      caption(selection.source?"Maine Health Data Organization · FY2022":"Definitive Healthcare · June 2024 · Figure 1")+
      '</div><div class="well" aria-live="polite"><h2>'+(lead>0?"Eastern Maine":"Maine Medical")+' leads by</h2>'+
      '<p class="major '+(lead>0?'blue':'positive')+'">$'+Math.round(Math.abs(lead)/1e6)+' million</p>'+
      caption(selection.source?"Why is Bangor’s published figure more than twice the state amount?":"All ten published values appear in a later CMS extract. Do the top two hold up?")+'</div></div>'+
      caption("This compares the two leaders among ten published entries. The ranking omits fiscal dates. Its exact source edition remains unknown.")+
      detail("Reconcile the change in the lead",'<div class="ledger">'+line("Bangor difference",money(east.published_revenue-east.state_revenue))+
        line("Portland difference",money(portland.published_revenue-portland.state_revenue))+line("Change in lead",money(gold.lead_swing))+
        '</div><p>This measures disagreement between sources. It cannot establish a loss of funds.</p><a href="trace.html">Inspect all ten matches</a>');
  }

  function filing() {
    const once = bangor.revenue - baseline.repeated;
    return heading("Eastern Maine Medical Center  /  Report "+bangor.report_id,"The same $1.18 billion appears twice.")+
      '<p class="intro">Both entries flow into inpatient revenue. What happens if we count the amount once and keep the deductions fixed?</p>'+
      '<div class="split block"><div><h2>Worksheet G-2 · Column 1</h2><div class="ledger space">'+
      cells.map((c,i)=>line("Line "+(i?"27.02":"18")+" · Row "+whole(c.source_row),money(c.amount))).join("")+
      '</div>'+caption(esc(cells[0].member)+" · "+bangor.starts+" – "+bangor.ends)+'</div>'+
      '<div class="well"><h2>Net patient revenue</h2><div class="ledger space">'+line("As filed",money(bangor.revenue))+
      line("Count once",money(once))+line("State accounts",money(ranking[0].state_revenue))+
      '</div><b class="positive">Within $1 of the state figure.</b></div></div>'+
      '<p class="block"><b>I’d hold the ranking.</b> The state accounts support counting the amount once. Portland’s separate $179.5 million difference remains unresolved.</p>'+
      code("cells")+caption('<a href="../docs/eastern-maine.md">Read the independent checks</a> · The original filing stays intact.');
  }

  function decision() {
    const mode = selection.scenario;
    const r = scenarios.find(s=>s.scenario===treatments[mode]);
    const notes = ["Both entries contribute. One report offsets the losses on the other 16.",
      "Keep all 17 reports. Subtract one repeated amount from Bangor’s revenue and keep expenses fixed.",
      "Remove the entire Bangor report, including its expenses. The population changes."];
    return heading("Back to the dashboard  /  Maine · 2022","Would you still report a surplus?")+
      tabs("scenario",["As filed","Count once","Omit report"],"Scenario")+caption(notes[mode])+metrics(r)+
      '<div class="split"><div>'+number(r.service_losses+" of "+r.reports)+'<h2>report a loss on patient services.</h2></div>'+
      '<div class="well"><h2>As filed · '+pct(baseline.pooled_margin)+'</h2><p class="space">I’d flag the surplus for review before using it in a budget or benchmark.</p>'+
      caption("Both alternatives are sensitivity tests. Neither changes the source filing.")+'</div></div>'+code("margin");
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
    const reuse = r===bangor ? detail("Which outputs use this filing?",
      '<div class="ledger">'+view.uses.map(u=>line(esc(u.family)+" · "+esc(u.edition),
        esc(u.product)+" / "+esc(u.output_key))).join("")+'</div>'+
      caption("These are dependencies. Summing across them would count the same hospital more than once.")) : "";
    const location = linked ?
      '<p class="space">'+esc(r.rpt_member)+' · Row '+whole(r.rpt_row)+'</p>'+
      caption(esc(g3.member)+" · G-3 line 3, column 1 · Row "+whole(g3.source_row)+" · "+money(g3.amount)) :
      '<p class="space">Statement '+esc(r.candidate_id)+' covers the same dates with another ID. I keep the summary in the denominator and withhold the worksheet link.</p>';
    const layers = [
      ["Preserve the original files",
        "The summary contains "+money(r.revenue)+" in net patient revenue. Its source is row "+whole(r.csv_row)+
        " including the header. I keep the downloaded CSV and the Medicare ZIP as separate editions.",
        "Land each original in object storage. Record its digest, capture date and file path in a Bronze Delta table.",
        detail("Inspect both source receipts",[csv,zip].map(s=>'<p class="space"><b>'+esc(s.id)+'</b> · '+whole(s.bytes)+' bytes</p>'+
          '<p>Captured '+esc(s.captured_at)+'</p><code>SHA-256 '+esc(s.sha256)+'</code><p>'+esc(s.url)+'</p>').join(""))],
      [linked?"An exact filing match":"Same dates, different filing",
        "Match file year, six-character provider number, both fiscal dates and report ID. Verify the original report header, then compare dollar totals before and after joining.",
        "Use typed Delta tables at report and worksheet-cell grain. Quarantine ambiguous candidates. Fail the job if a join multiplies revenue.",location],
      ["Pool revenue once",
        "This summary contributes "+money(r.service_income)+" of service income to Maine and the U.S. short-term cohort."+
        (inRanking?" The published ranking also shows its revenue at position "+inRanking.rank+".":" It is outside the published top ten."),
        "Serve financial views with Databricks SQL. Use Unity Catalog for table and column lineage. Keep explicit file and row locators for the individual values.",
        caption("A separate research measure adds government appropriations to service income. The dashboard keeps them separate.")]
    ];
    const [title,description,cloud,extra] = layers[selection.layer];
    const stages = [["Bronze","Source files"],["Silver","Report links"],["Gold","Measures"]];
    const trace = stages.map(([label,verb],i)=>
      '<button data-set="layer" value="'+i+'" aria-pressed="'+(i===selection.layer)+'">'+
      (i===2?"":'<b aria-hidden="true">→</b>')+label+'<span>'+verb+'</span></button>').join("");
    return heading("Medallion architecture  /  Data lineage","Follow a number through the warehouse.")+
      '<div class="controls block">'+picker("report","Maine · 2022 summary",maine.map(a=>[a.report_id,name(a)]))+
      '<div><b>'+money(r.revenue)+' net patient revenue</b>'+
      caption("CCN "+r.ccn+" · Report "+r.report_id+" · "+r.starts+" – "+r.ends)+'</div></div>'+
      '<div class="layers" role="group" aria-label="Medallion layer">'+trace+'</div>'+
      '<div class="split block" aria-live="polite"><div><p class="eyebrow">Local  /  Python · DuckDB · Parquet</p><h2>'+title+'</h2>'+
      '<p class="space">'+description+'</p>'+extra+'</div><div class="well"><p class="eyebrow">Databricks  /  Proposed design</p>'+
      '<p>'+cloud+'</p>'+caption("Lakeflow Jobs could orchestrate the same checks before publishing a new version.")+'</div></div>'+
      detail("Check match coverage and parent releases",'<div class="ledger">'+
        line("Exact IDs",whole(silver.pairing.same_id))+line("Different IDs for the period",whole(silver.pairing.different_id))+
        line("Summary only",silver.pairing.atlas_only)+line("Statement only",silver.pairing.statement_only)+
        Object.entries(manifest.parents).map(([k,v])=>line(esc(k),'<code>'+esc(v)+'</code>')).join("")+'</div>'+
        caption("The 17 eligible Maine reports include 15 exact links. Both other summaries still count."))+
      reuse+code("margin")+caption('<a href="../docs/financial.md">Engineering notes and rebuild instructions</a> · <a href="../warehouse/financial_gold.sql">Gold transformations</a> · <a href="guide.html#milestones">Methods</a> · <a href="tracker.html#milestones">Source checks</a>');
  }

  function further() {
    const ca = view.reversal;
    return heading("Beyond Maine","What else changes when the source changes?")+
      '<p class="intro">The same warehouse lets me check research against past editions and compare the same hospital periods across two extracts.</p>'+
      '<div class="block"><a class="route" href="#research">Why did three published figures stop matching?</a>'+
      '<a class="route" href="california.html">'+ca.reports+' California reports, two snapshots. How did a '+pct(ca.atlas_margin)+
      ' margin become '+pct(ca.statement_margin)+'?</a></div>'+
      caption('<a href="#dashboard">Explore the dashboard</a> · <a href="library.html">All studies</a> · <a href="tracker.html#milestones">Sources and checks</a>');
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
        '<a href="profitability.html">Full replication notes</a>')+
      detail("Inspect the first hospital across editions",'<pre><code>'+esc(sql.exhibit)+'</code></pre>');
  }

  // Hash routes support the browser's Back button and direct chapter links
  // under both file and HTTPS URLs. Controls change only the current chapter.
  const views = {dashboard:executive, ranking:compare, filing, decision, lineage, further, research};
  function render(changedPage=false) {
    const hash = location.hash.slice(1);
    const page = Object.hasOwn(views,hash) ? hash : "start";
    const i = chapters.indexOf(page);
    main.className = page;
    if (!i) start();
    else main.innerHTML = "<section>"+views[page]()+"</section>";
    document.querySelector("#progress").style.width = (i<0 ? 100 : (i+1)*100/chapters.length)+"%";

    const back = i>0 ? '<a href="#'+chapters[i-1]+'">← Back</a>' : "";
    const compareNext = page==="ranking" && selection.source===0;
    const next = i<0 ? "#further" : chapters[i+1] ? "#"+chapters[i+1] : "claims.html";
    const forward = compareNext ? '<button class="next" data-set="source" value="1">Compare sources</button>' :
      '<a class="next" href="'+next+'">'+(i<0?"More cases":labels[i])+'</a>';
    nav.innerHTML = back+'<span class="caption">'+(i<0 ? "Research replication" :
      "0"+(i+1)+" / 0"+chapters.length)+'</span>'+forward;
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
