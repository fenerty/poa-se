"use strict";
const {mission,study:analysis,panel}=window.POA_LEDGER_INPUTS;
if(mission.inputs.finance!==R.id || analysis.inputs.atlas!==R.id ||
   analysis.inputs.mission!==mission.id || panel.inputs.study!==analysis.id){
  throw Error("The guide and tracker need the same source editions as the atlas and study.");
}
const allSources=[...MOC_SOURCES,...OPPORTUNITIES];
const catalog=allSources.filter(v=>!v.active&&!v.watch);
const probes=new Map(allSources.map(v=>[v.id,v]));
const source=(id)=>{
  if(["origins","cms-service-area"].includes(id))return '<a href="#origins">Medicare patient origins</a>';
  if(["phc4","phc4-finance"].includes(id))return '<a href="#phc4">Pennsylvania financial reports</a>';
  if(["sites340b","hrsa-sites"].includes(id))return '<a href="#sites340b">340B registrations</a>';
  if(id==="dempsey")return '<a href="#dempsey">Dempsey original reports and revisions</a>';
  if(id==="retirement")return '<a href="#retirement">Retirement costs and wage floors</a>';
  if(id==="connecticut")return '<a href="#connecticut">Connecticut and public research</a>';
  if(id==="wage")return '<a href="#wage">Medicare wage index</a>';
  if(id==="payments")return '<a href="#payments">Medicare pricing</a>';
  if(id==="ancillary")return '<a href="#ancillary">National charge audit</a>';
  if(id==="retained")return '<a href="#retained">Published hospital income</a>';
  if(id==="publication")return '<a href="#publication">Revenue and published figures</a>';
  if(id==="staffing")return '<a href="#staffing">Staffing after buyouts</a>';
  if(id==="labor")return '<a href="#labor">Contract labor</a>';
  if(id==="investigations")return '<a href="#investigations">Published findings</a>';
  if(id==="research-trace")return '<a href="#research-trace">Financial figures in published research</a>';
  if(id==="agent-triage")return '<a href="#news">News triage</a>';
  if(id==="geisinger")return '<a href="#geisinger">Geisinger leadership records</a>';
  if(id==="news")return '<a href="#news">Leadership news monitor</a>';
  if(id==="persistence")return '<a href="#persistence">Signals across report editions</a>';
  if(id==="campus")return '<a href="#campus">Shared financial totals</a>';
  if(id==="proof")return '<a href="#proof">Report reviews and state margin reversals</a>';
  if(id==="national")return '<a href="#national">Financial integrity and revisions</a>';
  if(id==="case-audits")return '<a href="#integrity">Three hospital investigations</a>';
  if(id==="worksheet"||id==="local-roles"||probes.get(id)?.watch)return '<a href="#watch">'+esc(probes.get(id)?.name||(id==="worksheet"?"G-2 worksheets":"Leadership notices"))+'</a>';
  if(["benefit_history","pay_history","clinical_history"].includes(id))return '<a href="#longitudinal">'+({benefit_history:"Annual benefits",pay_history:"Annual CEO pay",clinical_history:"Outcome history"}[id])+'</a>';
  if(id==="cms-cost")return '<a href="tracker.html#editions">CMS cost reports</a>';
  if(id==="geography")return '<a href="tracker.html#geometry">State boundaries</a>';
  return '<a href="#'+id+'">'+esc(probes.get(id).name)+'</a>';
};
const block=(id,summary,content,cls="")=>'<details id="'+id+'"><summary class="'+cls+'">'+summary+'</summary><div class="receipt">'+content+'</div></details>';
// These two CSVs belong to the claims release, outside the Form 990 and study ledger.
// Keep their original source anchors available on both reference pages.
const studySources=allSources.filter(i=>i.active&&i.ledger!=="claims");
by("claimsSources").innerHTML=allSources.filter(i=>i.ledger==="claims").map(i=>block(i.id,
  '<b>'+esc(i.name)+'</b> · '+esc(i.edition),
  '<p>'+esc(i.evidence)+'</p><p>'+esc(i.grain)+' · '+esc(i.join)+'</p><p>'+esc(i.caveat)+'</p>'+
  '<p>Captured '+esc(i.captured_at)+' · '+fmt(i.bytes)+' bytes</p><p>SHA-256 <code>'+esc(i.sha256)+'</code></p>'+
  '<a href="'+esc(i.file)+'">CMS CSV ↗</a> · <a href="'+esc(i.url)+'">Dataset description ↗</a>')).join("");
function showProof(){
  const d=window.MOC_PROOF, national=window.MOC_NATIONAL;
  if(!d||!national||d.inputs.national!==national.id||national.inputs.atlas!==R.id){
    by("proof").innerHTML='<h2>Report review unavailable</h2><p>Check the selected national and financial releases before interpreting the comparisons.</p>';
    return;
  }
  const review=d.review,stats=d.stats,ctx=d.context;
  const base="../data/proof/"+d.id+"/";
  const labels={reconciled:"Reconciled",scenario:"Scenario",corroborated:"Corroborated",scope:"Scope only",open:"Open"};
  const counts=Object.entries(review.counts).map(([k,n])=>fmt(n)+" "+labels[k].toLowerCase()).join(" · ");
  by("proofScope").textContent="The national screen flagged "+review.selected+" reports for focused review. Removing the "+review.previous+
    " reports already identified by the earlier exact-dollar checks leaves "+review.rows.length+" reports from "+review.ccns+" provider numbers.";
  if(page==="guide"){
    const pa=d.flips.find(g=>g.id==="PA-CAH-2024"),test=ctx.paTest;
    const flagged=new Set(d.flips.flatMap(g=>g.drivers.map(r=>r.report)));
    const overlap=review.rows.filter(r=>flagged.has(r.report));
    by("proofOverlap").innerHTML="Omitting reports flagged by any national check changes the sign in "+fmt(stats.reversals)+" of "+fmt(stats.groups)+
      " groups. Of the "+fmt(flagged.size)+" flagged reports in those groups, "+(overlap.length===1?"only one appears":fmt(overlap.length)+" appear")+
      " among the "+fmt(review.rows.length)+" reviews above. "+
      overlap.map(r=>'<a href="proof.html?report='+esc(r.report)+'">See '+esc(r.name)+' · '+esc(r.year)+'</a>').join(" · ");
    const rate=(n,v)=>(n<0?"−":"+")+(Math.abs(n)*100/v).toFixed(2)+"%";
    by("proofExample").textContent="With all "+pa.base[0]+" reports, the pooled margin is "+rate(pa.base[4],pa.base[5])+
      ". Omitting Endless Mountains changes it to "+rate(pa.after[4],pa.after[5])+
      ". Using the audited patient revenue and operating expense for that hospital instead gives "+rate(test.service,test.net)+".";
    return;
  }
  by("proofRelease").textContent="Financial integrity / Local release "+d.id;
  by("proofManifest").href=base+"manifest.json";
  by("proofCSV").href=base+"drivers.csv";
  by("proofMetrics").innerHTML=[
    [review.documents,"distinct captured files for the report reviews","proof.html","Read the reviews"],
    [fmt(stats.reversals)+" / "+fmt(stats.groups),"state, type and year groups where the pooled margin changes sign","reversals.html","Explore reversals"],
    [stats.single,"reversals where removing a single report suffices","reversals.html?case=PA-CAH-2024","Open Pennsylvania"],
    [stats.reports,"flagged reports across the reversal groups",base+"drivers.csv","Inspect the rows"]
  ].map(([value,label,href,action])=>'<div class="tile"><b>'+esc(value)+'</b><span>'+label+'</span><a href="'+esc(href)+'">'+action+' →</a></div>').join("");
  by("proofReportTitle").textContent="Review decisions · "+counts;
  by("proofCases").innerHTML=review.rows.map(r=>block("proof-report-"+r.report,
    '<strong>'+esc(r.name)+'</strong> · FY '+esc(r.year)+' · '+esc(r.report)+' · <span class="tag">'+esc(labels[r.verdict])+'</span>',
    '<p>CCN '+esc(r.ccn)+' · '+esc(r.begin)+' to '+esc(r.end)+'</p><p>'+esc(r.detail)+'</p><p><strong>Limit</strong> · '+esc(r.limitation)+'</p>'+
    '<p>Sources checked · '+r.searched.map(esc).join(" · ")+'</p><div class="toolbar"><a href="proof.html?report='+esc(r.report)+'">Review the evidence</a>'+
    '<a href="profile.html?ccn='+esc(r.ccn)+'&amp;report='+esc(r.report)+'">CMS worksheet entries</a></div>')).join("");
  const editions=new Map();
  function add(meta,note,record){
    const key=meta.path||meta.url;
    if(!editions.has(key))editions.set(key,{meta,uses:[]});
    editions.get(key).uses.push({note,record});
  }
  for(const r of review.rows)for(const s of r.sources)add(s,s.locator,r);
  const captureCount=()=>[...editions.values()].filter(e=>e.meta.path).length;
  if(captureCount()!==review.documents)throw Error("Review document count mismatch");
  for(const t of ctx.tax)add({...t,title:t.filer+" · Form 990 · "+t.year,publisher:"GivingTuesday 990 Data Lake"},
    t.oid+" · EIN "+t.ein+" · "+t.begin+" to "+t.end+" · "+t.listings+" hospital listings. Return timestamp "+t.submitted+".");
  for(const t of ctx.pa)add({...t,title:"Endless Mountains Health Systems · "+t.year+" audit",publisher:"Federal Audit Clearinghouse"},
    t.id+" · Combining schedule, page "+t.page+". Patient revenue $"+fmt(t.patient)+" and expense $"+fmt(t.expense)+".");
  const state=window.MOC_WATCH.sources.find(t=>t.url===ctx.ca.url);
  add({...state,title:state.name,publisher:"California HCAI"},"Facility "+ctx.ca.facility+" · "+ctx.ca.name+" · Record "+ctx.ca.row+" in the state extract reused from the earlier case study.");
  const files=captureCount(),links=editions.size-files;
  const host=by("proofSources");
  by("proofLedgerTitle").textContent="Inspect "+files+" captured files and "+links+" link-only "+(links===1?"reference":"references");
  by("proofSourceNote").textContent=review.documents+" files support the reviews, including the three Maine sources already in the national release. "+
    "The state comparisons also use "+ctx.tax.length+" tax returns, "+ctx.pa.length+" Pennsylvania audits and one California extract. Each file appears once. Publisher links need internet access.";
  const entries=[...editions.values()];
  host.innerHTML=entries.map(({meta:s,uses},index)=>{
    const date=s.modified?"Source modified · "+esc(s.modified):"Publication date · "+esc(s.published||"Unconfirmed");
    const stamp=s.checked?" · Checked "+esc(s.checked):"";
    const file=s.path?'<p>Captured '+esc(s.captured_at)+' · '+fmt(s.bytes)+' bytes<br>SHA-256 <code>'+esc(s.sha256)+'</code></p>'+
      '<a href="../'+esc(s.path)+'">Captured file</a> · ':'<p>Reference page checked online. No local file or digest.</p>';
    const notes=uses.map(({note,record:r})=>'<p>'+(r?'<a href="proof.html?report='+esc(r.report)+'">Report '+esc(r.report)+'</a> · ':"")+esc(note)+'</p>').join("");
    const heading='<strong>'+esc(s.title)+'</strong> · '+(s.path?size(s.bytes):"Link checked");
    return block("proof-file-"+index,heading,'<p>'+esc(s.publisher)+' · '+date+stamp+'</p>'+notes+file+'<a href="'+esc(s.url)+'">Publisher ↗</a>');
  }).join("");
  const tokens=entries.map(({meta:s,uses})=>[s.title,s.publisher,s.path,s.url,s.sha256,s.published,s.captured_at,
    ...uses.flatMap(({note,record:r})=>[note,r?.name,r?.state,r?.report,r?.ccn,r?.year])].join(" ").toLowerCase());
  const search=by("proofQuery");
  function match(){
    const words=search.value.toLowerCase().trim().split(/\s+/);
    let n=0;
    tokens.forEach((v,i)=>{
      const ok=words.every(word=>v.includes(word));
      host.children[i].hidden=!ok;
      if(ok)n++;
    });
    by("proofFound").textContent=n+" of "+entries.length+" source entries";
  }
  search.oninput=match;
  match();
  by("proofHashes").innerHTML='<p>Uses <a href="#national">national release '+esc(national.id)+'</a> · DuckDB '+esc(d.inputs.duckdb)+'</p>'+
    Object.entries(d.inputs.files).map(([file,sha])=>'<p><a href="../'+esc(file)+'">'+esc(file)+'</a> · SHA-256 <code>'+esc(sha)+'</code></p>').join("");
}
function showOriginLedger(){
  if(page!=="tracker")return;
  const o=window.MOC_ORIGINS,p=window.MOC_PHC4,h=window.MOC_340B,t=window.MOC_TRACE;
  const title=(node,analysis)=>by(node).textContent="Local release · "+analysis.id;
  const unavailable=node=>{by(node).innerHTML="<h2>Evidence unavailable</h2><p>Verify this analysis and its source editions before using the results.</p>"};
  function receipt(entry,description){
    const label=[entry.publisher,entry.title].filter(Boolean).join(" · ");
    const when=entry.published?"Published "+entry.published:entry.as_of?"As of "+entry.as_of:
      entry.modified?"File modified "+entry.modified:"Publication date unavailable";
    const member=entry.member?"Compressed member "+entry.member+" · ":"";
    return `<article><a href="${esc(entry.url)}">${esc(label)} ↗</a>
     <p>${esc(when)} · Captured ${esc(entry.captured_at)} · ${fmt(entry.bytes)} bytes</p>
     <p>${esc(description)}</p>
     <p>${esc(member)}SHA-256 <code>${esc(entry.sha256)}</code></p>
     ${entry.member?`<p>Decoded CSV · ${fmt(entry.csv_bytes)} bytes · SHA-256 <code>${esc(entry.csv_sha256)}</code></p>`:""}</article>`;
  }
  if(o?.suppression&&o.inputs.study===analysis.id&&o.inputs.watch===window.MOC_WATCH?.id&&o.inputs.mission===mission.id){
    title("originRelease",o);
    const dir="../data/origins/"+o.id+"/";
    by("originManifest").href=dir+"manifest.json";
    by("originCSV").href=dir+"comparisons.csv";
    const {all,calendar}=o.suppression;
    by("originRanges").textContent=`Of ${all.shifted[0]} shifts in area poverty of at least one point, ${all.retained[0]} keep the threshold and direction. For the ${calendar.n} exact calendar periods, ${calendar.retained[0]} of ${calendar.shifted[0]} do. Independent checks reconstruct each ZIP’s weights and solve for both endpoints. The regression results remain separate.`;
    const stats=o.totals;
    by("originFiles").innerHTML=`<p><strong>${fmt(stats.excluded.Included)} of ${fmt(stats.baseline)} reports</strong> qualify for the paired comparison. The poverty estimate shifts at least one percentage point for ${fmt(o.shifts[0].atLeastOne)}. The national source contains ${fmt(stats.visible)} visible and ${fmt(stats.hidden)} masked hospital–ZIP rows.</p>`+
      o.sources.map(e=>receipt(e,fmt(e.rows)+" rows"+(e.catalog_modified?" · CMS catalog modified "+e.catalog_modified:""))).join("");
  }else unavailable("origins");
  if(p&&p.filing?.oid===o?.filing?.oid&&p.filing?.benefit===o?.filing?.net){
    title("phc4Release",p);
    by("phc4Finding").textContent=p.rows.length+" hospital periods at Endless Mountains align with hospital statements and tax returns. All "+p.unmatched.length+" Geisinger comparisons fail the fiscal date check. The Geisinger return reports "+p.filing.facilities.length+" facilities together.";
    by("phc4Files").innerHTML=p.editions.map(e=>{
      const r=p.rows.find(q=>q.phc4_year===e.year);
      return receipt(e,"Endless Mountains on PDF pages "+r.source_page+"–"+r.margin_page+
        ". Definitions on page "+e.definitions_page+" and fiscal dates in footnote 1 on page "+e.footnote_page+".");
    }).join("")+`<article><a href="${esc(p.filing.url)}">Geisinger Medical Center · 2024 Form 990 ↗</a>
      <p>${esc(p.filing.oid)} · ${esc(p.filing.begin)} to ${esc(p.filing.end)} · Schedule H, parts I and V</p>
      <p>Group ${esc(p.filing.group)} · $${fmt(p.filing.benefit)} net community benefit reported once for the filing. <a href="../config/phc4.lock.json">Original XML, capture date and hash</a></p></article>`;
  }else unavailable("phc4");
  if(h){
    title("siteRegistrationRelease",h);
    const s=h.summary,danville=h.parents.find(v=>v.id==="DSH390006");
    by("siteRegistrationFinding").textContent=s.matched_providers+" of "+s.providers+" selected Medicare provider numbers matched the HRSA register. Danville had "+danville.active_children+" participating child registrations at "+danville.addresses+" normalized address labels across "+danville.zips+" ZIP codes.";
    by("siteRegistrationFiles").innerHTML=receipt(h.source,fmt(h.source.rows)+" rows · "+h.source.sheet+" worksheet · Header on row "+h.source.header_row+". Danville parent DSH390006 on row "+danville.record+".");
  }else unavailable("sites340b");
  const pub=window.POA_PUBLICATION;
  if(pub?.national===window.MOC_NATIONAL?.id&&pub?.annual){
    title("publicationRelease",pub);
    const sum=k=>pub.annual.reduce((n,r)=>n+r[k],0);
    by("publicationFinding").textContent=fmt(sum("linked"))+" of "+fmt(sum("records"))+" Hospital Cost Tool rows linked by provider and both dates. "+fmt(sum("four_exact"))+" agree on all four dollar fields. One report matches the new test in "+fmt(pub.scan.tested)+" eligible filings. Two Form 990 returns independently check the revenue trend.";
    by("publicationFiles").innerHTML=pub.sources.map(s=>receipt(s,s.locator)).join("")+
     Object.entries(pub.outputs).map(([name,m])=>'<p>'+esc(name)+' · '+fmt(m.bytes)+' bytes · SHA-256 <code>'+esc(m.sha256)+'</code></p>').join("");
  }else unavailable("publication");
  const retained=window.POA_RETAINED;
  if(retained?.counts&&retained.publication===pub?.id&&retained.investigations===window.MOC_INVESTIGATIONS?.id){
    title("retainedRelease",retained);
    const c=retained.counts;
    by("retainedFinding").textContent=c.periods+" hospital periods across "+c.providers+" providers. "+c.exact+" match Medicare income exactly. Independent accounts challenge "+c.supported+" figures. YieldGuard publishes "+c.reused+" exact matches including "+c.both+" of the challenged figures.";
    by("retainedFiles").innerHTML=retained.sources.map(s=>receipt(s,s.locator)).join("")+
      "<p>Parent publication.parquet · SHA-256 <code>"+esc(retained.warehouse)+"</code></p>"+
      "<p>Medicare reports.parquet · SHA-256 <code>"+esc(retained.projection)+"</code></p>";
  }else unavailable("retained");
  const chargeAudit=window.POA_ANCILLARY;
  const payments=window.POA_PAYMENTS;
  const wage=window.POA_WAGE;
  if(wage?.case&&wage.parent===payments?.id){
    title("wageRelease",wage);
    by("wageFinding").textContent=wage.case.changes.length+" FY2024 hospital indexes changed. "+
      wage.floor.cn.states.length+" rural benchmarks reproduced in each FY2027 edition. "+
      fmt(wage.versions.changed)+" rates differ between the corrected text and Excel tables.";
    by("wageFiles").innerHTML=wage.sources.map(s=>receipt(s,s.locator)).join("");
  }else unavailable("wage");
  const ct=window.POA_CT;
  if(ct?.case&&ct.parent===wage?.id){
    title("ctRelease",ct);
    by("ctFinding").textContent=ct.case.history.length+" wage releases trace a $"+fmt(ct.case.bridge.net)+
      " revision. The original research check covers "+fmt(ct.replay.before.rows)+" hospital-years. "+
      fmt(ct.replay.changed["2023"])+" hourly wages change on the shared sample.";
    by("ctFiles").innerHTML=ct.sources.map(s=>receipt(s,s.locator)).join("");
  }else unavailable("connecticut");
  const ret=window.POA_RETIREMENT;
  if(ret?.screen&&ret.parent===ct?.id){
    title("retRelease",ret);
    by("retFinding").textContent=ret.audits.az.replay.elsewhere_pct+"% of Arizona’s modeled increase was outside the filing hospital. "+
      fmt(ret.screen.scope.n)+" reports support the national comparisons. "+fmt(ret.screen.revisions.national.large)+
      " revisions moved retirement categories in opposite directions by at least $1 million each.";
    by("retFiles").innerHTML=ret.sources.map(s=>receipt(s,s.locator)).join("");
  }else unavailable("retirement");
  const jd=window.POA_DEMPSEY;
  if(jd?.ohs&&jd.parent===ret?.id){
    title("jdRelease",jd);
    by("jdFinding").textContent=jd.ohs.reports.length+" original reports and "+jd.puf.length+" federal wage files. "+
      "The $"+fmt(jd.ohs.latest_gap)+" flag disappears when comparing the three original reports. "+
      "The published floor of "+jd.rates.revised.floor+" exceeds the "+jd.rates.filed.floor+" modeled from original inputs.";
    by("jdFiles").innerHTML=jd.sources.map(s=>receipt(s,s.locator)).join("");
  }else unavailable("dempsey");
  if(payments?.dsh&&payments.parent===chargeAudit?.id){
    title("paymentRelease",payments);
    by("paymentFinding").textContent=fmt(payments.dsh.recipients)+" projections reproduced. "+payments.psf.length+
      " annual rates match the contractor files. "+fmt(payments.aspirus.national.comparable)+" reports have both closing balances.";
    by("paymentFiles").innerHTML=payments.sources.map(s=>receipt(s,s.locator)).join("");
  }else unavailable("payments");
  if(chargeAudit?.summary&&chargeAudit.retained===retained?.id&&chargeAudit.publication===pub?.id){
    title("ancillaryRelease",chargeAudit);
    const s=chargeAudit.summary;
    by("ancillaryFinding").textContent=fmt(s.counts.tested.reports)+" comparable reports from "+fmt(s.reports)+
      " filings. "+fmt(s.exposure.three)+" had all three departments at scale. The 17-hospital sum and "+fmt(chargeAudit.payment.recipients)+" correction-notice projections reconcile.";
    by("ancillaryFiles").innerHTML=chargeAudit.sources.map(v=>receipt(v,v.locator)).join("")+
      chargeAudit.worksheets.map(m=>"<article>CMS file year "+m.year+" · "+fmt(m.rows)+" Worksheet C cells<p>ZIP · <code>"+esc(m.archive_sha256)+"</code></p><p>Extract · <code>"+esc(m.sha256)+"</code></p></article>").join("")+
      "<p>Local ancillary.parquet · "+fmt(chargeAudit.output.bytes)+" bytes · SHA-256 <code>"+esc(chargeAudit.output.sha256)+"</code></p>";
  }else unavailable("ancillary");
  const staff=window.POA_STAFFING;
  if(staff?.study?.coverage&&staff.validation){
    title("staffingRelease",staff);
    const c=staff.study.coverage,v=staff.validation.comparison;
    by("staffingFinding").textContent="16 Table 5 coefficients and t-statistics reproduced. "+c.early+" early private equity targets and "+c.late+" late. In a separate Medicare check, "+v.opposite+" of "+v.n+" provider trends moved in opposite directions. The research note uses "+(staff.sources.length-2)+" locked records and two cost report editions.";
    by("staffingFiles").innerHTML=staff.sources.map(s=>receipt(s,s.locator+(s.text_sha256?" · Survey text "+fmt(s.text_bytes)+" bytes · SHA-256 "+s.text_sha256:""))).join("");
  }else unavailable("staffing");
  const labor=window.MOC_LABOR;
  if(labor?.stats&&labor.press){
    title("laborRelease",labor);
    const s=labor.stats;
    by("laborFinding").textContent=s.iv+" of "+s.values+" populated profile values equal benefits. In "+s.both+" paired records, "+s.v+" equal direct care contract costs. Among six Geisinger providers, the measures changed by +24.7% and −76.0%. The archived reports reproduce "+labor.press.mirror.counts.either+" of 20 newsroom figures on a contract line.";
    by("laborFiles").innerHTML=labor.sources.map(m=>receipt(m,m.locator)).join("");
  }else unavailable("labor");
  const cases=window.MOC_INVESTIGATIONS;
  if(cases?.atlas===R.id&&cases.national===window.MOC_NATIONAL?.id){
    title("investigationRelease",cases);
    const a=cases.california.counts,p=cases.family.policy;
    by("investigationFinding").textContent=p.bars.length+" Wisconsin totals reconciled. All three downloads agree on the checked 2024 fields. "+cases.family.publications.indiana.appendix.n+" Indiana appendix records match on four dollar fields. The ten published profits matched "+cases.paper.matches.join(", ")+" times across the four editions in date order. "+fmt(a.rows)+" matched fiscal periods yielded "+a.changed+" reports with changes in patient-service dollars. One group crossed zero.";
    by("investigationFiles").innerHTML=cases.sources.map(s=>receipt(s,s.locator)).join("");
  }else unavailable("investigations");
  if(t?.ranking?.atlas===R.id&&t.national===window.MOC_NATIONAL?.id&&t.files?.length===t.sources.length){
    title("traceRelease",t);
    const rank=t.ranking;
    by("rankingFinding").textContent=`${rank.entries.length} published rows match unique net revenues across ${fmt(rank.summary.rows)} summary reports. Discharges and bed counts also agree. ${rank.entries.filter(r=>r.report!==r.worksheet_report).length} worksheet IDs differ. The summary was modified ${rank.summary.modified}, after the ${rank.as_of} HospitalView edition. Using Maine’s accounts for both leaders changes the gap by $${fmt(rank.state_pair.swing)}. The separate one-row scenario changes only Eastern Maine’s amount.`;
    by("pairFiles").innerHTML=rank.state_pair.sources.map(e=>receipt({...e,url:e.url+"#page="+e.pages[0]},e.locator)).join("");
    const s=t.stats;
    by("traceFinding").textContent=s.exact+" of "+s.reports+" selected reports from "+s.ccns+" provider numbers match the academic extract on fiscal period and three dollar figures. "+s.same_id+" also match by report ID. The replay reproduces "+s.years+" calendar-year results.";
    by("traceFiles").innerHTML=t.sources.map(src=>{
      const record=t.files.find(x=>x.id===src.id);
      return receipt({...record,...src},src.locator+" · "+src.limit);
    }).join("");
  }else unavailable("research-trace");
}
showOriginLedger();
showProof();
window.renderEditionLedger();
by("stages").innerHTML=MILESTONES.map(m=>block(m.id,
  '<b>'+esc(m.title)+'</b> &nbsp; <span class="tag '+(/proposal|parked|planned/i.test(m.state)?"pending":"")+'">'+m.state+'</span>',
  '<p>'+esc(m.now)+'</p><p><b>Demo check</b> · '+esc(m.demo)+'</p><p><b>Next</b> · '+esc(m.next)+'</p>'+m.inputs.map(source).join(" · "))).join("");
by("ideas").innerHTML=catalog.map(i=>block(i.id,
  '<b>'+esc(i.name)+'</b><span>'+esc(i.question)+'</span><span class="tag pending">'+(i.phase?"Phase "+i.phase:i.priority)+'</span>',
  '<a href="'+esc(i.url)+'">'+esc(i.publisher)+' ↗</a> · '+esc(i.edition)+
  '<div class="pair"><div><p><b>One record</b> · '+esc(i.grain)+'</p><p><b>Join</b> · '+esc(i.join)+'</p></div>'+
  '<div><p><b>Limitation</b> · '+esc(i.caveat)+'</p><p><b>Engineering demonstration</b> · '+esc(i.skill)+'</p></div></div>')).join("");
function filter(){
  const key=by("q").value.toLowerCase().trim(), group=by("group").value;
  let count=0;
  for(const i of catalog){
    const outside=!i.phase&&!["ahrq-systems","cms-chow","census-sahie","prism-briefs"].includes(i.id);
    const matches=(group==="all"||group==="planned"&&i.phase||group==="extras"&&!i.phase||group==="outside"&&outside)
      &&Object.values(i).join(" ").toLowerCase().includes(key);
    by(i.id).hidden=!matches;
    if(matches)count++;
  }
  by("matched").textContent=count+" of "+catalog.length+" proposals";
}
by("group").onchange=by("q").oninput=filter;
filter();
const live=mission.inputs;
const ahrq=live.systems,stories=live.narratives;
const releaseFolder="../data/mission/"+mission.id+"/";
const studyDir="../data/studies/"+analysis.id+"/";
const a=analysis.stats;
by("study").innerHTML='<div class="line"><h2>Ownership and research</h2><a href="study.html">Open Research Lab ↗</a></div>'+
  '<p>Local study '+analysis.id+' · '+analysis.built.slice(0,16).replace("T"," ")+' UTC · '+fmt(a.history.reports)+' historical observations, '+fmt(a.history.events)+' transaction records and two heart failure measures. '+analysis.overlapCount+' linked listings overlap a transaction.</p>'+
  '<div class="tiles">'+[[a.pairs,"Verified pairs"],[a.n,"Financial observations"],[a.pay,"Positive CEO pay"],[a.shared+a.other,"Leadership observations"]].map(([v,k])=>'<div class="tile"><b>'+fmt(v)+'</b><span>'+k+'</span></div>').join("")+'</div>'+
  '<div class="toolbar"><a href="history.html">Provider history</a><a href="#cms-chow">Transactions</a><a href="#cms-hf-mortality">Mortality</a><a href="#cms-hf-readmission">Readmissions</a><a href="../docs/study-plan.md">Plan</a><a href="../docs/study.md">Results</a><a href="'+studyDir+'manifest.json">Manifest</a></div>'+
  block("study-files","Study files and verification",'<p>Five Parquet exports checked against the model. The independent audit covers all 13 planned comparisons, 44 sensitivity runs and six follow-up estimates. These findings describe associations in a selected cohort.</p>'+
  ["analysis_rows","role_evidence","provider_history","ownership_events","clinical_rates"].map(name=>'<a href="'+studyDir+name+'.parquet">'+name+'.parquet</a>').join(" · ")+
  '<p><a href="../pipeline/regression.py">Estimation code</a> · <a href="../tests/audit_study.py">Independent calculation</a> · <a href="../docs/identity-reviews.md">16 provider reviews</a></p>');
const installed={
  ...Object.fromEntries(["ownership","outcomes"].flatMap(k=>analysis.inputs[k].editions.map(e=>[e.id,{...e,lock:k}]))),
  ...Object.fromEntries(live.nonprofit.editions.map(e=>[e.id,e])),
  ...Object.fromEntries(["historical","npi","provisional","qies","pay"].flatMap(k=>
    live[k].editions.map(e=>[e.id,{...e,edition:e.edition||e.as_of||live[k].edition,publisher:e.publisher||live[k].publisher,lock:k}]))),
  systems:{...ahrq,edition:"2023 · HospitalRanker extract",rows:ahrq.counts.rows},
  notes:{...stories,rows:stories.counts.rows}
};
const compact=mission.stats;
by("nonprofit").innerHTML='<div class="line"><h2>Phase 2 · Hospital relationships</h2><a href="mission.html">Explore Form 990 ↗</a></div>'+
  '<p>Local release '+mission.id+' · '+mission.built.slice(0,16).replace("T"," ")+' UTC. Sourced from '+fmt(compact.filings)+' tax returns, '+fmt(compact.listings)+' hospital listings and a separate snapshot of historical system affiliations.</p>'+
  '<div class="tiles">'+[[compact.decisions.matched,"Listings matched"],[compact.decisions.review,"For review"],[compact.decisions.unmatched,"No candidate"],[compact.ccns,"Distinct matching CCNs"],[compact.systems,"Historical systems"]].map(([n,t])=>'<div class="tile"><b>'+fmt(n)+'</b><span>'+t+'</span></div>').join("")+'</div>'+
  '<p>'+fmt(compact.enrichment.rules.direct)+' direct matches plus '+compact.enrichment.added+' new links. A separate CMS check supports '+compact.enrichment.validation.added.agree+' of the additions. The '+compact.enrichment.provisional+' FY 2025 previews carry no financial amounts. Part VII and Schedule J reconcile for '+mission.pay.stats.matched+' filings.</p>'+
  '<div class="toolbar"><a href="mission.html#pay">CEO pay</a><a href="mission.html#coverage">Link checks</a><a href="mission.html#compare">Benefit comparison</a><a href="../docs/mission.md">Methods &amp; tests</a><a href="'+releaseFolder+'manifest.json">Manifest</a><a href="'+releaseFolder+'mission.duckdb">Warehouse</a><a href="../warehouse/mission.sql">Model</a></div>'+
  '<p class="note">The 2023 system lookup uses a pinned third-party extract. Direct AHRQ retrieval returned HTTP 403. It provides a historical lead. Use the filer’s own description to check affiliations separately.</p>'+
  studySources.map(i=>{
    const e=installed[i.active];
    const role=i.active==="cms-hcris-fy2025"?"Preliminary":i.active==="qies"?"Validation only":i.active==="lancaster"?"One audited example":i.active==="systems"?"Historical lead":i.active==="hospitals"?"Review only":"Local release";
    const fields='<p>'+esc(i.grain)+' · '+esc(i.join)+'</p><p>'+esc(i.caveat)+'</p>';
    return block(i.id,'<b>'+esc(i.name)+'</b><span>'+esc(e.edition)+'</span><span>'+fmt(e.rows)+' source '+(e.rows===1?"record":"records")+'</span><span class="tag">'+role+'</span>',
      '<b>'+esc(e.publisher||e.source)+'</b> · '+esc(i.evidence)+fields+
      '<p>Publisher date or modification · '+esc(e.publisher_date||e.last_modified||"Unconfirmed for the mirror")+' &nbsp; Captured · '+esc(e.captured_at)+' · '+fmt(e.bytes)+' bytes</p>'+
      '<p>SHA-256 <code>'+e.sha256+'</code></p>'+
      '<a href="'+esc(e.url)+'">'+(e.pages?'First API page':'Retrieval URL')+' ↗</a> · <a href="../'+esc(e.path)+'">Captured bytes</a> · <a href="'+esc(i.url)+'">Reference ↗</a> · <a href="'+(e.lock==="ownership"?"history":e.lock==="outcomes"?"study":"mission")+'.html">Release</a>'+(e.lock?' · <a href="../config/'+e.lock+'.lock.json">Edition details and hashes</a>':""),"listrow");
  }).join("")+
  '<p class="small">The Part VII and Schedule J example and the original return use the same Lancaster XML. The combined study and Form 990 ledger covers '+new Set(studySources.map(i=>i.active)).size+' distinct inputs. The NPPES ZIP remains compressed. Only selected records enter the model. The FY 2024 CMS file is reused from the <a href="tracker.html#fy2024">financial atlas</a>.</p>';
if(page==="tracker"){
  const target="../data/panels/"+panel.id+"/";
  const listed=panel.sources;
  const familyLabels={pay_history:"CEO compensation",benefit_history:"Community benefit",clinical_history:"Heart failure outcomes"};
  by("longitudinal").innerHTML='<div class="line"><h2>Annual backfill · 2009–2024</h2><a href="transitions.html">Explore changes ↗</a></div>'+
    '<p>Local release '+panel.id+' · '+panel.built.slice(0,16).replace("T"," ")+' UTC. '+fmt(panel.stats.rows)+' returns, '+fmt(panel.stats.matched)+' reconciled CEO roles and '+fmt(panel.stats.clinical_rows)+' clinical records including unavailable scores.</p>'+
    '<div class="toolbar"><a href="'+target+'manifest.json">Manifest</a><a href="'+target+'annual.parquet">Annual observations</a><a href="'+target+'switches.parquet">Switches</a><a href="'+target+'comparisons.parquet">Peers</a><a href="../tests/audit_transitions.py">Audit</a><a href="../docs/transitions.md">Methods</a><a href="../docs/transition-reviews.md">40 filing checks</a></div>'+
    '<div class="choices"><label>Source<select id="family"><option value="">All annual sources</option>'+Object.entries(familyLabels).map(([v,n])=>'<option value="'+v+'">'+n+'</option>').join("")+
    '</select></label><label>Find edition<input type="search" id="vintage" placeholder="Year or file name"></label><span id="edcount" role="status"></span></div><details><summary>Inspect original files and editions</summary><div id="annualLedger"></div></details>'+
    '<p class="small">The ledger shows '+listed.length+' source entries, including existing 2024 filings and prior CMS inputs reused in this study. ZIP counts are selected measure rows. Direct releases show complete file counts. The <a href="../config/benefit_floors.lock.json">alternative benefit check</a> uses the same filings. Early clinical records come from a research archive.</p>';
  function ledger(){
    const filtered=listed.filter(x=>(!by("family").value||x.lock===by("family").value)&&
      [x.name,x.edition,x.id,x.path].join(" ").toLowerCase().includes(by("vintage").value.toLowerCase().trim()));
    if(by("vintage").value||by("family").value)by("annualLedger").parentElement.open=true;
    by("edcount").textContent=filtered.length+" of "+listed.length+" entries";
    by("annualLedger").innerHTML=filtered.map((x,i)=>block("annual-"+x.id,'<strong>'+esc(x.name)+'</strong> · '+esc(x.edition)+' · '+size(x.bytes),
      '<p>'+esc(x.publisher)+' · '+fmt(x.rows)+' rows · '+esc(x.id)+'</p><p>Publisher date or modification · '+esc(x.publisher_date||"Unknown for archive")+'<br>Captured · '+esc(x.captured_at)+'<br>SHA-256 <code>'+x.sha256+'</code></p>'+
      '<div class="toolbar"><a href="'+esc(x.url)+'">Publisher ↗</a><a href="../'+esc(x.path)+'">Original bytes</a><a href="../config/'+x.lock+'.lock.json">Checksums and coverage</a><a href="../docs/'+x.lock+'.md">Methods</a></div>')).join("");
  }
  by("family").onchange=by("vintage").oninput=ledger;
  ledger();
  const monitor=window.MOC_MONITOR;
  const issues=[...monitor.errors,...monitor.changed_years,...monitor.new_years,...monitor.missing_years];
  by("operations").innerHTML='<div class="line"><h3>CMS publisher comparison</h3><span class="tag">'+esc(monitor.status)+'</span></div>'+
    '<p>'+monitor.checked+' of '+R.editions.length+' editions checked · '+esc(monitor.checked_at)+' · '+monitor.seconds+' seconds · '+size(monitor.downloaded_bytes)+' received.</p>'+
    (issues.length?'<p>'+esc(issues.join(" · "))+'</p>':'')+
    '<p>Checks never promote changes. Publisher monitoring runs separately from the model. Hosting and human maintenance costs are unmeasured.</p><div class="toolbar"><a href="../data/monitor/latest.json">Latest report</a><a href="../docs/monitor.md">Monitoring and failure tests</a></div>';
  const ng=R.years.length*2*52;
  by("summary").textContent="Release "+R.id+" · Built "+R.built.slice(0,16).replace("T"," ")+" UTC · DuckDB "+R.engine+
    " · "+R.seconds+" seconds for the offline model, checks and exports. No hosted job is active.";
  by("bundle").href=manifestURL;
  by("metrics").innerHTML=[[first+"–"+last,"CMS file years"],[size(rawCounts.bytes),"Original CSVs"],[fmt(rawCounts.rows),"Source reports"],
    [fmt(rawCounts.included),"Eligible reports"],[fmt(4*ng),"Counts independently checked"]].map(([v,k])=>'<div class="tile"><b>'+v+'</b><span>'+k+'</span></div>').join("");
  by("editions").innerHTML=[...R.editions].reverse().map(e=>{
    const totals=R.reasons[e.year];
    const info='<b>FY '+e.year+'</b><span>'+fmt(e.rows)+' reports</span><span>'+fmt(totals.Included)+' included</span><span class="tag">Released locally</span>';
    const detail='<div class="pair"><div><h3>CMS Hospital Provider Cost Report</h3>'+
      '<p>Publisher file modified '+e.modified+'<br>Captured '+e.captured_at.replace("T"," ").replace("+00:00"," UTC")+'<br>'+fmt(e.bytes)+' bytes · '+esc(e.encoding)+'</p>'+
      '<p>Distribution ID <code>'+e.id+'</code></p><p>SHA-256 <code>'+e.sha256+'</code></p>'+
      '<a href="'+esc(e.url)+'">Publisher CSV ↗</a> · <a href="../'+e.path+'">Original bytes</a></div>'+
      '<div><h3>Reporting decisions</h3>'+Object.entries(totals).map(([k,v])=>'<div class="line"><span>'+esc(k)+'</span><b>'+fmt(v)+'</b></div>').join("")+
      '<p>All rows typed · SQL checks passed · Original CSV counts reconciled</p><a href="index.html?year='+e.year+'">Open FY '+e.year+' atlas ↗</a> · <a href="data/'+R.id+'/'+e.year+'.js">Browser data</a></div></div>';
    return block("fy"+e.year,info,detail,"listrow");
  }).join("")+block("geometry",'<b>2017 boundaries</b><span>us-atlas 3.0.1</span><span>51 jurisdictions</span><span class="tag">Display layer</span>',
    '<p>'+esc(R.geo.role)+'</p><p>'+esc(R.geo.transform)+'</p><p>Upstream checked '+R.geo.upstream.verified_on+' · Input SHA-256 <code>'+R.geo.input.sha256+'</code></p>'+
    '<a href="../config/geography.lock.json">Geography lock</a> · <a href="'+esc(R.geo.upstream.url)+'">Upstream geometry</a> · <a href="states.js">Bundled geometry and license</a>',"listrow");
  by("tests").innerHTML='<h3>Publication checks</h3>'+Object.entries(R.checks).map(([name,n])=>'<div class="line"><span>'+esc(name)+'</span><strong>'+n+'</strong></div>').join("")+
    '<p>Independent calculation · '+fmt(ng)+' matched groups</p><p>Parquet round trip · 0 differences</p>';
  by("files").innerHTML='<h3>Warehouse and Parquet exports</h3>'+Object.entries(R.warehouse).map(([file,stats])=>
    '<p><a href="../data/releases/'+R.id+'/'+esc(file)+'">'+esc(file)+'</a> · '+size(stats.bytes)+'</p>').join("")+
    '<p>Open the manifest for checksums of every local data product.</p><a href="'+manifestURL+'">Manifest ↗</a>';
}else{
  const pa=R.series.STH["2024"].PA;
  by("demo").textContent="Of "+pa[0]+" eligible short-term hospitals in the FY 2024 file, "+pa[1]+" reported a patient-service loss. Of those, "+pa[3]+" still had positive net income. Open Lancaster General to see a report that ends in 2025.";
  by("guideCoverage").textContent=fmt(rawCounts.rows)+" reports across "+R.years.length+" CMS editions. Of those, "+fmt(rawCounts.included)+
    " met the eligibility rules. The other "+fmt(rawCounts.rows-rawCounts.included)+" remain in the warehouse with their exclusion reasons.";
}
function follow(){
  const id=location.hash.slice(1);
  const item=by(probes.get(id)?.watch?"watch":id);
  if(!item)return;
  if(item.hidden&&item.closest("#proofSources")){by("proofQuery").value="";by("proofQuery").oninput()}
  else if(item.hidden){by("group").value="all";by("q").value="";filter()}
  for(let el=item.parentElement;el;el=el.parentElement)if(el.tagName==="DETAILS")el.open=true;
  if(item.tagName==="DETAILS")item.open=true;
  requestAnimationFrame(()=>item.scrollIntoView({block:"start"}));
}
window.addEventListener("hashchange",follow);
follow();

(()=>{
 const clean=()=>{
  for(const a of document.querySelectorAll('a[href^="../data/"]')){
   if(a.pathname.endsWith("/monitor/financial.json")||a.pathname.endsWith("/manifest.json")||
      a.pathname.endsWith("/monitor/latest.json")||/(?:drivers|persistence|campus|comparisons)\.csv$/.test(a.pathname)||/\/monitor\/(?:news|triage|triage-simulation|agent-suggestion|agent-receipt)\.json$/.test(a.pathname))continue;
   const description=document.createElement("span");
   description.className="small";
   description.textContent=a.textContent+" (full project)";
   a.replaceWith(description);
  }
 };
 const note=document.createElement("p");
 note.className="note";
 note.textContent="This edition includes selected extracts. Original downloads and analytical warehouses stay in the full project.";
 document.querySelector("#main .intro").after(note);
 clean();
 const ledger=document.getElementById("annualLedger");
 if(ledger)new MutationObserver(clean).observe(ledger,{childList:true});
})();
