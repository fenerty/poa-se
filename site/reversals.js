"use strict";
(()=>{
 const P=window.MOC_PROOF,C=P.context,rules=new Map(MOC_NATIONAL.rules.map(a=>[a.id,a]));
 const sel=by("rCase"),filter=by("rFilter");
 const money=n=>(n<0?"−":"")+"$"+fmt(Math.abs(n));
 const num=n=>(n<0?"−":n>0?"+":"")+Math.abs(n).toFixed(2);
 const pct=(s,d)=>num(100*s/d)+"%";
 const grouped=a=>pct(a[4],a[5]);
 const kinds={CAH:"Critical access",STH:"Short-term"};
 const profile=r=>`profile.html?ccn=${r.ccn}&amp;report=${r.report}`;
 const names=ids=>ids.map(k=>rules.get(k).name).join(" · ");
 const options=[...P.flips].sort((a,b)=>a.id.localeCompare(b.id));
 const selected=()=>options.find(q=>q.id===sel.value);
 function crosswalk(ein,reports){
   const taxes=C.tax.filter(e=>e.ein===ein).map(e=>`<a href="${esc(e.url)}">${e.year} Form 990 ↗</a>`).join(" &nbsp; ");
   return `<details><summary>Check the reporting entities and dollars</summary>${reports.map(k=>{
     const r=C.figures[k];
     return `<p><a href="${profile(r)}">${esc(r.name)} · ${r.ccn} ↗</a> &nbsp; ${r.begin} to ${r.end}<br>Gross ${money(r.gross)} · Net ${money(r.net)} · Expenses ${money(r.expenses)} · Overall income ${money(r.income)} · ${fmt(r.beds)} beds</p>`;
   }).join("")}
   <p>Schedule H identifies the facilities in the filing. A shared tax return does not apportion income across Medicare provider numbers.</p>
   <p>EIN ${ein.slice(0,2)}-${ein.slice(2)} &nbsp; ${taxes}</p></details>`;
 }
 function story(g){
   const report=g.drivers[0],a=C.paTest;
   const lead=(headline,copy)=>`<h2>${headline}</h2><p>${copy}</p>`;
   switch(g.id){
    case "PA-CAH-2024":return lead("Should a hospital disappear because a number repeated?",
     "Endless Mountains reported exactly $20,081,179 in net patient revenue three years running. Leaving it out moves Pennsylvania’s critical access hospitals into surplus. The audit suggests the group’s loss could be larger.")+
     `<div class="auditBand">
      <div>All 16 as filed<b>${grouped(g.base)}</b></div><div>Omit one hospital<b>${grouped(g.after)}</b></div>
      <div>Use audit figures for one<b>${pct(a.service,a.net)}</b></div></div>
      <p>Keep all 16. Substitute the hospital’s 2024 patient revenue and operating expenses from its standalone column. That yields ${money(a.service)} for the group. This tests a reporting difference. The two reporting bases may differ, so the filed values stay intact.</p>
      <div class="pLinks">${C.pa.map(q=>`<a href="${esc(q.url)}#page=${q.page}">${q.year} audit p. ${q.page} · ${money(q.patient)} less ${money(q.expense)} ↗</a>`).join("")}</div>`+
      crosswalk("232720289",["785482","817617","837482"]);
    case "ME-STH-2022":return lead("One hospital carries a statewide surplus.",
     "Eastern Maine reports $986 million in patient-service income. Its inpatient subtotal appears a second time. Removing one occurrence gives an exact match to the independent gross revenue figure. Omitting the whole hospital also changes the sign, by a different amount.")+
     '<div class="pLinks"><a href="national.html#maine">Compare both scenarios →</a><a href="proof.html?report=800403">Review the documents →</a></div>';
    case "HI-CAH-2015":return lead("One revenue line equals the entire operating expense.",
     'Kauai Veterans Memorial accounts for the only patient-service surplus among nine critical access hospitals. The exact match merits review. Excluding the whole hospital changes the size of the group. <a href="integrity.html?ccn=121300">Open the worksheet investigation →</a>');
    case "CA-STH-2013":return lead("Three campuses, just $2 apart in gross revenue.",
      `Two San Francisco reports, Davies and St. Luke’s, are enough together. A third campus reports nearly the same gross revenue and overall income. California’s <a href="${esc(C.ca.url)}">St. Luke’s facility record</a> (row ${C.ca.row}) shows ${money(C.ca.gross)} gross against ${money(C.figures["791813"].gross)} in CMS. Check which facilities each statement covers before adding dollars.`)+crosswalk("940562680",["791813","575593","799866"]);
    case "WI-CAH-2021":return lead("A 25-bed hospital shares four totals with another provider.",
     "Mercy Walworth and the Janesville short-term provider report identical gross and net patient revenue, operating expenses and overall income. The two appear on one tax return. Only Walworth enters this critical access group. It alone can change the sign. <a href=\"campus.html?report=830141\">Compare both providers →</a>")+crosswalk("390816848",["830141","759366"]);
    case "AZ-STH-2022":return lead("Two Banner hospitals report gross revenue as net.",
      "The allowance fields are blank at Estrella and Baywood. A blank cannot tell us whether the true amount is zero. Neither omission alone changes the sign. Omitting the two together does.")+crosswalk("450233470",["823536","808935"]);
    case "CA-STH-2016":return lead("This reversal needs ten reports.",
      "Even the nine largest patient-service losses among the flagged reports cannot erase the deficit. Removing ten can. A screen that selects large changes may systematically exclude genuine losses.");
    default:return lead(g.minimum===1?esc(report.name)+" can turn the result.":`At least ${g.minimum} reports must come out together.`,
     `The as-filed group shows ${money(g.base[4])} on patient care. ${esc(report.name)} reports ${money(report.service)}. ${g.sole>1?g.sole+" different single omissions can reverse this result.":g.minimum>1?"Test the smallest set below, then restore one report.":"Compare its removal with the full screen."} These flags identify sensitivity. The underlying reason still needs independent evidence.`);
   }
 }
 function update(){
   const g=selected(),omitted=[...by("rRows").querySelectorAll("input:checked")].map(i=>g.drivers[+i.value]);
   const s=g.base[4]-sum(omitted.map(r=>r.service)),n=g.base[5]-sum(omitted.map(r=>r.net));
   const change=100*(s/n-g.base[4]/g.base[5]);
   const line=(label,v,service,net,count)=>`<div>${label}<b>${v}</b>${fmt(count)} reports · ${money(service)} / ${money(net)}</div>`;
   by("rResult").innerHTML=line("As filed",grouped(g.base),g.base[4],g.base[5],g.base[0])+
    line("Your selection",pct(s,n),s,n,g.base[0]-omitted.length)+
    `<div>Change in margin<b>${num(change)} pp</b>${omitted.length} omitted · ${s*g.base[4]<0?"Sign reversed":s?"Same sign":"Break-even"}</div>`;
   for(const b of by("actions").children)b.setAttribute("aria-pressed",b.dataset.action===by("actions").dataset.active);
 }
 function choose(key){
   const g=selected();by("actions").dataset.active=key;
   for(const i of by("rRows").querySelectorAll("input")){
     const r=g.drivers[+i.value];
     i.checked=key==="all"||key==="min"&&+i.value<g.minimum||key==="focused"&&r.rules.some(k=>rules.get(k).tier==="focus");
   }
   update();
 }
 function render(){
   const g=selected();
   by("rLink").href="reversals.html?case="+g.id;
   by("rStory").innerHTML=`<p class="eyebrow">${g.state} · ${kinds[g.kind]} hospitals · CMS file year ${g.year}</p>`+story(g);
   by("rHint").textContent=`Omit any flagged report below. ${g.drivers.length===1?"This report is the only flag in the group.":"At least "+g.minimum+" of "+g.drivers.length+" must be omitted to reverse the sign."} ${fmt(g.coverage)} of ${fmt(g.base[0])} eligible reports match the detailed worksheet edition. Unmatched reports stay in.`;
   by("rRows").innerHTML=g.drivers.map((r,i)=>`<article>
     <label><input type="checkbox" value="${i}"><span>Omit ${esc(r.name)}<small>${esc(r.city)} · CCN ${r.ccn} · ${r.begin} to ${r.end}</small></span></label>
     <div class="rMoney"><span>Service income<b>${money(r.service)}</b></span><span>Margin without it<b>${num(r.without)}%</b></span><span>Contribution<b>${num(r.contribution)} pp</b></span></div>
     <div class="rWhy"><strong>${esc(names(r.rules))}</strong>${r.alone?" · Flips alone":""}${r.needed?" · Restoring it undoes the full reversal":""}
      ${r.delta!=null?`<br><a href="profile.html?ccn=${r.ccn}&amp;report=${r.prior}">Prior ${num(r.before)}%</a> → ${pct(r.service,r.net)} (${num(r.delta)} pp)`:""}
      <br>${money(r.net)} net patient revenue · CMS record ${fmt(r.record)} · <a href="${profile(r)}">Report ${r.report} →</a></div>
    </article>`).join("");
   by("rRows").onchange=()=>{by("actions").dataset.active="";update()};
   choose("all");
 }
 function list(id){
   sel.replaceChildren();
   for(const g of options){
    const visible={all:true,one:g.minimum===1,multi:g.minimum>1,up:g.base[4]<0,down:g.base[4]>0,tight:g.base[4]*g.focus[4]<0};
    if(visible[filter.value])sel.add(new Option(`${g.state} · ${g.year} · ${kinds[g.kind]} · ${g.base[4]<0?"Loss to surplus":"Surplus to loss"}`,g.id));
   }
   if([...sel.options].some(q=>q.value===id))sel.value=id;
   render();
 }
 for(const b of by("presets").querySelectorAll("button"))b.onclick=()=>{filter.value="all";list(b.dataset.where)};
 for(const b of by("actions").children)b.onclick=()=>choose(b.dataset.action);
 sel.onchange=render;filter.onchange=()=>list(sel.value);
 list(url.get("case")||"PA-CAH-2024");
 const cutoff=by("cutoff");
 P.thresholds.forEach((q,i)=>cutoff.add(new Option(q.threshold?q.threshold+" percentage points":"Disable annual change rule",i)));
 function thresholds(){
   const v=P.thresholds[+cutoff.value];
   by("tEffect").innerHTML=`<strong>${v.count} reversals</strong><p>${fmt(v.excluded)} reports omitted across all groups. ${v.remain} of the original 46 remain and ${v.new} additional groups cross zero.</p>`;
   by("tBars").innerHTML=P.thresholds.map((q,i)=>`<button aria-pressed="${q===v}" data-row="${i}"><span>${q.threshold?q.threshold+" pp":"Off"}</span><i style="width:${q.count*100/60}%"></i><b>${q.count}</b></button>`).join("");
   for(const b of by("tBars").children)b.onclick=()=>{cutoff.value=b.dataset.row;thresholds();by("tBars").children[cutoff.value].focus({preventScroll:true})};
 }
 cutoff.value=1;cutoff.onchange=thresholds;thresholds();
 by("download").href="../data/proof/"+P.id+"/drivers.csv";
})();
