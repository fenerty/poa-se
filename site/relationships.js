"use strict";
(()=>{
 const d=window.POA_RELATIONSHIPS;
 const firstNpi="1780781054";
 const pairKey=r=>[r.a,r.b].sort().join("|");
 const unique=xs=>[...new Set(xs)];
 const provider=new Map((d?.providers||[]).map(p=>[p.ccn,p]));
 const count=d?.counts;
 const valid=d?.id && d.release && d.warehouse && count && provider.size===count.providers && provider.size===d.providers.length &&
   sum(d.providers.map(p=>p.periods.length))===count.reports && d.pairs.length===count.shared_npis &&
   unique(d.pairs.map(pairKey)).length===count.pairs && unique(d.pairs.map(r=>r.npi)).length===d.pairs.length &&
   d.pairs.every(r=>r.a!==r.b && [r.a,r.b].every(ccn=>provider.get(ccn)?.links.some(l=>l.npi===r.npi))) &&
   d.pairs.some(r=>r.npi===firstNpi) && ["050757","390081"].every(ccn=>d.wage.cases.some(r=>r.ccn===ccn)) &&
   ["ctearly","hcris-2023"].every(id=>d.wage.coverage?.some(r=>r.edition===id && r.reports===r.agree+r.differ));
 if(!valid){
  by("main").innerHTML='<h1>Provider evidence unavailable</h1><p>Check the <a href="tracker.html#relationships">selected source editions</a> before using these comparisons.</p>';
  return;
 }
 const note=s=>'<p class="iSmall">'+esc(s)+'</p>';
 const small=s=>'<small>'+esc(s)+'</small>';
 const heading=s=>'<h3 class="relHero">'+esc(s)+'</h3>';
 const details=(s,body)=>'<details><summary>'+esc(s)+'</summary>'+body+'</details>';
 const section=(s,body)=>'<div class="relRecord"><h4>'+esc(s)+'</h4>'+body+'</div>';
 const highlight=(s,body)=>'<div class="relNote"><p class="eyebrow">'+esc(s)+'</p>'+body+'</div>';
 const pairLink=(ccn,label)=>'<a href="relationships.html?ccn='+encodeURIComponent(ccn)+'#search">'+esc(label)+'</a>';
 const trace=ccn=>'<a class="relUrl" href="observatory.html?ccn='+encodeURIComponent(ccn)+'#trace">Trace the Medicare worksheets →</a>';
 const postal=s=>String(s??"").replace(/^(\d{5})(\d{4})$/,"$1-$2").replace(/^(\d{5})-$/,"$1");
 const location=x=>[x.address,x.city,[x.state,postal(x.zip)].filter(Boolean).join(" ")].filter(Boolean).join(", ")||"Address unavailable";
 const address=x=>'<span>'+esc(location(x))+'</span>';
 const sourceRow=(s,n)=>s+" · Record "+fmt(n);
 const span=(a,b)=>a+" – "+b;
 const period=r=>span(r.start,r.finish);
 const primary=p=>p.links.find(l=>l.role==="primary")?.npi;
 const linkRole=l=>l.role==="primary"?"Primary":"Additional";
 const roleRef=(p,l)=>linkRole(l)+" NPI · "+(l.additional_row?"Additional file record "+fmt(l.additional_row):"Enrollment record "+fmt(p.enrollment.row));
 function addressCard(title,x){
  return section(title,x?'<b>'+esc(x.name)+'</b>'+address(x)+small("Record "+fmt(x.row)):small("No matched record in this edition."));
 }
 function enrollment(p){
  const e=p.enrollment;
  return section("Medicare enrollment · Dec 5, 2024",e?'<b>'+esc(e.legal)+'</b>'+
   (e.dba && e.dba!==e.legal?'<span>'+esc(e.dba)+'</span>':"")+address(e)+
   small("Enrollment "+e.id+" · Record "+fmt(e.row))+small("Associate ID "+e.associate):small("No enrollment match in this snapshot."));
 }
 function filings(p){
  return p.periods.map(r=>section("Medicare report "+r.report,'<b>'+esc(period(r))+'</b>'+
   (r.summary?'<span>'+esc(r.summary.name)+'</span>'+address(r.summary)+
    small(sourceRow("CMS summary · Report "+r.summary.report,r.summary.row)):small("No same-period CMS summary match.")))).join("");
 }
 function affiliations(p){
  const systems=p.systems.map(s=>'<b>'+esc(s.name||"No system listed")+'</b>'+small([s.id,"Mirror row "+fmt(s.row)].filter(Boolean).join(" · "))).join("");
  const events=p.events.map(e=>'<b>'+esc(e.date+" · "+e.kind)+'</b>'+
   small([e.role,e.peer?"Other CCN "+e.peer:"","Record "+fmt(e.row)].filter(Boolean).join(" · "))).join("");
  return section("AHRQ system linkage · 2023",systems||small("No linked system in this edition."))+
   section("Ownership events through Dec 5, 2024",events||small("No linked event from the report period through the enrollment snapshot."));
 }
 function taxes(p){
  const rows=p.tax.map(t=>{
   const reviewed=t.rule==="reviewed";
   return '<div><span class="'+(reviewed?"relKey":"relReview")+'">'+
    (reviewed?"Reviewed listing":"Candidate · Needs review")+'</span><b>'+esc(t.name)+'</b>'+address(t)+
    (t.license?small("License "+t.license):"")+small(period(t))+
    small((t.group?"Group return · ":"")+t.filer+" · EIN "+t.ein)+
    (t.subordinate?small("Subordinate EIN "+t.subordinate):"")+
    small("Return "+t.oid+" · Table "+t.tid+" · Record "+fmt(t.row))+'</div>';
  });
  return section("Schedule H · Tax year 2023",rows.join("")||small("No linked facility listing. Coverage is incomplete."));
 }
 function branch(p,npi){
  const l=p.links.find(l=>l.npi===npi),q=p.qies;
  return '<div><strong>CCN '+esc(p.ccn)+'</strong><b>'+esc(q.city+", "+q.state+" "+q.zip)+'</b>'+
   '<span>'+esc(q.address)+'</span>'+small(linkRole(l)+" NPI")+'</div>';
 }
 function compareCard(p,npi){
  const l=p.links.find(l=>l.npi===npi);
  return '<article class="iPanel"><p class="eyebrow">CCN '+esc(p.ccn)+'</p>'+heading(p.qies.name)+
    '<p class="iSmall">'+esc(roleRef(p,l))+'</p>'+
    section("QIES directory · Dec 2, 2024",address(p.qies)+small("Record "+fmt(p.qies.row)))+
    enrollment(p)+addressCard("CMS Care Compare · November 2026",p.directory)+
    (p.ccn==="360144"?note("The cost report summary lists a different street. The directory and reviewed tax listing both give Harvard Road."):"")+
    details("Reports, system and ownership",filings(p)+affiliations(p))+
    details("Schedule H facility listings",taxes(p))+
    '<div class="iLinks">'+pairLink(p.ccn,"See every linked NPI →")+trace(p.ccn)+'</div></article>';
 }
 const select=by("pairSelect");
 const pairFor=npi=>d.pairs.find(r=>r.npi===npi);
 const examples={sanford:firstNpi,sameZip:d.pairs.find(r=>[r.a,r.b].includes("241381"))?.npi,
   aspirus:d.pairs.find(r=>[r.a,r.b].includes("520019"))?.npi};
 const pairCount=new Map();
 for(const r of d.pairs){
  const territories=[r.a,r.b].map(ccn=>provider.get(ccn).qies.city);
  const label=territories[0]===territories[1]?territories[0]:territories.join(" / ");
  const system=provider.get(r.a).systems.find(s=>s.name && provider.get(r.b).systems.some(t=>t.id===s.id));
  select.add(new Option([r.npi,system?.name,label].filter(Boolean).join(" · "),r.npi));
  const k=pairKey(r);
  pairCount.set(k,[...(pairCount.get(k)||[]),r.npi]);
 }
 by("pairScope").textContent="In the October 2026 edition of Medicare’s FY2023 archive, I found "+
  fmt(count.shared_reports)+" reports connected by "+fmt(count.shared_npis)+" shared NPIs. Two Medicare directories list separate locations for both providers in each of the "+fmt(count.pairs)+
  " pairs. I could also trace "+fmt(count.tax_pairs)+
  " pairs to separate facility listings on a tax return for the same period.";
 function compare(){
  const r=pairFor(select.value),a=provider.get(r.a),b=provider.get(r.b);
  const sameZip=r.same_zip?"Same ZIP, different streets. ":a.qies.state!==b.qies.state?"Different states. ":"Different ZIP codes. ";
  const links=pairCount.get(pairKey(r));
  by("pairDiagram").innerHTML='<div class="relRoot"><b>NPI '+esc(r.npi)+'</b><span>'+
   esc("Same Medicare associate ID "+a.enrollment.associate)+'</span></div><div class="relBranches">'+
   branch(a,r.npi)+branch(b,r.npi)+'</div>'+
    note(sameZip+"The enrollment IDs differ. The primary NPIs are "+primary(a)+" and "+primary(b)+".")+
   (links.length>1?note("This pair shares "+links.length+" NPIs. Compare "+links.join(" and ")+" in the selector."):"");
  const match=r.match?"The registry address matches CCN "+r.match+".":"Neither QIES street address matches the full registry address.";
  const registry=highlight("NPI registry · Dec 14, 2026 · "+r.npi,
   '<p><strong>'+esc(match)+'</strong> '+esc(r.registry.name)+' · '+esc(location(r.registry))+'</p>'+
   small("NPPES record "+fmt(r.registry.row))+
   (r.registry.aliases||[]).map(x=>small(x.name+" · Other names record "+fmt(x.row))).join(""));
  const sharedReturn=a.tax.find(t=>t.rule==="reviewed" && b.tax.some(u=>u.rule==="reviewed" && u.oid===t.oid && t.tid!==u.tid));
  by("pairDetails").innerHTML=registry+'<div class="relGrid">'+compareCard(a,r.npi)+compareCard(b,r.npi)+'</div>'+
   (sharedReturn?note("Both facilities appear as separate listings on the same tax return for "+period(sharedReturn)+". Schedule H does not give the CCNs. I checked each listing against the location and reporting dates."):
    note("I could not corroborate this pair with two reviewed listings on the same tax return."));
  for(const [id,npi] of Object.entries(examples))by(id).setAttribute("aria-pressed",String(npi===r.npi));
 }
 for(const [id,npi] of Object.entries(examples))by(id).addEventListener("click",()=>{select.value=npi;compare()});
 select.addEventListener("change",compare);
 select.value=pairFor(url.get("npi"))?.npi||firstNpi;
 compare();


 // Different fiscal periods are retained to explain a failed match, never compared as revisions.
 const wageSources=new Map(d.wage.sources.map(s=>[s.id,s.url]));
 const latest=d.wage.coverage.find(r=>r.edition==="hcris-2023");
 const prior=d.wage.coverage.find(r=>r.edition==="ctearly");
 const total=latest.reports+prior.reports;
 by("wageCoverage").innerHTML='<p class="iIntro">I traced all '+fmt(total)+
  ' numeric provider rows in the corrected FY2027 wage file to the exact reporting period. <strong>'+
  fmt(latest.agree+prior.agree)+' matched both dollar amounts.</strong></p>'+
  '<p>I checked the October 2026 edition of the FY2023 archive first. I matched '+fmt(latest.reports)+
  ' rows by provider number and both dates. For the remaining '+(prior.reports===2?"two":fmt(prior.reports))+' rows I went back to April 2025.</p>'+
  '<p class="iSmall">Wage-related costs and total wages on S-3 Part III, lines 5 and 6, agree for '+fmt(latest.agree)+' of the October matches and '+
  fmt(prior.agree)+' of the April matches. The other '+fmt(latest.differ+prior.differ)+' rows have at least one difference.</p>';
 function source(id,label){
  const href=wageSources.get(id);
  return href?.startsWith("https://")?'<a href="'+esc(href)+'">'+esc(label)+'</a>':esc(label);
 }
 const money=n=>Number.isSafeInteger(n)?new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",minimumFractionDigits:n%100?2:0}).format(n/100):"Missing";
 const dates=x=>span(x.first_day,x.last_day);
 const wageTable=items=>'<div class="iScroll" tabindex="0"><table><thead><tr><th scope="col">Edition</th>'+
   '<th scope="col">Line 5 · Costs</th><th scope="col">Line 6 · Wages</th></tr></thead><tbody>'+
   items.map(x=>'<tr><th scope="row">'+source(x.source,x.stage)+small("Row "+fmt(x.row))+'</th>'+
    '<td>'+money(x.benefits_cents)+'</td><td>'+money(x.wages_cents)+'</td></tr>').join("")+'</tbody></table></div>';
 const wageButtons=[...by("wageCase").querySelectorAll("button")];
 function wage(ccn){
  const x=d.wage.cases.find(c=>c.ccn===ccn);
  const first=x.history[0],final=x.history.at(-1);
  const sale=x.ownership;
  wageButtons.forEach((b,i)=>b.setAttribute("aria-pressed",String(["050757","390081"][i]===ccn)));
  by("wageWhy").innerHTML=heading(x.name)+note(x.explanation)+
   (sale?note("The ownership record gives seller CCN "+sale.seller_ccn+" and buyer CCN "+sale.buyer_ccn+"."):
    '<p class="iSmall">The termination falls in federal FY2023, before the calendar-year report began. '+
    source("dshPools27","In the final rule (91 FR 49791)")+', CMS says FY2023 inpatient prospective payment hospitals could remain in the wage data after termination if their records passed reasonableness checks.</p>')+
   '<p class="iSmall">'+source("ipsf27","Provider file")+' · Termination '+esc(x.termination)+
   (x.qies_row?' · QIES record '+fmt(x.qies_row):'')+
   (sale?' · '+source("ownership","Ownership record "+sale.row):' · '+source("form","Dietary contract line 35"))+'</p>'+
   (x.qies_row?note("The unfiltered December 2024 QIES file confirms the termination date. The active hospital list excludes this CCN."):"")+
   (x.early.detail?details("Missing cell or reported zero?",
    note("The April archive skips dietary contract line 35 between numeric rows "+x.early.detail.adjacent_rows.map(fmt).join(" and ")+
      ". The preliminary wage file explicitly reports zero. I preserved that difference.")+
    note("The earlier report names contractor "+x.early.detail.contractor+" at ALPHA row "+fmt(x.early.detail.contractor_row)+".")):"");
  const receipt=(label,r)=>section(label,source(r.edition,dates(r))+
   small("Report "+r.report+" · "+fmt(r.days)+" days · RPT row "+fmt(r.rpt_row))+
   small("Line 5 "+money(r.benefits_cents)+" · Line 6 "+money(r.wages_cents))+
   small("NMRC rows "+fmt(r.row5)+" and "+fmt(r.row6)));
  by("wageTrace").innerHTML=heading(x.disposition)+
   receipt("April 2025 archive · Matches wage period",x.early)+
   receipt("Most recent period in October 2026 files · Different dates",x.latest)+
   '<p class="iSmall">The earlier report agrees with the preliminary wage file on both lines. The amounts below cover '+esc(dates(first))+'.</p>'+
   wageTable([first,final])+
   (x.delta_cents?note("Line 6 rose by "+money(x.delta_cents)+". The dietary contract line rose by the same amount. Line 5 stayed fixed."):
     note("Both lines are unchanged through the correction."))+
   details("See all six wage releases",wageTable(x.history)+
    note("Row numbers include the header. The corrected provider listing for area "+x.area+" shows "+money(x.adjusted_cents)+
     " in adjusted wages at row "+fmt(x.adjusted_row)+". Those wages enter the area calculation."));
 }
 wageButtons.forEach((b,i)=>b.addEventListener("click",()=>wage(["050757","390081"][i])));
 wage("050757");


 // Search all linked names, NPIs and literal CCNs. A suffix is part of the key.
 const query=by("providerSearch"),results=by("providerSelect");
 const normalize=x=>String(x??"").trim().replace(/(\d{2})-(\d{7})\b/g,"$1$2").toUpperCase();
 const index=d.providers.map(p=>{
  const fields=[p.ccn,p.name,p.state,...p.periods.flatMap(r=>[r.report,r.summary?.name]),
    ...[p.qies,p.directory,p.enrollment].flatMap(x=>x?[x.name,x.legal,x.dba,x.id,x.associate,x.address,x.city,x.state,x.zip]:[]),
    ...p.links.flatMap(l=>[l.npi,...l.peers]),...p.tax.flatMap(t=>[t.ein,t.subordinate,t.filer,t.name,t.zip]),
    ...p.systems.flatMap(s=>[s.name,s.id])];
  return {p,index:normalize(fields.join(" ")),label:[p.ccn,p.name,p.state].filter(Boolean).join(" · ")};
 });
 const listNPIs=(p,q)=>{
  if(!p.links.length)return note("No NPI links in this enrollment snapshot. The reports remain available.");
  const items=p.links.map(l=>{
   const related=l.peers.map(ccn=>provider.has(ccn)?pairLink(ccn,"CCN "+ccn):esc(ccn)+" (no October FY2023 report)").join(", ");
   const selected=l.npi===q||l.peers.includes(q);
   const npi=pairFor(l.npi)?'<a href="relationships.html?npi='+encodeURIComponent(l.npi)+'#pairs">'+esc(l.npi)+'</a>':esc(l.npi);
   return '<li'+(selected?' class="relCurrent"':'')+'><b>'+npi+'</b> · '+esc(linkRole(l))+
    (related?'<div>Also linked to '+related+'</div>':"")+
    small(l.additional_row?"Additional NPI record "+fmt(l.additional_row):"Enrollment record "+fmt(p.enrollment.row))+'</li>';
  });
  return '<ul class="relLinks">'+items.join("")+'</ul>';
 };
 function showProvider(){
  const p=provider.get(results.value),q=normalize(query.value),n=results.options.length;
  if(!p){
   by("providerStatus").textContent="No matching records in these sources. Check the spelling or clear the search.";
   by("providerTrace").replaceChildren();
   return;
  }
  const other=p.links.find(l=>l.peers.includes(q));
  let message=fmt(n)+(n===1?" reporting provider":" reporting providers")+
   " · Showing "+p.ccn+" · "+p.name+".";
  if(other && !provider.has(q))message+=" "+q+" appears only as a linked enrollment number. It shares NPI "+other.npi+" with "+p.ccn+".";
  else if(other)message+=" The selected provider shares NPI "+other.npi+" with "+q+".";
  else if(q && n>1)message+=" Multiple records match. Choose the provider and verify its dates.";
  by("providerStatus").textContent=message;
  by("providerTrace").innerHTML='<div class="relGrid"><article class="iPanel"><p class="eyebrow">CCN '+esc(p.ccn)+
   ' &nbsp; / &nbsp; '+fmt(p.periods.length)+(p.periods.length===1?" report":" reports")+'</p>'+heading(p.name)+
    filings(p)+trace(p.ccn)+addressCard("QIES directory · Dec 2, 2024",p.qies)+
    addressCard("CMS Care Compare · November 2026",p.directory)+affiliations(p)+taxes(p)+'</article>'+
   '<article class="iPanel"><p class="eyebrow">Enrollment &nbsp; / &nbsp; Dec 5, 2024</p>'+
   heading(fmt(p.links.length)+(p.links.length===1?" linked NPI":" linked NPIs"))+enrollment(p)+
   note("An NPI can appear on more than one CCN. Follow linked provider numbers where a report is available.")+
   listNPIs(p,q)+'</article></div>';
 }
 function find(){
  const q=normalize(query.value),terms=q.split(/\s+/).filter(Boolean);
  const isCCN=provider.has(q) || /^\d{2}[A-Z]\d{3}[A-Z]?$/.test(q);
  const subset=index.filter(item=>isCCN?
   item.p.ccn===q || item.p.links.some(l=>l.peers.includes(q)):
   terms.every(t=>item.index.includes(t)));
  const preferred=provider.has(q)?q:!q?"390006":subset[0]?.p.ccn;
  const container=document.createDocumentFragment();
  for(const {p,label} of subset)container.append(new Option(label,p.ccn,false,p.ccn===preferred));
  results.replaceChildren(container);
  results.disabled=!subset.length;
  showProvider();
 }
 function searchFor(value){
  query.value=value;
  find();
 }
 query.addEventListener("input",find);
 results.addEventListener("change",showProvider);
 by("resetProvider").addEventListener("click",()=>searchFor(""));
 for(const button of document.querySelectorAll("[data-query]"))button.addEventListener("click",()=>searchFor(button.dataset.query));
 by("providerScope").textContent="Search "+fmt(count.providers)+" CCNs across "+fmt(count.reports)+
  " filings. Keep leading zeros and suffixes. A linked provider number can appear in these results even when it has no report of its own in this edition.";
 if(count.associate_groups)by("providerScope").textContent+=" I found "+fmt(count.associate_groups)+
  " groups of filings with the same associate ID and dates across different CCNs, covering "+fmt(count.associate_reports)+" reports.";
 const request=url.get("ccn");
 searchFor(/^[a-zA-Z0-9]{6,7}$/.test(request)?request:"");
 by("iVersion").textContent="Provider relationships "+d.release+" · Browser edition "+d.id+" · Medicare warehouse "+d.warehouse;
})();
