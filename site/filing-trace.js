/* One financial report, from the published CSV to the Maine dashboard.
 * financial.js owns the report selector, manual layer choices, and deep links.
 * The optional playback only changes this diagram. It never runs SQL, changes
 * dashboard filters, or moves focus away from the reader's Play button.
 */
(() => {
  "use strict";
  const money = new Intl.NumberFormat("en-US", {style:"currency", currency:"USD", maximumFractionDigits:0});
  const rows = new Intl.NumberFormat("en-US");
  const escape = value => String(value).replaceAll("&","&amp;").replaceAll("<","&lt;")
    .replaceAll(">","&gt;").replaceAll('"',"&quot;");
  const file = source => escape(source.url.split("/").pop());

  // All icons are decorative. The layer name and the actual outcome of the
  // report check remain legible without motion, color, or a pointing device.
  const icons = [
    '<path d="M6 2h8l5 5v15H6zM14 2v6h5M9 12h7M9 16h7"/>',
    '<path d="M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2M14 10a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l2-2"/>',
    '<path d="M3 3v18h18M8 16v-4m5 4V6m5 10V9"/>'
  ];

  // The two G-2 rows are a deliberately narrow extract for Eastern Maine.
  // Check the release's report key and both row locators before showing it.
  // Other reports, even those with exact G-3 links, cannot inherit this pair.
  function inpatientEntries({r, bangor, view}, g3) {
    if (r.report_id !== bangor.report_id || r.ccn !== bangor.ccn) return "";
    const filed = view.scenarios.find(s => s.scenario==="as_filed" && s.report===r.report_id);
    const entries = [["01800","18",filed?.first_row],["02702","27.02",filed?.second_row]];
    if (!filed || !entries.every(([line, , row]) => view.cells.some(c =>
      c.line===line && c.source_row===row && c.member===g3.member && c.amount===filed.repeated))) return "";
    return '<div class="ft-check"><b>Why look closer?</b> G-2 includes the same '+
      money.format(filed.repeated)+' twice in inpatient revenue, before deductions.'+
      entries.map(([,line,row]) => '<div><span>G-2 · Line '+line+' · Col 1</span><span>Row '+
        rows.format(row)+'</span></div>').join("")+'</div>';
  }

  function silver(inputs, linked) {
    const {r,g3} = inputs;
    if (!linked) {
      const reason = r.decision==="compare_only" && r.candidate_id ?
        'The provider and dates match, but the worksheet lists report '+escape(r.candidate_id)+
        ' and the summary lists '+escape(r.report_id)+'.' :
        'I couldn’t verify a worksheet for this summary.';
      return '<h3>Keep the summary on its own</h3><p>'+reason+
        ' I count the summary and withhold the worksheet link.</p>';
    }
    const check = g3.amount===r.revenue ? 'G-3 shows the same net patient revenue.' :
      'G-3 shows '+money.format(g3.amount)+'. I’d review the difference before relying on it.';
    return '<h3>An exact filing match</h3><p>The provider, fiscal dates, and report number agree. '+check+'</p>'+
      '<p class="ft-source">'+escape(g3.member)+' · G-3 · Line 3 · Col 1 · Row '+
        rows.format(g3.source_row)+'</p>'+inpatientEntries(inputs,g3);
  }

  // This is the filed dashboard cohort. The "count once" scenario and the
  // alternative state accounts never replace a hospital's original dollars.
  function gold({r,inRanking}, cohort) {
    const share = 100*r.revenue/cohort.revenue;
    const rank = inRanking?.atlas_id===r.report_id ?
      ' The published ranking lists this hospital at #'+rows.format(inRanking.rank)+'.' : '';
    return '<h3>'+money.format(cohort.revenue)+' in net patient revenue</h3>'+
      '<div class="ft-share" aria-hidden="true"><i style="width:'+share+'%"></i></div>'+
      '<p>This report contributes <b>'+share.toFixed(1)+'%</b> of the Maine total across '+
      rows.format(cohort.reports)+' short-term hospital reports in the '+cohort.file_year+
      ' file. Each summary counts once, even when fiscal dates vary.'+rank+'</p>';
  }

  window.filingTrace = function filingTrace(inputs) {
    const {r,g3,csv,zip,view,layer=0} = inputs;
    const cohort = view.dashboard.find(d => d.file_year===csv.year && d.kind==="STH" && d.region==="ME");
    const linked = r.decision==="exact" && r.report_id===r.candidate_id &&
      r.exact_edition && r.exact_edition===zip?.id && g3?.report_id===r.report_id;
    const stages = [
      ["Bronze","CMS file",'<h3>Start with row '+rows.format(r.csv_row)+'</h3>'+
        '<p class="ft-source">'+file(csv)+'</p><p>Count the header as row 1. I keep the figure CMS published here. Next, can I find the same report in the worksheets?</p>'],
      ["Silver",linked ? "IDs match" : "No link",silver(inputs,linked)],
      ["Gold","Dashboard",gold(inputs,cohort)]
    ];
    const steps = stages.map(([name,caption],i) =>
      '<button type="button" data-set="layer" value="'+i+'" aria-pressed="'+(i===layer)+
      '" aria-controls="ft-'+i+'"><span class="ft-medal"><svg viewBox="0 0 24 24" aria-hidden="true">'+
      icons[i]+'</svg></span><b>'+name+'</b><span>'+caption+'</span></button>').join("");
    const notes = stages.map(([, ,text],i) =>
      '<div id="ft-'+i+'"'+(layer===i?'':' hidden')+'>'+text+'</div>').join("");
    const revenue = inputs.metric("revenue",money.format(r.revenue),"net patient revenue","selected");
    return '<section class="filing-trace" aria-label="Net patient revenue through the medallion architecture" data-layer="'+layer+'">'+
      '<div class="ft-top"><div><span>Net patient revenue as filed</span><strong>'+revenue+
      '</strong></div><button type="button" class="ft-play">Play trace</button></div>'+
      '<div class="ft-steps" role="group" aria-label="Medallion layer">'+
      '<div class="ft-rail" aria-hidden="true"><i></i></div>'+steps+'</div>'+
      '<div class="ft-note" aria-live="polite" aria-atomic="true">'+notes+'</div></section>';
  };

  // Playback is opt-in. Give the longer worksheet check more time. A manual
  // layer choice or new report rebuilds the chapter and ends the old tour.
  let timer;
  function show(trace,index) {
    trace.dataset.layer = String(index);
    trace.querySelectorAll(".ft-steps button").forEach((button,i) => {
      button.setAttribute("aria-pressed",String(i===index));
      trace.querySelector("#ft-"+i).hidden = i!==index;
    });
    const play = trace.querySelector(".ft-play");
    const done = index===2;
    play.textContent = done ? "Replay" : "Pause";
    trace.classList.toggle("ft-playing",!done);
    if (!done) timer = setTimeout(() => {
      if (trace.isConnected) show(trace,index+1);
    }, index===0 ? 4800 : 8200);
  }
  document.addEventListener("click",event => {
    const button = event.target.closest(".filing-trace button");
    if (!button) return;
    clearTimeout(timer);
    if (!button.classList.contains("ft-play")) return;
    const trace = button.closest(".filing-trace");
    if (trace.classList.contains("ft-playing")) {
      trace.classList.remove("ft-playing");
      trace.dataset.paused = "true";
      button.textContent = "Resume";
    } else {
      const start = trace.dataset.paused ? Number(trace.dataset.layer) : 0;
      delete trace.dataset.paused;
      show(trace,start);
    }
  });
})();
