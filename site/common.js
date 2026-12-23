"use strict";
const R=window.MOC_RELEASE;
const by=id=>document.getElementById(id);
const fmt=n=>n.toLocaleString("en-US");
const percent=n=>Number.isFinite(n)?(100*n).toFixed(1)+"%":"—";
const size=n=>n<1e6?(n/1000).toFixed(1)+" KB":(n/1e6).toFixed(2)+" MB";
const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const sum=a=>a.reduce((v,x)=>v+x,0);
const url=new URLSearchParams(location.search);
if(!R){
  document.body.innerHTML='<main><h1>Build the local data release</h1><p>The selected release is unavailable. See the <a href="../docs/runbook.md">runbook</a> for setup and recovery.</p></main>';
  throw Error("Missing verified release.js");
}
const first=R.years[0],last=R.years.at(-1);
const page=document.body.dataset.page;
// Existing case links stay available. Start here leads to the guided warehouse tour.
{
const routes=[
  ["financial","Start here","Trace a Maine ranking, then compare inpatient payments with the same mix of cases."],
  ["library","Case studies","See how a different choice of data changes a hospital ranking, a staffing trend or a payment estimate."],
  ["observatory","Engineering","Follow a wage difference from Medicare records through the warehouse, code and checks."],
  ["dashboard","National dashboard","Compare hospital finances by state and year, or look up one hospital’s reports, ownership and tax filings."],
  ["guide","Methods","See how I defined each measure, matched records and tested the limits of the comparison."],
  ["tracker","Sources &amp; checks","Check the original files, dates, versions and validation results behind each analysis."]
];
const sections={
 finance:["Hospital finances","arizona california retained ancillary holy-family campus profitability national proof reversals"],
 care:["Patients & staffing","community"],
 payments:["Medicare payments","claims federal wage payments dempsey connecticut"],
 engineering:["Engineering","observatory financial relationships reconciliation editions"],
 tools:["National dashboard","index dashboard profile history mission"],
 archive:["Research archive","study transitions events news staffing integrity signals"],
 cases:["Case studies","origins trace labor retirement"]
};
const topic=Object.keys(sections).find(k=>sections[k][1].split(" ").includes(page));
const parent=page==="explore"?"financial":topic==="engineering"?"observatory":topic==="tools"?"dashboard":topic?"library":page;
const roles={
 origins:"Defining a community",trace:"Verifying a ranking",labor:"Checking a definition",retirement:"Estimating a payment",
 index:"Financial atlas",profile:"Hospital profiles",history:"Ownership history",mission:"Nonprofit tax filings",
 financial:"Shared financial warehouse",reconciliation:"Wage reconciliation",relationships:"Matching providers",editions:"Comparing editions"
};
const evidence={
  index:"denominator",dashboard:"national",profile:"national",mission:"links",history:"links",
  trace:"research-trace",arizona:"publication",california:"investigations","holy-family":"investigations",
  profitability:"investigations",reversals:"proof",community:"watch",federal:"wage",
  observatory:"medicare",financial:"milestones",editions:"persistence",study:"provider-change",transitions:"longitudinal",
  events:"geisinger",signals:"watch"
};
const guide=topic?(evidence[page]||page):null;
const tracker=({denominator:"release",links:"nonprofit","provider-change":"study"})[guide]||guide;
by("mast").innerHTML=`<div class="shell top">
  <a class="identity" href="financial.html" aria-label="Present on Admission: Standard Error home"><img src="mark.svg" width="78" height="27" alt=""><span class="publication">Present on Admission: <em>Standard Error</em></span></a>
  <button id="menuToggle" aria-controls="mainNav" aria-expanded="false"><span>Menu</span><svg width="18" height="18" aria-hidden="true" viewBox="0 0 20 20"><path d="M2 4h16M2 10h16M2 16h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button>
  <nav id="mainNav" aria-label="Main">
    ${routes.map(([key,title,help])=>'<a href="'+key+'.html" '+(page===key?'aria-current="page"':parent===key?'aria-current="location"':'')+'>'+title+'<span>'+help+'</span></a>').join("")}
  </nav>
  <button type="button" class="theme-toggle" aria-label="Toggle dark mode" aria-pressed="false"></button>
  <button id="hospitalFinder" aria-haspopup="dialog"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg> <span>Find hospital</span></button>
  </div>`;
// A reader arriving via a shared link should be able to place the page without browser history.
if(topic&&parent!==page){
 const peer=roles[page];
 const up=parent+".html"+(peer?"":"?topic="+topic);
 const trail=document.createElement("div");
 trail.className="shell sectionPath";
 trail.innerHTML='<a href="'+up+'">← '+esc(sections[topic][0])+'</a>'+(peer?'<span>'+peer+'</span>':'<span>'+(topic==="archive"?"Earlier research":"Full index")+'</span>');
 by("mast").after(trail);
}
by("foot").innerHTML=`
  ${guide?`<div class="shell localAudit"><strong>Check this work</strong>
    <a href="guide.html#${guide}">Methods <span>Definitions and assumptions</span></a>
    <a href="tracker.html#${tracker}">Sources &amp; checks <span>Files and validation results</span></a>
  </div>`:""}
  <div class="shell line"><span>Present on Admission: Standard Error &nbsp; / &nbsp; <a href="https://apf.fyi/">Austin P. Fenerty</a></span>
  <span class="footLinks"><a href="library.html?topic=all">Full index</a><a href="library.html?topic=archive">Research archive</a><a href="https://github.com/fenerty/poa-se">Source code ↗</a></span></div>`;
}
// Preserve links into collapsed analyses, including links copied from earlier editions.
(()=>{
 function reveal(){
   const target=by(location.hash.slice(1));
   if(!target?.closest("details.caseMore"))return;
   let changed=false;
   for(let el=target;el;el=el.parentElement){
     if(el.tagName==="DETAILS"&&!el.open){el.open=true;changed=true}
   }
   if(changed)requestAnimationFrame(()=>target.scrollIntoView({block:"start"}));
 }
 window.addEventListener("hashchange",reveal);
 document.addEventListener("DOMContentLoaded",reveal);
})();
(()=>{
 const toggle=by("menuToggle"),main=by("mainNav");
 function mobile(open){
   toggle.setAttribute("aria-expanded",String(open));
   main.classList.toggle("expanded",open);
 }
 main.addEventListener("click",e=>{if(e.target.closest("a"))mobile(false)});
 toggle.onclick=()=>mobile(!main.classList.contains("expanded"));
 document.addEventListener("click",e=>{if(!e.target.closest("#mast"))mobile(false)});
 document.addEventListener("keydown",e=>{
   if(e.key==="Escape"){
    if(d.open){e.preventDefault();d.close();return}
    if(main.classList.contains("expanded")){mobile(false);toggle.focus()}
   }
 });
 by("mast").addEventListener("focusout",e=>{if(e.relatedTarget&&!by("mast").contains(e.relatedTarget))mobile(false)});
 document.body.insertAdjacentHTML("beforeend",`<dialog id="finder" aria-labelledby="finderTitle"><div class="finder-top"><h2 id="finderTitle">Find a hospital</h2><button id="finderClose" aria-label="Close search">✕</button></div>
 <label for="finderQ">Name, city, state or Medicare provider number</label><input id="finderQ" type="search" autocomplete="off" placeholder="Try Lancaster or 390100">
 <div class="small" id="finderState" role="status"></div><div id="finderHits"></div>
 <p class="small">Includes hospitals with an eligible financial report. For other names and provider numbers, <a href="history.html">search ownership records</a>.</p></dialog>`);
 const d=by("finder"),q=by("finderQ"),hits=by("finderHits"),message=by("finderState");
 function draw(){
   if(!window.MOC_PROVIDERS)return;
   const terms=q.value.toUpperCase().trim().split(/\s+/).filter(Boolean);
   hits.replaceChildren();
   if(!terms.length){message.textContent="Search "+fmt(MOC_PROVIDERS.rows.length)+" provider numbers, FY "+first+"–"+last+".";return}
   const items=MOC_PROVIDERS.rows.filter(r=>terms.every(t=>r.slice(0,4).join(" ").toUpperCase().includes(t)));
   message.textContent=items.length>20?"Showing the first 20 of "+fmt(items.length)+". Add a city or state to narrow results.":items.length?items.length+(items.length===1?" match":" matches"):"No match. Try the city or provider number.";
   for(const [ccn,name,city,st,y,kind,linked,ein] of items.slice(0,20)){
     const row=document.createElement("article");
     row.innerHTML='<h3>'+esc(name)+'</h3><span class="small">'+esc(city+", "+st+" · CCN "+ccn)+'</span>'+
      '<div class="finderlinks"><a href="index.html?year='+y+'&amp;state='+st+'&amp;type='+kind+'&amp;q='+ccn+'#hospitals">FY '+y+' report</a>'+
      '<a href="profile.html?ccn='+ccn+'">Financial profile</a><a href="history.html?ccn='+ccn+'">Ownership</a>'+(linked?'<a href="mission.html?ccn='+ccn+'">Form 990</a>':'')+
      (ein?'<a href="transitions.html?ein='+ein+'#filers">Pay history</a>':'')+'</div>';
     hits.append(row);
   }
 }
 function search(initial=""){
   mobile(false);
   if(!d.open)d.showModal();
   q.value=initial;q.focus();
   if(window.MOC_PROVIDERS){draw();return}
   message.textContent="Opening the local hospital index…";
   if(by("finderData"))return;
   const loader=document.createElement("script");
   loader.id="finderData";loader.src="providers.js";loader.onload=draw;
   loader.onerror=()=>{message.textContent="The hospital index is unavailable. Use the atlas or ownership search.";loader.remove()};
   document.head.append(loader);
 }
 by("finderClose").onclick=()=>d.close();
 d.addEventListener("click",e=>{const box=d.getBoundingClientRect();if(e.target===d&&(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom))d.close()});
 by("hospitalFinder").onclick=()=>search();
 q.oninput=draw;
 if(by("homeSearch"))by("homeSearch").onsubmit=e=>{e.preventDefault();search(by("homeQuery").value)};
 document.addEventListener("keydown",e=>{
   if(e.key==="/"&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!e.target.closest("input,textarea,select,[contenteditable]")&&!d.open){
    e.preventDefault();search();
   }
 });
})();
const manifestURL="data/"+R.id+"/manifest.json";
const rawCounts={rows:sum(R.editions.map(e=>e.rows)),bytes:sum(R.editions.map(e=>e.bytes)),
    included:sum(R.years.map(y=>R.reasons[y].Included))};
