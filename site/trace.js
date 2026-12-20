"use strict";
(function(){
 const d=window.MOC_TRACE,sel=by("traceReport"),stats=d.stats,rank=d.ranking;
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
   by("tLink").href="trace.html?report="+r.report;
 }
 sel.onchange=draw;
 for(const [name,step] of [["tPrev",-1],["tNext",1]])by(name).onclick=()=>{sel.selectedIndex=(sel.selectedIndex+step+d.rows.length)%d.rows.length;draw()};
 sel.value=url.get("report")||d.rows[0].report;
 if(sel.selectedIndex<0)sel.selectedIndex=0;
 draw();
 by("rankSource").href=src(rank.source).url;
 by("paperLink").href=src("dallas").url;
 by("stateSource").href=rank.reference+"#page=87";
 const toggle=by("tScenario");
 function compare(alt){
  toggle.setAttribute("aria-pressed",String(alt));
  toggle.textContent=alt?"Restore published list":"Use state figure";
  const fiscal=d.rows.find(r=>r.report==="800403");
  const effect=fiscal.annual.map(a=>{
   const delta=(fiscal.net-rank.alternative)*a.days/a.period_days;
   return `<p><b>${a.year}</b> · ${money(a.net)} → ${money(a.net-delta)}<br>${a.days}/${a.period_days} of the difference · ${money(delta)} lower</p>`;
  }).join("");
  const numbers=[["Eastern Maine",alt?rank.alternative:rank.first],["Maine Medical Center",rank.second]];
  by("rankBars").innerHTML=numbers.sort((a,b)=>b[1]-a[1]).map(([name,n],i)=>`<div class="line"><b>${i+1}. ${name}</b><span>${money(n)}</span></div>
  <i aria-hidden="true" class="${n===rank.second?"other":""}" style="width:${100*n/rank.first}%"></i>`).join("")+
    `<p id="rankConclusion">${alt?"Using the state’s fiscal 2022 amount, Eastern Maine moves to second.":"The published figure puts Eastern Maine first."}</p>`+
    (alt?`<details id="rankYears"><summary>How one amount changes two research years</summary>
    <p>Apply the same substitution to the calendar file, leaving adjacent reports unchanged.</p>${effect}
    <p class="small">Illustration only. This exercise does not estimate the effect on a published study.</p></details>`:"");
 }
 toggle.onclick=()=>compare(toggle.getAttribute("aria-pressed")!=="true");
 compare(false);
 const levels={data:"Data verified",ranking:"Ranking",citation:"Study citation",panel:"Period only",methods:"Methods",directory:"Directory"};
 by("traceSources").innerHTML=d.sources.map(s=>`<details id="ref-${s.id}"><summary><small>${levels[s.tier]}</small><span>${esc(s.publisher)} · ${esc(s.title)}</span></summary>
   <p>${esc(s.finding)}</p><p><b>Limit</b> · ${esc(s.limit)}</p>
   <p class="small">${link(s.id,s.tier==="data"?"Download ZIP · 175 MB":"View source")} · ${esc(s.locator)}</p></details>`).join("");
 document.querySelector("#queryLog ol").innerHTML=d.queries.map(q=>`<li>${esc(q)}</li>`).join("");
 by("tVersion").textContent=`Checked ${d.checked} · ${d.id}`;
})();
