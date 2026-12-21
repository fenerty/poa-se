"use strict";
(()=>{
 const data=window.POA_RECONCILIATION_RELEASE;
 const m=data?.manifest;
 if(!m || m.parent!==window.POA_PROVIDER_RELEASE?.id || m.warehouse!==window.POA_MEDICARE?.id){
   by("reconciliationVersion").textContent="Wage reconciliation unavailable. Verify the parent editions.";
   return;
 }
 const c=m.counts;
 by("reconciliationVersion").textContent="Local wage reconciliation "+data.id+" · Parent "+m.parent;
 by("reconciliationScope").textContent=fmt(m.extract.cells)+" worksheet cells in "+fmt(m.extract.reports)+
   " reports, including 50 filings used to check transfers where both dollar totals agree. All "+fmt(c.total)+" differences reconcile to individual lines. The earlier filing agrees on both totals for "+
   fmt(c.large_earlier_match)+" of the "+fmt(c.large)+" largest differences. "+fmt(c.legacy_only)+
   " reports show UW’s missing line pattern.";
 const receipts=m.sources.map(s=>{
   const date=s.modified||s.last_modified||s.published||s.edition;
   const link=/^https:\/\//i.test(s.url)?'<a href="'+esc(s.url)+'">'+esc(s.title)+' ↗</a>':esc(s.title);
   const files=m.stages.filter(t=>t.source===s.id).map(t=>'<p>'+esc(t.stage)+' · '+fmt(t.reports)+
     ' numeric provider records · '+fmt(t.matched)+' matching periods<br>'+esc([t.nested,t.member].filter(Boolean).join(" / "))+'</p>').join("");
   return '<article><b>'+link+'</b><p>Source date or edition '+esc(date||"unavailable")+
    ' · Retrieved '+esc(s.captured_at)+' · '+size(s.bytes)+'</p><p>'+esc(s.locator)+'</p>'+files+
    '<p>SHA-256 <code>'+esc(s.sha256)+'</code></p></article>';
 });
 const tables=Object.entries(m.tables).map(([name,t])=>'<article><b>'+esc(name)+'.parquet</b> · '+
   fmt(t.rows)+' rows · '+size(t.bytes)+'<p>SHA-256 <code>'+esc(t.sha256)+'</code></p></article>');
 by("reconciliationSources").querySelector(".receipt").innerHTML='<h3>Reused source files</h3>'+
   receipts.join("")+'<h3>Verified Parquet tables</h3>'+tables.join("");
})();
