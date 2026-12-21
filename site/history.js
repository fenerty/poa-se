"use strict";
const H=window.MOC_HISTORY,D=window.MOC_STUDY;
if(H.id!==D.id||D.inputs.atlas!==R.id)throw Error("Inconsistent history release");
const entries=new Map();
function entry(id){
 if(!entries.has(id))entries.set(id,{id,rows:[],events:[]});
 return entries.get(id);
}
for(const [id,group] of Object.entries(H.records)){
 const e=entry(id);
 for(const values of group){
  const r={};
  for(let i=0;i<H.columns.length;i++)r[H.columns[i]]=values[i];
  e.rows.push(r);
 }
}
for(const e of H.events)for(const ccn of new Set([e.buyer_ccn,e.seller_ccn]))if(ccn)entry(ccn).events.push(e);
for(const r of H.reviews)entry(r.ccn).review=r;
for(const r of D.rows)entry(r.ccn).study=r;
const all=[...entries.values()].sort((a,b)=>a.id.localeCompare(b.id));
const normalize=v=>v.toUpperCase().replace(/[^A-Z0-9]/g,"");
for(const item of all){
 const e=item.events.at(-1),r=item.rows.at(-1);
 item.name=r?.name||(e?.buyer_ccn===item.id?e.buyer_name:e?.seller_name)||"Unknown";
 item.tokens=[...new Set([item.id,...item.rows.flatMap(x=>[x.name,x.address,x.city,x.state]),...item.events.flatMap(x=>[x.buyer_name,x.seller_name,x.buyer_dba,x.seller_dba])].map(normalize))];
}
const chooser=by("provider"),scope=by("scope");
const go=id=>'<a href="?ccn='+encodeURIComponent(id)+'">'+esc(id)+'</a>';
function side(e,key){
 const isBuyer=key==="buyer",rows=isBuyer?e.after:e.before;
 const id=e[key+"_ccn"];
 return '<div><h3>'+(isBuyer?"Buyer":"Seller")+' · '+go(id)+'</h3>'+
  '<p>'+esc(e[key+"_name"])+'</p><span class="small">'+esc(e[key+"_dba"]||"No separate trade name")+'<br>Enrollment '+esc(e[key+"_enrollment_id"])+'<br>Associate ID '+esc(e[key+"_associate_id"])+'</span>'+
  '<span class="small">'+(isBuyer?"On effective date":"Day before")+' · '+(rows.length?rows.map(r=>'<a href="?ccn='+encodeURIComponent(id)+'#report-'+r.year+'-'+r.record+'">FY '+r.year+' report '+r.report+'</a>').join(", "):"No covering report in atlas")+'</span></div>';
}
function eventCard(e){
 return '<article class="event"><div class="line"><h3>'+e.effective_date+' · '+esc(e.transaction_type)+'</h3><span class="tag">'+(e.buyer_ccn===e.seller_ccn?"Same CCN":"Different CCNs")+'</span></div>'+
  '<div class="pair">'+side(e,"seller")+side(e,"buyer")+'</div><a href="tracker.html#cms-chow">CMS enrollment transaction · source row '+e.source_record+' ↗</a></article>';
}
function periodId(r){return "report-"+r.year+"-"+r.record}
function yearRow(r){
 const changed=r.events.length?"Event in period · "+r.events.join(", "):r.link;
 const ok=["STH","CAH"].includes(r.kind)&&r.included;
 const ccn=chooser.value;
 return '<details id="'+periodId(r)+'"><summary class="history-row"><strong>FY '+r.year+'</strong><span>'+esc(r.name)+'<small>'+r.begin+' to '+r.end+'</small></span><span>'+esc(changed)+'</span></summary>'+
  '<div class="receipt"><p>'+esc([r.address,r.city,r.state,r.zip.replace(/-$/,"")].join(" "))+'</p>'+
  '<p>Report '+r.report+' · '+esc(r.kind)+' · '+esc(r.link)+' · sequence '+esc(r.segment)+'</p>'+
  '<a href="tracker.html#fy'+r.year+'">CMS FY '+r.year+' · source row '+r.record+'</a>'+
  (ok?' · <a href="index.html?year='+r.year+'&amp;state='+r.state+'&amp;type='+r.kind+'&amp;q='+ccn+'#hospitals">Read financial report ↗</a>':" · Outside the financial comparison")+'</div></details>';
}
function show(id,change=true){
 const item=entries.get(id);
 if(change)try{history.replaceState(null,"","?ccn="+encodeURIComponent(id))}catch{}
 if(!item){by("historyPanel").innerHTML="<h2>No provider found</h2><p>Try a shorter hospital name or choose all provider numbers.</p>";return}
 const s=item.study,review=item.review;
 const items=[...item.rows].reverse(),stats=items[0];
 const reviewBox=review?'<aside class="note"><h3>Reviewed facility identity · '+esc(review.assessed)+'</h3><p>'+esc(review.note)+'</p><a href="'+esc(review.url)+'">'+esc(review.reference)+' ↗</a> · <a href="../docs/identity-reviews.md">Part V record '+review.record+'</a></aside>':"";
 const subject=s?'<p>'+esc(s.reason)+' · '+(s.eligible?(s.prior_ok?"Meets the preceding-report check":"Preceding report needs review"):"Outside the research sample")+'</p>'+
  '<div class="toolbar"><a href="study.html?ccn='+id+'#sample">Check this hospital’s record in the CEO study →</a><a href="mission.html?filing='+s.oid+'#facilities">View Form 990 →</a></div>':"";
 const years=item.rows.map(r=>'<a href="#'+periodId(r)+'" title="'+esc(r.begin+" · "+r.link)+'" class="'+(r.events.length||r.link==="Transaction boundary"?"boundary":r.link!=="Same site and name"?"check":"")+'">'+r.year+'</a>').join("");
 by("historyPanel").innerHTML='<div class="banner"><p class="eyebrow">CCN '+esc(id)+' · '+item.rows.length+' report'+(item.rows.length===1?'':'s')+' · '+item.events.length+' transaction'+(item.events.length===1?'':'s')+'</p><h2>'+esc(item.name)+'</h2>'+
  (stats?'<p>Last report here · '+esc([stats.address,stats.city,stats.state,stats.zip.replace(/-$/,"")].join(" "))+'</p>':"")+subject+'</div>'+
  (window.MOC_WATCH.events.some(e=>e.ccn===id||e.related_ccns.includes(id))?'<a class="toolbar" href="events.html?ccn='+id+'">See documented leadership roles →</a>':'')+
    (["121300","370057","670102","670321"].includes(id)?'<a class="toolbar" href="integrity.html?ccn='+(id==="670321"?"670102":id)+'">Open the financial integrity case →</a>':'')+
    (window.MOC_WATCH.flags.some(v=>v.ccn===id)?'<a class="toolbar" href="signals.html?ccn='+id+(window.MOC_WATCH.cases.some(r=>r.ccn===id)?'#national':'#search')+'">Investigate unusual margins →</a>':'')+
    (item.rows.length?'<a class="toolbar" href="profile.html?ccn='+id+'">Review financial flags and revisions →</a>':'')+
    reviewBox+'<h3 class="history-title">Recorded transactions</h3>'+
  (item.events.length?[...item.events].sort((a,b)=>b.effective_date.localeCompare(a.effective_date)).map(eventCard).join(""):'<p>No transaction with this exact provider number appears in the selected CMS file. Coverage is incomplete.</p>')+
  '<h3 class="history-title">Cost reports by file year</h3>'+
  (years?'<p class="small">Choose a year for source details. Blue marks matching names and sites, orange marks transaction boundaries and gray marks other observations.</p><div class="journey">'+years+'</div>'+items.map(yearRow).join(""):'<p>No reports in the FY 2011–2024 atlas use this exact code.</p>');
}
function jump(){
 const box=by(location.hash.slice(1));
 if(box?.tagName==="DETAILS"){box.open=true;box.scrollIntoView({block:"start"})}
}
const scopes={events:i=>i.events.length,diff:i=>i.events.some(e=>e.buyer_ccn!==e.seller_ccn),name:i=>i.rows.some(r=>r.link==="Same site, name differs"),review:i=>i.review,study:i=>i.study};
function filter(start){
 const term=normalize(by("query").value);
 const valid=all.filter(i=>(!scope.value||scopes[scope.value](i))&&(!term||i.tokens.some(k=>k.includes(term))));
 const options=valid.map(i=>new Option(i.id+" · "+i.name,i.id));
 chooser.replaceChildren(...options);
 const selected=start||term;
 if(valid.some(i=>i.id===selected))chooser.value=selected;
 chooser.disabled=!valid.length;
 by("found").textContent=fmt(valid.length)+" provider numbers across reports and transactions";
 show(chooser.value,!start);
}
by("query").oninput=scope.onchange=()=>filter();
chooser.onchange=()=>show(chooser.value);
window.addEventListener("hashchange",jump);
const c=D.stats.history;
by("numbers").innerHTML=[[c.ccns,"CCNs on cost reports"],[c.events,"CMS transaction rows"],[c.both,"Rows with reports on both dates"],[c.links["Same site, name differs"],"Adjacent reports with changed names at the same site"]].map(([n,v])=>'<div class="tile"><b>'+fmt(n)+'</b><span>'+v+'</span></div>').join("");
filter(url.get("ccn")||"130049");
jump();
