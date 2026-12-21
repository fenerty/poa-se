"use strict";
(()=>{
 const d=window.POA_OBSERVATORY;
 const dates=["April 2025","October 2026"];
 const amount=n=>Number.isSafeInteger(n)?(n<0?"−":"")+"$"+fmt(Math.abs(n)):"Missing";
 const delta=r=>r.match==="paired" && [r.early.benefits,r.latest.benefits].every(Number.isSafeInteger)
   ?r.latest.benefits-r.early.benefits:null;
 const skipped=r=>r.match==="paired" && r.early.status===r.latest.status && r.early.receipt===r.latest.receipt;
 const reissued=r=>skipped(r) && r.early.report!==r.latest.report;
 const large=r=>reissued(r) && Math.abs(delta(r))>=1000000;
 const copies=r=>Math.max(1,r.identity.npi_count);
 function replayJoin(rows){
  const filings=rows.filter(r=>r.latest);
  const multi=filings.filter(r=>copies(r)>1);
  return {reports:new Set(filings.map(r=>r.latest.report)).size,rows:sum(filings.map(copies)),
   correct:sum(filings.map(r=>r.latest.benefits??0)),repeated:sum(filings.map(r=>(r.latest.benefits??0)*copies(r))),
   multi:multi.length,with_amount:multi.filter(r=>r.latest.benefits!=null).length};
 }
 const showList=lines=>"<dl>"+lines.map(([label,value])=>
   "<div><dt>"+esc(label)+"</dt><dd>"+esc(value)+"</dd></div>").join("")+"</dl>";
 const note=text=>'<p class="iSmall">'+esc(text)+'</p>';
 const title=text=>"<h3>"+esc(text)+"</h3>";
 function validate(){
  if(!d?.id || !d.warehouse || !d.counts || !d.identity || d.sources?.length!==2 || !Array.isArray(d.rows))return false;
  const c=d.counts, rows=d.rows;
  if(d.sources[0]?.id!=="ctearly" || d.sources[1]?.id!=="hcris-2023" ||
     rows.some(r=>Boolean(r.latest)!==Boolean(r.identity) ||
      (r.match==="paired" && (!r.early || !r.latest))))return false;
  const matching=rows.filter(r=>r.match==="paired");
  const comparable=matching.filter(r=>reissued(r) && delta(r)!==null);
  if(matching.length!==c.paired || matching.filter(reissued).length!==c.reissued ||
     comparable.length!==c.comparable || comparable.filter(r=>delta(r)!==0).length!==c.changed ||
     comparable.filter(large).length!==c.large || !c.large || c.ambiguous!==0 ||
     rows.filter(r=>r.match==="early_only").length!==c.early_only ||
     rows.filter(r=>r.match==="latest_only").length!==c.latest_only ||
     c.latest!==d.identity.reports || rows.length!==c.paired+c.early_only+c.latest_only)return false;
  for(const key of ["early","latest"]){
   const reports=rows.filter(r=>r[key]);
   if(reports.length!==c[key] || new Set(reports.map(r=>r[key].report)).size!==reports.length ||
      sum(reports.map(r=>r[key].benefits??0))!==c[key+"_total"])return false;
  }
  const local=replayJoin(rows);
  const ccns=new Set(rows.filter(r=>r.latest).map(r=>r.ccn));
  return Object.keys(local).every(k=>local[k]===d.join_test?.[k]) &&
    rows.filter(r=>r.identity?.shared_links?.some(l=>ccns.has(l.ccn))).length===d.identity.shared_in_archive &&
    rows.some(r=>r.ccn==="070036" && large(r) && r.early.receipt==="2024-11-25") &&
    rows.some(r=>r.ccn==="390006" && r.latest?.report==="825435" && copies(r)>1);
 }
 if(!validate()){
  by("main").innerHTML="<h1>Medicare comparison unavailable</h1><p>The selected rows and edition checks could not be reconciled. Check the <a href='tracker.html#medicare'>source editions</a> before using these results.</p>";
  return;
 }
 const {counts:c,identity:ids,rows}=d;
 const example=rows.find(r=>r.ccn==="070036" && large(r));
 const current=new Set(rows.filter(r=>r.latest).map(r=>r.ccn));
 const linked=r=>r.identity?.shared_links?.some(link=>current.has(link.ccn));
 // Test the triggers on every matched period, including unchanged IDs and absent cells.
 const pairs=rows.filter(r=>r.match==="paired");
 const changed=r=>delta(r)!==null && delta(r)!==0;
 const rules={
  status:{label:"Status or receipt date",flag:r=>!skipped(r)},
  report:{label:"Report ID",flag:r=>r.early.report!==r.latest.report},
  processed:{label:"Processing date",flag:r=>r.early.processed!==r.latest.processed},
  benefits:{label:"Line 5 amount",flag:changed}
 };
 const changes=pairs.filter(changed);
 const missing=pairs.filter(r=>delta(r)===null);
 const bothMissing=missing.filter(r=>r.early.benefits==null && r.latest.benefits==null);
 const missedLarge=changes.filter(r=>skipped(r) && Math.abs(delta(r))>=1000000);
 by("headlineCount").textContent=fmt(missedLarge.length)+" revisions of at least $1 million";
 by("triggerScope").textContent="I matched "+fmt(pairs.length)+" pairs by provider number and both fiscal dates across the April 2025 and October 2026 editions. S-3 Part III, line 5 changed in "+
  fmt(changes.length)+", stayed the same in "+fmt(pairs.length-changes.length-missing.length)+" and was missing in both files for "+
  fmt(bothMissing.length)+"."+(missing.length!==bothMissing.length?" Another "+fmt(missing.length-bothMissing.length)+" pairs lack one amount.":"");
 const comparison=by("triggerComparison").tBodies[0];
 comparison.innerHTML=Object.entries(rules).map(([key,{label,flag}])=>{
  const caught=changes.filter(flag).length;
  const same=pairs.filter(r=>flag(r) && delta(r)===0).length;
  const cells=[caught,changes.length-caught,same,missing.filter(flag).length];
  return '<tr data-rule="'+key+'"><th scope="row">'+label+'</th>'+cells.map(n=>'<td>'+fmt(n)+'</td>').join("")+'</tr>';
 }).join("");
 const identical=pairs.every(r=>rules.report.flag(r)===rules.processed.flag(r));
 const caughtAll=changes.every(rules.report.flag);
 by("triggerFinding").textContent=(identical?"The report ID and processing date changed on the same "+fmt(pairs.filter(rules.report.flag).length)+" pairs"+
  (caughtAll?", including every observed cost change here. ":". "):"")+
  "I compare the amounts to measure the change and keep missing cells separate from zero.";
 const buttons=[...by("refreshRule").querySelectorAll("button")];
 const bar=(label,n,max,missed)=>'<div class="iSlope'+(missed?' obsSkipped':'')+'"><div><span>'+label+
  '</span><strong>'+amount(n)+'</strong></div><div class="iRail" aria-hidden="true"><i style="width:'+
  (100*n/max)+'%"></i></div></div>';
 function simulate(rule){
  buttons.forEach(button=>button.setAttribute("aria-pressed",String(button.dataset.rule===rule)));
  for(const row of comparison.rows)row.classList.toggle("obsRule",row.dataset.rule===rule);
  const reload=rules[rule].flag(example);
  const detail=rule==="report" || rule==="processed"?
    "The "+(rule==="report"?"report ID":"processing date")+" changed from "+example.early[rule]+" to "+example.latest[rule]+".":
    "Checking the worksheet picked up the revised amount.";
  const value=reload?example.latest.benefits:example.early.benefits;
  const gap=example.latest.benefits-value;
  by("refreshResult").innerHTML=bar("Stored after the update",value,example.latest.benefits,!reload)+
   bar("October 2026 worksheet",example.latest.benefits,example.latest.benefits,false)+
   '<div class="iHero"><strong'+(gap?' class="iLoss"':'')+'>'+amount(gap)+'</strong><p>'+
   (gap?'The update missed this increase. Both fields still matched the April 2025 file.':
    'No difference remains. '+esc(detail))+'</p></div>';
 }
 buttons.forEach(button=>button.addEventListener("click",()=>simulate(button.dataset.rule)));
 simulate("status");

 const join=d.join_test;
 const geisinger=rows.find(r=>r.ccn==="390006" && r.latest?.report==="825435");
 const g=replayJoin([geisinger]);
 by("joinStory").textContent="At Geisinger Medical Center, "+fmt(g.rows)+" NPIs link to one filing. I count its "+
  amount(g.correct)+" in wage-related costs once.";
 const modes=[...by("joinMode").querySelectorAll("button")];
 function joinScenario(repeat){
  modes.forEach((button,i)=>button.setAttribute("aria-pressed",String(Boolean(i)===repeat)));
  const key=repeat?"repeated":"correct";
  by("joinResult").innerHTML=showList([["Distinct reports",fmt(join.reports)],["Rows after joining",fmt(repeat?join.rows:join.reports)]])+
   bar("All reports",join[key],join.repeated,repeat)+
   bar("Geisinger · "+(repeat?fmt(g.rows)+" rows":"1 row"),g[key],g.repeated,repeat)+
   note(repeat?"Dollar check failed. "+fmt(join.with_amount)+" reports with a recorded cost were counted more than once.":
    "Dollar check passed. I kept the identifiers together for the "+fmt(join.multi)+" reports with several NPIs.");
 }
 modes.forEach((button,i)=>button.addEventListener("click",()=>joinScenario(Boolean(i))));
 joinScenario(false);

 // Keep the two values on separate sides, including periods absent from one edition.
 function table(r,lines){
  return '<table><thead><tr><th scope="col">Field</th>'+dates.map(x=>'<th scope="col">'+x+'</th>').join("")+
   '</tr></thead><tbody>'+lines.map(([label,field,render,coord])=>
   '<tr'+(field==="benefits"?' class="obsKey"':'')+'><th scope="row">'+esc(label)+
   (coord?'<small>'+esc(coord)+'</small>':'')+'</th>'+[r.early,r.latest].map(a=>
    '<td>'+esc(!a?"Absent":a[field]==null || a[field]===""?"Missing":render?render(a[field]):a[field])+'</td>').join("")+
    '</tr>').join("")+'</tbody></table>';
 }
 function report(r){
  const diff=delta(r);
  const subtitle=diff===null?(r.match==="paired"?"Missing cost cell":"One edition only"):
    diff===0?"Line 5 unchanged":(diff>0?"+":"")+amount(diff);
  let reason;
  if(r.match!=="paired")reason="No exact match in "+dates[r.early?1:0]+". I kept this period separate.";
  else if(skipped(r))reason="A refresh using status and receipt date alone would skip this report. "+
     (reissued(r)?"The report ID changed.":"The report ID also stayed the same.");
  else reason="The filing status or receipt date changed. Either change would trigger a refresh.";
  if(diff===0 && [r.early.wages,r.latest.wages].every(Number.isSafeInteger) && r.early.wages!==r.latest.wages){
   const wageChange=r.latest.wages-r.early.wages;
   reason+=" Wages on line 6 "+(wageChange>0?"rose":"fell")+" by "+amount(Math.abs(wageChange))+".";
  }
  by("reportTrace").innerHTML='<div class="iHero"><span>Change in wage-related costs</span><strong>'+
   esc(subtitle)+'</strong><p>'+esc(reason)+'</p></div>'+
   table(r,[["Report ID","report"],["Status code","status"],["Receipt date","receipt"],["Processed","processed"],
     ["Wage-related costs","benefits",amount,"S-3 III · 5, col. 4"],["Wages","wages",amount,"S-3 III · 6, col. 4"],
     ["Qualified pension","pension",amount,"S-3 IV · 4, col. 1"]])+
   note("The pension line records a component of costs. The comparison uses only Part III, line 5.");
  by("sourceRows").innerHTML=table(r,[["RPT report row","rpt_row",fmt],["NMRC · III, 5","row5",fmt],
     ["NMRC · III, 6","row6",fmt],["NMRC · IV, 4","row4",fmt]])+
     '<div class="iLinks"><a href="#archives">See archive names and hashes ↓</a></div>';
 }
 const pufText={
  aligned:"Both cost and wage amounts agree",
  different:"At least one amount differs",
  incomplete:"An amount is missing",
  ambiguous:"Multiple possible wage records",
  other_period:"Provider found for another period",
  absent:"No matching wage record"
 };
 const stateText={aligned:"State agrees",different:"State differs",missing:"No state comparison",ambiguous:"Multiple enrollments"};
 function identity(r){
  const x=r.identity;
  if(!x){
   by("identityTrace").innerHTML=title("Outside the identity check")+
    note("The cross-check starts from October 2026 reports. An April-only period cannot establish that a hospital closed or changed ownership.");
   return;
  }
  const lines=[];
  if(x.puf_row!=null)lines.push(["S-3 file row, including header",fmt(x.puf_row)],
   ["Wage-related costs",amount(x.puf_benefits)],["Wages",x.puf_wages==null?"Missing":"$"+fmt(Number(x.puf_wages))]);
  if(x.multicampus!=null)lines.push(["Multiple campuses flagged",x.multicampus?"Yes":"No"]);
  let html=title(pufText[x.puf_status])+note("I compared the October report with the corrected FY2027 Medicare wage file using the CCN and both dates. Both federal files can draw on the same filing.");
  if(lines.length)html+=showList(lines);
  if(x.state_copy)html+='<p class="iSmall"><a href="dempsey.html#editions">Connecticut’s copy of the original filing</a> matches the earlier wage-related costs and wages. The state preserved a second copy of the hospital’s figures.</p>';
  const context=[["Enrollments for this CCN",fmt(x.enrollments)],["Practice location",stateText[x.state_status]]];
  if(x.enrollments){
   context.push(["Distinct NPIs",fmt(x.npi_count)],["NPIs shared with other CCNs",fmt(x.shared_npis)]);
   if(x.sample_npi)context.push(["Primary NPI",x.sample_npi]);
   if(x.enrollment_row!=null)context.push(["Enrollment row, excluding header",fmt(x.enrollment_row)]);
  }
  context.push(["Ownership events during the period",fmt(x.events_in_period)],
   ["After period through Dec 5, 2024",fmt(x.events_to_snapshot)]);
  html+='<p class="eyebrow obsSub">Enrollment and ownership</p>'+showList(context);
  if(x.shared_npis){
   html+='<p class="iSmall"><strong class="obsFinding">The same National Provider Identifier (NPI) can lead to several provider numbers.</strong> A shared identifier alone tells us neither how many hospitals operated nor whether anyone billed twice.</p>';
   if(x.shared_links?.length){
    const links=x.shared_links.map(link=>{
     const ccn=esc(link.ccn);
     const ref=current.has(link.ccn)?'<a href="observatory.html?ccn='+encodeURIComponent(link.ccn)+'#trace">CCN '+ccn+' →</a>':
      'CCN '+ccn+' · Outside the October reports';
     return '<li>NPI '+esc(link.npi)+' · '+ref+'<small>Enrollment record '+fmt(link.enrollment_row)+
      (link.additional_row?' · Additional NPI record '+fmt(link.additional_row):' · Primary NPI')+'</small></li>';
    });
    html+='<ul class="obsLinked">'+links.join("")+'</ul>';
   }
  }
  if(x.multicampus)html+=note("The wage file flags multiple campuses. I kept the amount at the provider level.");
  html+='<p class="iSmall">The <a href="../docs/npi.md">December 5, 2024 enrollment snapshot</a> and <a href="../docs/ownership.md">ownership records</a> give context. They cannot verify a filing’s dollars or prove a continuous identity.</p>';
  by("identityTrace").innerHTML=html+'<div class="iLinks"><a href="relationships.html?ccn='+encodeURIComponent(r.ccn)+'#search">Inspect enrollment, location and filing evidence →</a></div>';
 }

 // A provider number alone cannot distinguish short, split and full-year reports.
 const multiplicity=new Map();
 for(const r of rows)multiplicity.set(r.ccn,(multiplicity.get(r.ccn)||0)+1);
 const key=r=>multiplicity.get(r.ccn)>1?[r.ccn,r.start,r.finish].join("|"):r.ccn;
 const search=by("providerSearch"),filter=by("providerFilter"),select=by("providerSelect");
 const groups=[
  ["all","All report periods",()=>true],
  ["large","Missed · $1M or more",large],
  ["smaller","Missed · under $1M",r=>reissued(r) && delta(r)!==null && delta(r)!==0 && !large(r)],
  ["stable","New ID · same costs",r=>reissued(r) && delta(r)===0],
  ["missing","Missing cost cell in a pair",r=>r.match==="paired" && delta(r)===null],
  ["unpaired","One edition only",r=>r.match!=="paired"],
  ["shared","Shared NPI",r=>r.identity?.shared_npis>0],
  ["multi","Several NPIs on one CCN",r=>r.identity?.npi_count>1],
  ["linked","Shared NPI within archive",linked],
  ["campus","Multiple campuses",r=>r.identity?.multicampus],
  ["different","Different wage file amounts",r=>r.identity?.puf_status==="different"],
  ["period","Wage file · different dates",r=>r.identity?.puf_status==="other_period"],
  ["event","Ownership event in period",r=>r.identity?.events_in_period>0]
 ];
 for(const [id,label,test] of groups)filter.add(new Option(label+" · "+fmt(rows.filter(test).length),id));
 const options=rows.map(r=>({r,key:key(r),label:r.ccn+" · "+(r.name||"Name unavailable")+" · "+r.start+" – "+r.finish,
  index:[r.ccn,r.name,r.state].join(" ").toUpperCase()}));
 const lookup=new Map(options.map(item=>[item.key,item.r]));
 function display(){
  const r=lookup.get(select.value);
  by("selectedReport").hidden=!r;
  if(!r){
   by("traceStatus").textContent="No matching reports. Try another search or reset the filters.";
   return;
  }
  by("providerTitle").textContent=(r.name||"Name unavailable")+(r.state?" · "+r.state:"");
  by("providerPeriod").textContent="CCN "+r.ccn+" · "+r.start+" – "+r.finish;
  by("traceStatus").textContent=fmt(select.options.length)+(select.options.length===1?" match":" matches")+
   " · Showing "+(r.name||r.ccn)+" for the period ending "+r.finish;
  report(r);
  identity(r);
 }
 function find(preferred){
  const test=groups[filter.selectedIndex][2];
  const terms=search.value.toUpperCase().trim().split(/\s+/).filter(Boolean);
  const subset=options.filter(item=>test(item.r) && terms.every(t=>item.index.includes(t)));
  const fragment=document.createDocumentFragment();
  for(const item of subset)fragment.append(new Option(item.label,item.key,false,item.key===preferred));
  select.replaceChildren(fragment);
  select.disabled=!subset.length;
  display();
 }
 function reset(group){
  search.value="";
  filter.value=group;
  find(group==="all"?key(example):null);
 }
 filter.addEventListener("change",()=>find(select.value));
 search.addEventListener("input",()=>find(select.value));
 select.addEventListener("change",display);
 by("resetTrace").addEventListener("click",()=>reset("all"));
 function revealTrace(){
  by("trace").open=true;
  by("trace").scrollIntoView();
  select.focus({preventScroll:true});
 }
 for(const hospital of ["dempsey","geisinger"])by(hospital+"Example").addEventListener("click",()=>{
  const row=hospital==="geisinger"?geisinger:example;
  filter.value="all";
  search.value=row.ccn;
  find(key(row));
  revealTrace();
 });
 for(const action of ["linked","multi"])by(action+"Example").addEventListener("click",()=>{
  reset(action);
  revealTrace();
 });
 const query=url.get("ccn");
 if(/^\d{6}$/.test(query)){
  search.value=query;
  find();
 }else reset("all");

 by("scopeNote").textContent="I paired "+fmt(c.paired)+" reports by CCN and dates. For "+fmt(c.reissued)+
   " pairs, the report ID changed while the status and receipt date stayed fixed. Both versions gave a cost amount in "+
   fmt(c.comparable)+" pairs. Of those, "+fmt(c.changed)+" amounts changed.";
 const split=[["large","Change of $1 million or more",c.large],["smaller","Smaller change",c.changed-c.large],
  ["stable","Same dollar amount",c.comparable-c.changed]];
 by("revisionBreakdown").innerHTML='<div class="obsBar" aria-hidden="true">'+split.map(([, ,n])=>'<i style="width:'+
  (100*n/c.comparable)+'%"></i>').join("")+'</div><ul class="obsBreak">'+split.map(([group,label,n])=>
   '<li><i aria-hidden="true"></i><button class="textlink" type="button" data-group="'+group+'">'+label+
   '</button><strong>'+fmt(n)+'</strong></li>').join("")+'</ul>';
 for(const button of by("revisionBreakdown").querySelectorAll("button")){
  button.addEventListener("click",()=>{
   reset(button.dataset.group);
   revealTrace();
  });
 }
 const p=ids.puf;
 by("identityCoverage").innerHTML=note("I checked "+fmt(ids.reports)+" reports against the FY2027 wage file and the December 2024 Medicare enrollment snapshot.")+
   showList([["Exact wage period · both amounts agree",fmt(p.aligned)],["Exact wage period · amounts differ",fmt(p.different)],
    ["Exact wage period · amounts incomplete",fmt(p.incomplete)],["Ambiguous wage match",fmt(p.ambiguous)],
    ["Same CCN, different wage period",fmt(p.other_period)],["No wage record for this CCN",fmt(p.absent)]])+
   showList([["Multiple campuses in wage file",fmt(ids.multicampus)],["CCN found in enrollments",fmt(ids.enrolled)],
    ["Practice location state agrees",fmt(ids.state.aligned)],["NPI shared across CCNs",fmt(ids.shared)],
    ["Other CCN also in October reports",fmt(rows.filter(linked).length)],
    ["Ownership event during period",fmt(ids.events)]]);
 const joined=[["Reports",fmt(c.early),fmt(c.latest)],["Paired",fmt(c.paired),fmt(c.paired)],
  ["Only in this edition",fmt(c.early_only),fmt(c.latest_only)],["Ambiguous",fmt(c.ambiguous),fmt(c.ambiguous)],
  ["Before join",amount(c.early_total),amount(c.latest_total)],
  ["After join",...["early","latest"].map(key=>amount(sum(rows.map(r=>r[key]?.benefits??0))))]];
 by("joinChecks").innerHTML='<table class="obsChecks"><thead><tr><th scope="col">FY2023</th>'+
  dates.map(t=>'<th scope="col">'+t+'</th>').join("")+'</tr></thead><tbody>'+
  joined.map(([label,a,b])=>'<tr><th scope="row">'+label+'</th><td>'+a+'</td><td>'+b+'</td></tr>').join("")+'</tbody></table>';
 by("warehouseScope").innerHTML=showList([["Medicare archive editions",fmt(c.editions)],
  ["Reports across editions",fmt(c.reports)],["Selected S-3 worksheet cells",fmt(c.cells)],["Warehouse ID",d.warehouse]]);
 by("sourceReceipts").innerHTML=d.sources.map((s,i)=>{
  const label=dates[i]+" · "+esc(s.id);
  const link=s.url.startsWith("https://")?'<a href="'+esc(s.url)+'">'+label+' ↗</a>':label;
  return '<article><h3>'+link+'</h3>'+note("File modified "+s.modified+" · Retrieved "+s.captured_at.slice(0,10))+
   note("Report file · "+s.rpt)+note("Numeric file · "+s.member)+'<code>SHA-256 · '+esc(s.sha256)+'</code></article>';
 }).join("");
 by("iVersion").textContent="Observatory edition "+d.id+" · Warehouse "+d.warehouse;

 // Keep saved report links and worksheet citations usable with the audit tools collapsed.
 function openAudit(){
  const target=by(location.hash.slice(1));
  if(!target?.closest(".obsAudit"))return;
  for(let el=target;el;el=el.parentElement)if(el.tagName==="DETAILS")el.open=true;
  target.scrollIntoView();
 }
 if(search.value)by("trace").open=true;
 addEventListener("hashchange",openAudit);
 by("sourceRows").addEventListener("click",event=>{
  if(event.target.closest('a[href="#archives"]')&&location.hash==="#archives")openAudit();
 });
 openAudit();
})();
