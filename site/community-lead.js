"use strict";
// The homepage uses only the two reviewed examples from the selected origins release.
(()=>{
 const onHome=page==="explore",data=onHome?window.MOC_ORIGINS_LEAD:window.MOC_ORIGINS;
 const host=by("gComparison");
 if(!data?.suppression||!data.examples["390006"]?.ranges||!data.examples["390270"]?.ranges){
   host.innerHTML='<a href="tracker.html#origins">Check the selected geography release →</a>';return;
 }
 const sites=[data.examples["390006"],data.examples["390270"]];
 const names=["Danville","Wyoming Valley"],keys=["county","origins","hidden"];
 const {minCases,maxCases}=data.suppression;
 const rates={
   county:sites.map(s=>[s.home.values[0]]),
   origins:sites.map(s=>[s.methods.cases.values[0]]),
   hidden:sites.map(s=>s.ranges[0])
 };
 const copy={
   county:"Montour County for Danville and Luzerne County for Wyoming Valley. What if patients cross county lines?",
   origins:"I used published Medicare discharges I could map to counties. Each stay counts separately, even when the same person returns. The averages are almost identical.",
   hidden:"In this hypothetical scenario, I varied each hidden count independently from "+minCases+" to "+maxCases+" stays per mapped ZIP. Either hospital could rank higher."
 };
 const scale=rate=>(rate-9)*20; // Same 9–14% scale across the three views.
 const steps=[
   ["Start with the address","Wyoming Valley appears to serve the poorer area. That assumes the county around each hospital represents everyone it serves.","Use patient origins"],
   ["Follow the patients","I weighted county rates by visible 2024 Medicare stays from each ZIP. Repeat stays count separately. The gap nearly disappears. Some ZIP counts are hidden.","Test the hidden counts"],
   ["Check the uncertainty","I assumed "+minCases+" to "+maxCases+" hypothetical stays per mapped ZIP with a hidden count. Either hospital could rank higher. I’d still review their main service counties separately.","Start again"]
 ];
 host.innerHTML=`${onHome?'<div class="walkHead"><span id="gStep"></span><b id="gAction"></b></div>':""}<div class="gChoice" role="group" aria-label="Compare area poverty rates">
    ${keys.map((key,i)=>`<button type="button" data-view="${key}" aria-pressed="false">${["Hospital county","Patient origins","Test hidden counts"][i]}</button>`).join("")}
   </div>
   <div class="gLive" aria-live="polite" aria-atomic="true">
    <div class="gResult"><h2>Area poverty rates</h2><strong id="gGap"></strong></div>
    <div class="gPlot">
    ${names.map((name,i)=>`<div class="gRow"><span>${name}</span><div class="gRule" aria-hidden="true"><i></i></div><b></b></div>`).join("")}
    <div class="gTicks" aria-hidden="true"><div>${[9,10,11,12,13,14].map(n=>`<span>${n}%</span>`).join("")}</div></div>
    </div><p id="gCaption"></p>
   </div>
   ${onHome?`<div class="walkActions"><button type="button" id="gNext"></button><a id="gContinue" href="origins.html">Full Geisinger case study →</a></div>`:""}
   <details id="gProof"><summary>Check the evidence</summary>
    ${sites.map((s,i)=>`<p><strong>${names[i]} · CCN ${["390006","390270"][i]}</strong><br>CMS 2024 Hospital Service Area CSV, rows ${s.hsaRows.map(fmt).join("–")} including the header in row 1. ${fmt(s.visible)} visible discharges, ${fmt(s.hidden)} hidden ZIP counts, ${fmt(s.hiddenMapped)} with usable geography.</p>`).join("")}
    <p><strong>Geisinger Medical Center · Schedule H</strong><br>$${fmt(data.filing.net)} net community benefit for a filing listing two facilities. No dollars are assigned to ZIPs.</p>
    <div class="pLinks"><a href="origins.html#geisinger">County map</a><a href="origins.html#filing">Filing</a><a href="tracker.html#origins">Sources and checksums</a></div>
   </details>`;
 const buttons=host.querySelectorAll("[data-view]");
 function show(key){
   const [a,b]=rates[key],ranged=key==="hidden";
   const gap=Math.max(a.at(-1)-b[0],b.at(-1)-a[0]);
   for(const button of buttons)button.setAttribute("aria-pressed",String(button.dataset.view===key));
   by("gGap").textContent=(ranged?"Up to ":"")+gap.toFixed(2)+" percentage point"+(gap<.015?"":"s")+" apart";
   host.querySelectorAll(".gRow").forEach((row,i)=>{
     const v=rates[key][i],mark=row.querySelector("i");
     mark.style.left=scale(v[0])+"%";
     mark.style.width=ranged?(scale(v[1])-scale(v[0]))+"%":"";
     mark.classList.toggle("gRange",ranged);
     row.querySelector("b").textContent=v.map(x=>x.toFixed(2)).join("–")+"%";
   });
   if(!onHome){by("gCaption").textContent=copy[key];return}
   const i=keys.indexOf(key),[heading,caption,next]=steps[i];
   by("gStep").textContent="Step "+(i+1)+" of "+keys.length;
   by("gAction").textContent=heading;
   by("gCaption").textContent=caption;
   const button=by("gNext");
   button.textContent=next+(i===2?"":" →");
   button.onclick=()=>show(keys[(i+1)%keys.length]);
   by("gContinue").textContent=i===2?"How I tested the missing counts →":"Full Geisinger case study →";
   by("gContinue").href="origins.html?view="+key+(i===2?"#missing":"");
   host.classList.toggle("complete",i===2);
 }
 for(const button of buttons)button.onclick=()=>show(button.dataset.view);
 show(keys.includes(url.get("view"))?url.get("view"):"county");
})();
