// Check local delivery independently from the analytical Python validation.
"use strict";
const {readFileSync}=require("node:fs");
const {resolve}=require("node:path");
const {createHash}=require("node:crypto");
const assert=require("node:assert/strict");
const read=file=>readFileSync(resolve(__dirname,"..",file));
const json=f=>JSON.parse(read(f));
const sha=data=>createHash("sha256").update(data).digest("hex");
function object(file,key){
 const text=read("site/"+file+".js").toString();
 const prefix="window.MOC_"+key+" = ";
 assert(text.startsWith(prefix)&&text.endsWith(";\n"),file);
 return JSON.parse(text.slice(prefix.length,-2));
}
const p=object("panel-data","PANEL"),s=object("study-data","STUDY");
const folder="data/panels/"+p.id+"/",version=json(folder+"manifest.json");
const scripts="panel/"+p.id+"/",issuers=object(scripts+"issuers","ISSUERS");
const providers=object("providers","PROVIDERS");
assert.equal(providers.id,p.id);
assert.equal(p.inputs.study,s.id);
assert.deepEqual(p.inputs,version.inputs);
assert.equal(Object.keys(issuers).length,p.stats.eins);
assert.equal(p.sources.length,75);
assert.equal(p.years.length,16);
assert.deepEqual(p.years.map(r=>r.year),Array.from({length:16},(_,i)=>2009+i));
for(const [path,digest] of Object.entries(p.inputs.models))assert.equal(sha(read(path).toString().replace(/\r\n/g,"\n")),digest,path);
for(const [path,digest] of Object.entries(p.inputs.locks))assert.equal(sha(read("config/"+path+".lock.json")),digest,path);
for(const [file,desc] of Object.entries(version.files)){
 const bytes=read(folder+file);
 assert.equal(sha(bytes),desc.sha256,file);
 if(file.startsWith("web/"))assert.equal(sha(read("site/"+file.slice(4))),desc.sha256,file);
}
const unique=new Set(),data=new Map();
for(const c of "0123456789abcdef"){
 const part=object(scripts+c,"PARTS['"+c+"']");
 for(const [ein,records] of Object.entries(part)){
   assert(!unique.has(ein)&&/^\d{9}$/.test(ein));
   unique.add(ein);assert.equal(issuers[ein][1],c);
   for(const values of records){
     assert.equal(values.length,p.fields.length);
     const r=Object.fromEntries(p.fields.map((k,i)=>[k,values[i]]));
     assert(!data.has(r.oid)&&/^OID-\d+$/.test(r.oid));
     assert(/^https:\/\/(nccs-efile\.s3\.us-east-1|gt990datalake-rawdata\.s3)\.amazonaws\.com\//.test(r.url),r.url);
     if(r.pay!=null)assert.equal(r.pay,r.org+r.related+r.other);
     if(r.part_only!=null)assert.equal(r.exposure,null);
     if(r.exposure===1)assert(r.peer_n>0&&r.pay>0);
     if(r.margin!=null)assert(/^\d{6}$/.test(r.ccn)&&r.file_year&&r.report);
     data.set(r.oid,{...r,ein});
   }
 }
}
assert.equal(unique.size,p.stats.eins);assert.equal(data.size,37283);
for(const [,name,city,st,y,kind,,ein] of providers.rows){
 assert(st&&y&&kind);
 if(ein)assert(unique.has(ein));
}
for(const e of p.events){
 assert.equal(data.get(e.oid).exposure,1);assert.equal(data.get(e.prior_oid).exposure,0);
 assert.equal(data.get(e.oid).ein,data.get(e.prior_oid).ein);
 for(const v of Object.values(e.values)){
   assert(v.pre_end<e.t+"-01-01"&&v.post_start>e.t+"-12-31");
   assert(Math.abs(v.after-v.before-v.change)<1e-10);
 }
}
const m=p.results.margin;
assert.deepEqual([p.events.length,m.n,m.matched.n,m.matched.groups],[67,20,19,11]);
assert(m.matched.lo<0&&m.matched.hi>0&&m.matched.p>.05);
for(const k of ["benefit","mortality","readmission"])assert.equal(p.results[k].matched.p,null);
assert(m.change>0&&m.influence.without.change<0);
assert(!p.fields.includes("person"));
console.log("Checked "+p.id+", "+data.size+" filings across 16 partitions, "+p.events.length+" changes and every browser hash.");
