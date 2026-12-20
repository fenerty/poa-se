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
const link=(p,name)=>'<a href="'+p+'.html" '+(p===page?'aria-current="page"':'')+'>'+name+'</a>';
by("mast").innerHTML=`<div class="shell top">
  <a class="identity" href="explore.html" aria-label="Present on Admission: Standard Error home"><img src="mark.svg" width="78" height="27" alt=""><span class="publication">Present on Admission: <em>Standard Error</em></span></a>
  <button id="menuToggle" aria-controls="mainNav" aria-expanded="false"><span>Menu</span><svg width="18" height="18" aria-hidden="true" viewBox="0 0 20 20"><path d="M2 4h16M2 10h16M2 16h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button>
  <nav id="mainNav" aria-label="Main">
    ${link("explore","Overview")}${link("index","Atlas")}${link("mission","Form 990")}${link("history","Ownership")}
    <div class="navgroup"><button data-panel="studiesNav" aria-expanded="false" aria-controls="studiesNav" class="${["origins","trace","campus","editions","news","proof","reversals","national","profile","study","transitions","signals","community","events","integrity"].includes(page)?"here":""}">Research</button>
    <div id="studiesNav" hidden>${link("origins","Where patients live")}${link("trace","From a filing to a ranking")}${link("campus","Shared hospital financials")}${link("national","National financial integrity")}${link("events","Leadership timeline")}${link("transitions","Before and after shared reporting")}<a href="explore.html#routeTitle">All investigations →</a></div></div>
    <div class="navgroup"><button data-panel="methodNav" aria-expanded="false" aria-controls="methodNav" class="${["guide","tracker"].includes(page)?"here":""}">Evidence</button>
    <div id="methodNav" hidden>${link("guide","Field guide")}${link("tracker","Build tracker")}<a href="news.html#triage">Agent review</a><a href="tracker.html#longitudinal">Annual sources</a></div></div>
  </nav>
  <button id="hospitalFinder" aria-haspopup="dialog"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg> <span>Find hospital</span></button>
  </div>`;
by("foot").innerHTML=`<div class="shell line"><span>Present on Admission: Standard Error &nbsp; / &nbsp; Austin Fenerty</span><span><a href="guide.html">Field guide</a> &nbsp; · &nbsp; <a href="https://github.com/fenerty/poa-se">GitHub</a> &nbsp; · &nbsp; <a href="tracker.html">Build tracker</a> &nbsp; · &nbsp; <a href="tracker.html#release">Atlas · ${R.id.slice(0,8)}</a></span></div>`;
(()=>{
 const toggle=by("menuToggle"),main=by("mainNav"),buttons=main.querySelectorAll("[data-panel]");
 function closeNav(focus){
   for(const b of buttons){
    const div=by(b.dataset.panel);
    if(!div.hidden&&focus)b.focus();
    div.hidden=true;b.setAttribute("aria-expanded","false");
   }
 }
 function mobile(open){
   toggle.setAttribute("aria-expanded",String(open));
   main.classList.toggle("expanded",open);
   if(!open)closeNav();
 }
 toggle.onclick=()=>mobile(!main.classList.contains("expanded"));
 for(const b of buttons)b.onclick=()=>{
    const div=by(b.dataset.panel),open=div.hidden;
    closeNav();div.hidden=!open;b.setAttribute("aria-expanded",String(open));
 };
 document.addEventListener("click",e=>{
   if(!e.target.closest(".navgroup"))closeNav();
   if(!e.target.closest("#mast"))mobile(false);
 });
 document.addEventListener("keydown",e=>{
   if(e.key==="Escape"){
    if(d.open){e.preventDefault();d.close();return}
    if([...buttons].some(b=>!by(b.dataset.panel).hidden))closeNav(true);
    else if(main.classList.contains("expanded")){mobile(false);toggle.focus()}
   }
 });
 main.addEventListener("focusout",e=>{if(e.relatedTarget&&!main.contains(e.relatedTarget))closeNav()});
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
   closeNav();mobile(false);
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
