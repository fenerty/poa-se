"use strict";
(()=>{
const {trace:t,evidence:e,counts:c,cases,flags,sources,offsets}=window.MOC_WATCH;
const money=n=>n==null?"—":(n<0?"−":"")+"$"+fmt(Math.abs(n));
const rate=n=>n==null?"—":n.toFixed(2).replace("-","−")+"%";
const pts=n=>n==null?"—":(n>0?"+":"")+n.toFixed(2).replace("-","−")+" pp";
const table=(header,rows)=>`<div class="rule-table" tabindex="0" role="region" aria-label="Scrollable figures"><table><thead><tr>${header.map(v=>'<th scope="col">'+v+'</th>').join("")}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map((v,i)=>i?'<td>'+v+'</td>':'<th scope="row">'+v+'</th>').join("")+'</tr>').join("")}</tbody></table></div>`;
const item=(title,n)=>`<div><span>${title}</span><strong>${n}</strong></div>`;
const jumps=(name,val,attr)=>by(name).querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset[attr]===val)));
const ll=t.years.find(v=>v.year===2014),u=ll.components;
by("ledger").innerHTML=`<div class="source-controls"><strong>Patient revenue</strong><span class="eyebrow">Worksheet G-2</span></div>`+
 table(["Line","Inpatient","Outpatient"],[["17–26",money(u.inpatient.subtotal),money(u.outpatient.subtotal)],["27",money(u.inpatient.line27),money(u.outpatient.line27)],["Gap",money(0),money(u.outpatient.delta)]])+
 `<div class="ribbon"><span style="flex:${u.total.subtotal}">17–26 · $5.38B</span><span style="flex:${ll.line27}">27 · $5.33B</span></div>
 <div class="source-controls"><span>Gross patient revenue</span><strong>${money(ll.gross)}</strong></div>`;
const messages={asFiled:"Gross patient revenue less $4,296,715,535 in allowances gives $6,414,278,253 in net revenue. After $1,233,753,680 in operating expenses, $5,180,524,573 remains.",
omit:"Leave out the whole Loma Linda comparison. Each of the remaining hospitals still contributes its original change. The average turns negative.",
withoutLine:"Illustration only. Subtract all $5,330,496,894 on line 27. This assumes no revenue for that line, even though the hospital reported observation activity.",
crosscheck:"Illustration only. Replace G-2 observation revenue with $33,055,575 in charges and home health with $5,489,149. These substitutions test the arithmetic. Neither is a verified correction."};
function scenario(key){
 jumps("switches",key,"scenario");
 const r=e[key],omit=key==="omit";
 by("scenario").innerHTML=`<div class="measures">${item("Loma Linda · 2014 margin",omit?"Omitted":rate(r.margin))}
 ${item("Change from 2012",omit?"Omitted":pts(r.change))}${item("Mean · "+(e.n-Number(omit))+" hospitals",pts(omit?e.withoutCase:r.mean))}</div><p>${messages[key]}</p>`;
}
by("switches").querySelectorAll("button").forEach(b=>b.onclick=()=>scenario(b.dataset.scenario));scenario("asFiled");
const zip=y=>sources.find(s=>s.year===y&&s.path.endsWith(".ZIP")&&!s.id.startsWith("nber")).url;
function evidence(){
 const y=Number(by("recordYear").value),r=t.years.find(a=>a.year===y),tax=e.taxes.find(a=>a.year===y);
 by("independent").innerHTML=table(["Source and scope","Measure","Amount","Locator"],[
  [`<a href="${esc(zip(y))}">Medicare · 050327</a>`,"Net patient revenue",money(r.net),"Report "+r.report],
  ...e.california.filter(a=>a.year===y).map(a=>[`<a href="${esc(a.url)}">California · ${a.fac===106361246?"Medical Center":"Children’s Hospital"}</a>`,"Net patient revenue",money(a.net),a.fac+" · row "+a.row]),
  [`<a href="${esc(tax.url)}">Form 990 · 95-3522679</a>`,"Program service revenue",money(tax.program),"Part I, line 9"],
  ["Same nonprofit","Revenue less expenses",money(tax.surplus),"Part I, line 19"]]);
 by("cells").innerHTML=`<p>${r.begin} through ${r.end} · CMS report ${r.report} · ${esc(r.status_label)} · processed ${r.processed}. Open <a href="${esc(zip(y))}">the CMS archive</a> or <a href="${esc(sources.find(s=>s.id==="nber-2014").url)}">the archived 2014 edition</a>. Record numbers start at 1 in each file.</p>`+
 table(["Worksheet / line / column","Value","File","Record"],Object.entries(r.cells).filter(([,x])=>x?.record).map(([k,v])=>[esc(k),esc(typeof v.value==="number"?fmt(v.value):v.value),esc(v.member),fmt(v.record)]));
}
by("recordYear").onchange=evidence;evidence();
by("funnel").textContent=`We screened ${fmt(c.worksheets)} Medicare reports. Of ${fmt(c.tested)} with a line 27 amount of at least $1 million and a positive subtotal on the same side, only Loma Linda repeated that subtotal exactly. Four hospitals combined a large line 27 with a sharp one-year peak in margin.`;
const names={"050327":"Loma Linda","670102":"AD Hospital East","121300":"Kauai Veterans Memorial","370057":"Muscogee Creek"};
const notes={"050327":"The inpatient subtotal repeats exactly. The outpatient gap matches the home-health discrepancy. In the next report, line 27 has no reported total.",
"670102":"The reconciling item exactly equals other expenses. Despite the high patient-service margin, the hospital reported a $39,183,363 overall loss. Removing revenue alone would ignore the offset.",
"121300":"The outpatient entry exactly equals the hospital’s entire operating expense. No other linked report has that match at $1 million or more. The worksheet does not explain why.",
"370057":"The hospital labels the inpatient entry “IHS TRANSFER.” A transfer can change reported revenue without an equivalent increase in patient activity. Its purpose requires further documentation."};
function compare(ccn){
 const r=cases.find(r=>r.ccn===ccn);
 jumps("caseButtons",ccn,"hospital");
 by("anomaly").innerHTML=`<div class="paper-detail"><div><p class="eyebrow">${esc(r.state)} · CCN ${r.ccn} · FY ${r.year}</p><h3>${esc(r.hospital)}</h3>
 <p>${esc(notes[ccn]||"Review the underlying report for accounting scope.")}</p>${ccn==="050327"?'':'<p><a href="integrity.html?ccn='+ccn+'"><b>Open the full case and test its impact →</b></a></p>'}
 <p class="small">${r.start} to ${r.end} · Report ${r.report} · CMS summary row ${fmt(r.csv_record)}</p>
 <p><a href="history.html?ccn=${ccn}#report-${r.year}-${r.csv_record}">See provider history</a> &nbsp; · &nbsp; <a href="${esc(zip(r.year))}">CMS source ZIP</a></p></div>
 <div><p class="eyebrow">Line 27 · ${esc(r.label)}</p>
 <strong class="total">${money(r.total27)}</strong><p>${rate(100*r.total27/r.total28)} of gross patient revenue</p>
 <div class="measures">${[r.prior_margin,r.margin,r.next_margin].map((v,i)=>item("FY "+(r.year-1+i),rate(v))).join("")}</div>
 <p class="small">Patient-service margin by file year</p></div></div>`;
}
for(const r of cases){
 const b=document.createElement("button");b.textContent=names[r.ccn]||r.hospital;b.dataset.hospital=r.ccn;
 b.onclick=()=>compare(r.ccn);by("caseButtons").appendChild(b);
}
compare(cases.some(v=>v.ccn===url.get("ccn"))?url.get("ccn"):"050327");
by("limits").innerHTML=`<p>We linked ${fmt(c.linked)} worksheets to the ${fmt(c.puf)} summary reports on exact file year, report number, provider and dates. The editions differ. The subtotal test runs on all worksheets, including those without a matching summary.</p>
<p>Line 27 must be at least $1 million and 40% of positive gross revenue. Of ${c.large} such reports, ${c.included} matched eligible summaries and ${c.trios} also had contiguous, eligible reports of the same type and provider on both sides. ${c.peaks} margins beat both neighbors by at least 15 percentage points. All four passed the additional continuity checks.</p>
<p>We also checked whether line 27 totals of at least $1 million matched operating expense or total other expenses. The five matches include reports outside the atlas population. A matching amount alone cannot establish a mistake.</p>`+
table(["Provider","File year","Line 27","Equal amount","Matches","Eligibility"],offsets.map(v=>[`<a href="history.html?ccn=${v.ccn}">${esc(v.hospital)}</a>`,v.year,esc(v.label),money(v.total27),v.ccn==="121300"?"Operating expense":"Other expenses",esc(v.disposition)]));
by("population").textContent=`Of ${fmt(c.pairs)} continuous pairs of annual reports, ${fmt(c.jumps)} moved at least 30 percentage points. In ${fmt(c.divergent)}, net patient revenue doubled or halved while operating expenses stayed within 25% of the prior year. These thresholds identify leads for review.`;
let start=0;
for(const year of [...new Set(flags.map(v=>v.year))].sort().reverse())by("flagYear").add(new Option(year,year));
function filter(reset=true){
 if(reset)start=0;
 const s=by("flagSearch").value.trim().toUpperCase(),year=by("flagYear").value;
 const a=flags.filter(v=>v[by("flagRule").value]&&(!year||String(v.year)===year)&&(!s||[v.hospital,v.state,v.ccn].join(" ").toUpperCase().includes(s)));
 by("flagCount").textContent=a.length?`${start+1}–${Math.min(start+10,a.length)} of ${fmt(a.length)} pairs`:"No matching reports";
 by("priorFlags").disabled=!start;by("moreFlags").disabled=start+10>=a.length;
 by("flagList").innerHTML=a.slice(start,start+10).map(v=>`<details><summary><span>${esc(v.hospital)} · ${esc(v.state)}</span><span>${v.year-1}–${v.year} &nbsp; ${pts(v.post-v.pre)}</span></summary><div class="receipt"><a href="history.html?ccn=${v.ccn}">CCN ${v.ccn} · Provider history →</a>${table(["Report","Net patient revenue","Operating expenses","Margin"],[[v.prior_id,money(v.before_net),money(v.before_expense),rate(v.pre)],[v.report,money(v.after_net),money(v.after_expense),rate(v.post)]])}</div></details>`).join("");
}
by("flagSearch").value=url.get("ccn")||"";
by("flagSearch").oninput=by("flagYear").onchange=by("flagRule").onchange=()=>filter();
by("priorFlags").onclick=()=>{start-=10;filter(false)};
by("moreFlags").onclick=()=>{start+=10;filter(false)};filter();
})();
