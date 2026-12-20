"use strict";
(()=>{
 const C=window.MOC_CAMPUS,P=window.MOC_PROOF;
 if(!C||C.inputs.atlas!==R.id||C.inputs.proof!==P?.id||C.inputs.national!==window.MOC_NATIONAL?.id){
   by("main").innerHTML="<h1>Check the selected editions</h1><p>The comparison needs the matching atlas, national screen and evidence files.</p>";return;
 }
 const money=n=>n==null?"—":(n<0?"−$":"$")+fmt(Math.abs(n));
 const short=n=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",notation:"compact",maximumFractionDigits:2}).format(n);
 const signed=(n,k=2)=>(n<0?"−":n>0?"+":"")+Math.abs(n).toFixed(k);
 const margin=a=>100*a.service/a.net;
 const kind={STH:"Short-term",CAH:"Critical access",combined:"Both types"};
 const id=g=>[g.state,g.kind,g.year].join("-");
 const names={exact:"Four identical totals",near:"Four totals within $10",revenue:"Revenue pair within $10 only",split:"Net revenue diverges"};
 by("cCSV").href="../data/campus/"+C.id+"/campus.csv";
 function scope(){
   const k=by("cRule").value,results=C[k];
   by("cSteps").innerHTML=["all","eligible","byType"].map((key,i)=>{
     const g=results[key];
     return `<div><span>${["All CMS summary reports","Eligible reports pooled across types","Within state, year and hospital type"][i]}</span>
     <strong>${g.groups} sets</strong>${g.reports} of ${fmt(g.tested)} testable reports
     <div class="cTrack"><i style="width:${100*g.groups/results.all.groups}%"></i></div>
     <b title="${money(g.net)}">${short(g.net)}</b> across ${g.excess} extra copies</div>`;
   }).join("");
   by("cRuleNote").textContent={
    exact:"Of 19 sets in the combined atlas, 17 pair a short-term and a critical access hospital. Only St. Elizabeth East and Central in Indiana repeat within one type, in 2011 and 2013. Both are included in the original state totals.",
    near:"This tolerance includes all exact matches. Small differences can reflect rounding or revisions. The extra candidates need independent review before any adjustment.",
    revenue:"The same gross and net patient revenue can coexist with different expenses. Collapsing those reports would discard distinct results. This screen counts revenue at risk only."
   }[k]+" These are potential overlaps in nominal dollars, with no finding of overpayment. The calculations below use the exact four-field rule.";
 }
 by("cRule").onchange=scope;scope();
 const impact=by("cImpact");
 for(const g of C.impact)impact.add(new Option(`${g.state} · ${g.year} · ${kind[g.kind]}`,id(g)));
 function showImpact(key){
   impact.value=key;
   const g=C.impact.find(a=>id(a)===key),a=g.before,b=g.once,d=g.masked;
   const levels=[a,b,d],delta=margin(b)-margin(a);
   const max=Math.max(.1,...levels.map(r=>Math.abs(margin(r))));
   by("cBars").innerHTML=levels.map((v,i)=>{
    const m=margin(v);
    return `<div><div class="line"><b>${["As filed","One per identical set","Set aside all shared reports"][i]}</b><strong>${signed(m)}%</strong></div>
     <div class="cBar"><i style="${m<0?"right":"left"}:50%;width:${49*Math.abs(m)/max}%;background:${m<0?"var(--warm)":"var(--accent)"}"></i></div>
     <small>${v.n} observations · ${money(v.service)} / ${money(v.net)}</small></div>`;
   }).join("");
   by("cImpactText").textContent=(g.copies?`Counting each identical statement once removes ${money(a.net-b.net)} of repeated net patient revenue. The pooled margin changes by ${signed(delta,3)} percentage points.`:
    "No two reports inside this group share all four figures. Counting each statement once leaves the result unchanged. The financials may still cover providers outside this group.")+
    (a.service*d.service<0?" Setting aside every shared report changes the sign.":"");
   const related=P.flips.find(z=>z.id===key);
   by("cRelated").innerHTML=`<a href="campus.html?report=${g.exposed[0]}#register">Inspect the reports →</a>`+(related?`<a href="reversals.html?case=${key}">Compare broader exclusions →</a>`:"");
 }
 for(const b of by("cPresets").children)b.onclick=()=>showImpact(b.dataset.pick);
 impact.onchange=()=>showImpact(impact.value);
 showImpact("WI-combined-2021");

 const group=by("cGroup"),query=by("cQuery"),filter=by("cFilter");
 const comments={
 '520066':`A single <a href="${esc(P.context.tax.find(e=>e.ein==="390816848").url)}">2021 tax filing</a> lists Janesville and Walworth on Schedule H. Their two 2021 reports each show $806,295,725 in total assets. Beds and discharges differ. The filing supplies no allocation of the shared figures. <a href="reversals.html?case=WI-CAH-2021">Trace the 2021 reversal →</a>`,
 '150003':"Both providers enter Indiana’s short-term comparison. Their 2011 and 2013 statements match exactly. In 2012 a few dollars separate them. The two periods with exact matches contribute $633,633,228 in potentially repeated net revenue.",
 '260163':'A 2021 settlement changed expenses at Bonne Terre while keeping net patient revenue identical to Farmington. <a href="editions.html?report=783847">Trace the change across editions →</a>',
 '282000':'The hospital-wide 2024 file-year deficit of $7,712,606 also appears in the audit for the year ending June 2025. It occurs on three Medicare reports. All three fall outside the two atlas types. <a href="proof.html?report=827554">Check the audit scope →</a>',
 '050008':'The three San Francisco providers agree within $10 on gross revenue, expenses and overall income. Net patient revenue diverges by more than $1 billion. No one value can stand in for all three. <a href="reversals.html?case=CA-STH-2013">See the state comparison →</a>'
 };
 function filing(f){
   if(!f)return "";
   const reasons={aligned:"Two separate facility entries appear under the same filer for the same period. This supports shared reporting scope. It does not establish which financial amounts belong to either facility.",
    dates:"The two facilities appear on one return, but its dates do not align. Do not assign this return to the reporting period.",
    address:"Shelby’s street address differs. The same city and facility name warrant review. This pair is outside the 15 accepted links.",
    missing:"No corresponding same-period return was located for these two facilities in the selected tax-year extract. This does not establish separate filing."};
   return `<details><summary>Schedule H · ${f.status==="aligned"?"Same filer and period":"Link unresolved"}</summary>
     <p>${reasons[f.status]}</p>
     ${f.oid?`<p><a href="${esc(f.xml)}">${esc(f.filer)} ↗</a> · EIN ${esc(f.ein)} · ${esc(f.oid)} · ${f.start} to ${f.stop}</p>
     ${f.listings.map(v=>`<p>${v.ccn} · ${esc(v.name)} · ${esc(v.address)} · row ${fmt(v.row)} · ${esc(v.table)}${v.license?" · License "+esc(v.license):""}</p>`).join("")}`:""}
     <p><a href="${esc(f.url)}">NCCS facility file ↗</a> · <a href="tracker.html#longitudinal">Edition register</a></p>
    </details>`;
 }
 function view(){
   if(!group.value){by("cCards").innerHTML="<p class='cPad'>No matching reports. Clear the search or change the evidence filter.</p>";return}
   const curr=C.groups[+group.value],rows=curr.members,r=rows[0],count=rows.filter(m=>m.disposition==="Included").length;
   const lines=[["Provider","ccn"],["Hospital type","kind"],["Beds","beds"],["Discharges","discharges"],["Gross revenue","gross"],["Net revenue","net"],["Operating expenses","expense"],["Overall income","income"],["Total assets","assets"],["Atlas","disposition"]];
   const selected=rows.find(v=>comments[v.ccn]);
   const date=`${r.start} to ${r.stop}`;
   const card=t=>`<article><h3>${esc(t.name)}</h3><p class="small">${esc(t.address)} · ${esc(t.city)}, ${esc(t.state)}</p>${lines.map(([label,k])=>{
    const v=t[k],same=v!=null&&rows.every(z=>z[k]===v);
    return `<div class="pPair ${same&&typeof v==="number"?"equal":""}"><span>${label}</span><strong>${v==null?"—":typeof v==="number"?(["beds","discharges"].includes(k)?fmt(v):money(v)):esc(kind[v]||v)}</strong></div>`;
   }).join("")}
   <p class="small">${t.year} summary · Record ${fmt(t.record)} · Report ${t.report}</p>
   <a href="${esc(R.editions.find(x=>x.year===t.year).url)}">CMS file ↗</a>
   ${t.linked?` · <a href="profile.html?ccn=${t.ccn}&amp;report=${t.report}">Worksheet →</a>`:" · No exact worksheet link"}</article>`;
   by("cCards").innerHTML=`<div class="cCase"><div class="line"><b>${names[curr.test]} · ${date}</b><a href="campus.html?report=${r.report}#register">Case link</a></div>
    <p>${rows.length} provider numbers · ${count} in the atlas. Blue rows show exactly equal numbers. A dash marks a missing field.</p>
    ${selected?"<p>"+comments[selected.ccn]+"</p>":""}${filing(curr.filing)}</div>
    <div class="cGrid" style="--cols:${Math.min(3,rows.length===4?2:rows.length)}">${rows.map(card).join("")}</div>`;
 }
 function choices(target){
   group.replaceChildren();
   C.groups.forEach((item,i)=>{
     const a=item.members;
     if(filter.value&&filter.value!==item.test)return;
     const key=a.map(r=>[r.ccn,r.name,r.state,r.city,r.report,r.year].join(" ")).join(" ").toLowerCase();
     if(query.value.trim()&&!query.value.trim().toLowerCase().split(/\s+/).every(term=>key.includes(term)))return;
     group.add(new Option(`${a[0].year} · ${a[0].state} · ${a[0].name} (+${a.length-1})`,i));
     if(a.some(r=>r.report===target))group.value=i;
   });
   view();
 }
 group.onchange=view;filter.onchange=query.oninput=()=>choices();
 for(const b of document.querySelectorAll("[data-record]"))b.onclick=()=>{query.value=filter.value="";choices(b.dataset.record)};
 choices(url.get("report")||"830141");

 function studies(){
   const k=by("cModel").value,p=by("cPolicy").value,res=C.models[k],base=C.models.filed[p],now=res[p];
   const rationale={
    exact:"The strict flag covers all 115 summary reports, including reports whose counterpart is outside the atlas.",
    expanded:"This includes four-field matches within $10, gross and net pairs within $10, and the two San Francisco groups whose net revenues diverge.",
    direct:"Eastern Maine and three Reeves transfers reconcile independently. An explanation for an offset is different from a finding of duplication.",
    loma:"Add the Loma Linda 2014 endpoint as a separate stress test. It drives the change of sign. The evidence does not identify a definitive replacement amount.",
    broad:"The national rules also select large annual changes. Excluding these can select for stable hospitals. The figures measure sensitivity to that choice."
   };
   const stat=(label,x,y,key="beta")=>`<div class="cEstimate"><span>${label}</span><span>${signed(x[key],3)} → <b>${signed(y[key],3)} pp</b></span>
    <small>n = ${x.n} → ${y.n}${typeof y.lo==="number"?" · 95% interval after exclusion ["+signed(y.lo)+", "+signed(y.hi)+"]":""}</small></div>`;
   const keys={pay:"Doubling CEO compensation",shared:"Shared CEO pay reporting",margin:"5 pp higher patient-service margin",related:"Related pay",readmission:"readmission rate",mortality:"mortality rate",benefit:"community benefit share",assistance:"assistance share"};
   const title=r=>keys[r.x]+" → "+(r.y==="margin"?"patient-service margin":keys[r.y]);
   const e=base.events.margin,u=now.events.margin;
   by("cFindings").innerHTML=`<p class="pCaution">${rationale[k]} <b>${res.now} current and ${res.prior} prior report matches</b> in the 2024 study. ${res.panel} direct margin cases and ${res.peers} peers touched in the leadership comparison.</p>
   <h3>Original estimate → After exclusion</h3>
   ${[0,3,2].map(i=>stat(title(base.study[i]),base.study[i],now.study[i])).join("")}
   ${stat("Before and after first shared pay report",e,u,"change")}
   ${stat("Change relative to matched peers",e.matched,u.matched,"difference")}
   <p>Both the original and Loma Linda exclusion intervals for the matched comparison span zero. A change in direction alone cannot establish a leadership effect.</p>
   <details><summary>Remaining regression estimates and clinical comparisons</summary>
   ${base.study.map((a,i)=>[0,2,3].includes(i)?"":stat(title(a),a,now.study[i])).join("")}
   ${["benefit","readmission","mortality"].map(key=>stat("Matched change in "+keys[key],base.events[key].matched,now.events[key].matched,"difference")).join("")}
   <p>${res.filings} of 480 one-to-one filing comparisons and ${res.county} of 451 county links share a flagged report. Financial-only exclusions retain outcomes measured independently of the flagged amounts. Whole-observation exclusions test changes in membership.</p>
   <p>Differences are in percentage points. Intervals use the original clustering. These are exploratory estimates. See the <a href="national.html#studies">national study</a> for adjusted tests and endpoint definitions.</p></details>`;
 }
 by("cModel").onchange=by("cPolicy").onchange=studies;studies();
})();
