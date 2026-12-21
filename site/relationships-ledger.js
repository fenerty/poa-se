"use strict";
(()=>{
 const data=window.POA_PROVIDER_RELEASE;
 if(!data||data.manifest.warehouse!==window.POA_MEDICARE?.id){
  by("relationshipVersion").textContent="Provider selection unavailable";
  return;
 }
 const m=data.manifest,c=m.counts;
 const totals=m.wage.coverage.reduce((a,r)=>[a[0]+r.reports,a[1]+r.agree],[0,0]);
 by("relationshipVersion").textContent="Local provider release "+data.id+" · Parent "+m.warehouse;
 by("relationshipScope").textContent=fmt(c.providers)+" CCNs · "+fmt(c.reports)+" filings · "+
  fmt(c.pairs)+" pairs sharing "+fmt(c.shared_npis)+" NPIs · "+fmt(c.reviewed)+" reviewed Schedule H listings. "+
  "Across two editions, "+fmt(totals[0])+" numeric wage rows match an exact reporting period. "+
  fmt(totals[1])+" agree on both amounts. Browser edition "+data.view+".";
 const link=(u,t)=>/^https:\/\//i.test(u)?'<a href="'+esc(u)+'">'+esc(t)+' ↗</a>':esc(t);
 const receipts=m.sources.map(s=>{
  const date=s.edition||s.published||s.publisher_date||s.modified||s.last_modified;
  const pages=(s.pages||[]).map(p=>'<p>'+link(p.url,"Records after offset "+p.offset)+
   ' · Retrieved '+esc(p.captured_at)+' · <code>'+esc(p.sha256)+'</code></p>').join("");
  return '<article><b>'+link(s.url,s.title||s.name||s.id)+'</b><p>Source date or edition '+
   esc(date||"unavailable")+' · Retrieved '+esc(s.captured_at)+' · '+size(s.bytes)+'</p>'+
   (s.locator?'<p>'+esc(s.locator)+'</p>':'')+'<p>SHA-256 <code>'+esc(s.sha256)+'</code></p>'+pages+'</article>';
 });
 const tables=Object.entries(m.tables).map(([name,t])=>'<article><b>'+esc(name)+'.parquet</b> · '+
  fmt(t.rows)+' rows · '+size(t.bytes)+'<p>SHA-256 <code>'+esc(t.sha256)+'</code></p></article>');
 by("relationshipSources").querySelector(".receipt").innerHTML='<h3>Reused source files</h3>'+
  receipts.join("")+'<h3>Verified Parquet tables</h3>'+tables.join("");
})();
