"use strict";
(()=>{
 const d=window.POA_RECONCILIATION,obs=window.POA_OBSERVATORY,impl=window.POA_IMPLEMENTATION;
 const w=window.POA_MEDICARE,p=window.POA_PROVIDER_RELEASE,q=window.POA_RECONCILIATION_RELEASE;
 const pick=by("lineHospital"),root=by("lineage");
 const dollars=n=>n==null?"Absent":(n<0?"−":"")+"$"+(Math.abs(n)/100).toLocaleString("en-US",{minimumFractionDigits:n%100?2:0});
 const row=n=>n==null?"Absent":fmt(n);
 const period=r=>[r.ccn,r.start,r.finish].join("|");
 const match=new Map(obs.rows.map(r=>[period(r),r]));
 const ref=r=>r.latest||r.early;
 const final=r=>r.history.at(-1);
 const benefits=new Set(["17","22","25.50","25.51","25.52"]);
 const part=(c,key)=>c.sign*((c.corrected??0)-(c[key]??0));
 function audit(r){
   const pair=match.get(period(r));
   if(!pair||!final(r)||r.history.length!==d.stages.length||r.components.length===0)return false;
   if(!r.history.every((v,i)=>v==null||(v.source===d.stages[i].source&&v.stage===d.stages[i].stage)))return false;
   for(const key of ["early","latest"]){
     const a=r[key],b=pair[key];
     if(!a&&!b)continue;
     if(!a||!b||a.report!==b.report||a.rpt_row!==b.rpt_row||a.row6!==b.row6||a.row5!==b.row5||
        a.wages!==100*b.wages||a.benefits!==100*b.benefits)return false;
     const delta=items=>sum(items.map(c=>part(c,key)));
     if(delta(r.components)!==final(r).wages-a.wages||
        delta(r.components.filter(c=>benefits.has(c.line)))!==final(r).benefits-a.benefits)return false;
   }
   return final(r).wages-ref(r).wages===r.gap && final(r).benefits-ref(r).benefits===r.benefit_gap &&
    r.components.every(c=>part(c,r.latest?"latest":"early")===c.effect);
 }
 const verified=w.id===obs.warehouse&&w.id===impl.warehouse&&w.id===p.manifest.warehouse&&w.id===q.manifest.warehouse&&
   p.id===impl.relationships&&p.id===d.parent&&p.id===q.manifest.parent&&q.id===d.id&&d.id===impl.reconciliation&&
   new Set(d.rows.map(period)).size===d.counts.total&&d.rows.length===q.manifest.tables.wage_bridges.rows&&
   d.rows.every(audit);
 if(!verified){
   root.innerHTML='<p role="alert">I could not reconcile the selected records and release IDs. <a href="tracker.html#reconciliation">Check the release files</a>.</p>';
   return;
 }
 const metrics=obs.counts, coverage=impl.coverage, total=p.manifest.tables.wage_lineage.rows;
 const views={
   load:["Original hospital records",["load","fields"],w,["editions","filings","worksheet_cells","wage_reports"]],
   period:["Match the reporting period",["period"],w,["wage_comparisons"]],
   stages:["Six versions of the wage file",["stages"],q,["wage_stage_rows"]],
   link:["Resolve the provider and fiscal dates",["link"],p,["provider_periods","wage_exceptions","wage_lineage"]],
   verify:["Reconcile the two totals",["verify"],q,["wage_bridges","wage_cells"]],
   changes:["Explain the difference by line",["changes","verify"],q,["wage_changes","wage_bridges"]]
 };
 const cash=n=>dollars(n);
 const table=(head,items)=>'<div class="lineScroll" tabindex="0"><table><thead><tr>'+head.map(v=>'<th scope="col">'+esc(v)+'</th>').join("")+
    '</tr></thead><tbody>'+items.map(a=>'<tr>'+a.map((v,i)=>i?'<td>'+esc(v)+'</td>':'<th scope="row">'+esc(v)+'</th>').join("")+'</tr>').join("")+'</tbody></table></div>';
 const text=s=>'<p>'+esc(s)+'</p>';
 const file=(f,title,locator)=>'<details class="lineFile"><summary>'+esc(title)+'</summary><p>'+esc(locator)+'</p><a href="'+esc(f.url)+'">Original file ↗</a> · Retrieved '+esc(f.captured_at.slice(0,10))+
     '<code>SHA-256 '+esc(f.sha256)+'</code></details>';
 const amountNote="Amounts in dollars. I calculate differences in integer cents. An absent cell contributes zero to a subtotal and remains distinct from a reported zero.";
 function code(ids,sources=impl.code){
   return ids.map(id=>{
     const c=sources[id];
     return '<div class="lineCode"><a href="../'+c.path+'">'+c.path+'</a> · lines '+c.start+'–'+c.end+
       '<pre tabindex="0"><code>'+esc(c.text)+'</code></pre><details><summary>Verify the source file</summary><code>SHA-256 '+c.sha256+'</code></details></div>';
   }).join("");
 }
 const source=id=>d.sources.find(s=>s.id===id);
 const archives=obs.sources;
 const lines=r=>r.components.filter(c=>c.effect!==0).length;
 function records(r,node){
   const a=r.early,b=r.latest,u=ref(r),f=final(r),changes=r.components;
   const fields=[["Report ID","report"],["Receipt date","receipt"],["Processed","processed"],["Filing status","status"]];
   switch(node){
    case "load":
     return text("Medicare publishes a ZIP with a report index and numeric worksheet cells. I retain each edition and both row locators so a later filing cannot overwrite the evidence.")+
      table(["Archive","Report","Index row","S-3 III.6 row","Total wages"],[a,b].map((v,i)=>[i?"October 2026":"April 2025",v?.report||"No match",row(v?.rpt_row),row(v?.row6),cash(v?.wages)]))+
      archives.map((s,i)=>file(s,(i?"October 2026":"April 2025")+" · FY2023 archive",s.rpt+" and "+s.member+" · S-3 Part III, line 6, column 4")).join("");
    case "period":
     return text("I keep the provider number as text and match both fiscal dates. Report IDs identify filings within an edition. A full outer join retains one-sided periods and separates ambiguous candidates.")+
       table(["Field","April 2025","October 2026"],fields.map(([label,key])=>[label,a[key],b?.[key]??"No match"]).concat([["Total wages",cash(a.wages),cash(b?.wages)]]))+
       text(b?"The two filings cover the same reporting period. "+(a.receipt===b.receipt&&a.status===b.status?"Receipt date and filing status stayed the same.":"Receipt date or filing status changed."):"The later archive has no exact period. I keep the earlier report as a documented exception.");
    case "stages":
     return text("I keep every matching release of the FY2027 S-3 wage file. Final and Correction are separate members in the same download. An unmatched period stays empty.")+
       table(["Release","File row","Created","Total wages","Wage-related costs"],d.stages.map((s,i)=>{
        const t=r.history[i];return [s.stage,row(t?.row),t?.created||"No match",cash(t?.wages),cash(t?.benefits)];
       }))+d.stages.map(s=>file(source(s.source),s.stage+" · "+s.source,[s.nested,s.member].filter(Boolean).join(" / "))).join("");
    case "link":
     return text("I linked "+fmt(total)+" corrected wage rows using the six-character provider number and exact start and end dates. Two exceptions required an earlier filing. I kept each documented link separate from the standard match.")+
       table(["Selected wage row","Provider","Period begins","Period ends","Report","Match"],[[row(f.row),r.ccn,r.start,r.finish,u.report,b?"October":"April exception"]])+
       table(["Selected archive","Providers","Both totals agree","Review"],coverage.map(t=>[t.edition,fmt(t.reports),fmt(t.agree),fmt(t.differ)]))+
       '<p><a href="relationships.html?ccn='+r.ccn+'#search">Inspect the provider crosswalk →</a></p>';
    case "verify":
     return text("I subtract the selected cost report from the corrected FY2027 wage file. Line 6 already includes line 5. Testing both catches changes that cancel in the total.")+
       table(["S-3 Part III","Report "+u.report,"Correction row "+row(f.row),"Difference","Unexplained"],
       [["6 · Total wages",cash(u.wages),cash(f.wages),cash(r.gap),cash(r.gap-sum(changes.map(c=>c.effect)))],
        ["5 · Wage-related costs",cash(u.benefits),cash(f.benefits),cash(r.benefit_gap),cash(r.benefit_gap-sum(changes.filter(c=>benefits.has(c.line)).map(c=>c.effect)))]])+
       text("Both differences reconcile to the signed component changes. This is an accounting check on the available editions.");
    case "changes":
     return text("I compare the corrected wage file with report "+u.report+" from "+(b?"October 2026":"April 2025")+". The last column shows the effect on total wages after reversing the sign of excluded costs.")+
       table(["S-3 Part II","Report row","Report","Wage file","Effect"],changes.map(c=>[c.line+" · "+c.label,row(b?c.latest_row:c.early_row),cash(b?c.latest:c.early),cash(c.corrected),cash(c.effect)]))+
       '<div class="lineSum"><b>Explained '+cash(sum(changes.map(c=>c.effect)))+'</b><span>Unexplained '+cash(r.gap-sum(changes.map(c=>c.effect)))+'</span></div>'+
       '<details class="lineFile"><summary>Compare the cells in both archives</summary>'+
       table(["Line","April row","April amount","October row","October amount","Wage field"],changes.map(c=>[c.line,row(c.early_row),cash(c.early),row(c.latest_row),cash(c.latest),"IIWG"+c.line.replace(".","_")]))+
       text(amountNote+" Lines that changed only in hours or only against the earlier edition can have zero dollar effect.")+'</details>'+
       '<p><a href="reconciliation.html?ccn='+r.ccn+'#detail">Review the full wage calculation and hours →</a></p>';
   }
 }
 function checks(node,release,names){
   const c=metrics;
   const messages={
    load:"I compare cell counts, totals and row locators with the source files. Each filing has a unique edition and report ID.",
    period:fmt(c.early)+" April reports and "+fmt(c.latest)+" October reports yield "+fmt(c.paired)+" exact pairs, "+c.early_only+" April-only and "+c.latest_only+" October-only periods. "+c.ambiguous+" ambiguous matches.",
    stages:"The corrected release matches all "+d.counts.total+" selected periods. Earlier releases may omit a period. I require one slot per period and release.",
    link:fmt(total)+" distinct correction rows link to "+fmt(total)+" distinct providers. "+fmt(total-d.rows.length)+" agree on both amounts and "+d.rows.length+" need reconciliation.",
    verify:"This page recomputed the line 5 and line 6 gaps for every available filing in all "+d.rows.length+" comparisons and checked each filing against the warehouse extract.",
    changes:"This page recomputed each signed effect and the unexplained balance for all "+d.rows.length+" differences. All reconcile to the cent. That leaves the reason for a revision open."
   };
   return text(messages[node])+text("Selected build "+release.id+" · Parquet output tables")+
    table(["Table","Rows","Bytes"],names.map(name=>[name,fmt(release.manifest.tables[name].rows),fmt(release.manifest.tables[name].bytes)]))+
    '<details class="lineFile"><summary>Verify the table fingerprints</summary>'+names.map(name=>'<code>'+name+' · SHA-256 '+release.manifest.tables[name].sha256+'</code>').join("")+'</details>'+
    '<p><a href="tracker.html#'+(release===q?"reconciliation":release===p?"relationships":"medicare")+'">See the original inputs and build checks →</a></p>';
 }
 const providers=new Map(d.rows.map(r=>[r.ccn,r]));
 for(const r of d.rows)pick.add(new Option(r.ccn+" · "+r.name+" · "+cash(r.gap),r.ccn));
 by("warehouseScale").innerHTML=[[metrics.editions,"Archive editions"],[metrics.reports,"Cost reports"],[metrics.cells,"Worksheet cells"]]
   .map(([n,t])=>'<div><b>'+fmt(n)+'</b>'+t+'</div>').join("");
 by("lineTitle").textContent="Data lineage explorer";
 const steps=[...root.querySelectorAll("[data-node]")],modes=[...by("lineModes").querySelectorAll("button")];
 let stage="changes",mode="records";
 function show(save=true){
   const r=providers.get(pick.value);
   const [name,ids,release,tables]=views[stage];
   by("lineFinding").innerHTML='<div><b>'+cash(r.gap)+'</b><span>Wage file minus cost report</span></div><div><strong>'+esc(r.name)+' · '+esc(r.ccn)+'</strong><span>'+esc(r.start)+' to '+esc(r.finish)+'</span>'+
    text(r.note||"The corrected wage file differs from the matched cost report. Inspect the changed components below.")+'</div>';
   by("loadMetric").textContent=fmt(metrics.reports)+" filings";
   by("periodMetric").textContent=fmt(metrics.paired)+" FY2023 pairs";
   by("stagesMetric").textContent=d.stages.length+" FY2027 releases";
   by("linkMetric").textContent=fmt(total)+" linked rows";
   by("verifyMetric").textContent=d.rows.length+" differences";
   by("changesMetric").textContent=lines(r)+" line"+(lines(r)===1?"":"s")+" with dollar impact";
   for(const b of steps)b.setAttribute("aria-pressed",b.dataset.node===stage);
   for(const b of modes)b.setAttribute("aria-pressed",b.dataset.mode===mode);
   by("lineName").textContent=name;
   by("lineBody").innerHTML=mode==="records"?records(r,stage):mode==="checks"?checks(stage,release,tables):
    text("Selected implementation from build "+release.id+". The Python and SQL below run during the offline build.")+code(ids);
   if(save){
     const next=new URL(location.href);
     next.search=new URLSearchParams({provider:r.ccn,step:stage,inspect:mode});
     next.hash="lineage";history.replaceState(null,"",next);
   }
 }
 function restore(){
   const options=new URLSearchParams(location.search);
   pick.value=providers.has(options.get("provider"))?options.get("provider"):"500008";
   stage=Object.hasOwn(views,options.get("step"))?options.get("step"):"changes";
   mode=["code","checks"].includes(options.get("inspect"))?options.get("inspect"):"records";
   show(false);
 }
 for(const b of steps)b.onclick=()=>{stage=b.dataset.node;show()};
 for(const b of modes)b.onclick=()=>{mode=b.dataset.mode;show()};
 pick.onchange=()=>{mode="records";show()};
 window.addEventListener("popstate",restore);
 by("lineExport").onclick=()=>{
   const r=providers.get(pick.value);
   const payload={units:"integer cents and hundredths of hours",warehouse:w.id,relationships:p.id,
    reconciliation:d.id,period:r,archives,stages:d.stages,
    wage_sources:d.sources.filter(s=>d.stages.some(stage=>stage.source===s.id)),
    tables:{warehouse:w.manifest.tables,relationships:p.manifest.tables,reconciliation:q.manifest.tables},
    implementations:impl.code};
   const anchor=document.createElement("a");
   anchor.download="medicare-"+r.ccn+"-"+d.id+".json";
   anchor.href=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:"application/json"}));
   anchor.click();setTimeout(()=>URL.revokeObjectURL(anchor.href),1000);
 };
 by("releaseTest").innerHTML=text("Each run builds in a temporary directory. I calculate a release ID from the manifest, validate the files and only then change the selected release. A failed validation leaves the previous selection in place. Identical inputs and outputs reuse the same directory.")+
   text("Verification rebuilds the tables and compares the resulting manifest with the selected one. The comparison includes source and implementation hashes, table rows and Parquet fingerprints.")+
   '<details><summary>Inspect selection and replay code</summary>'+code(["release","replay"])+'</details>'+
   '<p><a href="../tests/test_medicare.py">Open the warehouse tests</a> · <a href="tracker.html#medicare">Inspect this release</a></p>';
 const run=by("matchRun"),result=by("matchFindings"),output=by("matchOutput");
 const rank=window.MOC_TRACE.ranking;
 by("matchCode").innerHTML=code(["ranking"],impl);
 run.textContent="Search "+fmt(rank.summary.rows)+" Medicare records";
 function replay(rows){
   if(!rows||rows.length!==rank.summary.rows)throw Error("Incomplete Medicare summary");
   const matches=rank.entries.map(e=>{
     const same=rows.filter(r=>r[7]===e.net);
     if(same.length!==1)throw Error(e.label+" has "+same.length+" matches");
     const [ccn,,city,state,,start,end,,,,,report,record]=same[0];
     if(state!=="ME"||city!==e.city.toUpperCase()||ccn!==e.ccn||start!==e.begin||end!==e.end||
        report!==e.report||record+1!==e.line)throw Error("Record mismatch for "+e.label);
     return [e.label,"$"+fmt(e.net),fmt(record+1),ccn,report,e.worksheet_report,
        report===e.worksheet_report?"Same ID":"Different ID"];
   });
   const changed=matches.filter(r=>r[4]!==r[5]).length;
   result.textContent=matches.length+" unique matches across "+fmt(rows.length)+" records. "+
     changed+" worksheet IDs differ from the summary. Matching only on report ID would lose those hospitals.";
   output.innerHTML=table(["Hospital","Revenue","CSV line","Provider","Summary ID","Worksheet ID","Comparison"],matches)+
     file(rank.summary,"Verify the Medicare summary","Line numbers include the CSV header.");
 }
 run.onclick=async()=>{
   run.disabled=true;
   result.textContent="Reading the FY2022 summary…";
   output.replaceChildren();
   try{
     if(rank.atlas!==R.id||!R.editions.some(e=>e.year===rank.summary.year&&e.sha256===rank.summary.sha256))
       throw Error("Different summary editions");
     const index=R.id+"-"+rank.summary.year;
     window.MOC_ROWS??={};
     if(!window.MOC_ROWS[index])await new Promise((resolve,reject)=>{
       const s=document.createElement("script");
       s.src="data/"+R.id+"/"+rank.summary.year+".js";
       s.onload=resolve;
       s.onerror=()=>reject(Error("Could not load the Medicare summary"));
       document.head.append(s);
     });
     replay(window.MOC_ROWS[index]);
   }catch(error){
     result.textContent=error.message+". Stopped before accepting the matches. Check the FY2022 source in Sources & checks.";
   }finally{run.disabled=false}
 };
 restore();
})();
