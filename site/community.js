"use strict";
(()=>{
 const data=window.MOC_COUNTIES;
 if(!data?.series||!data.results?.length){
   by("main").innerHTML='<div class="intro"><h1>County data unavailable</h1><p>Restore the local release using the <a href="../docs/community.md">county data guide</a>.</p></div>';
   return;
 }
 const numeric=Number.isFinite;
 const rate=(v,digits=1)=>numeric(v)?v.toFixed(digits)+"%":"—";
 const signed=(v,digits=2)=>numeric(v)?(v>0?"+":v<0?"−":"")+Math.abs(v).toFixed(digits):"—";
 const pv=v=>numeric(v)?v<0.001?"&lt;0.001":v.toFixed(3):"—";
 const metrics=[
   {key:"uninsured_pct",name:"Uninsured under 65",color:"#214cce",dash:""},
   {key:"poverty_pct",name:"Poverty",color:"#ab3516",dash:"8 4"},
   {key:"unemployment_pct",name:"Unemployment",color:"#812faa",dash:"2 5"}
 ];
 const swatch=m=>'<svg aria-hidden="true" width="22" height="10"><line x1="1" y1="5" x2="21" y2="5" stroke="'+m.color+'" stroke-width="3" stroke-linecap="round" stroke-dasharray="'+m.dash+'"/></svg>';
 by("countyLegend").innerHTML=metrics.map(m=>'<span>'+swatch(m)+m.name+'</span>').join("");
 const field=(values,key)=>values[data.fields.indexOf(key)];
 const normal=s=>s.normalize("NFKD").toLowerCase().replace(/[\u0300-\u036f'.]/g,"").replace(/\bsaint\b/g,"st").replace(/[^a-z0-9]+/g," ").trim();
 const states=Object.fromEntries(("AL Alabama|AK Alaska|AZ Arizona|AR Arkansas|CA California|CO Colorado|CT Connecticut|DE Delaware|DC District of Columbia|FL Florida|GA Georgia|HI Hawaii|ID Idaho|IL Illinois|IN Indiana|IA Iowa|KS Kansas|KY Kentucky|LA Louisiana|ME Maine|MD Maryland|MA Massachusetts|MI Michigan|MN Minnesota|MS Mississippi|MO Missouri|MT Montana|NE Nebraska|NV Nevada|NH New Hampshire|NJ New Jersey|NM New Mexico|NY New York|NC North Carolina|ND North Dakota|OH Ohio|OK Oklahoma|OR Oregon|PA Pennsylvania|RI Rhode Island|SC South Carolina|SD South Dakota|TN Tennessee|TX Texas|UT Utah|VT Vermont|VA Virginia|WA Washington|WV West Virginia|WI Wisconsin|WY Wyoming").split("|").map(s=>[s.slice(0,2),s.slice(3)]));
 const groups=new Map();
 for(const h of data.hospitals){
   if(!h.fips)continue;
   if(!groups.has(h.fips))groups.set(h.fips,[]);
   groups.get(h.fips).push(h);
 }
 const choices=Object.entries(data.series).map(([id,rows])=>{
   const recent=rows.at(-1),st=field(recent,"state"),name=field(recent,"county");
   const hospitals=groups.get(id)||[];
   return {id,st,name,label:name+", "+st,start:field(rows[0],"year"),end:field(recent,"year"),
     search:normal(name+" "+st+" "+id+" "+states[st]),hospitals,
     aliases:hospitals.map(h=>normal(h.hospital+" "+h.ccn+" "+h.state))};
 }).sort((a,b)=>a.label.localeCompare(b.label));
 const query=by("countySearch"),results=by("countyResults"),selector=by("countyYear");
 const plot=by("countyChart"),tip=by("countyTip");
 let current,series,index,marks=[],active=-1;
 const DEFAULT="06071",year=2024;
 function close(){
   results.hidden=true;query.setAttribute("aria-expanded","false");
   query.removeAttribute("aria-activedescendant");active=-1;
 }
 function activate(i){
   const items=results.querySelectorAll("[role=option]");
   if(!items.length)return;
   active=(i+items.length)%items.length;
   items.forEach((el,j)=>el.setAttribute("aria-selected",String(j===active)));
   query.setAttribute("aria-activedescendant",items[active].id);
   items[active].scrollIntoView({block:"nearest"});
 }
 function suggest(){
   const q=normal(query.value),terms=q.split(" ");
   const matches=s=>terms.every(t=>t.length===2&&/^[a-z]+$/.test(t)?s.split(" ").includes(t):s.includes(t));
   const hits=[];
   for(const c of choices){
     const direct=matches(c.search);
     const match=direct?-1:c.aliases.findIndex(matches);
     if(!direct&&match<0)continue;
     const rank=!q?(c.id===DEFAULT?0:1):c.id===q?0:c.search.startsWith(q)?1:direct?2:3;
     hits.push({c,rank,hospital:match<0?"":c.hospitals[match].hospital});
   }
   hits.sort((a,b)=>a.rank-b.rank);
   results.innerHTML=hits.slice(0,30).map(({c,hospital})=>{
     const n=c.hospitals.length;
     const info=hospital||("FIPS "+c.id+" · "+c.start+"–"+c.end+(n?" · "+n+" study hospital"+(n===1?"":"s"):""));
     return '<div role="option" id="countyHit'+c.id+'" data-fips="'+c.id+'" aria-selected="false">'+esc(c.label)+'<small>'+esc(info)+'</small></div>';
   }).join("")||'<div role="option" aria-disabled="true">No matching county or study hospital. Try a five-digit FIPS code.</div>';
   by("countyStatus").textContent=hits.length?(hits.length>30?"Showing the first 30 of ":"")+fmt(hits.length)+" county matches.":"No matches.";
   results.scrollTop=0;results.hidden=false;query.setAttribute("aria-expanded","true");
   active=-1;query.removeAttribute("aria-activedescendant");
 }
 function choose(id){
   if(!id)return;
   query.value="";close();selectCounty(id);
 }
 query.oninput=suggest;
 query.onclick=()=>{if(results.hidden)suggest()};
 query.onkeydown=e=>{
   if(e.key==="Escape"){e.preventDefault();close();return}
   if(e.key==="ArrowDown"||e.key==="ArrowUp"){
     e.preventDefault();if(results.hidden)suggest();
     if(results.querySelector("[data-fips]"))activate(e.key==="ArrowDown"?active+1:active<0?-1:active-1);
   }
   if(e.key==="Enter"){
     e.preventDefault();if(results.hidden)suggest();
     choose(results.querySelectorAll("[data-fips]")[Math.max(0,active)]?.dataset.fips);
   }
   if(e.key==="Tab")close();
 };
 results.onmousedown=e=>e.preventDefault();
 results.onclick=e=>{const id=e.target.closest("[data-fips]")?.dataset.fips;if(id){query.focus({preventScroll:true});choose(id)}};
 document.addEventListener("pointerdown",e=>{if(!e.target.closest(".county-find"))close()});
 document.addEventListener("focusin",e=>{if(!e.target.closest(".county-find"))close()});
 function selectCounty(id,requested){
   current=choices.find(c=>c.id===id)||choices.find(c=>c.id===DEFAULT);
   series=data.series[current.id].map(vals=>Object.fromEntries(data.fields.map((k,i)=>[k,vals[i]])));
   by("countyCode").textContent="FIPS "+current.id+"    /    "+current.start+"–"+current.end;
   by("countyName").textContent=current.label;
   by("countyCase").hidden=current.id!==DEFAULT;
   selector.replaceChildren(...series.map(r=>new Option(r.year,r.year)));
   const target=series.findIndex(r=>r.year===requested);
   showYear(target<0?series.length-1:target);
   renderHospitals();
 }
 function showYear(i){
   index=i;const selected=series[index],base=series.find(r=>r.year===2014)||series[0];
   selector.value=String(selected.year);by("countyPrev").disabled=i===0;by("countyNext").disabled=i===series.length-1;
   by("countyRates").innerHTML='<span class="visually-hidden">'+selected.year+'</span>'+metrics.map(m=>{
     const value=selected[m.key],ref=base[m.key],diff=value-ref;
     const detail=!numeric(value)?"No estimate for "+selected.year:
       !numeric(ref)?"No estimate for "+base.year:
       selected.year===base.year?"Comparison year":
       Math.abs(diff)<0.001?"Same rate as "+base.year:
       signed(diff,1)+" percentage point"+(Math.abs(Math.abs(diff)-1)<0.001?"":"s")+" vs. "+base.year;
     return '<div class="county-rate"><span class="rate-key">'+swatch(m)+m.name+'</span><strong>'+rate(value)+'</strong><small>'+detail+'</small></div>';
   }).join("");
   by("countyReset").hidden=current.id===DEFAULT&&selected.year===year;
   const params=new URLSearchParams({fips:current.id,year:selected.year});
   try{history.replaceState(null,"","?"+params+location.hash)}catch{}
   renderChart();renderTable();
 }
 by("countyReset").onclick=()=>choose(DEFAULT);
 by("countyPrev").onclick=()=>showYear(index-1);
 by("countyNext").onclick=()=>showYear(index+1);
 selector.onchange=()=>showYear(selector.selectedIndex);

 function renderChart(){
   const w=Math.max(200,plot.clientWidth),h=plot.clientHeight,left=36,right=w-19,top=14,bottom=h-31;
   plot.setAttribute("viewBox","0 0 "+w+" "+h);tip.hidden=true;
   const high=Math.max(0,...series.flatMap(r=>metrics.map(m=>r[m.key])).filter(numeric));
   const step=high<=10?2:high<=25?5:10,ceiling=Math.max(step,Math.ceil(high/step)*step);
   const y=value=>bottom-value/ceiling*(bottom-top);
   const x=i=>left+(right-left)*(series.length===1?0.5:i/(series.length-1));
   marks=series.map((_,i)=>x(i));
   const title=esc(current.label)+" annual rates, "+current.start+" to "+current.end;
   let html='<title id="trendTitle">'+title+'</title><desc id="trendDesc">Percentages for uninsured people under 65, poverty and unemployment. Exact rates follow in the annual table.</desc>';
   if(!series.some(r=>metrics.some(m=>numeric(r[m.key])))){
     plot.innerHTML=html+'<text x="50%" y="50%" text-anchor="middle">No published estimates</text>';
     by("countyHint").textContent="These agencies provide no county rates for this geography.";return;
   }
   for(let v=0;v<=ceiling;v+=step){
     html+='<path d="M'+left+' '+y(v)+'H'+right+'" stroke="#d3daf0"/><text x="'+(left-6)+'" y="'+(y(v)+4)+'" text-anchor="end">'+v+'%</text>';
   }
   const stride=Math.ceil(44/((right-left)/Math.max(1,series.length-1)));
   series.forEach((r,i)=>{
     if(i!==0&&i!==series.length-1&&(i%stride||marks.at(-1)-x(i)<40))return;
     html+='<text x="'+x(i)+'" y="'+(h-8)+'" text-anchor="middle">'+r.year+'</text>';
   });
   html+='<path d="M'+x(index)+' '+top+'V'+bottom+'" stroke="#101b3a" stroke-width="1.5" stroke-dasharray="3 3"/>';
   for(const m of metrics){
     let path="",dots="",connected=false;
     series.forEach((r,i)=>{
       if(!numeric(r[m.key])){connected=false;return}
       const cx=x(i),cy=y(r[m.key]),on=i===index;
       path+=(connected?"L":"M")+cx+" "+cy;connected=true;
       dots+='<circle cx="'+cx+'" cy="'+cy+'" r="'+(on?5.5:2.8)+'" fill="'+m.color+'" stroke="white" stroke-width="'+(on?2:1)+'"/>';
     });
     html+='<path d="'+path+'" fill="none" stroke="'+m.color+'" stroke-dasharray="'+m.dash+'" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>'+dots;
   }
   plot.innerHTML=html+'<line id="countyGuide" y1="'+top+'" y2="'+bottom+'" stroke="#485778" visibility="hidden"/>';
   by("countyHint").textContent=current.end<year?"This county code ends in "+current.end+". Later geographies are kept separate.":"Select a year on the chart or use the year controls.";
 }
 function nearest(e){
   const dx=e.clientX-plot.getBoundingClientRect().left;
   return marks.reduce((best,x,i)=>Math.abs(dx-x)<Math.abs(dx-marks[best])?i:best,0);
 }
 plot.onclick=e=>showYear(nearest(e));
 plot.onpointermove=e=>{
   const guide=by("countyGuide");
   if(e.pointerType==="touch"||!guide)return;
   const i=nearest(e),r=series[i],x=marks[i];
   guide.setAttribute("x1",x);guide.setAttribute("x2",x);guide.setAttribute("visibility","visible");
   tip.innerHTML="<strong>"+r.year+"</strong>"+metrics.map(m=>"<p>"+m.name+"<b>"+rate(r[m.key])+"</b></p>").join("");
   tip.style.left=x>plot.clientWidth/2?"0":"auto";tip.style.right=x>plot.clientWidth/2?"auto":"0";tip.hidden=false;
 };
 plot.onpointerleave=()=>{tip.hidden=true;by("countyGuide")?.setAttribute("visibility","hidden")};
 new ResizeObserver(renderChart).observe(plot);
 function renderTable(){
   const record=v=>numeric(v)?fmt(v):"—";
   by("countyTable").innerHTML='<caption>'+esc(current.label)+' · Percentages and source rows</caption><thead><tr>'+
     ["Year","Uninsured under 65","Margin of error","Poverty","Poverty interval","Unemployment","SAHIE row","SAIPE line","ERS row"].map(h=>'<th scope="col">'+h+'</th>').join("")+
     '</tr></thead><tbody>'+series.map((r,i)=>{
       const margin=!numeric(r.uninsured_moe)?"—":r.uninsured_moe===0?"&lt;0.1 pt":"±"+r.uninsured_moe.toFixed(1)+" pts";
       const interval=numeric(r.poverty_lower)?rate(r.poverty_lower)+" to "+rate(r.poverty_upper):"—";
       return '<tr class="'+(i===index?"current":"")+'"><th scope="row">'+r.year+'</th>'+
         [rate(r.uninsured_pct),margin,rate(r.poverty_pct),interval,rate(r.unemployment_pct),record(r.sahie_record),record(r.saipe_record),record(r.laus_record)].map(v=>'<td>'+v+'</td>').join("")+'</tr>';
     }).join("")+'</tbody>';
 }

 function renderHospitals(){
   const matched=current.hospitals,n=matched.length;
   by("countyJump").textContent=n+" study hospital"+(n===1?"":"s")+" in 2024";
   by("countyHospitalTitle").textContent=current.label;
   by("countyHospitalText").textContent=n?
     "The percentages show net community benefit as a share of the filing organization’s expenses. Each Form 990 period matches the hospital’s financial report.":
     current.end<year?"This county code had no 2024 estimates, so it could not enter the study.":
     "No hospital in the matched study sample reports this county. Other hospitals may serve its residents.";
   by("countyHospitals").innerHTML=matched.slice().sort((a,b)=>a.hospital.localeCompare(b.hospital)).map(h=>{
      const financial=h.kind?'<a href="index.html?year=2024&amp;state='+h.state+'&amp;type='+h.kind+'&amp;q='+h.ccn+'#hospitals">CMS report '+h.report+'</a>':"";
      return '<article class="county-hospital"><div><h3>'+esc(h.hospital)+'</h3><p class="small">CCN '+h.ccn+' · '+h.begin+' to '+h.end+'</p>'+
        '<div class="toolbar"><a href="mission.html?filing='+encodeURIComponent(h.oid)+'#results">Form 990</a>'+financial+
        '<a href="history.html?ccn='+h.ccn+'">Ownership</a></div></div><div><strong>'+rate(h.benefit,2)+'</strong><small>of expenses</small></div></article>';
   }).join("")+(!n?'<a href="community.html?fips=06037#explorer">Explore Los Angeles County instead →</a>':"");
 }
 function renderStudy(){
   const estimates=data.results,total=data.hospitals.length,matched=data.matched;
   const max=Math.max(1,...estimates.flatMap(r=>[Math.abs(r.lo),Math.abs(r.hi)]).filter(numeric).map(Math.ceil));
   const pos=v=>50+50*v/max;
   const title=r=>metrics.find(m=>m.key===r.key).name;
   const step=r=>"+"+r.step+" percentage point"+(r.step===1?"":"s");
   const ci=r=>numeric(r.lo)?signed(r.lo)+" to "+signed(r.hi):"Withheld";
   const crosses=estimates.every(r=>numeric(r.lo)&&r.lo<=0&&r.hi>=0);
   by("countyConclusion").textContent="We matched "+matched+" of "+total+" hospitals to "+groups.size+" counties or equivalents. "+
     (crosses?"None of the three adjusted comparisons showed a clear relationship. Each 95% confidence interval spans zero.":"The estimates below compare otherwise similar hospitals in counties with different rates.");
   by("countyModels").innerHTML='<div class="county-forest"><div class="model-line model-axis"><span>County rate increase</span><span>Difference in community benefit share</span><div>Estimate and 95% interval</div></div>'+
     estimates.map(r=>'<div class="model-line"><div><strong>'+title(r)+'</strong><small>'+step(r)+'</small></div>'+
       '<div class="model-track" aria-hidden="true">'+(numeric(r.beta)?'<i style="left:'+pos(r.lo)+'%;width:'+(pos(r.hi)-pos(r.lo))+'%"></i><b style="left:'+pos(r.beta)+'%"></b>':"")+'</div>'+
       '<div><strong>'+signed(r.beta)+'</strong><small>'+ci(r)+'</small></div></div>').join("")+
     '<div class="model-line model-axis"><span></span><div class="model-scale" style="position:relative" aria-hidden="true"><span>−'+max+'</span><span>0</span><span>+'+max+'</span></div></div>'+
     '<p class="small">Each dot shows the adjusted difference in community benefit as a share of expenses, in percentage points. The horizontal line shows the 95% confidence interval. The vertical mark indicates no difference.</p></div>';
   const reasons=new Map();
   for(const h of data.hospitals)if(!h.fips)reasons.set(h.reason,(reasons.get(h.reason)||0)+1);
   const explanations={missing_county:"no county reported",no_exact_county:"no exact county match",ambiguous_county:"ambiguous county name",legacy_ct_county:"former Connecticut county",outside_county_universe:"outside Census coverage"};
   const exclusions=[...reasons].sort((a,b)=>b[1]-a[1]).map(([k,n])=>n+" with "+(explanations[k]||"an unresolved county"));
   const all=data.counts.annual[year];
   by("countyCoverage").innerHTML='<p>We started with '+total+' eligible pairs in the <a href="study.html">2024 hospital study</a>. Each ties one Form 990 hospital listing to one Medicare report covering the same period. The reported state, county name and CMS file year had to identify a single county code. We excluded '+(total-matched)+' hospitals ('+exclusions.join(", ")+').</p>'+
     '<p>Across the full FY 2024 cost report file, '+fmt(all.matched)+' of '+fmt(all.reports)+' reports had an unambiguous county. The financial periods can extend into 2025. The county estimates cover calendar 2024.</p>'+
     '<p>Changing the county updates the local profile. The year control applies to the rates alone. These exploratory comparisons use all matched 2024 hospitals, equally weighted.</p>';
   by("countyMethods").innerHTML='<p>We used three separate linear regressions. Each compares the expense share on Schedule H, Part I, line 7k for the county rate increase shown, holding log₂ bed count, rural status, critical access status and Census region fixed.</p>'+
     '<p>Shared counties, hospital systems and recurring leadership records can connect hospitals. We group connected records for cluster-robust standard errors. Each interval uses a two-sided 95% t reference. Holm adjustment applies to the three p-values. We withhold estimates with fewer than 30 groups.</p>'+
     '<div class="scroll-table" tabindex="0" role="region" aria-label="Regression results"><table><caption>Adjusted differences in percentage points</caption><thead><tr>'+
     ["County rate","Increase","Hospitals","Groups","Estimate","Std. error","95% interval","p","Holm p"].map(h=>'<th scope="col">'+h+'</th>').join("")+
     '</tr></thead><tbody>'+estimates.map(r=>'<tr><th scope="row">'+title(r)+'</th>'+
       [step(r),r.n,r.g,signed(r.beta,3),numeric(r.se)?r.se.toFixed(3):"—",ci(r),pv(r.p),pv(r.adj)].map(v=>'<td>'+v+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>'+
     '<p>Patient mix, local prices, teaching roles and reporting practices can differ across hospitals. The linked sample excludes many organizations and may tell a different story from all hospitals nationally.</p>';
   by("countyVersion").textContent="Local release "+data.id+" · "+fmt(data.counts.county_years)+" county-years · "+fmt(choices.length)+" distinct county codes";
 }
 renderStudy();selectCounty(url.get("fips"),Number(url.get("year")));
})();
