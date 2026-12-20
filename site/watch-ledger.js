"use strict";
(()=>{
 const w=window.MOC_WATCH;
 const dated=w.events.filter(v=>v.effective).length;
 const display=s=>s.id==="laus"?"BLS unemployment · "+s.name:s.name||(s.path.endsWith(".ZIP")?"Medicare hospital worksheets":"Source");
 const edition=s=>'<details><summary>'+esc(display(s))+' · '+esc(s.year||"2000–2025")+' · '+size(s.bytes)+'</summary><div class="receipt">'+
  '<p>'+esc(s.id)+' · '+fmt(s.rows)+' source records · '+(s.projection?"G-2 summary by report":s.county_rows?fmt(s.county_rows)+" county rows":"Case evidence")+'</p>'+
  '<p>Publisher date or file modification '+esc(s.publisher_date||s.modified||s.last_modified||"unavailable")+' · captured '+esc(s.captured_at)+'</p>'+
  '<a href="'+esc(s.url)+'">Publisher file or query ↗</a> · <a href="../'+esc(s.path)+'">Local input</a>'+
  '<p class="small">SHA-256 <code>'+esc(s.sha256)+'</code></p>'+
  (s.projection?'<p class="small"><a href="../'+esc(s.projection)+'">G-2 CSV</a> · SHA-256 <code>'+esc(s.projection_sha256)+'</code></p>':'')+'</div></details>';
 by("watch").innerHTML='<p class="eyebrow">Phase 2 / Local build '+w.id+'</p><h2>Financial checks, leadership and county context</h2>'+
  '<div class="tiles"><div class="tile"><b>'+fmt(w.counts.worksheets)+'</b><span>CMS worksheets · 14 years</span><a href="signals.html">Inspect the four spikes →</a></div>'+
  '<div class="tile"><b>'+dated+' / '+w.events.length+'</b><span>Reviewed notices with effective dates</span><a href="events.html">Verify roles and sources →</a></div>'+
  '<div class="tile"><b>'+fmt(w.county.counts.matched)+'</b><span>Reports linked to calendar-year counties</span><a href="community.html">Inspect the county study →</a></div></div>'+
  '<p>Current CMS archives and an earlier 2014 snapshot, California annual extracts, original IRS returns, annual Census estimates and BLS unemployment via USDA. Four annual ZIPs serve both the national screen and the Loma Linda trace. The leadership register records public links and review dates separately.</p>'+
  '<div class="toolbar"><a href="../data/watch/'+w.id+'/manifest.json">Build manifest</a><a href="../config/leadership-events.json">Role evidence</a><a href="../config/worksheet.lock.json">Annual worksheets</a><a href="../config/hcris_trace.lock.json">Revision trace</a><a href="../config/community.lock.json">County inputs</a><a href="../config/loma.lock.json">California and IRS</a><a href="../pipeline/screen.sql">Review SQL</a></div>'+
  '<details><summary>Inspect '+w.sources.length+' captured editions and original hashes</summary><div id="watchLedger" style="overflow-wrap:anywhere">'+w.sources.map(edition).join("")+'</div></details>';
})();
