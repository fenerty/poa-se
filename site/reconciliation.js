"use strict";
(()=>{
 const d=window.POA_RECONCILIATION;
 const corrected=r=>r.history.at(-1);
 const reference=r=>r.latest||r.early;
 const absGap=r=>Math.abs(r.gap);
 const large=r=>absGap(r)>=100000000;
 function valid(){
  if(!d?.id || !d.parent || !d.counts || !Array.isArray(d.rows) || !Array.isArray(d.sources) ||
     d.transitions?.length!==54 || d.stages?.length!==6 || !d.followup?.uw || !d.followup.harborview)return false;
  const {rows,counts:c}=d;
  const pattern=rows.filter(r=>r.legacy_only);
  if(rows.length!==c.total || new Set(rows.map(r=>r.ccn)).size!==rows.length ||
     pattern.length!==c.legacy_only || sum(pattern.map(r=>r.gap))!==c.legacy_cents ||
     sum(pattern.map(r=>corrected(r).legacy_hours))!==c.legacy_hours ||
     Object.values(d.followup).some(x=>x.replay_cents!==x.adjusted_cents) ||
     rows.filter(large).length!==c.large || rows.filter(r=>r.earlier_match).length!==c.earlier_match ||
     rows.filter(r=>large(r)&&r.earlier_match).length!==c.large_earlier_match)return false;
  return rows.some(r=>r.ccn==="500008" && r.early && r.latest && r.gap===3450548400) &&
   rows.every(r=>r.history.length===6 && corrected(r) && reference(r) &&
     corrected(r).wages-reference(r).wages===r.gap && corrected(r).benefits-reference(r).benefits===r.benefit_gap &&
     r.components.reduce((n,item)=>n+item.effect,0)+r.totals.residual===r.gap);
 }
 if(!valid()){
  by("main").innerHTML='<h1>Wage comparison unavailable</h1><p>The totals and detail did not reconcile. Review the <a href="tracker.html#reconciliation">source editions</a> before using these figures.</p>';
  return;
 }
 const {counts:c}=d;
 const rows=[...d.rows].sort((a,b)=>absGap(b)-absGap(a)||a.ccn.localeCompare(b.ccn));
 const exact=rows.filter(r=>r.totals.residual===0).length;
 by("residualCheck").textContent="I rebuilt "+fmt(exact)+" of the "+fmt(c.total)+
  " gaps to the cent from individual worksheet lines. That explains the arithmetic. The reason for a change can still be unclear.";
 const providers=new Map(rows.map(r=>[r.ccn,r]));
 const sources=new Map(d.sources.map(s=>[s.id,s.url]));
 const source=(id,label)=>{
  const href=sources.get(id);
  return href?.startsWith("https://")?'<a href="'+esc(href)+'">'+esc(label)+'</a>':esc(label);
 };
 const num=n=>Number.isSafeInteger(n);
 const dollars=new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:0});
 const cents=new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"});
 const money=n=>num(n)?(n%100?cents:dollars).format(n/100):"Missing";
 const signed=n=>!num(n)?"Unavailable":(n>0?"+":n<0?"−":"")+money(Math.abs(n));
 const hours=n=>num(n)?fmt(n/100):"Missing";
 const compact=n=>Math.abs(n)>=100000000?(n>0?"+":"−")+"$"+(Math.abs(n)/100000000).toFixed(2)+"M":signed(n);
 const note=s=>'<p class="iSmall">'+esc(s)+'</p>';
 const small=s=>'<small>'+esc(s)+'</small>';
 const heading=s=>'<h3 class="recHeading">'+esc(s)+'</h3>';
 const details=(s,body)=>'<details><summary>'+esc(s)+'</summary>'+body+'</details>';
 const focus=s=>'<div class="recFocus">'+esc(s)+'</div>';
 const hero=(s,amount,note)=>'<div class="iHero"><span>'+esc(s)+'</span><strong>'+esc(amount)+'</strong><p>'+esc(note)+'</p></div>';
 const dateRange=r=>r.start+" – "+r.finish;
 const table=(titles,items,highlight=-1)=>'<table class="recTable"><thead><tr>'+
   titles.map(s=>'<th scope="col">'+esc(s)+'</th>').join("")+'</tr></thead><tbody>'+
   items.map(([label,...values],i)=>'<tr'+(i===highlight?' class="recUsed"':'')+'><th scope="row">'+label+'</th>'+
    values.map(v=>'<td>'+v+'</td>').join("")+'</tr>').join("")+'</tbody></table>';
 function activate(el,action){
  const buttons=[...by(el).querySelectorAll("button")];
  function set(index){
   buttons.forEach((b,i)=>b.setAttribute("aria-pressed",String(i===index)));
   action(index);
  }
  buttons.forEach((b,i)=>b.addEventListener("click",()=>set(i)));
  return set;
 }
 const uw=providers.get("500008");
 by("nationalContext").textContent="Of "+fmt(d.stages.at(-1).legacy)+" providers with dollars on line 15 in the corrected wage file, "+
   fmt(c.legacy_only)+" had the same pattern. Their earlier reports showed "+money(c.legacy_cents)+" and "+hours(c.legacy_hours)+
   " hours that were absent from all three lines in the later reports.";
 const edition=activate("filingChoice",i=>{
  const file=i?uw.early:uw.latest,w=corrected(uw);
  const diff=w.wages-file.wages;
  const band=(label,value)=>'<div>'+small(label)+'<b>'+money(value)+'</b></div>';
  by("uwResult").innerHTML='<div class="recEquation">'+band("Corrected wage file",w.wages)+
    band("Cost report "+file.report,file.wages)+'</div>'+
    hero("Wage file minus cost report",signed(diff),i?
      "The earlier report includes $34,505,484 and 221,660 hours for home office physician administration.":
      "The later report has no entry on line 15 or either of its two replacement lines.")+
    table(["Part III · Total","Wage file","Cost report"],[
      ["Paid hours",hours(w.hours),hours(file.hours)],
      ["Report created",esc(w.created),esc(file.created)]]);
 });
 edition(0);
 function related(x){
  const evidence=d.related?.[x.ccn];
  by("relatedCheck").hidden=by("relatedHeadline").hidden=!evidence;
  if(!evidence)return;
  const a=evidence.early,b=evidence.current;
  const r=providers.get(x.ccn);
  const benefits=h=>money(h.physician_benefits)+small("Row "+fmt(h.physician_benefits_row));
  by("relatedHeadline").textContent=(evidence.exact?"At Harborview, the earlier wage entry matches a separate adjustment on the School of Medicine line.":
    "At UW Medical Center, the School of Medicine adjustment exceeds the earlier wage entry by "+money(evidence.gap_cents)+".")+
    " The adjustment remained in the later report.";
  const line=(label,i)=>[label,...[a,b].map(h=>money(h.cents[i])+small("Row "+fmt(h.nmrc[i])))];
  by("relatedTrace").innerHTML=note("Worksheet A-8-1, line 3 · "+a.label)+
   table(["Field","April 2025","October 2026"],[line("4 · Reported cost",0),line("5 · Already on A",1),line("6 · Adjustment",2),
     ["S-3 II · Line 15",money(a.s3_cents),money(b.s3_cents)],
     ["S-3 II · Line 25.52",benefits(r.early),benefits(r.latest)]],2)+
   note("The later report still includes wage-related costs for these physicians on line 25.52. Five of the 26 reports with a missing salary line retain those costs.")+
   note("The adjustment equals column 4 minus column 5. This accounting entry alone cannot establish eligible physician wages or hours.")+
   note("Dollar amounts use NMRC rows. The School of Medicine label appears at ALPHA rows "+fmt(a.alpha)+" and "+fmt(b.alpha)+".")+
   '<a href="https://www.cms.gov/files/document/r24p240i.pdf#page=166">Medicare worksheet instructions, §4017 →</a>';
 }
 const replay=activate("replayChoice",i=>{
  const x=d.followup[i?"harborview":"uw"],y=x.control;
  related(x);
  by("replayResult").innerHTML=heading("CCN "+x.ccn+" · $"+esc(x.table_hourly)+" per hour")+
    table(["Calculation","Adjusted wages","Hours"],[
     ["Medicare file",money(x.adjusted_cents),fmt(x.adjusted_hours)],
     ["Replay with line 15",money(x.replay_cents),fmt(x.adjusted_hours)],
     ["Omit line 15",money(x.without_cents),fmt(x.without_hours)]],1)+
    note("Before adjustments, line 15 contributes "+money(x.legacy*100)+" and "+fmt(x.legacy_hours)+
     " hours. Omitting it lowers the adjusted wage input by "+money(x.replay_cents-x.without_cents)+
     " and the adjusted hourly wage to $"+(x.without_cents/100/x.without_hours).toFixed(4)+".")+
    note("Corrected S-3 row "+fmt(x.corrected_row)+" · Occupational mix output row "+fmt(x.adjusted_row)+
     " · Table 2, cell J"+x.table_row);
  by("nextYear").innerHTML=note("Earlier report "+x.early+" processed "+x.processed+". Medicare issued the revised instructions "+
    x.issued+". The later report was "+x.latest+".")+
    note("For July 2024 through June 2025, the next preliminary wage file shows "+money(y.line1501*100)+
     " and "+fmt(Number(y.hours))+" hours on employee line 15.01. The older line and contractor line both show zero.")+
    '<div class="iLinks">'+source("w28","FY2028 preliminary row "+fmt(y.row))+
    source("hcris-2024","Report "+y.report+" · NMRC row "+fmt(y.nmrc))+'</div>';
 });
 replay(0);
 const transfer=by("transferProvider");
 const outcomes={moved:"Same dollars on a new line",absent:"No entry on any of the three lines",
   kept:"Same dollars on the old line",changed:"Different dollars on a new line"};
 const totals=[];
 for(const [kind,label] of Object.entries(outcomes)){
  const items=d.transitions.filter(x=>x.outcome===kind).sort((a,b)=>b.pay-a.pay);
  totals.push([esc(label),fmt(items.length)]);
  const group=document.createElement("optgroup");
  group.label=label;
  for(const t of items)group.append(new Option(t.ccn+" · "+t.name,t.ccn));
  transfer.append(group);
 }
 by("transferCounts").innerHTML=table(["Later report","Providers"],totals,1);
 function showTransfer(){
  const t=d.transitions.find(x=>x.ccn===transfer.value);
  const line=k=>({1500:"15",1501:"15.01",1502:"15.02"})[k]||"Absent";
  const row=(title,h)=>[title+small(line(h.line)),money(h.pay),hours(h.hours)];
  const locator=h=>note("Report "+h.report+" · RPT "+fmt(h.rpt_row)+
   (h.pay_row?" · NMRC "+fmt(h.pay_row)+" and "+fmt(h.hours_row):" · No matching Part II entry"));
  by("transferEvidence").innerHTML=heading(t.name)+note(dateRange(t))+
    table(["Edition · Line","Wages","Hours"],[
      row("April 2025",t.early),row("October 2026",t.latest),row("Corrected",{...t,line:1500})],1)+
    note(outcomes[t.outcome]+(t.latest.hours==null?".":t.latest.hours===t.hours?
      ". The hours agree.":". The hours differ by "+hours(Math.abs(t.latest.hours-t.hours))+"."))+
    details("Check the source rows",locator(t.early)+locator(t.latest)+
     note("FY2027 corrected S-3 row "+fmt(t.puf_row))+
     '<div class="iLinks">'+source("ctearly","April 2025")+source("hcris-2023","October 2026")+
      source("w27","Corrected wage file")+'</div>');
 }
 transfer.value="490009";
 transfer.addEventListener("change",showTransfer);
 showTransfer();
 by("stageTotals").innerHTML=note("Of the "+fmt(c.total)+" selected records, "+fmt(c.unchanged)+
  " had the same total wages, wage-related costs and total hours in every release. This includes "+fmt(c.large_unchanged)+
  " of the "+fmt(c.large)+" largest differences.")+
  table(["Stage","Exact period","Total wages match correction"],d.stages.map(s=>[
   source(s.source,s.stage),fmt(s.matched),fmt(s.agreement)]));
 by("legacyStages").innerHTML=table(["Stage","Numeric rows","Line 15","15.01 or 15.02"],d.stages.map(s=>[
   source(s.source,s.stage),fmt(s.reports),fmt(s.legacy),s.split==null?"Unavailable":fmt(s.split)]))+
  note("Counts include nonzero dollar entries. The preliminary export did not separate the new lines. Provider populations vary across releases.")+
  note("Of the "+fmt(c.legacy_only)+" reports that lost line 15 without a replacement, "+fmt(c.same_receipt)+
   " kept the same receipt date and "+fmt(c.same_status)+" kept the same status code.");
 by("gapCount").textContent="The April 2025 filing agrees with the corrected wage file on wage-related costs and total wages in "+
  fmt(c.earlier_match)+" of "+fmt(c.total)+" cases, including "+fmt(c.large_earlier_match)+" of the "+fmt(c.large)+
  " gaps of at least $1 million. Select a hospital to see which entries changed.";
 function report(r){
  const referenceName=r.latest?"October 2026":"April 2025";
  const compare=(label,file,gap)=>file?[label,money(file.wages),signed(gap)]:[label,"No match","—"];
  const data=[compare("April 2025",r.early,r.totals.early_gap),compare("October 2026",r.latest,r.latest?r.gap:null),
    ["Corrected wage file",money(corrected(r).wages),"Reference"]];
  const context={archive:"The corrected file matches both earlier totals.",
   wage:r.latest?"The two filings agree on both totals.":"The April report supplies the only exact fiscal period.",
   both:"The corrected file differs from both filings."};
  by("reportTrace").innerHTML='<p class="eyebrow">CCN '+esc(r.ccn)+' &nbsp; / &nbsp; '+esc(dateRange(r))+'</p>'+
    heading(r.name)+hero("Corrected file minus "+referenceName+" filing",signed(r.gap),context[r.kind])+
    table(["Source","Total wages","Gap"],data,r.latest?1:0)+
    (r.note?focus(r.note):"")+
    note("A positive gap means the wage file is higher. The comparison uses total wages before the occupational mix adjustment.");
  by("traceLinks").innerHTML='<a href="#detail">Inspect the lines and releases ↓</a>'+
   '<a href="observatory.html?ccn='+encodeURIComponent(r.ccn)+'#trace">Source reports →</a>'+
   (r.ccn==="390081"?'<a href="relationships.html#periods">Missing period →</a>':
    '<a href="relationships.html?ccn='+encodeURIComponent(r.ccn)+'#search">Provider identity →</a>');
 }


 const isFiling=(r,key)=>key==="corrected" || Boolean(r[key]);
 function components(r){
  const rows=[...r.components].sort((a,b)=>Math.abs(b.effect)-Math.abs(a.effect));
  const next=rows.map((x,i)=>{
   const cells=[["early","April 2025"],["latest","October 2026"],["corrected","Wage file"]].map(([k,label])=>{
    const row=k==="corrected"?corrected(r).row:x[k+"_row"];
    const hrow=x[k+"_hours_row"];
    return isFiling(r,k)?[label+(k==="corrected"?small("S-3 row "+fmt(row)):""),
     money(x[k])+(row!=null && k!=="corrected"?small("NMRC "+fmt(row)):""),
     hours(x[k+"_hours"])+(hrow!=null?small("NMRC "+fmt(hrow)):"")]:[label,"No match","—"];
   });
   return '<details'+(i===0?" open":"")+'><summary><span>'+esc(x.line+" · "+x.label)+'</span><b>'+
    signed(x.effect)+'</b></summary>'+table(["Part II","Dollars","Paid hours"],cells)+
    (x.sign===-1?note("This line is subtracted from total wages."):"")+'</details>';
  });
  const residual=r.totals.residual;
  by("components").innerHTML=heading("Contributions to the "+signed(r.gap)+" gap")+
   '<div class="recBreakdown">'+next.join("")+'</div>'+
   (next.length?"":note("No individually changed Part II inputs were isolated for this comparison."))+
   table(["Reconciliation","Amount"],[
    ["Changed lines",signed(r.gap-residual)],["Remaining difference",signed(residual)],
    ["Wage file minus filing",signed(r.gap)]],2);
 }
 function history(r){
  const w=corrected(r),stages=r.history.filter(Boolean);
  const same=stages.length===6 && stages.every(x=>x.wages===w.wages && x.benefits===w.benefits && x.hours===w.hours);
  const title=same?"All six releases agree":stages.length<6?"Some periods could not be matched":"The wage records changed";
  const timeline=r.history.map((h,i)=>h?[source(h.source,h.stage)+small("Row "+fmt(h.row)),money(h.wages),hours(h.hours)]:
   [esc(d.stages[i].stage),"No match","—"]);
  by("wageHistory").innerHTML=heading(title)+
   table(["FY2027","Total wages","Paid hours"],timeline,5)+
   note("I compared the same provider and fiscal dates at each stage. The totals here precede the occupational mix adjustment.")+
   details("Separate wage-related costs from total wages",table(["Report","Wage-related costs","Total wages"],
    [["April 2025",r.early],["October 2026",r.latest],["Corrected file",w]].map(([label,h])=>
      h?[label,money(h.benefits),money(h.wages)]:[label,"No match","—"]))+
      note("The corrected file differs from the selected report by "+signed(r.benefit_gap)+" on line 5 and "+signed(r.gap)+" on line 6."))+
   (r.adjusted?details("Check the adjusted wage input",note("In the corrected area file, row "+
    fmt(r.adjusted.row)+" gives "+money(r.adjusted.wages)+" in adjusted wages and "+hours(r.adjusted.hours)+" hours for this provider in area "+
    r.adjusted.area+". Adjusted wages are inputs to a calculation. They do not measure hospital payments.")):"");
  const receipt=(h,id,label)=>h?'<li>'+source(id,label)+' · Report '+esc(h.report)+small("Received "+h.receipt+" · Status "+h.status)+small("Created "+h.created+" · Processed "+h.processed+
    " · RPT row "+fmt(h.rpt_row))+small("Status "+h.status+" · Receipt date "+h.receipt)+
    small("NMRC line 5 row "+fmt(h.row5)+" · Line 6 row "+fmt(h.row6)+" · Hours row "+fmt(h.hours_row))+'</li>':
    '<li>'+esc(label)+' · No exact fiscal match</li>';
  by("receipts").innerHTML='<ul class="recAudit">'+receipt(r.early,"ctearly","April 2025")+
    receipt(r.latest,"hcris-2023","October 2026")+'</ul>'+
   table(["Wage release","Created","S-3 row"],stages.map(h=>[source(h.source,h.stage),esc(h.created),fmt(h.row)]))+
   note("Use the Medicare report ID within the indicated archive. Both archive files count records from one. The public wage file counts its header as row one.");
 }

 // Rank by magnitude. A shared zero line keeps opposite signs visible on one scale.
 const search=by("providerSearch"),ranking=by("ranking");
 let selected=providers.get(url.get("ccn"))||uw,scope=0;
 function select(r){
  selected=r;
  for(const button of document.querySelectorAll("[data-ccn]")){
   button.setAttribute("aria-pressed",String(button.dataset.ccn===r?.ccn));
  }
  by("selection").hidden=by("detail").hidden=!r;
  if(!r)return;
  report(r);
  by("selectedProvider").textContent=r.name+" · "+r.ccn+" / "+dateRange(r);
  components(r);
  history(r);
 }
 const max=absGap(rows[0]);
 function render(){
  const words=search.value.toUpperCase().trim().split(/\s+/).filter(Boolean);
  const subset=rows.filter(r=>(scope===2?r.legacy_only:scope===1||large(r)) && words.every(word=>(r.ccn+" "+r.name+(r===uw?" UW":"")).toUpperCase().includes(word)));
  const active=subset.includes(selected)?selected:subset[0];
  by("resultCount").textContent=subset.length?fmt(subset.length)+(subset.length===1?" record":" records")+
   (scope===2?" · No replacement on 15.01 or 15.02":" · Largest absolute gap first"):
   "No matching records. Clear the search"+(scope===1?".":" or try All differences.");
  ranking.innerHTML=subset.map(r=>{
   const width=50*absGap(r)/max;
   const direction=r.gap<0?"recMinus":"recPlus";
   return '<button type="button" data-ccn="'+esc(r.ccn)+'"><span>'+esc(r.name)+small("CCN "+r.ccn)+'</span>'+
    '<span class="recAxis '+direction+'" aria-hidden="true"><i style="left:'+(r.gap<0?50-width:50)+'%;width:'+width+
    '%"></i></span><b class="'+direction+'">'+compact(r.gap)+'</b></button>';
  }).join("");
  select(active);
  const picked=ranking.querySelector('[aria-pressed="true"]');
  if(picked)ranking.scrollTop=picked.offsetTop-ranking.offsetTop-ranking.clientHeight/2+picked.offsetHeight/2;
 }
 const threshold=activate("scopeChoice",i=>{scope=i;render()});
 threshold(Number(!large(selected)));
 search.addEventListener("input",render);
 ranking.addEventListener("click",event=>{
  const item=event.target.closest("button");
  if(item)select(providers.get(item.dataset.ccn));
 });
 function jump(ccn,target){
  selected=providers.get(ccn);
  search.value="";
  threshold(Number(!large(selected)));
  by(target).scrollIntoView();
  const destination=by(target).querySelector("h2");
  destination.tabIndex=-1;
  destination.focus({preventScroll:true});
 }
 for(const b of document.querySelectorAll(".recExamples button"))b.addEventListener("click",()=>jump(b.dataset.ccn,"compare"));
 by("uwTrace").addEventListener("click",()=>jump("500008","detail"));
 by("iVersion").textContent="Wage reconciliation "+d.id+" · Provider relationships "+d.parent;
})();
