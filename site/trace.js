"use strict";
(function(){
 const d=window.MOC_TRACE,sel=by("traceReport"),stats=d.stats,rank=d.ranking;
 if(rank.atlas!==R.id||!R.editions.some(e=>e.year===rank.summary.year&&e.sha256===rank.summary.sha256)){
  by("main").innerHTML='<h1>Check the selected editions</h1><p>The ranking and the CMS release differ. <a href="tracker.html#research-trace">Inspect the sources →</a></p>';
  return;
 }
 const money=n=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:0}).format(n);
 const src=id=>d.sources.find(s=>s.id===id);
 const link=(id,title)=>`<a href="${esc(src(id).url)}">${esc(title)} ↗</a>`;
 by("traceStats").innerHTML=[
   [`${stats.exact} / ${stats.reports}`,"reports match on three amounts"],
   [stats.years,"calendar totals reconstructed"],
   [stats.profiles,"report values also found in directories"]
 ].map(([n,title])=>`<div><strong>${n}</strong><span>${title}</span></div>`).join("");
 for(const r of d.rows)sel.add(new Option(`${r.name} · ${r.year} · ${r.ccn}`,r.report));
 function draw(){
   const r=d.rows[sel.selectedIndex];
   const same=r.report===r.external_report;
   const label=(k,v)=>`<div><dt>${k}</dt><dd>${v}</dd></div>`;
   const prop=r.directory?`<p>${link(r.directory.source,src(r.directory.source).publisher+" · "+r.directory.year)} also lists this revenue figure.</p>`:"";
   const cards=r.annual.map(a=>`<div class="tYear"><div class="line"><b>Calendar ${a.year}</b><strong>${money(a.net)}</strong></div>
    <div class="track" aria-hidden="true"><i style="width:${100*a.days/a.period_days}%"></i></div>
    <span>${a.days} of ${a.period_days} days from this report · ${money(a.contribution)}</span>
    <details><summary>Reproduce the total · CSV row ${fmt(a.line)}</summary>
    ${a.parts.map(p=>`<p>Report ${esc(p.report)} · row ${fmt(p.line)}<br>${money(p.net)} × ${p.days}/${p.period_days} = ${money(p.contribution)}</p>`).join("")}
    <p>Sum before rounding. The check agrees with the published calendar value within half a cent.</p></details></div>`).join("");
   by("traceDetail").innerHTML=`<div class="tFact"><p class="eyebrow">01 &nbsp; / &nbsp; Fiscal report match</p>
    <h2>${esc(r.name)}</h2><p>CCN ${r.ccn} · ${r.begin} to ${r.end}</p>
    <small>Net patient revenue in both files</small><strong>${money(r.net)}</strong>
    <dl>${label("Gross patient revenue",money(r.gross))}${label("Operating expense",money(r.expenses))}${label("CMS record",r.report)}${label("Research file record",r.external_report)}</dl>
    <p class="${same?"":"caution"}">${same?"The provider, period and record ID agree.":"The record ID changed. The same provider and dates identify the earlier report."} All three amounts match row ${fmt(r.line)} of Sacarny’s report CSV.</p>
    <div class="source-line"><a href="profile.html?ccn=${r.ccn}&amp;report=${r.report}">Hospital record →</a>${link("reports","Research data ZIP · 175 MB")}</div>${prop}</div>
    <div class="tPath"><p class="eyebrow">02 &nbsp; / &nbsp; Calendar-year reconstruction</p>
    <h3>${r.annual.length===1?"One report covers the calendar year":"One report contributes to two years"}</h3>
    <p>Each bar shows how many days of this report fall in the calendar year. Each total includes all reports that cover the year.</p>
    ${cards}
    <p class="small"><b>Same dates, different question.</b> The ${link("zenodo","medical liability panel")} includes this period at row ${fmt(r.panel_line)}. Its fields contain no patient revenue.</p></div>`;
   by("tLink").href="trace.html?report="+r.report+"#research";
 }
 sel.onchange=draw;
 for(const [name,step] of [["tPrev",-1],["tNext",1]])by(name).onclick=()=>{sel.selectedIndex=(sel.selectedIndex+step+d.rows.length)%d.rows.length;draw()};
 sel.value=url.get("report")||d.rows[0].report;
 if(sel.selectedIndex<0)sel.selectedIndex=0;
 draw();
 by("rankSource").href=src(rank.source).url;
 by("paperLink").href=src("dallas").url;
 const pair=rank.state_pair;
 const peer=pair.sources.find(s=>s.report==="A"),hospital=pair.sources.find(s=>s.report==="B");
 by("statePairLink").href=peer.url+"#page="+peer.pages[0];
 by("stateSource").href=by("stateEast").href=hospital.url+"#page="+hospital.pages[0];
 by("statePeer").href=hospital.url+"#page="+hospital.pages[1];
 by("pairNumbers").innerHTML='<table><thead><tr><th scope="col">Net patient revenue</th><th scope="col">Published list</th><th scope="col">Maine FY'+pair.year+'</th></tr></thead><tbody>'+
   [["Eastern Maine",rank.first,pair.first],["Maine Medical Center",rank.second,pair.second],
    ["Eastern Maine’s lead",rank.first-rank.second,pair.gap]].map(([name,a,b])=>
     '<tr><th scope="row">'+name+'</th><td>'+money(a)+'</td><td>'+money(b)+'</td></tr>').join("")+
   '</tbody></table><b>Difference between leads &nbsp; '+money(pair.swing)+'</b>';
 by("rankCount").textContent=fmt(rank.summary.rows);
 by("rankCSV").href=rank.summary.url;
 const article=d.files.find(f=>f.id===rank.source);
 by("rankCitation").textContent=`Definitive Healthcare · HospitalView as of ${rank.as_of} · Published ${src(rank.source).published} · Captured ${article.captured_at} · CMS summary modified ${rank.summary.modified}`;
 by("rankMath").innerHTML=[
  ["Filed net patient revenue",money(rank.first)],
  ["Repeated subtotal","−"+money(rank.repeated)],
  ["After one subtraction",money(rank.first-rank.repeated)],
  ["Maine’s hospital figure",money(rank.alternative)]
 ].map(([label,value])=>`<div><dt>${label}</dt><dd>${value}</dd></div>`).join("");
 const fiscal=d.rows.find(r=>r.report===rank.entries[0].report);
 by("rankEffect").innerHTML=fiscal.annual.map(a=>{
  const delta=(fiscal.net-rank.alternative)*a.days/a.period_days;
  return `<section><h3>Calendar ${a.year}</h3><b>${money(a.net)} → ${money(a.net-delta)}</b><br>${a.days}/${a.period_days} of the difference · ${money(delta)} lower</section>`;
 }).join("");
 function rankRow(r,i,open){
  const subject=r.report===fiscal.report;
  const original=r.worksheet_report===r.report;
  return `<details data-ccn="${esc(r.ccn)}"${open?" open":""} class="${subject?"subject":""}">
   <summary><span class="rankNumber">${i+1}</span><span>${esc(r.label)}</span>
   <span aria-hidden="true" class="rankTrack"><i style="width:${100*r.value/rank.first}%"></i></span>
   <span class="rankAmount">${money(r.value)}</span></summary>
   <div class="rankRecord">
    <p><b>${esc(r.city)} · Definitive ID ${esc(r.publisher_id)}</b> · Published rank ${r.rank}</p>
    <p>Published and CMS summary values agree on <b>${money(r.net)}</b> of net patient revenue, <b>${fmt(r.discharges)}</b> discharges and <b>${fmt(r.beds)}</b> beds.</p>
    <p>CCN ${esc(r.ccn)} · ${esc(r.begin)} to ${esc(r.end)}<br>CMS CSV row ${fmt(r.line)} · Data record ${fmt(r.line-1)} after the header</p>
    ${original?"":"<p class='changedId'>The worksheet has a different report number. Its provider, dates, net revenue and bed count still match.</p>"}
    <div class="source-line"><a href="index.html?state=ME&amp;year=${rank.summary.year}&amp;type=STH&amp;q=${encodeURIComponent(r.ccn)}#hospitals">Summary ${esc(r.report)} →</a>
    <a href="profile.html?ccn=${encodeURIComponent(r.ccn)}&amp;report=${encodeURIComponent(r.worksheet_report)}#profileDetail">Worksheet ${esc(r.worksheet_report)} →</a></div>
   </div></details>`;
 }
 const toggle=by("tScenario");
 function compare(alt){
  toggle.setAttribute("aria-pressed",String(alt));
  toggle.textContent=alt?"Restore published list":"Use the state figure for Eastern Maine";
  const open=new Set([...by("rankBars").querySelectorAll("details[open]")].map(el=>el.dataset.ccn));
  const entries=rank.entries.map(r=>({...r,value:alt&&r.report===fiscal.report?rank.alternative:r.net}));
  entries.sort((a,b)=>b.value-a.value);
  by("rankBars").innerHTML=entries.map((r,i)=>rankRow(r,i,open.has(r.ccn))).join("");
  by("rankConclusion").textContent=alt?
    "One substitution · Eastern Maine moves to second, "+money(rank.second-rank.alternative)+" behind Maine Medical Center.":
    "Published list · Eastern Maine leads Maine Medical Center by "+money(rank.first-rank.second)+".";
 }
 toggle.onclick=()=>compare(toggle.getAttribute("aria-pressed")!=="true");
 compare(false);
 const levels={data:"Data verified",ranking:"Ranking",citation:"Study citation",panel:"Period only",methods:"Methods",directory:"Directory"};
 by("traceSources").innerHTML=d.sources.map(s=>`<details id="ref-${s.id}"><summary><small>${levels[s.tier]}</small><span>${esc(s.publisher)} · ${esc(s.title)}</span></summary>
   <p>${esc(s.finding)}</p><p><b>Limit</b> · ${esc(s.limit)}</p>
   <p class="small">${link(s.id,s.tier==="data"?"Download ZIP · 175 MB":"View source")} · ${esc(s.locator)}</p></details>`).join("");
 document.querySelector("#queryLog ol").innerHTML=d.queries.map(q=>`<li>${esc(q)}</li>`).join("");
 by("tVersion").textContent=`Checked ${d.checked} · ${d.id}`;
 function openEvidence(){
   const key=location.hash.slice(1);
   if(["pair","rankMatches","worksheetCells"].includes(key))by(key).open=true;
 }
 window.addEventListener("hashchange",openEvidence);
 openEvidence();
 if(!location.hash&&sel.value===url.get("report")){
   by("researchCheck").open=true;
   by("research").scrollIntoView();
 }
})();
