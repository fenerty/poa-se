// Independent temporal and payload checks. Node's standard library is sufficient.
"use strict";
const assert=require("node:assert/strict");
const {readFileSync}=require("node:fs");
const {createHash}=require("node:crypto");
const {resolve}=require("node:path");
const read=f=>readFileSync(resolve(__dirname,"..",f));
const sha=b=>createHash("sha256").update(b).digest("hex");
function payload(file,id){
 const raw=read("site/"+file+".js").toString(),prefix="window.MOC_"+id+" = ";
 assert.ok(raw.startsWith(prefix)&&raw.endsWith(";\n"));
 return JSON.parse(raw.slice(prefix.length,-2));
}
const s=payload("study-data","STUDY"),h=payload("history-data","HISTORY");
const mission=payload("mission-data","MISSION"),atlas=payload("release","RELEASE");
const dir="data/studies/"+s.id+"/", manifest=JSON.parse(read(dir+"manifest.json"));
assert.equal(s.id,h.id);
assert.equal(s.id,manifest.id);
assert.deepEqual(s.inputs,manifest.inputs);
assert.equal(s.inputs.atlas,atlas.id);
assert.equal(s.inputs.mission,mission.id);
assert.equal(sha(read("site/mission-data.js")),s.inputs.mission_js);
for(const [file,digest] of Object.entries(s.inputs.model))assert.equal(sha(read(file).toString().replace(/\r\n/g,"\n")),digest);
for(const [file,meta] of Object.entries(manifest.files)){
 const b=read(dir+file);
 assert.equal(meta.bytes,b.length);
 assert.equal(meta.sha256,sha(b));
 if(file.endsWith(".js"))assert.equal(meta.sha256,sha(read("site/"+file)));
}
for(const key of ["outcomes","ownership"]){
 const lock=JSON.parse(read("config/"+key+".lock.json"));
 assert.deepEqual(s.inputs[key],lock);
 for(const f of [...lock.editions,lock.output])assert.equal(sha(read(f.path)),f.sha256);
}
const events=new Map(), ccns=new Map();
for(const e of h.events){
 const id=Number(e.source_record);
 assert(!events.has(id));
 events.set(id,e);
 for(const k of new Set([e.buyer_ccn,e.seller_ccn])){
  if(!ccns.has(k))ccns.set(k,[]);
  ccns.get(k).push(e);
 }
}
const colliding=(ccn,begin,end)=>(ccns.get(ccn)||[]).filter(e=>begin<=e.effective_date&&e.effective_date<=end);
const locators=new Set(),byCCN=new Map(),counts={};
for(const [ccn,arr] of Object.entries(h.records)){
 const rr=arr.map(row=>Object.fromEntries(h.columns.map((k,i)=>[k,row[i]])));
 byCCN.set(ccn,rr);
 for(const [index,r] of rr.entries()){
  const key=r.year+"-"+r.record;
  assert(!locators.has(key));locators.add(key);
  const hits=colliding(ccn,r.begin,r.end).map(e=>Number(e.source_record));
  assert.deepEqual([...r.events].sort(),hits.sort());
  counts[r.link]=(counts[r.link]||0)+1;
  const prev=rr[index-1];
  if(r.link.startsWith("Same site")){
   assert.equal(r.year,prev.year+1);
   assert.equal(Date.parse(r.begin)-Date.parse(prev.end),86400000);
   assert.equal(prev.segment,r.segment);
   assert.equal(colliding(ccn,prev.begin,r.end).length,0);
   assert.equal(prev.kind,r.kind);
   assert.equal(prev.state,r.state);
  }else if(prev)assert.notEqual(prev.segment,r.segment);
 }
}
assert.deepEqual(counts,s.stats.history.links);
for(const e of h.events){
 for(const side of ["before","after"]){
  const id=side==="before"?e.seller_ccn:e.buyer_ccn;
  const day=new Date(Date.parse(e.effective_date)-(side==="before"?86400000:0)).toISOString().slice(0,10);
  const rows=(byCCN.get(id)||[]).filter(r=>r.begin<=day&&day<=r.end);
  assert.deepEqual(rows.map(({report,year,record})=>({report,year,record})),e[side]);
 }
}
const overlaps={};
for(const r of mission.sites.filter(r=>r.ccn)){
 const ev=colliding(r.ccn,r.begin,r.end);
 if(ev.length)overlaps[r.record]=ev.map(e=>({record:+e.source_record,date:e.effective_date,kind:e.transaction_type}));
}
assert.deepEqual(overlaps,s.overlaps);
assert.deepEqual([locators.size,events.size,ccns.size,Object.keys(overlaps).length,h.reviews.length],[86212,779,891,6,16]);
assert.deepEqual([s.stats.n,s.stats.pay,s.stats.shared,s.stats.other],[478,215,78,130]);
assert.deepEqual(s.models.primary.filter(v=>v.adj!=null&&v.adj<.05).map(v=>v.x+"-"+v.y),["pay-margin","margin-benefit","shared-margin"]);
assert.equal(s.models.followup.length,6);
assert(s.models.followup.every(v=>v.n===197));
assert(s.models.followup.filter(v=>v.mode==="prior").every(v=>v.lo<0&&v.hi>0));
assert(!JSON.stringify(s).includes("NAME_PERS"));
console.log("Verified "+s.id+", "+locators.size+" dated reports, "+events.size+" ownership records, all boundary and exposure links.");
