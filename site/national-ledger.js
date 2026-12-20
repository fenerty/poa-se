"use strict";
(()=>{
 const d=window.MOC_NATIONAL;
 const src=[...d.versions.editions,...d.maine.outside.sources];
 const entries=src.map(e=>'<details><summary>'+esc(e.title||e.name)+' · '+size(e.bytes)+'</summary><div class="receipt"><p><a href="'+esc(e.url)+'">'+esc(e.publisher)+' ↗</a> · '+esc(e.locator||fmt(e.rows)+" archive reports")+'</p>'+
 '<p>Publication or last modification '+esc(e.published||e.publisher_date||"unknown")+' · captured '+esc(e.captured_at)+'</p><p><a href="../'+esc(e.path)+'">Local input</a> · SHA-256 '+esc(e.sha256)+'</p>'+
 (e.finding?'<p>'+esc(e.finding)+' '+esc(e.scope)+'</p>':'<p>Archive projection hash '+esc(e.projection_sha256)+'</p>')+'</div></details>').join("");
 by("national").innerHTML='<p class="eyebrow">Financial integrity / Local release '+esc(d.id)+'</p><h2>National checks and hospital revisions</h2>'+
 '<div class="tiles"><div class="tile"><b>'+fmt(d.stats.matched)+'</b><span>Exact summary and worksheet matches</span><a href="national.html#screen">Ten review rules →</a></div>'+
 '<div class="tile"><b>'+fmt(d.versions.counts.main.paired)+'</b><span>Paired periods in FY 2011–21</span><a href="national.html#revision">Compare releases →</a></div>'+
 '<div class="tile"><b>'+fmt(d.providers.length)+'</b><span>Medicare provider numbers</span><a href="profile.html?ccn=200033">Explore profiles →</a></div></div>'+
 '<p>Fourteen current CMS archives supply the worksheet cells. Twelve older NBER snapshots cover 2011–22, including three reused files. The sparse 2022 archive stays separate. Two Maine publications and one Form 990 document reporting scope and independent totals.</p>'+
 '<p>On December 20, 2026 UTC the on-demand monitor matched the length and modification headers of all 14 CMS archives. That check did not download or hash remote files. The offline build verified stored inputs separately. No hosted refresh is running.</p>'+
 '<div class="toolbar"><a href="../data/national/'+d.id+'/manifest.json">Release manifest</a><a href="../data/national/'+d.id+'/evidence.csv">Report checks CSV</a><a href="../data/monitor/financial.json">Monitor result</a><a href="../docs/financial-monitor.md">Monitoring</a><a href="../docs/national.md">Rules</a><a href="../config/revisions.lock.json">Archive lock</a><a href="../config/eastern-maine.json">Maine evidence</a><a href="#watch">Current archive files</a></div>'+
 '<details><summary>Review 15 historical and independent input files</summary><div id="nationalLedger">'+entries+'</div></details>';
})();
