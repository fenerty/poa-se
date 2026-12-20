// Independent release and site integrity checks using only Node's standard library.
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm"),crypto=require("node:crypto");
const assert=require("node:assert/strict");
const root=path.resolve(__dirname,"..");
const read=f=>fs.readFileSync(path.join(root,f));
const data=f=>JSON.parse(read(f));
const hash=f=>crypto.createHash("sha256").update(read(f)).digest("hex");
const ctx=vm.createContext({window:{MOC_ROWS:{}}});
const evaluate=f=>vm.runInContext(read("site/"+f).toString(),ctx,{timeout:3000,filename:f});
for(const js of ["release","sources","opportunities","roadmap","states","national-data","proof-data","campus-data","persistence-data","geisinger-data","news-data","origins-data","phc4-data","340b-data","research-trace-data"])evaluate(js+".js");
const {MOC_SOURCES,OPPORTUNITIES,MILESTONES,MOC_RELEASE:r,MOC_STATES}=ctx.window;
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
  for(const id of item.inputs)assert.ok(ids.has(id)||["pay_history","clinical_history","benefit_history","worksheet","local-roles","case-audits","national","proof","geisinger","campus","persistence","news","research-trace","agent-triage"].includes(id),"Unknown source "+id);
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
for(const f of ["origins-data.js","comparisons.csv"])verifyBytes(originBase+f,om.files[f]);
verifyBytes("site/origins-data.js",om.files["origins-data.js"]);
for(const files of [origins.inputs.files,phc4.inputs,hrsa.inputs.files]){
 for(const [f,digest] of Object.entries(files))assert.equal(hash(f),digest,f);
}
assert.equal(origins.filing.oid,phc4.filing.oid);
assert.equal(origins.filing.net,phc4.filing.benefit);
assert.equal(trace.national,ctx.window.MOC_NATIONAL.id);
assert.equal(trace.config_sha256,hash("config/research-trace.json"));
assert.equal(trace.rows.length,8);
const receipt=data("data/monitor/agent-receipt.json");
assert.equal(receipt.snapshot,news.id);
assert.equal(receipt.applied,false);
assert.equal(receipt.decision,"await_human_review");
for(const f of ["site/origins.html","site/trace.html","docs/origins.md","docs/phc4.md","docs/340b.md","docs/research-trace.md","docs/agent-triage.md","site/campus.html","site/news.html","site/editions.html","docs/campus.md","docs/news.md","docs/geisinger.md","docs/persistence.md","site/proof.html","site/reversals.html","site/national.html","site/profile.html","site/integrity.html","site/signals.html","site/events.html","site/community.html","site/index.html","site/explore.html","site/transitions.html","site/tracker.html","site/guide.html","site/mission.html","site/history.html","site/study.html","README.md","PLAN.md","docs/runbook.md","docs/mission.md","docs/monitor.md"]){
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
    for(const name of ["release","sources","opportunities","roadmap","evidence"])assert.ok(s.includes('src="'+name+'.js"'));
    for(const anchor of ['id="proof"','href="proof.html?report=811195"','href="reversals.html?case=PA-CAH-2024"'])assert.ok(s.includes(anchor),f+" missing "+anchor);
  }
  if(/^site\/(tracker|guide|proof|reversals|explore)\.html$/.test(f)){
    assert.ok(s.includes('src="national-data.js"'),f);
    if(f!=="site/explore.html")assert.ok(s.includes('src="proof-data.js"'),f);
  }
}
const active=[...MOC_SOURCES,...OPPORTUNITIES].filter(x=>x.active);
assert.equal(new Set(active.map(x=>x.active)).size,18);
for(const v of active)assert.ok(v.evidence);
console.log("Verified "+r.id+", "+rows+" browser rows, "+included+" eligible, "+MILESTONES.length+" milestones and "+[...MOC_SOURCES,...OPPORTUNITIES].filter(x=>!x.active&&!x.watch).length+" proposals.");
console.log("Verified "+proof.id+", "+review.rows.length+" reviews, "+captured.size+" documents, "+links.size+" external reference and "+flips.length+" reversals.");
