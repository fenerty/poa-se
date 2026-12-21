"use strict";
(()=>{
 const w=window.POA_WAGE;
 if(!w||w.id!=="31e0448547562ee3"){
  by("main").innerHTML="<h1>Wage evidence unavailable</h1><p>Check the selected wage edition before interpreting the comparisons.</p>";
  return;
 }
 const {case:c,oh,versions:v,floor:f}=w;
 const sources=new Map(w.sources.map(s=>[s.id,s]));
 const ref=id=>esc(sources.get(id).url);
 document.querySelectorAll("[data-ref]").forEach(a=>{a.href=sources.get(a.dataset.ref).url;});
 by("iVersion").textContent="Local wage edition "+w.id+" · "+w.sources.length+" source records · Payment edition "+w.parent;
 const money=(d,n=0)=>"$"+Number(d).toLocaleString("en-US",{minimumFractionDigits:n,maximumFractionDigits:n});
 const idx=n=>n===null?"Missing":(n/10000).toFixed(4);
 const table=(headers,rows)=>'<div class="iScroll" tabindex="0"><table><thead><tr>'+
  headers.map(s=>'<th scope="col">'+esc(s)+'</th>').join("")+'</tr></thead><tbody>'+
  rows.map(row=>'<tr><th scope="row">'+row[0]+'</th>'+row.slice(1).map(s=>'<td>'+s+'</td>').join("")+'</tr>').join("")+
  '</tbody></table></div>';
 const list=rows=>"<dl>"+rows.map(([k,x])=>"<div><dt>"+k+"</dt><dd>"+x+"</dd></div>").join("")+"</dl>";
 const hero=(label,n,note)=>'<div class="iHero"><span>'+label+'</span><strong>'+n+'</strong><p>'+note+'</p></div>';
 const group=(id,initial,render)=>{
  const buttons=[...by(id).querySelectorAll("button")];
  function select(i){
   buttons.forEach((b,j)=>b.setAttribute("aria-pressed",String(i===j)));
   render(i);
  }
  buttons.forEach((b,i)=>b.addEventListener("click",()=>select(i)));
  select(initial);
 };
 const hospitals=["John Dempsey","Nantucket Cottage","Mary Hitchcock"];
 if(by("singles")){
  const ma=w.precedents.nantucket;
  const az=window.POA_RETIREMENT;
  if(az?.id==="68a148f5c052b4fc"){
   const a=az.audits.az,r=a.replay;
   by("azSplit").innerHTML=hero("Independent reconstruction",money(r.total.base),
    "Arizona’s index would have risen from "+a.published.corrected.index+" to "+a.counterfactual_index+".")+
    '<div class="iSlope"><div><span>At the other 53 hospitals</span><strong>'+r.elsewhere_pct+
    '%</strong></div><div class="iRail" style="background:var(--accent)"><i style="width:'+r.elsewhere_pct+'%"></i></div></div>'+
    list([["St. Joseph’s",money(r.st_joseph.base)],["Other 53 hospitals",money(r.elsewhere.base)],
     ["Of those, 45 urban hospitals",money(r.urban.base)]]);
  }else by("azSplit").textContent="Arizona evidence unavailable. Check the local edition.";
  by("singles").innerHTML=table(["State","Hospital","Floor","At floor"],f.singles.map((r,i)=>
   [r.state,hospitals[i],r.floor.toFixed(4),r.numeric_matching+" / "+r.numeric]));
  by("mass").innerHTML=table(["Area","Hospitals","OIG estimate"],ma.areas.map(r=>
   [esc(r.name),r.hospitals,money(r.estimate)]).concat([["Total",ma.other_hospitals,money(ma.other_estimate)]]));
  return;
 }
 group("payroll",1,i=>{
  const x=i?c.after:c.before;
  by("hourly").innerHTML=hero("Average hourly wage after adjustments",money(x.ahw,2),
   i?"Up "+percent(x.ahw/c.before.ahw-1)+" with nearly the same payroll.":"The original rule spread wages over too many hours.")+
   list([["Payroll hours on line 1",fmt(+c.history[i+4].hours)],["Adjusted hours",fmt(x.provider_hours)],
    ["Adjusted wages",money(x.provider_wages)],["North Carolina floor",x.rural_index],["Wilkes payment index",x.charlotte_reclass]]);
 });
 by("history").innerHTML=table(["Payroll file","Line 1 hours"],c.history.map((r,i)=>
  ['<a href="'+ref(r.id)+'">'+["Preliminary","January","Proposed","April","Original","Corrected"][i]+'</a>',fmt(+r.hours)]));
 const states=[["34","NC","North Carolina"],["41","RI","Rhode Island"],["09","DC","District of Columbia"],
               ["08","DE","Delaware"],["42","SC","South Carolina"],["44","TN","Tennessee"]];
 const groups=states.map(([code])=>c.changes.filter(x=>x.ccn.startsWith(code)));
 by("states").innerHTML=states.map(([,abbr],i)=>'<button>'+abbr+' · '+groups[i].length+'</button>').join("");
 group("states",0,i=>{
  const records=groups[i], changes=new Map();
  for(const x of records){
   const k=x.before+" → "+x.after;
   changes.set(k,(changes.get(k)||0)+1);
  }
  by("roster").innerHTML=hero(states[i][2],records.length+(i===0?" of "+c.nc:""),
   "Providers with a higher published index.")+list([...changes].map(([k,n])=>[k,n]));
  by("changed").innerHTML=table(["Provider","Before","After","Row"],records.map(x=>
   [x.ccn+"<small>"+esc(x.county)+"</small>",x.before,x.after,x.new_row]));
 });
 function amounts(data,isOhio){
  return table(["Provider","Cases","Mix","Change"],data.records.map(r=>{
   const name=r.ccn+"<small>"+esc(r.name)+"</small>";
   if(r.reason)return [name,"—","—",r.reason==="no_impact"?"No volume":"Terminated"];
   const total=(isOhio?r.isolated_cents:r.effect)/100;
   return [name+(r.hospital_specific?"<small>Special rate</small>":""),fmt(+r.cases),r.case_mix,
      isOhio&&r.ccn==="360068"?"Excluded":money(total)];
  }));
 }
 by("ncModel").innerHTML=amounts(w.nc,false);
 by("ohRows").innerHTML=amounts(oh.impact,true);
 const s=c.snf;
 by("nursing").innerHTML=table(["Component","Urban","Rural"],["Physical therapy","Occupational therapy","Speech therapy",
  "Nursing","Non-therapy ancillary","Non-case-mix"].map((label,j)=>[label,...["urban","rural"].map(place=>{
   const a=s.before[place][j],b=s.after[place][j];
   return money(a/100,2)+"<small>"+(a===b?"Unchanged":"→ "+money(b/100,2))+"</small>";
  })]));
 group("toledo",0,i=>{
  const state=f.cn.states.find(r=>r.state==="OH"), m=i?state:oh.compare;
  by("ohModel").innerHTML=hero("Reconstructed Ohio minimum",m.floor.toFixed(4),i?
   "The corrected group excludes Toledo.":"Only Toledo has been added back.")+list([
    ["Providers in group",m.n],["Payroll hours",fmt(oh.active_hours+(i?0:oh.toledo_hours))],
    ["Average wage",money(m.ahw,2)],["National wage",money(f.cn.national,2)],
    ["Index before national multiplier",m.index.toFixed(4)],["National multiplier",f.cn.factor],
    ["Change for 50 peers vs. including Toledo",i?"+"+money(oh.peers.cents/100):"$0"]]);
 });
 by("formatsTable").innerHTML=table(["Provider","Text","Excel","Impact"],v.examples.map(r=>
  [r.ccn+"<small>"+({"360068":"Toledo","250078":"Forrest General","360180":"Cleveland Clinic"})[r.ccn]+"</small>",
   idx(r.prior),idx(r.rate),r.impact]));
 by("largeChanges").innerHTML=table(["Provider","Original row","Text","Revised row","Excel"],v.large.map(r=>
  [r.ccn,r.original_row,idx(r.prior),r.corrected_row,idx(r.corrected)]));
 by("hashes").innerHTML=Object.entries(v.hashes).map(([k,h])=>"<p>Table "+k+" · SHA-256 for both versions</p><code>"+h+"</code>").join("");
 group("single",0,i=>{
  const x=f.singles[i];
  by("floorGroup").innerHTML=hero(hospitals[i]+" · "+x.ccn,x.floor.toFixed(4),
    x.numeric_matching+" of "+x.numeric+" numeric providers match the floor.")+
    table(["Eligible group","Records","Hourly wage"],x.variants.map((r,j)=>
     [["Rural group","Excluding outbound","Including inbound"][j],r.n,money(r.ahw,2)]))+
    '<p class="iSmall">Of '+x.members.length+' rural or rural-designated records, '+x.outbound.length+
    ' were classified elsewhere for payment. The remaining hospital set the highest average. Group counts overlap.</p>';
 });
 by("ctRows").innerHTML=table(["Medicare release","Wage-related costs"],w.ct.history.map((r,i)=>
  ['<a href="'+ref(r.source)+'">'+["Preliminary","Proposal","Corrected"][i]+'</a>',money(r.benefits)]));
})();
