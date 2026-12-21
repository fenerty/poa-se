"use strict";
(()=>{
 const d=window.POA_HOME;
 if(!d||d.atlas!==R.id)throw Error("Unexpected homepage edition");
 const dollars=v=>"$"+fmt(v);
 const millions=v=>"$"+fmt(Math.round(Math.abs(v)/1e6))+" million";
 const names=["Eastern Maine","Maine Medical Center"];
 function compare(state){
   const values=state?d.state:d.rank;
   by("rankHeading").textContent=(state?"Maine Medical Center":"Eastern Maine")+" leads by "+millions(values[0]-values[1]);
   by("homeBars").innerHTML=names.map((name,i)=>
     '<div class="barName"><span>'+name+'</span><b>'+dollars(values[i])+'</b></div>'+
     '<div class="barRail"><i style="width:'+100*values[i]/d.rank[0]+'%"></i></div>').join("");
   by("homeConclusion").textContent=state?
     "The lead changes hands. Comparing both hospitals across sources moves the gap by "+dollars(d.swing)+".":
     "Switch to Maine’s accounts to check the same two hospitals.";
   for(const button of document.querySelectorAll("[data-rank]"))button.setAttribute("aria-pressed",Number(button.dataset.rank)===state);
 }
 for(const button of document.querySelectorAll("[data-rank]"))button.onclick=()=>compare(Number(button.dataset.rank));
 compare(0);
 const locationInput=by("hState"),year=by("hYear"),kind=by("hType");
 const states=[...MOC_STATES].map(f=>f.properties).sort((a,b)=>a.name.localeCompare(b.name));
 locationInput.add(new Option("United States","US"));
 for(const s of states)locationInput.add(new Option(s.name,s.postal));
 for(const y of [...d.years].reverse())year.add(new Option(y,y));
 let screen=0;
 function render(){
   const state=locationInput.value,fy=Number(year.value),type=kind.value;
   const groups=new Map(d.groups.filter(r=>r[0]===fy&&r[1]===type).map(r=>[r[2],r]));
   const values={};
   for(const [code,r] of groups){
     const [n,count]=r[3+screen];
     values[code]={n,count,rate:n?count/n:null};
   }
   renderMap(by("homeMap"),{values,selected:state==="US"?null:state,onSelect:st=>{
     locationInput.value=state===st?"US":st;render();
   }});
   const row=groups.get(state),[n,count,service,revenue]=row?.[3+screen]||[0,0,0,0];
   const omitted=(row?.[3][0]||0)-n,maine=state==="ME"&&fy===2022&&type==="STH";
   const margin=revenue?(100*service/revenue).toFixed(2).replace("-","−")+"%":"—";
   by("homeStats").innerHTML='<div><strong>'+(n?fmt(count)+" of "+fmt(n):"—")+'</strong>Hospitals with losses</div>'+
     '<div><strong>'+margin+'</strong>Combined margin</div>';
   by("screenHelp").textContent=maine?(screen?
    "Without Eastern Maine, all 16 remaining hospitals report losses. This test drops the whole hospital. It does not correct its filing.":
    "Most Maine hospitals reported a loss, yet their combined patient care margin was positive. Try omitting Eastern Maine’s flagged report."):
    (n?fmt(omitted)+" reports omitted. The combined margin divides total patient care income by total net patient revenue. A flag calls for review.": "No eligible reports for this selection. Try another year or hospital type.");
   by("homeReset").hidden=maine&&!screen;
   by("expandDashboard").href="dashboard.html?"+new URLSearchParams({state,year:fy,type,screen:4+screen});
   for(const b of document.querySelectorAll("[data-filtered]"))b.setAttribute("aria-pressed",Number(b.dataset.filtered)===screen);
 }
 for(const b of document.querySelectorAll("[data-filtered]"))b.onclick=()=>{screen=Number(b.dataset.filtered);render()};
 for(const input of [locationInput,year,kind])input.onchange=render;
 function reset(){locationInput.value="ME";year.value="2022";kind.value="STH";screen=0;render()}
 by("homeReset").onclick=()=>{reset();locationInput.focus({preventScroll:true})};
 reset();
 const [a,b]=["390006","390270"].map(c=>MOC_ORIGINS_LEAD.examples[c]);
 const shares=new Map(a.methods.cases.distribution.map(x=>[x.fips,x.share]));
 const common=sum(b.methods.cases.distribution.map(x=>Math.min(x.share,shares.get(x.fips)||0)));
 const gap=(a,b)=>Math.abs(a.values[0]-b.values[0]).toFixed(2);
 by("geoStory").textContent="The poverty gap fell from "+gap(a.home,b.home)+" percentage points to "+gap(a.methods.cases,b.methods.cases)+" when I weighted counties by visible Medicare stays. Yet the two hospitals’ discharge shares across counties overlapped by just "+percent(common)+".";
})();
