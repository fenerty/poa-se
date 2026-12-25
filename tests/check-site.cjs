// Independent release and site integrity checks using only Node's standard library.
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm"),crypto=require("node:crypto");
const assert=require("node:assert/strict");
const root=path.resolve(__dirname,"..");
const read=f=>fs.readFileSync(path.join(root,f));
const data=f=>JSON.parse(read(f));
const hash=f=>crypto.createHash("sha256").update(read(f)).digest("hex");
const ctx=vm.createContext({window:{MOC_ROWS:{}}});
const evaluate=f=>vm.runInContext(read("site/"+f).toString(),ctx,{timeout:3000,filename:f});
for(const js of ["release","sources","opportunities","roadmap","states","national-data","proof-data","campus-data","persistence-data","geisinger-data","news-data","origins-data","phc4-data","340b-data","research-trace-data","dempsey-data","retirement-data","connecticut-data","wage-data","payments-data","ancillary-data","retained-data","publication-data","staffing-data","labor-data","investigations-data"])evaluate(js+".js");
const {MOC_SOURCES,OPPORTUNITIES,MILESTONES,MOC_RELEASE:r,MOC_STATES}=ctx.window;
evaluate("ledger-inputs.js");
const ledgerParents=ctx.window.POA_LEDGER_INPUTS;
assert.equal(ledgerParents.study.inputs.atlas,r.id);
assert.equal(ledgerParents.study.inputs.mission,ledgerParents.mission.id);
assert.equal(ledgerParents.panel.inputs.study,ledgerParents.study.id);
const libraryHTML=read("site/library.html").toString();
const libraryPages=new Set(Array.from(libraryHTML.matchAll(/class="libEntry" href="([a-z-]+\.html)/g),m=>m[1]));
assert.equal((libraryHTML.match(/class="libEntry" href="claims\.html\?from=library"/g)||[]).length,1);
for(const file of fs.readdirSync(path.resolve(root,"site")).filter(n=>n.endsWith(".html"))){
  if(!["explore.html","library.html","tracker.html","guide.html"].includes(file)){
    assert.ok(libraryPages.has(file),file+" is missing from the library");
  }
}
const opening=read("site/explore.html").toString();
assert.doesNotMatch(opening,/src="(?:[\w-]+-data|providers|dashboard)\.js"/);
assert.match(opening,/id="startRoutes"/);
assert.equal((libraryHTML.match(/ data-pick/g)||[]).length,4,"Four selected case studies");
assert.deepEqual([...libraryHTML.matchAll(/href="([^"]+)" data-pick/g)].map(m=>m[1]),["trace.html","origins.html","labor.html","retirement.html"]);
const manifest=data("site/data/"+r.id+"/manifest.json");
const defined=data("config/cms.lock.json");
assert.equal(JSON.stringify(defined.editions), JSON.stringify(r.editions));
assert.equal(hash("site/states.js"),r.geo.output.sha256);
assert.equal(MOC_STATES.length,51);
assert.equal(new Set(MOC_STATES.map(x=>x.properties.postal)).size,51);
assert.equal(manifest.id,r.id);
assert.equal(manifest.site["release.js"].sha256,hash("site/release.js"));
assert.ok(Object.values(r.checks).length>=6&&Object.values(r.checks).every(x=>x===0));
let rows=0,included=0;
for(const e of r.editions){
  const f="data/"+r.id+"/"+e.year+".js";
  assert.equal(hash("site/"+f),manifest.site[e.year+".js"].sha256);
  assert.equal(hash(e.path),e.sha256);
  evaluate(f);
  const d=ctx.window.MOC_ROWS[r.id+"-"+e.year];
  assert.equal(d.length,e.rows);
  assert.equal(new Set(d.map(x=>x[11])).size,d.length);
  const counts={},seen=new Set();
  for(const row of d){
    assert.equal(row.length,r.columns.length);
    assert.equal(row[0].length,6);
    assert.ok(row[12]>=1&&row[12]<=e.rows);
    seen.add(row[12]);
    const key=row[13];
    counts[key]=(counts[key]||0)+1;
    if(key==="Included"){
      assert.equal(row[7]-row[8],row[9]);
      assert.ok(row[10]!==null);
      included++;
    }
  }
  assert.equal(seen.size,e.rows);
  assert.deepEqual(counts,JSON.parse(JSON.stringify(r.reasons[e.year])));
  assert.equal(counts.Included,r.series.STH[e.year].US[0]+r.series.CAH[e.year].US[0]);
  rows+=d.length;
}
for(const file in manifest.warehouse)assert.equal(hash("data/releases/"+r.id+"/"+file),manifest.warehouse[file].sha256);
// Anchor the reviews to the release used by the national profiles and the source ledger.
const proof=JSON.parse(JSON.stringify(ctx.window.MOC_PROOF));
const dir="data/proof/"+proof.id+"/", proofManifest=data(dir+"manifest.json");
const {review,flips,stats,context}=proof;
assert.equal(proof.inputs.national,ctx.window.MOC_NATIONAL.id);
for(const key of ["id","inputs","stats","thresholds"])assert.deepEqual(proof[key],proofManifest[key],key);
for(const [file,digest] of Object.entries(proof.inputs.files))assert.equal(hash(file),digest,file);
function verifyBytes(file,meta){
  assert.equal(fs.statSync(path.join(root,file)).size,meta.bytes,file);
  assert.equal(hash(file),meta.sha256,file);
}
for(const file of ["drivers.csv","proof-data.js"])verifyBytes(dir+file,proofManifest.files[file]);
verifyBytes("site/proof-data.js",proofManifest.files["proof-data.js"]);
assert.equal(review.selected,22);
assert.equal(review.previous,6);
assert.equal(review.rows.length,review.selected-review.previous);
assert.equal(new Set(review.rows.map(x=>x.report)).size,16);
assert.equal(new Set(review.rows.map(x=>x.ccn)).size,review.ccns);
assert.deepEqual(review.counts,{reconciled:4,scenario:1,corroborated:8,scope:3});
assert.deepEqual(review.counts,proofManifest.reviews);
for(const [label,n] of Object.entries(review.counts))assert.equal(review.rows.filter(x=>x.verdict===label).length,n);
const captured=new Map(),links=new Set();
function checkDocument(s){
  assert.equal(new URL(s.url).protocol,"https:");
  assert.ok(Number.isFinite(Date.parse(s.captured_at)),s.path);
  if(captured.has(s.path))assert.deepEqual(captured.get(s.path),[s.url,s.sha256,s.bytes],s.path);
  else verifyBytes(s.path,s);
  captured.set(s.path,[s.url,s.sha256,s.bytes]);
}
for(const row of review.rows){
  assert.ok(row.sources.length&&row.limitation&&row.detail,row.report);
  for(const s of row.sources){
    assert.ok(s.locator&&s.publisher&&s.title&&Number.isFinite(Date.parse(s.checked)),s.url);
    if(s.path)checkDocument(s);
    else{
      assert.ok(!s.bytes&&!s.sha256&&!s.captured_at);
      assert.equal(new URL(s.url).protocol,"https:");
      links.add(s.url);
    }
  }
}
assert.equal(links.size,1);
assert.equal(captured.size,33);
assert.equal(captured.size,review.documents);
assert.equal(captured.size,proofManifest.documents);
const ca=data("config/loma.lock.json").editions.find(x=>x.url===context.ca.url);
for(const s of [...context.tax,...context.pa,ca])checkDocument(s);
assert.equal(captured.size,42);
assert.equal(stats.groups,1344);
assert.equal(flips.length,46);
assert.equal(flips.length,stats.reversals);
assert.equal(flips.flatMap(x=>x.drivers).length,stats.reports);
const driverIds=new Set(flips.flatMap(x=>x.drivers.map(d=>d.report)));
assert.equal(driverIds.size,stats.reports);
assert.deepEqual(review.rows.filter(x=>driverIds.has(x.report)).map(x=>x.report),["800403"]);
const pa=flips.find(x=>x.id==="PA-CAH-2024"), audit=context.pa.find(x=>x.year===pa.year);
assert.deepEqual(pa.drivers.map(x=>x.report),["837482"]);
assert.equal(context.paTest.service,pa.after[4]+audit.patient-audit.expense);
assert.equal(context.paTest.net,pa.after[5]+audit.patient);
assert.ok(pa.base[4]<0&&pa.after[4]>0&&context.paTest.service<0);
const ids=new Set(["geography","cms-cost"]);
for(const moduleName of ["pay_history","clinical_history","benefit_history"]){
  const lock=data("config/"+moduleName+".lock.json");
  assert.ok(lock.editions.length&&hash(lock.output.path)===lock.output.sha256);
}
for(const row of [...MOC_SOURCES,...OPPORTUNITIES]){
  for(const k of ["id","name","publisher","url","edition","grain","join","caveat","question","skill","priority"])assert.ok(row[k]?.trim(),row.id+" missing "+k);
  assert.ok(!ids.has(row.id));ids.add(row.id);
  assert.equal(new URL(row.url).protocol,"https:");
}
for(const item of MILESTONES){
  assert.ok(item.now&&item.next&&item.demo);
  for(const id of item.inputs)assert.ok(ids.has(id)||["pay_history","clinical_history","benefit_history","worksheet","local-roles","case-audits","national","proof","geisinger","campus","persistence","news","research-trace","publication","retained","ancillary","payments","wage","connecticut","retirement","dempsey","staffing","labor","investigations","agent-triage"].includes(id),"Unknown source "+id);
}
assert.ok(MILESTONES.find(m=>m.id==="p2").inputs.includes("proof"));
for(const s of MOC_SOURCES)assert.ok(MILESTONES.find(m=>m.id==="p"+s.phase)?.inputs.includes(s.id));
const {MOC_CAMPUS:campus,MOC_PERSISTENCE:persist,MOC_GEISINGER:geo,MOC_NEWS:news}=ctx.window;
for(const [name,item] of Object.entries({campus,persistence:persist,geisinger:geo})){
 for(const [file,digest] of Object.entries(item.inputs.files))assert.equal(hash(file),digest,file);
 if(name==="geisinger")continue;
 const base="data/"+name+"/"+item.id+"/",m=data(base+"manifest.json");
 assert.equal(item.inputs.national,ctx.window.MOC_NATIONAL.id);
 for(const file of [name+".csv",name+"-data.js"])verifyBytes(base+file,m.files[file]);
 verifyBytes("site/"+name+"-data.js",m.files[name+"-data.js"]);
}
assert.equal(campus.inputs.proof,proof.id);
assert.equal(campus.exact.byType.groups,2);
assert.equal(persist.periods[0].pairs,67210);
assert.equal(geo.events.length,12);
const inbox=data("config/news.lock.json");
assert.equal(inbox.id,news.id);
for(const [f,metadata] of Object.entries(inbox.files))verifyBytes(f,metadata);
const {MOC_ORIGINS:origins,MOC_TRACE:trace,MOC_340B:hrsa,MOC_PHC4:phc4}=ctx.window;
const originBase="data/origins/"+origins.id+"/",om=data(originBase+"manifest.json");
assert.equal(om.id,origins.id);
for(const f of ["origins-data.js","origins-lead.js","comparisons.csv"])verifyBytes(originBase+f,om.files[f]);
verifyBytes("site/origins-data.js",om.files["origins-data.js"]);
verifyBytes("site/origins-lead.js",om.files["origins-lead.js"]);
evaluate("origins-lead.js");
const lead=ctx.window.MOC_ORIGINS_LEAD;
assert.equal(lead.id,origins.id);
assert.equal(JSON.stringify(lead.suppression),JSON.stringify(om.suppression));
assert.equal(lead.suppression.all.retained[0],71);
assert.equal(lead.suppression.calendar.retained[0],33);
for(const ccn of ["390006","390270"])assert.deepEqual(lead.examples[ccn],origins.examples[ccn]);
const distributions=Object.values(lead.examples).map(r=>new Map(r.methods.cases.distribution.map(d=>[d.fips,d.share])));
const commonWeight=[...distributions[0]].reduce((s,[f,w])=>s+Math.min(w,distributions[1].get(f)||0),0);
assert.ok(Math.abs(commonWeight-.0508744003)<1e-9);
// The national sample links to the annual summary used by the study. A provider
// profile can instead show a newer worksheet with the same period and a new ID.
const shifted=origins.comparisons.filter(v=>v.reason==="Included"&&Math.abs(v.home[0]-v.origin[0])>=origins.suppression.threshold);
assert.equal(shifted.length,106);
for(const v of shifted){
 const annual=ctx.window.MOC_ROWS[r.id+"-"+v.begin.slice(0,4)];
 const matches=annual.filter(t=>t[3]===v.state&&t[4]===v.kind&&t[13]==="Included"&&t.slice(0,4).join(" ").includes(v.ccn));
 assert.equal(matches.length,1,v.ccn);
 assert.deepEqual(Array.from(matches[0],String).filter((x,i)=>[0,5,6,11].includes(i)),[v.ccn,v.begin,v.end,v.report]);
}
for(const files of [origins.inputs.files,phc4.inputs,hrsa.inputs.files,trace.inputs.files]){
 for(const [f,digest] of Object.entries(files))assert.equal(hash(f),digest,f);
}
assert.equal(origins.filing.oid,phc4.filing.oid);
assert.equal(origins.filing.net,phc4.filing.benefit);
assert.equal(trace.national,ctx.window.MOC_NATIONAL.id);
assert.equal(trace.config_sha256,hash("config/research-trace.json"));
assert.equal(trace.rows.length,8);
assert.equal(trace.ranking.atlas,r.id);
assert.equal(JSON.stringify(trace.ranking.summary),JSON.stringify(r.editions.find(e=>e.year===2022)));
assert.equal(trace.ranking.entries.length,10);
const pair=trace.ranking.state_pair;
assert.equal(pair.first-pair.second,-662175566);
assert.equal(pair.gap,pair.first-pair.second);
assert.equal(trace.ranking.first-trace.ranking.second-pair.gap,pair.swing);
assert.equal(pair.swing,999803288);
assert.equal(pair.sources.length,2);
for(const src of pair.sources){
  const item=data("config/eastern-maine.json").sources.find(s=>s.path===src.path);
  assert.equal(item.sha256,src.sha256);
  assert.equal(item.url.split("#")[0],src.url);
}
for(const row of trace.ranking.entries){
 const matches=ctx.window.MOC_ROWS[r.id+"-2022"].filter(x=>x[0]===row.ccn&&String(x[11])===row.report);
 assert.equal(matches.length,1,row.ccn);
 assert.equal(matches[0][12]+1,row.line);
}
const cases=ctx.window.MOC_INVESTIGATIONS;
assert.equal(cases.atlas,r.id);
assert.equal(cases.national,ctx.window.MOC_NATIONAL.id);
for(const [src,digest] of Object.entries(cases.files))assert.equal(hash(src),digest);
assert.equal(cases.family.policy.members.reduce((s,m)=>s+m.income,0),1188645446);
assert.equal(cases.family.policy.bars.length,23);
const coverage=cases.family.publications;
assert.equal(coverage.original.income-coverage.omitted.income,cases.family.original.income);
assert.equal(coverage.lines.join(","),"4289,21654,62105");
assert.equal(coverage.indiana.appendix.n,114);
assert.equal(coverage.prism.years[1].service-coverage.prism.scenario,2247480000);
const exclusions=coverage.prism.omissions;
assert.equal(new Set(exclusions.map(t=>t.omitted)).size,6);
assert.equal(exclusions.filter(t=>t.change<0).map(t=>t.omitted).join(","),"520107");
for(const test of exclusions){
  const results=coverage.prism.years.map(y=>y.records.filter(r=>r.ccn!==test.omitted).reduce((s,r)=>s+r.service,0));
  assert.equal(test.prior,results[0]);
  assert.equal(test.latest,results[1]);
  assert.equal(test.change,results[1]-results[0]);
}
assert.equal(cases.paper.matches.join(","),"10,9,7,7");
assert.equal(cases.california.groups.length,48);
assert.equal(cases.california.counts.rows,included);
const receipt=data("data/monitor/agent-receipt.json");
assert.equal(receipt.snapshot,news.id);
assert.equal(receipt.applied,false);
assert.equal(receipt.decision,"await_human_review");
const labor=ctx.window.MOC_LABOR;
assert.equal(labor.stats.iv,82);
assert.equal(labor.stats.v,0);
assert.equal(labor.press.mirror.counts.either,19);
for(const [file,digest] of Object.entries(labor.files))assert.equal(hash(file),digest);
{
const audit=ctx.window.POA_PUBLICATION;
const retained=ctx.window.POA_RETAINED;
const chargeAudit=ctx.window.POA_ANCILLARY;
const prices=ctx.window.POA_PAYMENTS;
const w=ctx.window.POA_WAGE;
assert.equal(w.parent,prices.id);
const ct=ctx.window.POA_CT;
assert.equal(ct.parent,w.id);
const ret=ctx.window.POA_RETIREMENT;
assert.equal(ret.parent,ct.id);
for(const f of ["medicare-release.js","observatory-data.js","observatory-rows.js"])evaluate(f);
const med=ctx.window.POA_MEDICARE,obs=ctx.window.POA_OBSERVATORY;
assert.equal(med.id,obs.warehouse);
assert.equal(obs.warehouse,ctx.window.POA_CT.warehouse);
assert.equal(obs.warehouse,ctx.window.POA_RETIREMENT.warehouse);
for(const file of [med.manifest,obs])for(const [f,digest] of Object.entries(file.files))assert.equal(hash(f),digest,f);
assert.equal(obs.rows.length,6113);
assert.equal(med.manifest.sources.length,15);
assert.equal(med.manifest.identity.sources.length,5);
const pairs=obs.rows.filter(r=>r.early && r.latest);
assert.equal(pairs.length,6079);
assert.equal(pairs.filter(({early:a,latest:b})=>a.status===b.status&&a.receipt===b.receipt&&
  a.benefits!=null&&b.benefits!=null&&Math.abs(a.benefits-b.benefits)>=1e6).length,220);
const providerPeriods=obs.rows.filter(r=>r.latest);
assert.equal(new Set(providerPeriods.map(r=>r.latest.report)).size,6109);
assert.equal(new Set(providerPeriods.map(r=>r.ccn)).size,6046);
assert.equal(providerPeriods.reduce((n,r)=>n+(r.latest.benefits??0),0),113427666637);
assert.equal(providerPeriods.reduce((n,r)=>n+(r.latest.benefits??0)*Math.max(1,r.identity.npi_count),0),244883392361);
for(const f of ["relationships-release.js","relationships-data.js","relationships-rows.js"])evaluate(f);
const relationships=ctx.window.POA_RELATIONSHIPS,identityRelease=ctx.window.POA_PROVIDER_RELEASE;
assert.equal(relationships.release,identityRelease.id);
assert.equal(relationships.id,identityRelease.view);
assert.equal(relationships.warehouse,med.id);
assert.equal(relationships.providers.length,6046);
assert.equal(relationships.providers.reduce((n,p)=>n+p.periods.length,0),6109);
assert.equal(relationships.providers.flatMap(p=>p.tax).filter(t=>t.rule==="reviewed").length,12);
assert.equal(new Set(relationships.pairs.flatMap(p=>[p.a,p.b])).size,16);
assert.equal(new Set(relationships.pairs.map(p=>[p.a,p.b].join("|"))).size,9);
assert.equal(relationships.wage.coverage.reduce((n,r)=>n+r.agree,0),2888);
for(const record of [identityRelease.manifest,relationships]){
  for(const [path,digest] of Object.entries(record.files))assert.equal(hash(path),digest,path);
}
for(const f of ["reconciliation-release.js","reconciliation-data.js"])evaluate(f);
const reconciliation=ctx.window.POA_RECONCILIATION,recRelease=ctx.window.POA_RECONCILIATION_RELEASE;
assert.equal(reconciliation.id,recRelease.id);
assert.equal(reconciliation.parent,identityRelease.id);
assert.equal(recRelease.manifest.parent,identityRelease.id);
assert.equal(recRelease.manifest.warehouse,med.id);
assert.equal(reconciliation.rows.length,119);
assert.equal(reconciliation.rows.filter(r=>r.large).length,15);
assert.equal(reconciliation.rows.filter(r=>r.legacy_only).length,26);
assert.equal(reconciliation.rows.reduce((n,r)=>n+r.components.length,0),recRelease.manifest.tables.wage_changes.rows);
for(const r of reconciliation.rows){
  assert.equal(r.components.reduce((n,c)=>n+c.effect,0),r.gap,r.ccn);
  assert.equal(r.gap,r.history.at(-1).wages-(r.latest||r.early).wages);
}
for(const [path,digest] of Object.entries(recRelease.manifest.files))assert.equal(hash(path),digest,path);
const jd=ctx.window.POA_DEMPSEY;
assert.equal(jd.parent,ret.id);
assert.equal(jd.ohs.as_filed_gap,-16231553);
assert.equal(jd.mac.review.mac_desk_review,false);
assert.ok(read("site/dempsey.js").toString().includes(jd.id));
assert.ok(read("site/wage.js").toString().includes(ret.id));
assert.ok(libraryHTML.includes(ret.audits.az.replay.elsewhere_pct+"%"));
for(const [file,digest] of Object.entries(jd.files))assert.equal(hash(file),digest);
for(const [,key] of read("site/dempsey.html").toString().matchAll(/data-ref="([^"]+)"/g))assert.ok(jd.sources.some(s=>s.id===key&&s.url),key);
assert.equal(ret.screen.scope.n,20222);
assert.equal(ret.audits.az.replay.elsewhere_pct,"95.3");
assert.equal(ret.ct.threshold.all.cents,1621057804);
assert.ok(read("site/retirement.js").toString().includes(ret.id));
for(const [file,digest] of Object.entries(ret.files))assert.equal(hash(file),digest);
for(const [,key] of read("site/retirement.html").toString().matchAll(/data-ref="([^"]+)"/g))assert.ok(ret.sources.some(s=>s.id===key&&s.url),key);
assert.equal(ct.case.bridge.net,37300166);
assert.equal(ct.replay.after.rows,14549);
assert.ok(read("site/connecticut.js").toString().includes(ct.id));
for(const [file,digest] of Object.entries(ct.files))assert.equal(hash(file),digest);
for(const [,key] of read("site/connecticut.html").toString().matchAll(/data-ref="([^"]+)"/g))assert.ok(ct.sources.some(s=>s.id===key&&s.url),key);
assert.ok(MILESTONES.find(m=>m.id==="federal").inputs.includes("wage"));
assert.equal(w.oh.peers.cents,604375421);
assert.equal(w.case.changes.length,69);
assert.equal(w.floor.cn.states.length,49);
for(const [file,digest] of Object.entries(w.files))assert.equal(hash(file),digest);
for(const f of ["site/federal.html","site/wage.html"]){
 for(const [,key] of read(f).toString().matchAll(/data-ref="([^"]+)"/g))assert.ok(w.sources.some(s=>s.id===key&&s.url),key);
}
assert.equal(prices.parent,chargeAudit.id);
assert.equal(prices.dsh.combined_cents,37274103);
assert.equal(prices.psf.length,7);
assert.equal(prices.aspirus.tax_income,49806390);
for(const [file,digest] of Object.entries(prices.files))assert.equal(hash(file),digest);
for(const [,key] of read("site/payments.html").toString().matchAll(/data-ref="([^"]+)"/g))assert.ok([...prices.sources,...chargeAudit.sources].some(s=>s.id===key&&s.url),key);
assert.equal(chargeAudit.retained,retained.id);
assert.equal(chargeAudit.publication,audit.id);
assert.equal(chargeAudit.system.reported.income,-1748028948);
assert.equal(chargeAudit.summary.exposure.three,20300);
assert.equal(chargeAudit.worksheets.reduce((n,r)=>n+r.rows,0),5262829);
assert.equal(chargeAudit.payment.joint.delta_cents,7577110);
for(const [file,digest] of Object.entries(chargeAudit.files))assert.equal(hash(file),digest);
for(const [,key] of read("site/ancillary.html").toString().matchAll(/data-source="([^"]+)"/g))assert.ok(chargeAudit.sources.some(s=>s.id===key&&s.url),key);
assert.equal(retained.publication,audit.id);
assert.equal(retained.investigations,ctx.window.MOC_INVESTIGATIONS.id);
assert.equal(retained.rows.filter(r=>r.reuse&&r.supported).length,5);
assert.equal(retained.rows.length,16);
assert.equal(retained.ranking.peers,249);
for(const [file,digest] of Object.entries(retained.files))assert.equal(hash(file),digest);
for(const [,key] of read("site/retained.html").toString().matchAll(/data-source="([^"]+)"/g))assert.ok(retained.sources.some(s=>s.id===key&&s.url),key);
assert.equal(audit.national,ctx.window.MOC_NATIONAL.id);
assert.equal(audit.case.trends.asFiled.pct.toFixed(1),"-83.6");
assert.equal(audit.case.trends.returns.pct.toFixed(1),"6.7");
assert.equal(audit.case.trends.once.pct.toFixed(1),"6.4");
assert.equal(audit.case.delta,804839000);
assert.equal(audit.annual.reduce((s,r)=>s+r.linked,0),62610);
for(const [file,digest] of Object.entries(audit.files))assert.equal(hash(file),digest);
for(const [,key] of read("site/arizona.html").toString().matchAll(/data-source="([^"]+)"/g))assert.ok(audit.sources.some(s=>s.id===key&&s.url),key);
}
const staff=ctx.window.POA_STAFFING;
assert.equal(staff.study.core.both.n,4281);
assert.equal(staff.followup.fixed.only.both.pairs,52);
assert.equal(staff.followup.deal.dominant,101);
assert.equal(staff.followup.timeline["2012"].model.n,4651);
assert.equal(staff.sources.length,25);
for(const [,key] of read("site/staffing.html").toString().matchAll(/data-ref="([^"]+)"/g))assert.ok(staff.sources.some(s=>s.id===key&&s.url),key);
assert.equal(staff.validation.comparison.opposite,309);
assert.equal(staff.external.matched[0].links.length,12);
for(const [file,digest] of Object.entries(staff.files))assert.equal(hash(file),digest);
for(const f of ["site/library.html","site/dashboard.html","site/reconciliation.html","docs/reconciliation.md","site/relationships.html","docs/relationships.md","site/observatory.html","docs/medicare.md","site/dempsey.html","docs/dempsey.md","site/retirement.html","docs/retirement.md","site/connecticut.html","docs/connecticut.md","site/federal.html","site/wage.html","docs/wage.md","site/payments.html","docs/payments.md","site/ancillary.html","docs/ancillary.md","site/retained.html","docs/retained.md","site/arizona.html","docs/publication.md","site/staffing.html","docs/staffing.md","site/labor.html","docs/labor.md","site/holy-family.html","site/profitability.html","site/california.html","docs/investigations.md","site/origins.html","site/trace.html","docs/origins.md","docs/phc4.md","docs/340b.md","docs/research-trace.md","docs/agent-triage.md","site/campus.html","site/news.html","site/editions.html","docs/campus.md","docs/news.md","docs/geisinger.md","docs/persistence.md","site/proof.html","site/reversals.html","site/national.html","site/profile.html","site/integrity.html","site/signals.html","site/events.html","site/community.html","site/index.html","site/explore.html","site/transitions.html","site/tracker.html","site/guide.html","site/mission.html","site/history.html","site/study.html","README.md","PLAN.md","docs/runbook.md","docs/mission.md","docs/monitor.md"]){
  const s=read(f).toString();
  if(f.endsWith(".html")){
    assert.ok(s.includes("Present on Admission: Standard Error"),f+" missing title");
    assert.ok(s.includes('href="favicon.svg"'),f+" missing project icon");
    assert.ok(!s.includes("Margin of Care"),f+" stale title");
  }
  for(const hit of s.matchAll(/(?:href="|src="|\]\()([^"?#)]+)/g)){
    const ref=hit[1];
    if(ref.includes("://"))continue;
    assert.ok(fs.existsSync(path.resolve(root,path.dirname(f),decodeURIComponent(ref))),f+" broken link "+ref);
  }
  if(f.includes("tracker")||f.includes("guide")){
    for(const anchor of ['id="claims"','id="claimsSources"','href="claims.html','href="../docs/claims.md"','href="../docs/claims-methods.md"'])assert.ok(s.includes(anchor),f+" missing "+anchor);
    assert.ok(s.includes('src="ledger-inputs.js"'));
    assert.doesNotMatch(s,/src="(?:mission|study|panel)-data\.js"/);
    for(const name of ["release","sources","opportunities","roadmap","evidence"])
      assert.match(s,new RegExp('src="'+name+'\\.js(?:\\?v=[a-z0-9]+)?"'),f+" missing "+name);
    for(const anchor of ['id="proof"','href="proof.html?report=811195"','href="reversals.html?case=PA-CAH-2024"'])assert.ok(s.includes(anchor),f+" missing "+anchor);
  }
  if(/^site\/(tracker|guide|proof|reversals|dashboard)\.html$/.test(f)){
    assert.ok(s.includes('src="national-data.js"'),f);
    if(f!=="site/dashboard.html")assert.ok(s.includes('src="proof-data.js"'),f);
  }
}
const active=[...MOC_SOURCES,...OPPORTUNITIES].filter(x=>x.active);
assert.equal(new Set(active.filter(x=>x.ledger!=="claims").map(x=>x.active)).size,18);
// Both reference pages expose these receipts without loading the browser projection.
// Check the copied metadata against the selected claims edition on every site audit.
evaluate("claims-release.js");
const claims=ctx.window.POA_CLAIMS;
const claimSources=active.filter(x=>x.ledger==="claims");
assert.deepEqual(claimSources.map(x=>x.active).sort(),["provider-2024","service-2024"]);
for(const item of claimSources){
  const src=claims.manifest.sources.find(x=>x.id===item.active);
  assert.equal(item.file,src.url);
  for(const key of ["captured_at","bytes","sha256"])assert.equal(item[key],src[key],item.active+" "+key);
  assert.equal(hash(src.path),src.sha256);
}
const trackerHTML=read("site/tracker.html").toString();
for(const id of [claims.id,claims.manifest.financial])assert.ok(trackerHTML.includes("<code>"+id+"</code>"),id);
assert.ok(MILESTONES.find(m=>m.id==="p6").now.includes(claims.id));
assert.match(read("site/reference.js").toString(),/\["claims",/);
for(const v of active)assert.ok(v.evidence);
console.log("Verified "+r.id+", "+rows+" browser rows, "+included+" eligible, "+MILESTONES.length+" milestones and "+[...MOC_SOURCES,...OPPORTUNITIES].filter(x=>!x.active&&!x.watch).length+" proposals.");
console.log("Verified "+proof.id+", "+review.rows.length+" reviews, "+captured.size+" documents, "+links.size+" external reference and "+flips.length+" reversals.");
