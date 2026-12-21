"use strict";
(()=>{
 const {summary:s,system:g,payment:p,sources}=window.POA_ANCILLARY;
 const by=id=>document.getElementById(id);
 const urls=Object.fromEntries(sources.map(r=>[r.id,r.url]));
 urls.s10guide+="#page=128";
 urls.fy25rule+="#page=845";
 for(const link of document.querySelectorAll("[data-source]"))link.href=urls[link.dataset.source];
 const cash=x=>x==null?"Blank":(x<0?"−":"")+"$"+fmt(Math.abs(x));
 const cents=x=>"$"+(x/100).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});
 const pct=n=>(n<0?"−":"")+Math.abs(n).toFixed(1)+"%";
 const dl=rows=>rows.map(([label,v])=>"<div><dt>"+esc(label)+"</dt><dd>"+esc(v)+"</dd></div>").join("");
 const table=(headers,rows)=>"<table><thead><tr>"+headers.map(h=>'<th scope="col">'+esc(h)+'</th>').join("")+
   "</tr></thead><tbody>"+rows.map(([a,...rest])=>'<tr><th scope="row">'+esc(a)+'</th>'+rest.map(v=>"<td>"+esc(v)+"</td>").join("")+"</tr>").join("")+"</tbody></table>";
 const hero=(label,x)=>'<div class="iHero"><span>'+label+'</span><strong class="'+(x<0?"iLoss":"")+'">'+cash(x)+'</strong></div>';
 function choose(attr,show){
  const buttons=[...document.querySelectorAll("[data-"+attr+"]")];
  const set=b=>{for(const item of buttons)item.setAttribute("aria-pressed",String(item===b));show(b.dataset[attr])};
  for(const button of buttons)button.addEventListener("click",()=>set(button));
  set(buttons[0]);
 }
 const a=window.POA_PAYMENTS.aspirus;
 const mn=["240047","241308"].map(c=>a.reports.find(v=>v.ccn===c));
 by("funds").innerHTML=table(["Report line","St. Luke’s","Lake View"],[
   ["G-1 · Opening","opening"],["G-1 · Income","income"],["G-1 · Closing","closing"],["G · Balance","balance"],["Difference","gap"]
 ].map(([label,k])=>[label,...mn.map(v=>cash(v[k]))]));
 by("fundList").innerHTML=table(["Provider","G","G-1","Gap"],a.reports.map(r=>[r.ccn,cash(r.balance),cash(r.closing),cash(r.gap)]));
 const captions={
  reported:"Both published profiles sum Medicare reports. Two negative revenue figures enter that sum.",
  replace_patient_only:"Substitute Minnesota net patient revenue for two hospitals. Keep Medicare expenses and other income unchanged.",
  replace_both:"Use both Minnesota institutions’ reported revenue, expenses and bottom lines. Keep the other 15 reports unchanged."
 };
 choose("scenario",key=>{
  if(key==="tax"){
   by("balance").innerHTML=hero("Net income with two tax summaries",a.tax_income)+"<dl>"+dl([
    ["Other 15 hospitals",cash(g.omit_both.income)],["St. Luke’s tax result",cash(a.tax["240047"].income)],["Lake View tax result",cash(a.tax["241308"].income)]])+
    "</dl><p>Revenue less expenses for each tax filer. Differences in entity scope prevent a definitive hospital result.</p>";
   return;
  }
  const v=g[key];
  by("balance").innerHTML=hero(key==="reported"?"Published net income":"Net income in this test",v.income)+
    "<dl>"+dl([["Patient revenue",cash(v.net)],["Operating expenses",cash(v.expenses)],["Patient-care margin",pct(v.patient_margin)],
    ["Other 15 hospitals’ net income",cash(g.omit_both.income)]])+"</dl><p>"+captions[key]+"</p>";
 });
 by("roster").innerHTML=table(["Medicare ID","Report","Patient revenue","Net income"],g.members.map(r=>[r.ccn,r.report,cash(r.net),cash(r.income)]));
 choose("facility",key=>{
  const ccn=key==="duluth"?"240047":"241308",m=g.members.find(r=>r.ccn===ccn),v=g[key];
  by("comparison").innerHTML='<p class="iSmall">Medicare '+ccn+' · Report '+m.report+' · Minnesota '+v.hccis+'</p>'+
    '<div class="iScroll">'+table(["Measure","Medicare","Minnesota"],[
    ["Gross revenue",cash(m.gross),cash(v.gross)],["Deductions",cash(m.allowances),cash(-v.adjustments)],
    ["Patient revenue",cash(m.net),cash(v.net)],["Operating costs",cash(m.expenses),cash(v.expenses)],
    ["Net income",cash(m.income),cash(v.income)]])+'</div>'+
    '<p class="iSmall">The patient-care formula gives '+pct(100*m.service/m.net)+' on a negative Medicare denominator and '+pct(v.patient_margin)+' on positive state revenue. The official institution operating margin is '+v.operating_margin+'%.</p>';
 });
 const counts=s.counts;
 by("screen").innerHTML=dl([["Original Medicare reports",fmt(s.reports)],["Comparable reports",fmt(counts.tested.reports)],
  ["Ancillary gap of $1M or more",fmt(counts.short.reports)],["Hospital totals agree within $1 despite that gap",fmt(counts.offset.reports)],
  ["Hospital and ancillary gaps agree within $1",fmt(counts.similar.reports)],["Hendrick’s three departments present at scale",fmt(s.exposure.three)],
  ["Exact three-department matches at scale",fmt(counts.exact.reports)]]);
 by("annual").innerHTML=table(["File year","All reports","Tested","$1M gap","Exact block at scale"],
    s.annual.map(r=>[String(r.year),fmt(r.reports),fmt(r.tested),fmt(r.short),fmt(r.exact)]));
 const reasons={missing_total:"Missing total",nonpositive_total:"Nonpositive total",no_ancillary_charges:"No positive ancillary charges",
  no_split:"Missing or nonpositive inpatient or outpatient total",c_rollup:"Charge components differ",no_ancillary_revenue:"No positive ancillary revenue"};
 by("excluded").innerHTML=dl(Object.entries(s.excluded).map(([k,n])=>[reasons[k],fmt(n)]));
 choose("hospital",rid=>{
  const r=s.examples.find(x=>x.report===rid),a=r.state_accounts,h=r.digits.find(x=>x.line===a.cost_center);
  const label={6500:"Respiratory therapy",7200:"Implantable devices",7400:"Renal dialysis"}[h.line];
  const alt=r.digits.length>1?"A different $100 million reduction on the drug line also fits. The surrounding years point to dialysis.":"The proposed entry is a sensitivity test.";
  by("digits").innerHTML='<h2>'+label+'</h2><p class="iSmall">Inpatient charges · Report '+rid+' · Line '+(h.line/100)+'</p><dl>'+
    dl([["Previous fiscal year",cash(h.neighbors[0].amount)],["Reported",cash(h.amount)],["Next fiscal year",cash(h.neighbors[1].amount)],
    ["After removing one digit",cash(h.replacement)],["Total charges as filed",cash(r.charges)],["Gross revenue as filed",cash(r.gross)],["State gross revenue",cash(a.gross)]])+
    '</dl><p class="iSmall">'+alt+' The <a href="'+esc(urls.all)+'">NASHP workbook</a> repeats the charge total in X'+r.published.sheet_row+'. <a href="'+esc(urls[a.source])+'">State accounts ↗</a></p>';
 });
 choose("pay",key=>{
  const filed=key==="published";
  const rows=p.records.flatMap(r=>{
   const name=r.ccn==="050324"?"Scripps":"Temecula",v=filed?r.filed:r.gross;
   return [[name+" · 2021 cost-to-charge ratio",v.ccr],[name+" · Uncompensated care",cash(v.ucc)],
      [name+" · FY2025 allocation",cents(filed?r.published_cents:r.joint_cents)]];
  });
  by("allocation").innerHTML='<div class="iHero"><span>Combined change from the published figures</span><strong>'+
   (filed?"$0.00":"+"+cents(p.joint.delta_cents))+'</strong></div><dl>'+dl(rows)+'</dl>';
 });
})();
