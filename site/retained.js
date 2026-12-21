"use strict";
(()=>{
 const audit=window.POA_RETAINED;
 const by=id=>document.getElementById(id);
 const money=x=>(x<0?"−":"")+"$"+fmt(Math.abs(x));
 const source=Object.fromEntries(audit.sources.map(s=>[s.id,s.url+(s.page?"#page="+s.page:"")]));
 for(const link of document.querySelectorAll("[data-source]"))link.href=source[link.dataset.source];
 const details=entries=>entries.map(([label,n])=>"<div><dt>"+esc(label)+"</dt><dd>"+esc(n)+"</dd></div>").join("");
 const dollars=entries=>details(entries.map(([k,v])=>[k,money(v)]));
 const tx=audit.rows.filter(r=>r.ccn==="450229");
 const modes={
  reported:["Net income · Medicare, NASHP and YieldGuard",r=>r.income],
  tax:["Revenue less expenses · Form 990, Part I",r=>r.tax.income],
  audit:["Audited revenue less audited expenses · Schedule D",r=>r.tax.audited_difference]
 };
 const buttons=document.querySelectorAll("button[data-view]");
 function compare(key){
  for(const b of buttons)b.setAttribute("aria-pressed",String(b.dataset.view===key));
  const [label,value]=modes[key],total=tx.reduce((n,r)=>n+value(r),0);
  by("hendrick").innerHTML='<div class="iHero"><span>'+label+'</span><strong class="'+(total<0?"iLoss":"")+'">'+money(total)+'</strong></div><dl>'+
   dollars(tx.map(r=>["Year ended "+r.fiscal_year,value(r)]))+'</dl>';
 }
 for(const b of buttons)b.addEventListener("click",()=>compare(b.dataset.view));
 compare("reported");
 const a=tx[0],s=a.sensitivity,w=audit.wisconsin;
 by("bridge").innerHTML=dollars([
  ["Operating room",s.cells["C0/05000/008"][0]],["Recovery room",s.cells["C0/05100/008"][0]],
  ["Delivery and labor room",s.cells["C0/05200/008"][0]],["Three charges combined",s.delta],
  ["Gap between worksheets",s.gap],["Patient revenue as filed",a.cms_revenue],
  ["Patient revenue in the test",s.test_net],["Patient revenue in Texas records",a.state_net]
 ]);
 by("neighborhood").innerHTML=dollars([["2022 revenue as filed",audit.rows.find(r=>r.ccn==="520213").cms_revenue],
  ["2022 with one zero removed",w.patient],["2025 revenue as filed",w.later.at(-1).net]]);
 const notes={
  2384:["City of Hope Phoenix","A likely $805 million duplicate explains the inflated profit. Part I of the tax return shows a $14.6 million surplus. Hospital Finance Atlas’s 83.6% revenue decline changes to growth in both the test and the tax filings.","irs23","irs24","atlasAZ"],
  8547:["Penrose","A negative $760 million expense offsets low patient revenue. The tax return covers nine hospitals. It cannot isolate this result.","co990"],
  11328:["Larkin Community","Medicare shows no contractual allowance. A compilation of Florida state data lists $322 million in deductions and $2.35 million in income for the same provider and year. Both sources show a gain.","fl17"],
  16008:["Gateway Regional","The filing covers March through December. Illinois reports the calendar year. A separate Medicare filing covers January and February. The period mismatch leaves the loss unresolved.","il23"],
  30099:["Mayo Clinic Austin","The report covers six months in Austin. The tax return covers a full year and two facilities. It cannot validate this loss.","mn990"],
  45257:["Mercy Oklahoma City","Another income line carries $331 million. Combined revenue comes within $609,000 of the return. The revenue classification deserves review, but both sources show a surplus.","mercy990"],
  45521:["Bristow Medical Center","No reported allowance and a short period make the apparent profit suspect. I found no matching outside account for those 250 days."],
  48149:["UPMC Pinnacle Lancaster","Pennsylvania reports a −34.75% total margin. The longer tax year shows a $19.9 million deficit. The Medicare profile reports 135.3% revenue growth in a short closing period.","pa19","pa990","paProfile"],
  54301:["Hendrick Medical Center","The three-line test closes both the inpatient and outpatient gaps. The tax return shows a $53.2 million surplus and Texas confirms the scale of patient revenue.","txirs18","tx18"],
  54302:["Hendrick Medical Center","The tax return shows a $67.2 million surplus. Two charges explain the ancillary gap within $1 in total. They fail the separate inpatient and outpatient checks.","txirs19","tx19"],
  55979:["Doctors Hospital Tidwell","Charges agree with gross revenue. A separate $68.4 million expense already reduces income. I found no matching independent income figure."],
  62105:["Holy Family Memorial","The state survey shows a $23.3 million loss. The extra-zero test matches its direction and changes Froedtert’s position from first to last.","wha","comparison","ha24"],
  62387:["Froedtert Neighborhood","The entity listed on Schedule R has just $19.8 million in income before expenses. A second year checks the scope. The test turns the published 92% revenue decline into 122% growth.","wi990","wi990b","wiPayer"],
  64078:["Texas General","The profit looks unusually large, but charges and gross revenue agree within $128,000. A matching independent statement is still missing."],
  64176:["AD Hospital East","A separate $691.6 million expense offsets the apparent revenue. Changing only one side could create a new error."],
  64362:["Advanced Dallas","The Medicare report shows a smaller loss. The $3,663,396 difference matches the expense difference exactly. The earlier report version remains unverified."]
 };
 const choice=by("recordChoice");
 for(const row of audit.rows){
  const [label]=notes[row.sheet_row];
  choice.add(new Option(row.fiscal_year+" · "+label,row.sheet_row));
 }
 function inspect(){
  const row=audit.rows.find(r=>r.sheet_row===Number(choice.value));
  const [name,explanation,...refs]=notes[row.sheet_row];
  const reuse=row.reuse?'<a href="'+esc(source[row.reuse])+'">YieldGuard prints this exact income ↗</a>':'No exact NASHP income reuse verified here.';
  by("record").innerHTML='<h2>'+esc(name)+'</h2><p><strong>'+(row.supported?"Strong contrary evidence":"Unresolved")+
   '</strong> · '+esc(row.state)+' · '+row.ccn+'</p><p>'+esc(explanation)+'</p><dl>'+details([
    ["Fiscal period",row.period_start+" to "+row.period_end],["NASHP revenue · R"+row.sheet_row,"Invalid"],
    ["NASHP income · U"+row.sheet_row,money(row.income)],["Medicare income",money(row.cms_income)],
    ["Medicare report",row.report],["CMS file year / RPT row",row.file_year+" / "+fmt(row.rpt_row)]
   ])+'</dl><p>'+reuse+'</p><div class="iLinks">'+refs.map(k=>'<a href="'+esc(source[k])+'">'+esc(audit.sources.find(x=>x.id===k).title)+' ↗</a>').join("")+
   '<a href="profile.html?ccn='+row.ccn+'&amp;report='+row.report+'#profileDetail">Medicare details →</a></div>';
 }
 choice.addEventListener("change",inspect);
 choice.value="54301";
 inspect();
})();
