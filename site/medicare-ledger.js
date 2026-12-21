"use strict";
(()=>{
 const release=window.POA_MEDICARE;
 if(!release || release.id!==window.POA_CT?.warehouse ||
    release.id!==window.POA_RETIREMENT?.warehouse){
  by("medicareVersion").textContent="Medicare warehouse selection unavailable";
  return;
 }
 const m=release.manifest,c=m.counts;
 const bytes=Object.values(m.tables).reduce((n,t)=>n+t.bytes,0);
 by("medicareVersion").textContent="Local warehouse · "+release.id+" · "+m.engine;
 by("medicareScope").textContent=fmt(c.editions)+" cost report archives · "+fmt(c.reports)+" filings · "+
  fmt(c.cells)+" selected S-3 cells · "+size(bytes)+" of local Parquet tables. "+
  "The provider check matches "+fmt(m.identity.puf_matched)+" of "+fmt(m.identity.puf_rows)+
  " numeric wage rows on provider number and both dates.";
 const receipt=(s,archive)=>{
  const title=archive?"FY"+s.year+" · "+s.id:s.title||s.name;
  const date=archive?s.modified:s.edition||s.published||s.modified||s.last_modified;
  const link=/^https:\/\//i.test(s.url)?'<a href="'+esc(s.url)+'">'+esc(title)+' ↗</a>':esc(title);
  const scope=archive?'<p>'+fmt(s.reports)+' reports · '+fmt(s.cells)+' cells. Line 5 has '+
   fmt(s.line5_present)+' amounts totaling $'+fmt(s.line5_total)+' before and after the join.</p>'+
   '<p>'+esc(s.rpt)+' · '+esc(s.member)+'</p><p>Projection SHA-256 <code>'+esc(s.extract_sha256)+'</code></p>':
   '<p>'+esc(s.locator||s.publisher||s.id)+'</p>';
  return '<article><b>'+link+'</b><p>'+(archive?"Modified ":"Edition or source date ")+esc(date||"unavailable")+
   ' · Retrieved '+esc(s.captured_at)+' · '+size(s.bytes)+'</p><p>SHA-256 <code>'+esc(s.sha256)+'</code></p>'+scope+'</article>';
 };
 by("medicareSources").querySelector(".receipt").innerHTML='<h3>Medicare cost reports</h3>'+
  m.sources.map(s=>receipt(s,true)).join("")+'<h3>Identity and wage checks</h3>'+
  m.identity.sources.map(s=>receipt(s,false)).join("")+'<h3>Verified Parquet outputs</h3>'+
  Object.entries(m.tables).map(([name,t])=>'<article><b>'+esc(name)+'.parquet</b> · '+fmt(t.rows)+
  ' rows · '+size(t.bytes)+'<p>SHA-256 <code>'+esc(t.sha256)+'</code></p></article>').join("");
})();
