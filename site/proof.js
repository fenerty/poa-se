"use strict";
(()=>{
 const P=window.MOC_PROOF,D=window.MOC_NATIONAL,all=P.review.rows;
 const labels={all:"All reports",reconciled:"Direct reconciliations",scenario:"Two adjustments",corroborated:"Partial support",scope:"Scope only"};
 const cash=n=>(n<0?"−":"")+"$"+fmt(Math.abs(n));
 const select=by("pReport"),link=id=>"proof.html?report="+id;
 const pair=(name,v)=>`<div class="pPair"><span>${esc(name)}</span><strong>${esc(v)}</strong></div>`;
 const calc=(r)=>{
   const f=r.figures;
   if(r.report==="800403")return pair("Reported net patient revenue",cash(r.net))+pair("Less one occurrence",cash(r.net-r.amount))+pair("Independent hospital figure",cash(f.patient))+'<a href="national.html#maine">Test the effect on Maine →</a>';
   if(r.ccn==="191326")return pair("Audited transfer expense",cash(f.transfer))+pair("CMS service income",cash(r.service))+pair("If the transfer leaves patient care",cash(r.service-r.amount))+pair("Filed overall income",cash(r.income))+
    '<p class="small">Reclassifying the revenue outside patient care while retaining the expense leaves overall income unchanged. This illustration holds all other entries fixed.</p><div class="pLinks">'+all.filter(q=>q.ccn===r.ccn).map(q=>`<a href="${link(q.report)}">${q.year} transfer</a>`).join("")+'</div>';
   if(r.report==="811195")return pair("CMS overall income",cash(r.income))+pair("Less one two-column total",cash(r.income-f.repeated_total))+pair("Less the pharmacy line too",cash(f.illustrative_income))+pair("Audit basis from Schedule D",cash(f.audited_excess));
   return pair("Net patient revenue",cash(r.net))+pair("Service income",cash(r.service))+pair("Overall income",cash(r.income));
 };
 function render(){
   const r=all.find(t=>t.report===select.value);
   by("pLink").href=link(r.report);
   const rule=D.rules.find(a=>a.id===r.match.id);
   by("pBody").innerHTML=`<div class="pLead">
    <p class="eyebrow">${esc(r.name)} · ${r.state} · CCN ${r.ccn}</p><h2>${esc(r.headline)}</h2>
    <p>${esc(r.detail)}</p><div class="pCaution"><b>${r.verdict==="reconciled"?"Direct reconciliation":labels[r.verdict]}</b> &nbsp; ${esc(r.limitation)}</div></div>
    <div class="pTwin pProof">
     <div><h3>${esc(rule.name)} · ${cash(r.amount)}</h3>
     <p class="small">CMS report ${r.report} · ${r.begin} to ${r.end} · ${esc(r.disposition||"No exact atlas record")}</p>
     ${r.match.cells.map(([k,v])=>pair(k,typeof v==="number"?cash(v):v)).join("")}
     <p class="small">${esc(r.match.note)} NMRC identifies a numeric source row. ALPHA identifies a text row.</p>
     <a href="profile.html?ccn=${r.ccn}&amp;report=${r.report}">View hospital profile →</a></div>
     <div><h3>Check the amounts</h3>${calc(r)}</div>
    </div>
    <div class="rPad"><h3>Follow the outside evidence</h3>
     ${r.sources.map(s=>`<article class="sourceNote"><a href="${esc(s.url)}">${esc(s.title)} ↗</a>
     <p class="small">${esc(s.publisher)}${s.published?" · "+esc(s.published):""} · ${s.sha256?"Archived":"Link only"} · Checked ${esc(s.checked)}</p>
     <p>${esc(s.locator)}</p>${s.finding?"<p>"+esc(s.finding)+"</p>":""}${s.scope?"<p>"+esc(s.scope)+"</p>":""}</article>`).join("")}
     <details><summary>Research trail and file fingerprints</summary>
     <ul>${r.searched.map(s=>"<li>"+esc(s)+"</li>").join("")}</ul>
     ${r.sources.filter(s=>s.sha256).map(s=>`<p class="small">${esc(s.path)} · ${fmt(s.bytes)} bytes<br>SHA-256 <code>${esc(s.sha256)}</code></p>`).join("")}</details></div>`;
 }
 by("pScores").innerHTML=Object.entries(labels).map(([k,v])=>`<button data-level="${k}"><b>${k==="all"?all.length:P.review.counts[k]}</b>${v}</button>`).join("");
 function filter(level,id){
   for(const b of by("pScores").children)b.setAttribute("aria-pressed",b.dataset.level===level);
   select.replaceChildren();
   for(const q of all.filter(q=>level==="all"||q.verdict===level))select.add(new Option(q.state+" · "+q.year+" file · "+q.name+" · "+q.report,q.report));
   if(all.some(r=>r.report===id))select.value=id;
   by("pPrev").disabled=by("pNext").disabled=select.length<2;
   render();
 }
 for(const b of by("pScores").children)b.onclick=()=>filter(b.dataset.level);
 const step=d=>{select.selectedIndex=(select.selectedIndex+d+select.length)%select.length;render()};
 by("pPrev").onclick=()=>step(-1);by("pNext").onclick=()=>step(1);select.onchange=render;
 filter("all",url.get("report"));
})();
