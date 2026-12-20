"use strict";
const P=window.MOC_PANEL;
const labels={margin:"Patient-service operating margin",benefit:"Net community benefit / expenses",readmission:"Heart failure · 30-day readmission",mortality:"Heart failure · 30-day mortality"};
const descriptions={
 margin:"Patient-service income divided by net patient revenue. This excludes other income.",
 benefit:"Net community benefit as a percentage of expenses on a single-hospital filing. It can include activities beyond that hospital.",
 readmission:"Risk-standardized unplanned readmission after discharge. Only comparable fee-for-service periods enter.",
 mortality:"Risk-standardized death within 30 days of admission. Lower rates mean fewer deaths in the reported model."};
const pretty=n=>n==null?"—":(n<0?"−":"")+Math.abs(n).toFixed(2);
const delta=n=>n==null?"—":(n>0?"+":"")+pretty(n);
const pct=n=>n==null?"—":pretty(n)+"%";
const money=n=>n==null?"—":(n<0?"−$":"$")+fmt(Math.abs(n));
const fact=(k,v)=>'<div class="measure"><span>'+k+'</span><strong>'+v+'</strong></div>';
const einLabel=n=>n.slice(0,2)+"-"+n.slice(2);
const peers=new Map(P.controls.map(r=>[r.oid,r]));
const initial=url.get("outcome");
let metric=Object.hasOwn(labels,initial)?initial:"margin",selected=url.get("event");
function param(k,v){
 const t=new URLSearchParams(location.search);
 if(v)t.set(k,v);else t.delete(k);
 try{history.replaceState(null,"","?"+t+location.hash)}catch{}
}
function renderComparison(){
 const result=P.results[metric],peer=result.matched;
 const clinical=metric==="mortality"||metric==="readmission";
 for(const b of document.querySelectorAll("[data-key]"))b.setAttribute("aria-pressed",String(b.dataset.key===metric));
 const score=peer.p==null?'Only '+peer.groups+' connected groups. No significance test.':
   '95% interval '+delta(peer.lo)+' to '+delta(peer.hi)+' points. Two-sided p = '+peer.p.toFixed(3)+', Holm-adjusted p = '+peer.adj.toFixed(3)+'.';
 const finding={margin:"One extreme report reverses the average",benefit:"The average rose, but the median fell",readmission:"Only five hospitals have comparable rates",mortality:"The change is small and uncertain"}[metric];
 const included=P.events.filter(e=>e.values[metric]);
 const positives=included.filter(e=>e.values[metric].change>0).length;
 const declines=included.filter(e=>e.values[metric].change<0).length;
 by("brief").innerHTML='<div class="observed"><p class="eyebrow">Paired change · '+result.n+' hospitals</p><h3>'+finding+'</h3>'+
  '<p class="small">'+labels[metric]+'</p><div class="numbers"><div>Before<strong>'+pct(result.before)+'</strong></div><div>After<strong>'+pct(result.after)+'</strong></div><div>Mean change<strong>'+delta(result.change)+' <small>pp</small></strong></div></div>'+
  fact("Median individual change",delta(result.median)+" pp")+
  fact("Direction",positives+" rose · "+declines+" fell"+(result.n>positives+declines?" · "+(result.n-positives-declines)+" flat":""))+
  '<p class="small">'+descriptions[metric]+' All changes are in percentage points (pp).</p></div>'+
  '<div class="relative"><p class="eyebrow">Matched comparison</p><h3>'+delta(peer.difference)+' <small>pp vs. peers</small></h3>'+
  '<p>'+peer.n+' hospitals with '+peer.controls+' distinct comparison hospitals.</p>'+
  fact("Change in matched subset",delta(peer.treated)+" pp")+fact("Change among peers",delta(peer.comparison)+" pp")+
  '<p class="small">'+score+'</p></div>';
 const out=P.events.find(e=>e.oid===result.influence.oid);
 let note=metric==="margin"?'<strong>Check the largest change.</strong> '+esc(out.hospital)+' reported a '+delta(out.values.margin.change)+' point change. Omitting that one case changes the average to <strong>'+delta(result.influence.without.change)+' points</strong>. The original remains in the study. <a href="?outcome=margin&amp;event='+out.oid+'#cases">Inspect both reports ↓</a>':
  metric==="benefit"?'Allowing category totals that reconcile after flooring individual net amounts at zero gives '+delta(result.category_floor.change)+' points across '+result.category_floor.n+' hospitals. At the broader filing level, '+P.results.issuer.n+' organizations with comparable benefit data changed by '+delta(P.results.issuer.change)+' points, regardless of hospital linkage.':
  'For '+included.filter(e=>e.values[metric].pandemic).length+' of '+result.n+' comparisons a window was shortened or touched the pandemic period. These samples cannot tell us whether a change in leadership affected patient care.';
 by("sensitivity").innerHTML='<p class="note">'+note+'</p><details><summary>Does the pattern persist under stricter definitions?</summary><div class="receipt">'+
  fact("Shared again in the next filing year · "+result.persist.n+" hospitals",delta(result.persist.change)+" pp")+
  fact("Different CEO name and a previously observed peer · "+result.changed.n+" hospitals",delta(result.changed.change)+" pp")+
  fact("Mean change when any one case is omitted",delta(result.influence.low)+" to "+delta(result.influence.high)+" pp")+
  '<p>These are descriptive checks. Missing follow-up can change the mix of hospitals. A different normalized name can reflect a spelling change.</p></div></details>';
 by("lost").innerHTML=fact("First observed reporting changes",P.stats.switches)+Object.entries(result.reasons).map(([k,n])=>fact(esc(k),"−"+n)).join("")+
  fact("Complete pairs",result.n)+'<p>One exclusion reason per event, in order. '+(clinical?'Clinical periods must be non-overlapping, match state and population and stay within the permitted date range.':'Annual fiscal reports must fall entirely outside the calendar year of the reporting change.')+'</p>';
 drawCases();
}
function drawCases(){
 const mode=by("casesFilter").value;
 const events=P.events.filter(e=>mode==="all"||e.values[metric]&&(mode!=="ongoing"||e.persists)).sort((a,b)=>(b.values[metric]?.change??-Infinity)-(a.values[metric]?.change??-Infinity)||a.hospital.localeCompare(b.hospital));
 const max=Math.max(1,...events.map(e=>Math.abs(e.values[metric]?.change||0)));
 if(!events.some(e=>e.oid===selected))selected=events[0]?.oid;
 by("casesIntro").textContent=labels[metric]+" · "+events.length+" observations. Bars show percentage point changes from zero. Select a row for dates and sources.";
 by("caseList").innerHTML=events.map(e=>{
  const v=e.values[metric]?.change;
  return '<button data-event="'+e.oid+'" aria-pressed="'+(selected===e.oid)+'"><span class="event-label">'+esc(e.hospital)+'</span><strong>'+delta(v)+'</strong>'+
   '<span class="small">'+e.t+' · '+esc(e.state||"Filer")+'</span><span class="changebar" aria-hidden="true">'+
   (v==null?'':'<i style="'+(v<0?'right:50%;background:#da4b20':'left:50%')+';width:'+Math.abs(50*v/max)+'%"></i>')+'</span></button>';
 }).join("");
 for(const b of by("caseList").querySelectorAll("button"))b.onclick=()=>{
   selected=b.dataset.event;param("event",selected);
   for(const row of by("caseList").querySelectorAll("button"))row.setAttribute("aria-pressed",String(row===b));
   detail(P.events.find(e=>e.oid===selected));
   if(innerWidth<790)by("caseRecord").scrollIntoView({block:"nearest"});
 };
 const active=by("caseList").querySelector('[aria-pressed="true"]');
 if(active)by("caseList").scrollTop=active.offsetTop-by("caseList").offsetTop;
 detail(events.find(e=>e.oid===selected));
}
function detail(e){
 if(!e){by("caseRecord").textContent="No observations in this selection.";return}
 const v=e.values[metric],clinical=metric==="readmission"||metric==="mortality";
 const dates=(d,label)=>'<div class="date-value"><div>'+label+'<span class="small">'+v[d+"_start"]+' – '+v[d+"_end"]+'</span></div><strong>'+pct(v[d==="pre"?"before":"after"])+'</strong></div>';
 function evidence(d){
   if(clinical)return '<p>'+esc(v[d+"_source"])+' · '+esc(v[d+"_member"]||"Direct CSV")+' · row '+fmt(v[d+"_row"])+'</p>';
   return '<p>'+esc(v[d+"_source"])+' · Schedule H row '+fmt(v[d+"_row"])+' · CMS report '+esc(v[d+"_report"])+'</p>';
 }
 const ledger=v?'<div class="event-values">'+dates("pre","Before")+dates("post","After")+'</div>'+
  fact("Change",delta(v.change)+" pp")+(v.peers?fact("Peer change",delta(v.peer_change)+" pp"):'<p>No peer within the matching rules.</p>')+
  '<details><summary>Source rows and comparison hospitals</summary><div class="receipt">'+evidence("pre")+evidence("post")+
  (clinical?'<p>Timing and source flags · '+esc(v.flags||"None")+'. <a href="../docs/clinical_history.md">Definitions</a></p>':'')+
  (v.peers||[]).map(id=>{const r=peers.get(id);return '<p><a href="history.html?ccn='+r.ccn+'">'+esc(r.hospital)+'</a> · '+delta(r.values[metric].change)+' pp</p>'}).join("")+'</div></details>':
  '<p class="note">'+esc(e.excluded[metric])+' for this outcome. No value assigned.</p>';
 by("caseRecord").innerHTML='<p class="eyebrow">'+e.t+' · EIN '+einLabel(e.ein)+(e.linked?' · CCN '+e.ccn:'')+'</p>'+
  '<h3>'+esc(e.hospital)+'</h3><p class="small">'+(e.new_name?"Normalized CEO name changed":"Same normalized CEO name")+' · '+
  (e.persists?"Shared again next year":e.after_known?"Name seen once next year":"Next role unresolved or unavailable")+'</p>'+
  ledger+'<div class="toolbar"><a id="goPay" href="?ein='+e.ein+'#filers">Open pay history ↓</a>'+(e.linked?'<a href="history.html?ccn='+e.ccn+'">Provider timeline →</a>':"")+'</div>';
 by("goPay").onclick=ev=>{ev.preventDefault();by("orgQuery").value="";listOrgs(e.ein);by("filers").scrollIntoView()};
}
for(const b of by("metricBar").querySelectorAll("button"))b.onclick=()=>{
 metric=b.dataset.key;selected=null;param("outcome",metric);param("event",null);renderComparison();
};
by("casesFilter").onchange=drawCases;
renderComparison();
const covers=P.years;
by("coveragePlot").innerHTML='<p class="small">Share of eligible returns with a reconciled CEO role · 2009–2024</p>'+
  '<div class="coverbars">'+covers.map(r=>'<div><span>'+Math.round(100*r.matched/r.eligible)+'%</span><i style="height:'+100*r.matched/r.eligible+'%"></i><small>'+r.year+'</small></div>').join("")+'</div>'+
  '<p>Across '+fmt(P.stats.rows)+' returns, '+fmt(P.stats.matched)+' CEO roles reconciled on both schedules. Another '+fmt(P.stats.part_only)+' have only a usable Part VII amount. They do not enter leadership comparisons. Early gaps and changing e-filing coverage make year-to-year sharing rates hard to interpret.</p>';
by("yearTable").innerHTML='<div class="scroll-table" tabindex="0"><table><caption>Returns by tax year · a dash precedes the comparison period</caption><thead><tr>'+["Year","Filings","Eligible","Reconciled","VII only","Shared","Linked","Switches"].map(v=>'<th scope="col">'+v+'</th>').join("")+'</tr></thead><tbody>'+
 covers.map(r=>'<tr><th scope="row">'+r.year+'</th>'+["filings","eligible","matched","part_only","shared","linked","switches"].map(k=>'<td>'+(r[k]==null?"—":fmt(r[k]))+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
window.MOC_PARTS={};
const requests=new Map();
function source(name){
 if(requests.has(name))return requests.get(name);
 const wait=new Promise((resolve,reject)=>{
  const script=document.createElement("script");
  script.src="panel/"+P.id+"/"+name+".js";
  script.onload=resolve;script.onerror=reject;
  document.head.append(script);
 });
 requests.set(name,wait);
 return wait;
}
let issuers;
const selector=by("orgChoice");
const unavailable=()=>{by("orgHistory").textContent="Pay history could not load. Check the local release files."};
function listOrgs(prefer){
 if(!issuers)return;
 const q=by("orgQuery").value.toUpperCase().replace(/[^A-Z0-9]/g,"");
 const filtered=issuers.filter(([id,[name]])=>!q||id.includes(q)||name.toUpperCase().replace(/[^A-Z0-9]/g,"").includes(q));
 selector.replaceChildren(...filtered.map(([id,[name]])=>new Option(name+" · "+einLabel(id),id)));
 if(filtered.some(([id])=>id===prefer))selector.value=prefer;
 selector.disabled=!filtered.length;
 by("orgCount").textContent=fmt(filtered.length)+(filtered.length===1?" organization. ":" organizations. ")+"Select a year for filing evidence.";
 payDetails().catch(unavailable);
}
async function payDetails(){
 const id=selector.value,box=by("orgHistory");
 if(!id){box.textContent="No returns match. Try a shorter name or an EIN.";return}
 if(by("orgQuery").value||id!=="953522679"||url.get("ein"))param("ein",id);else param("ein",null);
 const [name,bucket]=MOC_ISSUERS[id];
 box.textContent="Loading selected returns…";
 await source(bucket);
 if(id!==selector.value)return;
 const records=MOC_PARTS[bucket][id].map(values=>Object.fromEntries(P.fields.map((f,i)=>[f,values[i]]))).sort((a,b)=>b.year-a.year);
 const highest=Math.max(1,...records.map(r=>r.pay??r.part_only??0));
 const row=r=>{
  const amount=r.pay??r.part_only;
  const status=r.exposure===1?"Shared":r.exposure===0?"Name seen once":r.pay!=null?"Unclassified":r.part_only?"Part VII only":"No amount";
  const href=/^https:\/\/(nccs-efile\.s3\.us-east-1|gt990datalake-rawdata\.s3)\.amazonaws\.com\/[A-Za-z0-9_./-]+$/.test(r.url)?'<a href="'+esc(r.url)+'">Original XML ↗</a>':"";
  return '<details><summary class="pay-year"><strong>'+r.year+'</strong><span>'+status+'</span><span class="pay-line" aria-hidden="true"><i style="width:'+100*(amount||0)/highest+'%;background:'+(r.part_only?"#ab3516":"#214cce")+'"></i></span><strong>'+money(amount)+'</strong></summary>'+
   '<div class="receipt"><p>'+r.begin+' to '+r.end+' · '+esc(r.oid)+' · Part I row '+r.record+'</p>'+
   '<p>'+esc(r.status)+(r.year<2012?' · Schedule J has no title column this year.':'')+'</p>'+
   (r.pay!=null?fact("Reportable from filer",money(r.org))+fact("Reportable from related organizations",money(r.related))+fact("Other compensation",money(r.other))+
    '<p>Part VII '+esc(r.vii)+' · Schedule J '+esc(r.schedule_j)+(r.peer_n?' · '+r.peer_n+' other EINs reporting this package':'')+'</p>':
     r.part_only?'<p>Part VII '+esc(r.vii)+' only. No shared role assigned.</p>':'')+
   fact("Community benefit / expenses",pct(r.benefit))+fact("Patient-service margin",pct(r.margin))+
   '<p>'+esc(r.file_reason)+' · '+esc(r.reason)+'</p>'+
   '<div class="toolbar">'+href+(r.ccn?'<a href="history.html?ccn='+r.ccn+'">CCN '+r.ccn+' · FY '+r.file_year+' report '+r.report+' →</a>':'')+
   (r.year===2024?'<a href="mission.html?filing='+r.oid+'">2024 return →</a>':'')+'</div></div></details>';
 };
 box.innerHTML='<h3>'+esc(name)+' · '+einLabel(id)+'</h3><p class="small">Nominal calendar-year compensation. Bars use a common scale for this organization. Years with no filing are omitted.</p>'+records.map(row).join("");
}
selector.onchange=()=>payDetails().catch(unavailable);
by("orgQuery").oninput=()=>listOrgs();
source("issuers").then(()=>{
 issuers=Object.entries(MOC_ISSUERS).sort((a,b)=>a[1][0].localeCompare(b[1][0]));
 listOrgs(url.get("ein")||"953522679");
}).catch(unavailable);
