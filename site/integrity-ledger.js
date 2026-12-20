"use strict";
(()=>{
 const d=window.MOC_INTEGRITY;
 const entries=d.cases.flatMap(c=>c.context.sources.map(s=>({...s,ccn:c.ccn})));
 const archive=d.archives.map(a=>({...a,title:"Medicare Form 2552-10 · FY "+a.year,publisher:"NBER archive",published:a.published,locator:"RPT, ALPHA and NMRC files",
  finding:"Selected worksheet values match the current edition with the same report number.",scope:"Historical snapshot of the same filing."}));
 const ledger=archive.concat(entries);
 function entry(s){
   return '<details><summary>'+esc(s.ccn||s.year)+' · '+esc(s.title)+'</summary><div class="receipt">'+
    '<p><a href="'+esc(s.url)+'">'+esc(s.publisher)+' ↗</a> · '+esc(s.locator)+'</p>'+
    '<p>'+esc(s.finding)+'</p><p>'+esc(s.scope)+'</p>'+
    '<p>Publication or last modification '+esc(s.published||"unconfirmed")+' · '+(s.path?'captured '+esc(s.captured_at)+' · <a href="../'+esc(s.path)+'">Local original</a>':'reviewed '+esc(s.checked)+' · original held by publisher')+'</p>'+
    (s.sha256?'<p class="small">'+size(s.bytes)+' · SHA-256 '+esc(s.sha256)+'</p>':'')+'</div></details>';
 }
 by("integrity").innerHTML='<p class="eyebrow">Financial integrity / Local build '+d.id+'</p><h2>Three more hospital investigations</h2>'+
  '<p>We reconciled 494 cells across 11 Medicare reports from seven annual editions. Two archived reports reproduce 93 selected cells. Five additional public files are stored locally alongside the two archives. The other sources have links and review notes.</p>'+
  '<div class="toolbar"><a href="integrity.html">Open cases →</a><a href="../data/integrity/'+d.id+'/manifest.json">Impact calculations</a><a href="../docs/integrity.md">Methods</a><a href="../config/case-archives.lock.json">Archive lock</a><a href="../pipeline/integrity.py">Model</a><a href="../tests/test_integrity.py">Independent checks</a></div>'+
  '<details><summary>Inspect '+ledger.length+' external records and archive editions</summary><div id="caseLedger">'+ledger.map(entry).join("")+'</div></details>';
})();
