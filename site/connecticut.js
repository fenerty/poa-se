"use strict";
(()=>{
 const d=window.POA_CT;
 if(d?.id!=="e5520d7a1f285ae9"){
  by("main").innerHTML="<h1>Connecticut evidence unavailable</h1><p>Verify the selected files before using this comparison.</p>";
  return;
 }
 const {case:c,state:s,replay:r,controls:o}=d,b=c.bridge;
 const money=n=>(n<0?"−":"")+"$"+fmt(Math.abs(n));
 const num=n=>n.toFixed(7).replace("-","−");
 const urlFor=new Map(d.sources.map(v=>[v.id,v.url]));
 for(const a of document.querySelectorAll("[data-ref]")){
  const v=a.dataset,u=urlFor.get(v.ref);
  a.href=v.line?u.replace("raw.githubusercontent.com","github.com").replace("perfRDD/","perfRDD/blob/")+"#L"+v.line:
    u+(v.pageNo?"#page="+v.pageNo:"");
 }
 by("iVersion").textContent="Local edition "+d.id+" · "+d.sources.length+" source records · Wage investigation "+d.parent;
 const list=rows=>"<dl>"+rows.map(([k,v])=>"<div><dt>"+k+"</dt><dd>"+v+"</dd></div>").join("")+"</dl>";
 const hero=(label,n,note)=>'<div class="iHero"><span>'+label+'</span><strong>'+n+'</strong><p>'+note+'</p></div>';
 const table=(labels,rows)=>'<div class="iScroll"><table role="table"><thead role="rowgroup"><tr role="row">'+
  labels.map(k=>'<th scope="col" role="columnheader">'+k+'</th>').join("")+'</tr></thead><tbody role="rowgroup">'+
  rows.map(([k,...v])=>'<tr role="row"><th scope="row" role="rowheader" data-label="'+labels[0]+'">'+k+'</th>'+
   v.map((x,i)=>'<td role="cell" data-label="'+labels[i+1]+'">'+x+'</td>').join("")+'</tr>').join("")+
  '</tbody></table></div>';
 function select(id,initial,render){
  const buttons=[...by(id).querySelectorAll("button")];
  function change(i){
   buttons.forEach((v,n)=>v.setAttribute("aria-pressed",String(i===n)));
   render(i);
  }
  buttons.forEach((v,i)=>v.addEventListener("click",()=>change(i)));
  change(initial);
 }
 select("ctFiling",1,i=>{
  const a=c.reports[i],k=a.cells;
  by("ctLedger").innerHTML=hero("Wage-related costs · Part III, line 5",money(k.IIIWG5[0]),
   "Report "+a.report+" · Processed "+a.processed)+list([
    ["State retirement on A-8-1",money(a.state_retirement[0])],
    ["401(k) employer contributions",k.IVWG1?money(k.IVWG1[0]):"Blank"],
    ["Qualified pension cost",money(k.IVWG4[0])],
    ["Part IV total",money(k.IVWG24[0])],
    ["Less exclusions",money(k.IIIWG5[0]-k.IVWG24[0])]]);
 });
 by("ctBridge").innerHTML=list([["New 401(k) entry",money(b.retirement)],["Pension increase",money(b.pension)],
  ["Gross change",money(b.gross)],...Object.entries(b.offsets).map(([key,v])=>["Effect of Part II line "+key.slice(4),money(-v)]),
  ["Net change",money(b.net)]]);
 by("ctAudit").innerHTML=list([["Pension increase × 3",money(3*b.pension)],["Other retirement entry",money(b.retirement)]])+
  hero("Implied annual amount",money(b.implied),"The university reported $98.2 million.")+
  list([["Medicare A-8-1, both versions",money(c.reports[0].state_retirement[0])],["Difference",money(s.difference)]]);
 by("ctNext").innerHTML=table(["Hospital year","A-8-1","401(k) line","Pension line"],[c.reports[1],c.next_year].map((x,i)=>
  [2024+i,money(x.state_retirement[0]),money(x.cells.IVWG1[0]),money(x.cells.IVWG4[0])]));
 select("ctRate",1,i=>{
  const m=i?c.revised:c.scenario;
  by("ctPrice").innerHTML=hero("Connecticut wage benchmark",m.floor,i?"Reproduces the corrected floor.":"Replaces one input in the final calculation.")+
   list([["Wage-related costs",money(m.benefits)],["Adjusted wages",money(Math.round(m.adjusted_cents/100))],
    ["Paid hours after adjustments",fmt(m.hours)],["Average hourly wage","$"+m.ahw],["National average","$"+c.factors.national]]);
 });
 by("ctHistory").innerHTML=table(["Release","S-3 row","Wage-related costs"],c.history.map((x,i)=>
  [["Preliminary","January","Proposal","April","Final","Correction"][i],x.row,money(x.benefits)]));
 select("ctStudy",0,i=>{
  const m=[r.before,r.after,r.held][i];
  by("ctEstimate").innerHTML=hero("Estimated change in log hourly wage",num(m.slope),
   ["Reproduces the published estimate at four decimals.","Corrected wages with all filters reapplied.",
    "Corrected wages for the original hospital-years."][i])+
   list([["Hospital-years",fmt(m.rows)],["Hospitals",fmt(m.providers)],["Receiving the adjustment",fmt(m.dosed)],
    ["Standard error",num(m.se)],["95% interval",m.ci95.map(v=>v.toFixed(6).replace("-","−")).join(" to ")]]);
 });
 by("ctYears").innerHTML=table(["Fiscal year","Table 2 IDs","Matched impact rows"],r.editions.map(x=>
  [x.year,fmt(x.table),x.joined?fmt(x.joined):"Wages only"]));
 const index=n=>(n/10000).toFixed(4);
 by("ctOhio").innerHTML=hero("Increase in the index after correction",
  ((o.revised-o.before)/(o.original-o.before)).toFixed(2)+"×","Relative to the increase projected in September.")+
  list([["FY2026 index",index(o.before)],["Original FY2027",index(o.original)],["Corrected FY2027",index(o.revised)],
   ["Increase, original",index(o.original-o.before)],["Increase, corrected",index(o.revised-o.before)]]);
})();
