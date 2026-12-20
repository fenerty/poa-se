"use strict";
(()=>{
 const data=window.MOC_NATIONAL,years=data.years;
 const state=by("dState"),type=by("dType"),year=by("dYear"),screen=by("dScreen"),range=by("dRange");
 const places=new Map([["US","United States"],...MOC_STATES.map(({properties:p})=>[p.postal,p.name]).sort((a,b)=>a[1].localeCompare(b[1]))]);
 for(const [k,v] of places)state.add(new Option(v,k));
 for(const y of [...years].reverse())year.add(new Option(y,y));
 const money=v=>v==null?"—":(v<0?"−":"")+new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",notation:"compact",maximumFractionDigits:2}).format(Math.abs(v));
 const rate=a=>a?.[5]?100*a[4]/a[5]:null;
 const pct=v=>v==null?"—":v.toFixed(2).replace("-","−")+"%";
 const total=(label,note,x)=>`<div><span>${label}</span><b>${x}</b><small>${note}</small></div>`;
 function chart(points,current){
   const present=points.filter(d=>d!==null);
   if(!present.length)return '<p class="small">No eligible data for this series.</p>';
   const scale=Math.max(Math.max(...present,0)-Math.min(...present,0),.5);
   const step=[.1,.25,.5,1,2,5,10,20,25,50,100,200,500,1000].find(v=>v>=scale/4)||scale;
   const lo=Math.floor(Math.min(...present,0)/step)*step,hi=Math.max(lo+step,Math.ceil(Math.max(...present,0)/step)*step);
   const x=i=>51+i*(370/(years.length-1)),y=v=>20+(hi-v)/(hi-lo)*140;
   let out='<svg viewBox="0 0 440 200" role="img" aria-label="Pooled margins over time. Annual values follow in the table." style="width:100%;display:block">';
   for(let v=lo;v<=hi+step*.01;v+=step){
     out+=`<text x="44" y="${y(v)+4}" text-anchor="end">${+v.toFixed(2)}%</text><path d="M51 ${y(v)}H421" stroke="${Math.abs(v)<.001?"#7584a9":"#d3daf0"}"/>`;
   }
   out+=`<path d="M${x(years.indexOf(current))} 11V167" stroke="#bd401a" stroke-dasharray="3 4"/>`;
   points.forEach((v,i)=>{
     if(v===null)return;
     if(i&&points[i-1]!==null)out+=`<path d="M${x(i-1)} ${y(points[i-1])}L${x(i)} ${y(v)}" fill="none" stroke="#214cce" stroke-width="2.6"/>`;
     out+=`<circle cx="${x(i)}" cy="${y(v)}" r="${years[i]===current?5.8:3.8}" fill="${years[i]===current?"#c6441d":"#214cce"}" stroke="white" stroke-width="1.3"><title>FY ${years[i]} · ${pct(v)}</title></circle>`;
   });
   for(const i of [0,4,8,years.length-1])out+=`<text x="${x(i)}" y="188" text-anchor="middle">${years[i]}</text>`;
   return out+"</svg>";
 }
 function render(){
   const s=state.value,k=type.value,y=Number(year.value),i=Number(screen.value);
   range.value=y;
   const subset=data.map.filter(r=>r[1]===k),series=years.map(yr=>subset.find(r=>r[2]===s&&r[0]===yr));
   const g=series[years.indexOf(y)],a=g?.[i],b=g?.[4],n=a?.[0]||0;
   by("dMetrics").innerHTML=total("Hospitals",fmt((b?.[0]||0)-n)+" omitted",fmt(n))+
    total("Net patient revenue","Current dollars",money(n?a[5]:null))+
    total("Losing on patient care",n?fmt(a[1])+" of "+fmt(n)+" hospitals":"No reports",n?percent(a[1]/n):"—")+
    total("Pooled margin",n?money(a[4])+" service income":"No reports",pct(rate(a)));
   const values={};
   for(const r of subset)if(r[0]===y&&r[2]!=="US"){
     const [n,count]=r[i];values[r[2]]={n,count,rate:n?count/n:null};
   }
   renderMap(by("dMap"),{values,selected:s==="US"?null:s,onSelect:st=>{state.value=st===s?"US":st;render()}});
   by("dMapLabel").textContent=type.selectedOptions[0].text+" · FY "+y;
   by("dTrendTitle").textContent=places.get(s)+" · "+y;
   by("dPlot").innerHTML=chart(series.map(t=>rate(t?.[i])),y);
   const spans=g&&g[4][4]*g[6][4]<0;
   by("dCompare").innerHTML=!g?"No eligible reports in this group. Try another year or hospital type.":`
   <div class="dVs">${["As filed","Omit focused","Omit all flags"].map((z,j)=>`<button data-group="${j+4}" aria-pressed="${j+4===i}">${z}<strong>${pct(rate(g[4+j]))}</strong></button>`).join("")}</div>
   <p>${spans?'<b>Excluding flagged reports changes the sign.</b> <a href="reversals.html?case='+s+'-'+k+'-'+y+'">Trace this reversal →</a>':(a[1]?fmt(a[3])+" of "+fmt(a[1])+" hospitals with service losses reported positive net income.":n?"No patient-service losses in this group.":"This filter leaves no eligible reports.")}</p>
   <p class="small">${fmt(g[3])} of ${fmt(b[0])} reports match the detailed worksheet edition. Unmatched reports stay in. Exclusions test sensitivity and can remove real losses. <a href="index.html?state=${s}&amp;year=${y}&amp;type=${k}#hospitals">As-filed records →</a></p>`;
   for(const b of by("dCompare").querySelectorAll("button"))b.onclick=()=>{
     screen.value=b.dataset.group;render();
     by("dCompare").querySelector('button[aria-pressed="true"]').focus({preventScroll:true});
   };
   by("dNumbers").innerHTML=`<table class="pTable"><thead><tr><th>FY</th><th>Shown</th><th>Eligible</th><th>Loss rate</th><th>Margin</th></tr></thead><tbody>${series.map((t,j)=>`<tr><td>${years[j]}</td><td>${fmt(t?.[i][0]||0)}</td><td>${fmt(t?.[4][0]||0)}</td><td>${t?.[i][0]?percent(t[i][1]/t[i][0]):"—"}</td><td>${pct(rate(t?.[i]))}</td></tr>`).join("")}</tbody></table>`;
 }
 for(const el of [state,type,year,screen])el.onchange=render;
 range.oninput=()=>{year.value=range.value;render()};
 function preset(s,y){state.value=s;type.value="STH";year.value=y;screen.value=4;render()}
 by("dReset").onclick=()=>preset("US",years.at(-1));
 by("dMaine").onclick=()=>{preset("ME",2022);state.focus();state.closest(".desk").scrollIntoView()};
 render();
 function fit(){
   const shared=by("exposure").value==="shared";
   by("modelHead").textContent=shared?"Do hospitals reporting shared CEO pay have higher margins?":"Do hospitals with higher CEO pay have higher margins?";
   const results=data.models.baseline.study.dependent.followup.filter(r=>r.x===by("exposure").value);
   const p=v=>v.toFixed(2).replace("-","−"),pos=v=>(v+5)/21*100;
   by("modelTake").textContent=`The estimated gap falls from ${p(results[0].beta)} to ${p(results[2].beta)} percentage points after accounting for ${shared?"pay level":"shared reporting"}, system affiliation and prior margin. The final interval includes zero.`;
   const labels=["Adjust for beds, rural status, type and region",shared?"Add pay and system affiliation":"Add shared reporting and system affiliation","Add prior margin"];
   by("forest").innerHTML=results.map((r,i)=>`<div class="estimate"><div>${labels[i]} <b>${p(r.beta)} <small>[${p(r.lo)}, ${p(r.hi)}]</small></b></div>
    <div class="ci" aria-hidden="true"><i style="left:${pos(r.lo)}%;width:${pos(r.hi)-pos(r.lo)}%"></i><em style="left:${pos(r.beta)}%"></em></div></div>`).join("")+
    '<div class="ciScale">'+[-5,0,5,10,15].map(v=>`<span style="left:${pos(v)}%">${v}</span>`).join("")+'</div>';
 }
 by("exposure").onchange=fit;fit();
})();
