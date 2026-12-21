"use strict";
(()=>{
 const d=window.POA_DEMPSEY;
 if(d?.id!=="c550220e2d0e8631"){
  by("main").innerHTML="<h1>Dempsey evidence unavailable</h1><p>Check the selected files before using the comparison.</p>";
  return;
 }
 const {ohs,mac,rates,checks}=d,reports=ohs.reports;
 const money=n=>(n<0?"−":"")+"$"+fmt(Math.abs(n));
 const sources=new Map(d.sources.map(x=>[x.id,x.url]));
 for(const el of document.querySelectorAll("[data-ref]")){
  const {ref,pageNo}=el.dataset;
  el.href=sources.get(ref)+(pageNo?"#page="+pageNo:"");
 }
 by("iVersion").textContent="Local edition "+d.id+" · "+d.sources.length+" additional sources · National screen "+d.parent;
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

 select("filingStage",0,i=>{
  const gap=i?ohs.latest_gap:ohs.as_filed_gap;
  const label=gap>0?"Above both neighbors combined":"Below both neighbors combined";
  const values=reports.slice(1).map(r=>["June "+r.fy,money((i?r.latest:r).line4)]);
  const note=i?"Two revised reports and one still at its original amount.":"Three original reports pass the consistency check.";
  by("pensionTest").innerHTML=hero(label,money(Math.abs(gap)),note)+list(values)+
   '<p class="iSmall">'+(i?"If earlier years stay fixed, a following-year amount of "+money(checks.following_threshold)+
   " would close the gap. This threshold makes no assumption about a future revision.":"The earlier reports were later revised. Passing the test cannot establish that the amounts were correct.")+"</p>";
 });
 by("filingHistory").innerHTML=table(["June end","As filed","Later file","Change"],reports.map(r=>[
  '<a href="'+esc(sources.get("mcr"+r.fy.toString().slice(-2)))+"#page="+r.pages[1]+'">'+r.fy+'</a>',
  money(r.line4),money(r.latest.line4),money(r.change.line4)]));
 select("floorStage",0,i=>{
  const a=[rates.filed,rates.benefit_only,rates.revised][i];
  by("floorCalc").innerHTML=hero(i===2?"Published floor":"Modeled floor",a.floor,
    ["Original wage and hour inputs under final rules.","Keep the final hours and salaries. Restore only the original benefit total.","Recomputed from the final wage inputs."][i])+
   list([["Benefits",money(a.benefits)],["Adjusted hours",fmt(a.hours)],["Hourly wage","$"+a.ahw],
     ["Standard operating difference from published",money(i===2?0:-Math.round(rates.all.cents/100))]]);
 });
 by("pufCheck").innerHTML=table(["Index year","File","Row","Benefits","Wages"],d.puf.map(r=>[
   r.fy,r.revised?"Final basis":"Preliminary",r.row,money(r.benefits),money(r.wages)]));
 const {Q,WI,WJ}=d.moves;
 by("moves").innerHTML=list([["Q · Retirement across "+Q.rows+" cost centers",money(Q.totals[1])],
   ["WI · Net salary change",money(WI.totals[0]-WI.totals[2])],["WJ · Salary transfers",money(WJ.totals[0])]]);
 const a=d.state.years["2025"];
 by("agency").innerHTML=list([["Dempsey · 401(k) line",money(reports[3].line1)],
   ["UConn Health · Positive ARP entries",money(Math.round(a.arp_positive_cents/100))],
   ["Difference in reporting scope",money(Math.round(checks.excess_over_agency_arp_cents/100))]]);
 by("reviewCounts").innerHTML=hero("John Dempsey Hospital","Included twice","CCN 070036 · S-3 row "+mac.s3[0].row+" in both releases")+
   table(["Release","Included","Excluded","Dempsey benefits"],mac.s3.map((v,i)=>[
    i?"April 2026":"January 2026",fmt(v.active),v.deleted,money(v.benefits)]))+
   list([["Returned to the calculation",mac.review.restored.length],["Newly excluded",mac.review.removed.length]]);
})();
