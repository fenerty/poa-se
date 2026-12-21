"use strict";
(()=>{
 const d=window.POA_RETIREMENT;
 if(d?.id!=="68a148f5c052b4fc"){
  by("main").innerHTML="<h1>Retirement evidence unavailable</h1><p>Verify the selected files before using these comparisons.</p>";
  return;
 }
 const {screen:s,ct,maine:m}=d,az=d.audits.az,r=az.replay;
 const money=n=>n==null?"—":(n<0?"−":"")+"$"+fmt(Math.abs(n));
 const cents=n=>money(Math.round(n/100));
 const rate=n=>(n/10000).toFixed(4);
 const pct=(a,b)=>(100*a/b).toFixed(2)+"%";
 const urls=new Map(d.sources.map(v=>[v.id,v.url]));
 for(const a of document.querySelectorAll("[data-ref]")){
  const v=a.dataset;
  a.href=urls.get(v.ref)+(v.pageNo?"#page="+v.pageNo:"");
 }
 by("iVersion").textContent="Local edition "+d.id+" · "+d.sources.length+" additional sources · Connecticut "+d.parent;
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

 select("azGroup",2,i=>{
  const a=[r.total,r.st_joseph,r.elsewhere,r.urban][i];
  const portion=(100*Number(a.weighted_cases)/Number(r.total.weighted_cases)).toFixed(1);
  by("azImpact").innerHTML=hero(["All affected hospitals","Filing hospital","Outside St. Joseph’s","Urban floor recipients"][i],
   money(a.base),portion+"% of the modeled total · "+fmt(a.cases)+" Medicare cases")+
   '<div class="iRail"><i style="width:'+portion+'%"></i></div>'+
   list([["Corrected index",az.published.corrected.index],["With all four errors",az.counterfactual_index],
         ["Operating amount",money(a.operating)],["Capital amount",money(a.capital)]]);
 });
 // Use the correction notice rows for the worked example, not the earlier Impact copy.
 const pub=az.published,st=r.inputs[pub.ccn],high=az.counterfactual_index,low=pub.corrected.index;
 const weighted=st.cases*Number(st.tacmiv36);
 const operating=r.labor_rate*(high-low),capital=r.capital_rate*(high**r.gaf_exponent-low**r.gaf_exponent);
 const fixed=(n,digits)=>Number(n).toLocaleString("en-US",{minimumFractionDigits:digits,maximumFractionDigits:digits});
 const power=index=>index+"<sup>"+r.gaf_exponent+"</sup>";
 by("azExample").innerHTML='<p class="iSmall">Provider '+pub.ccn+" · Table 2 row "+st.table2_row+" · Impact row "+st.impact_row+"</p>"+
  list([["Cases × case mix<small>Bills × TACMIV36</small>",fmt(st.cases)+" × "+st.tacmiv36],
   ["Weighted cases",fixed(weighted,4)],
   ["Operating per weighted case<small>$"+fixed(r.labor_rate,2)+" × ("+high+" − "+low+")</small>","$"+fixed(operating,6)],
   ["Capital per weighted case<small>$"+fixed(r.capital_rate,2)+" × ("+power(high)+" − "+power(low)+")</small>","$"+fixed(capital,6)],
   ["Operating increase",money(Math.round(weighted*operating))],["Capital increase",money(Math.round(weighted*capital))],
   ["Combined increase",money(Math.round(weighted*(operating+capital)))]]);
 by("azTotal").innerHTML=list([["Medicare cases",fmt(r.total.cases)],["Weighted cases",fixed(r.total.weighted_cases,4)],
  ["Increase per weighted case","$"+fixed(operating+capital,6)],["Estimated increase",money(r.total.base)]]);
 by("azRows").innerHTML=table(["Provider","Group","Cases","Case mix","Table 2 row","Impact row"],
  Object.entries(r.inputs).map(([k,v])=>[k,az.published.urban_floor_ccns.includes(k)?"Urban":
   az.published.redesignated_rural_ccns.includes(k)?"Redesignated":"Rural",fmt(v.cases),v.tacmiv36,v.table2_row,v.impact_row]));
 select("screenChoice",0,i=>{
  const group=[s.revisions,s.movements,s.windows][i],a=group.national,b=group.member;
  const hits=[a.large,a.switches,a.peaks][i],n=i===2?a.positive:a.n;
  const notes=[
   "Compare April 2025 and October 2026 releases for the same reporting periods. At least $1 million moves each way between line 4 and lines 1–3 combined.",
   "Consecutive years where qualified pension cost fell by at least $1 million and the 401(k) line rose by at least $1 million. Unreported cells count as zero for this test.",
   "All three pension amounts must be positive. The middle amount exceeds the sum of the two neighbors by more than $2."
  ];
  const stats=[
   [["Any qualified pension revision",a.changed],["Opposing changes of any size",a.opposing],["Exact offsets in retirement costs",a.exact_swap],["Large shifts in floor groups",b.large+" of "+b.n]],
   [["Distinct providers with this pattern",a.switch_providers],["Pension amount still positive",a.staying],["Largest 401(k) increase","John Dempsey"]],
   [["Distinct providers tested",fmt(s.windows.national.positive_ccns)],["Gaps of $1 million or more",a.large],["Flags in FY2027 floor groups",b.peaks+" of "+b.positive],["Large gaps in those groups",b.large]]
  ];
  by("screenResult").innerHTML=hero(pct(hits,n)+" of eligible comparisons",fmt(hits)+" of "+fmt(n),notes[i])+list(stats[i])+
   '<p class="iSmall">These are review counts. The tests overlap and cannot be added. <a href="#records">Inspect filings ↓</a></p>';
 });
 select("meChoice",1,i=>{
  const a=s.ledger[["e766073","827392","844101"][i]];
  by("meFiling").innerHTML=hero("Wage-related costs · Part III, line 5",money(a.benefits),
   "Report "+a.report+" · Processed "+a.processed)+list([["401(k) line",money(a.dc)],["Nonqualified pension",money(a.nonqualified)],
    ["Qualified pension",money(a.pension)],["Part IV subtotal",money(a.subtotal)]]);
 });
 by("mePlan").innerHTML=table(["Year ended September","Plan deposits","Three-year mean"],
  Object.entries(m.fiscal_cash).map(([k,v])=>[k,money(v),m.rolling[k]?money(Math.round(Number(m.rolling[k].mean))):"—"]));
 const peak=s.peaks.find(p=>p.ccn==="070036");
 by("ctPensions").innerHTML=[peak.prev,peak.report,peak.following].map(k=>{
  const a=s.ledger[k];
  return '<div class="iSlope"><div><span>June '+a.finish.slice(0,4)+'</span><strong>'+money(a.pension)+
   '</strong></div><div class="iRail"><i style="width:'+(100*a.pension/peak.pension)+'%"></i></div></div>';
 }).join("")+list([["2023 and 2025 combined",money(peak.p0+peak.p2)],["2024 above that sum",money(peak.excess)]]);
 select("priceChoice",1,i=>{
  const x=i===2?ct:ct.threshold;
  by("ctExposure").innerHTML=hero("Modeled reduction · Standard operating amount",cents(i?x.all.cents:0),
   ["Moving costs between eligible lines leaves the total and allocation unchanged.",
    "Only the 2024 pension amount falls, just enough to equal 2023 and 2025 combined. I held all other lines and exclusions fixed.",
    "I restored the earlier benefit total. The $37.3 million change includes two retirement lines and three adjustments."][i])+
   list([["Change in eligible benefits",money(i?-x.decrease:0)],["Published floor",rate(x.published)],
    ["Scenario floor",rate(i?x.floor:x.published)],["At the other 25 hospitals",cents(i?x.peers.cents:0)],
    ["Excluding three hospital-specific rates",cents(i?x.no_hsp.cents:0)]]);
  by("ctHospitals").innerHTML=table(["Hospital","Index","Reduction","Cases","Case mix","Impact row"],
   x.records.map(v=>[esc(v.name)+"<small>"+v.ccn+(v.hospital_specific?" · Special rate":"")+"</small>",
    rate(i?v.before:x.published),cents(i?v.effect:0),v.cases,v.case_mix,v.impact_row]));
 });
 const pay=d.payroll;
 by("payrollCheck").innerHTML=hero("401(k) line as a share of salary",pct(pay.line1,pay.salary),
  "FY2025 report "+pay.report+" · State payment matched on A-8-1")+
  list([["Reported salaries",money(pay.salary)],["Audited salaries",money(pay.audited)],
   ["All salaries at 7%",cents(pay.all_salary_cents)],["Reported on line 1",money(pay.line1)],
   ["Payroll required at 7%",money(pay.required_salary)]]);
 const groups=new Map(s.cohort.map(a=>[a.report,a]));
 let chosen=0;
 function render(){
  const i=chosen,base=x=>i===1?x.prev:x.report;
  const all=[s.shifted.filter(x=>x.large),s.switches,s.peaks.filter(x=>x.strict&&x.excess>2)][i];
  const rows=all.filter(x=>!by("poolOnly").checked||groups.has(base(x)));
  by("recordCount").textContent=fmt(rows.length)+" of "+fmt(all.length)+" comparisons · "+
    ["Opposing revisions of at least $1 million each","Pension down and 401(k) line up by at least $1 million each","Three positive years with a gap above $2"][i];
  const holder=by("recordTable");
  holder.innerHTML='<label class="iSelect">Hospital · fiscal end · benchmark group<select id="hospitalChoice"></select></label>';
  const pick=by("hospitalChoice");
  rows.forEach((v,j)=>{
   const pool=groups.get(base(v));
   pick.add(new Option(v.name+" · "+s.ledger[v.report].finish+(pool?" · "+pool.pool+" group of "+pool.contributors:""),String(j)));
  });
  function show(){
   const v=rows[pick.selectedIndex],pool=groups.get(base(v));
   const keys=[i===0?"e"+v.prev:v.prev,v.report,...(i===2?[v.following]:[])];
   const change=i===2?"Middle year gap "+money(v.excess):"Qualified pension change "+money(v.pension_delta)+
    (i?" · 401(k) change "+money(v.delta1):" · Other retirement change "+money(v.other_delta)+" · Benefit change "+money(v.benefit_delta));
   const info=pool?pool.pool+" · "+pool.contributors+" in group · S-3 wage file row "+pool.s3_row+
    (pool.aligned?" · Both totals agree":" · Wage totals differ")+(pool.frontier?" · Before frontier adjustment":""):
     "No match to a winning FY2027 rural group for the reference period";
   const cell=(a,k,n)=>money(a[k])+(a["row"+n]?'<small>Row '+a["row"+n]+'</small>':"");
   by("filing").innerHTML='<p><strong>'+esc(v.name)+" · "+v.ccn+"</strong><br>"+change+'</p><p class="iSmall">'+info+"</p>"+
    table(["Report","Fiscal end","401(k)","Annuities","Nonqualified","Qualified","IV subtotal","III benefits"],keys.map(key=>{
     const a=s.ledger[key];
     return [a.report+"<small>"+(a.vintage==="early"?"Early":"Latest")+" · RPT "+a.rpt_row+"</small>",a.finish+"<small>Archive "+a.year+"</small>",
        cell(a,"dc",1),cell(a,"annuity",2),cell(a,"nonqualified",3),cell(a,"pension",4),cell(a,"subtotal",24),cell(a,"benefits",5)];
    }));
  }
  pick.addEventListener("change",show);
  show();
 }
 by("poolOnly").addEventListener("change",render);
 select("lookupChoice",0,i=>{chosen=i;render();});
})();
