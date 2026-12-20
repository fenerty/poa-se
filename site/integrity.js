"use strict";
(()=>{
const D=window.MOC_INTEGRITY;
const info={
 "121300":{name:"Kauai Veterans Memorial",state:"Hawaii",lead:"One number appears on both sides of the ledger.",hook:"Other patient revenue exactly equals the hospital’s entire operating expense. It is the only linked report with that match at $1 million or more.",test:"Remove the repeated outpatient revenue once. Keep the operating expense. Both patient-service income and overall income fall by the amount removed.",headline:"Hawaii’s own figures challenge the surplus"},
 "370057":{name:"Muscogee Creek Nation",state:"Oklahoma",lead:"The transfer is larger than the surplus.",hook:"A transfer appears inside patient revenue in 2016. A different transfer appears below patient-service income the following year. Where the money lands changes the margin.",test:"Move the IHS transfer from patient revenue to other income. Keep the underlying funding and total net income unchanged.",headline:"A transfer can change what the margin measures"},
 "670102":{name:"AD Hospital East",state:"Texas",lead:"A 91.52% margin and a $39.18 million loss.",hook:"A Houston hospital reported a reconciling item as patient revenue. The same amount appears in other expenses, offsetting the gain before the bottom line.",test:"Move the reconciling expense to a deduction from patient revenue. Reduce patient revenue and other expenses equally. Overall net income is unchanged.",headline:"Two matching entries cancel at the bottom line"}
};
const dollars=n=>n==null?"—":(n<0?"−":"")+"$"+fmt(Math.abs(n));
const num=(n,places=2)=>n.toFixed(places).replace("-","−");
const rate=n=>num(n)+"%";
const points=n=>(n>0?"+":"")+num(n)+" pp";
const anchor=(href,text)=>`<a href="${esc(href)}">${esc(text)}</a>`;
const table=(head,body)=>`<div class="figures" role="region" aria-label="${esc(head[0])} comparison" tabindex="0"><table><thead><tr>${head.map(h=>`<th scope="col">${h}</th>`).join("")}</tr></thead><tbody>${body.map(row=>`<tr><th scope="row">${row[0]}</th>${row.slice(1).map(v=>`<td>${v}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
const detail=(heading,body)=>`<details><summary>${heading}</summary><div class="receipt">${body}</div></details>`;
const control=(id,attr,val)=>by(id).querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset[attr]===val)));
let active;
function plot(){
 const r=active.chain[1], show=by("overlay").checked;
 const values=active.chain.map(v=>v.margin),alt=active.test.margin;
 const hi=Math.max(...values,alt,0),lo=Math.min(...values,alt,0);
 const x=i=>64+i*154,y=n=>38+(hi-n)/(hi-lo)*127;
 const path=v=>`M${x(0)} ${y(values[0])} L${x(1)} ${y(v)} L${x(2)} ${y(values[2])}`;
 const labels=active.chain.map((v,i)=>`<circle cx="${x(i)}" cy="${y(v.margin)}" r="6" stroke="white" stroke-width="2" fill="#214cce"/><text x="${x(i)}" y="${y(v.margin)+(i===1?-14:24)}">${rate(v.margin)}</text><text class="yr" x="${x(i)}" y="220">FY ${v.year}</text>`).join("");
 by("chart").innerHTML=`<svg viewBox="0 0 436 240" role="img" aria-label="${active.chain.map(v=>v.year+' margin '+rate(v.margin)).join(', ')}${show?', scenario '+rate(alt):''}"><path d="M34 ${y(0)}H410" stroke="#a4b1d2" stroke-dasharray="3 3"/><text x="14" y="${y(0)+4}" class="yr">0</text>
 <path d="${path(values[1])}" stroke="#214cce" fill="none" stroke-width="3.5"/>${show?`<path d="${path(alt)}" fill="none" stroke="#ce4216" stroke-dasharray="6 5" stroke-width="3"/><circle cx="218" cy="${y(alt)}" r="5" fill="#ce4216"/><text x="218" y="${y(alt)+24}" style="fill:#ab3516">${rate(alt)}</text>`:""}${labels}</svg>`;
}
function comparison(c){
 const [before,r,after]=c.chain,s=c.context.sources,fig=c.context.figures;
 if(c.ccn==="121300")return [
  `<h3>Verify the amount</h3><p>On G‑2, line 27 lists ${dollars(r.amount)} in outpatient revenue. The same amount appears directly below the revenue total as expense on line 29. It also ties to worksheet A, line 200 and G‑3, line 4.</p><p>Discharges fell from ${before.discharges} to ${r.discharges}. Worksheet C charges fell slightly to ${dollars(r.charges)}.</p>`,
  `<h3>Check the hospital column</h3><p>Hawaii’s ${anchor(s[1].url,"financial statement, page 49")} covers the same July–June period. The hospital reports ${dollars(fig.patient)} in net patient revenue after bad debt and a ${dollars(-fig.operating)} operating loss.</p><p>Removing the repeated entry narrows the revenue gap from ${dollars(r.net-fig.patient)} to ${dollars(fig.patient-c.test.net)}. Expense totals still differ by ${dollars(r.expenses-fig.expense)}. In the following year the two net patient revenue figures were ${dollars(33019908-after.net)} apart.</p>`];
 if(c.ccn==="370057")return [
  `<h3>Separate charges from support</h3><p>On G‑2, inpatient revenue before the transfer is $7,453,637. It matches worksheet C inpatient charges exactly. Excluding the transfer puts gross patient revenue ${dollars(r.charges-r.gross+r.amount)} below total charges.</p><p>Patient days moved from ${fmt(before.patient_days)} to ${fmt(r.patient_days)}. The following report lists $13,021,939 in interfund transfers under other income. The descriptions and amounts differ.</p>`,
  `<h3>Check the funding recipient</h3><p>The ${anchor(s[1].url,"Indian Health Service report")} describes compact funding for the Nation. A separate ${anchor(s[7].url,"federal audit record")} shows $47,797,042 in program expenditures across the auditee. Neither allocates this entry to the Okmulgee medical center.</p><p>The provider number also appears on 2011 and 2012 Okmulgee Memorial records. Two short periods and a reporting change separate those filings from this comparison.</p>`];
 const second=D.secondary.find(x=>x.year===2023);
 return [`<h3>Find the offset</h3><p>G‑3 line 2 is blank. Gross and net patient revenue both read ${dollars(r.net)}. The line 27 item reappears as “Reconciling item” on G‑3 line 27.02 and equals all other expenses. Revenue alone tells half the story.</p><p>Report ${second.report} in Dallas shows the same pattern for ${dollars(second.amount)}. The 167-day report stays outside the annual comparisons.</p>`,
  `<h3>Check the Texas survey</h3><p>${anchor(s[0].url,"Texas’s 2023 workbook")} lists ${dollars(fig["670102"].gross)} in gross revenue and ${dollars(fig["670102"].net)} net for Houston. It includes ${dollars(fig["670102"].outpatient)} in outpatient revenue. The corresponding G‑2 outpatient total is blank.</p><p>We matched facility names and cities. The survey lacks exact dates and Medicare IDs. Its figures cannot establish a replacement value. The Dallas survey also covers more days than its Medicare filing.</p>`];
}
function treatment(c){
 const r=c.chain[1],a=c.test,meta=info[c.ccn];
 const ledger=[["Net patient revenue","net"],["Operating expenses","expenses"],["Patient-service income","service"],["Other income","other_income"],["Other expenses","other_expense"],["Total net income","income"]];
 const lines=ledger.map(([title,k])=>[title,dollars(r[k]),dollars(k==="expenses"?r.expenses:a[k])]);
 lines.splice(3,0,["Patient-service margin",rate(r.margin),rate(a.margin)]);
 const summary=table(["Account","As filed","Scenario"],lines);
 const history=table(["File year","Gross revenue","Allowances","C charges","Discharges","Service margin"],c.chain.map(v=>[v.year,dollars(v.gross),dollars(v.allowances),dollars(v.charges),fmt(v.discharges),rate(v.margin)]));
 return `<h2>${meta.headline}</h2><div class="twoNotes">${comparison(c).map(v=>'<div>'+v+'</div>').join("")}</div>
 <div class="experiment"><div><p class="eyebrow">Illustration only</p><h3>${rate(r.margin)} → ${rate(a.margin)}</h3><p>${meta.test}</p><p class="small">We hold operating expenses fixed. A dash means no reported cell. For the arithmetic, absent other income or expense contributes zero. These are sensitivity tests. The correct treatment remains unresolved.</p></div>${summary}</div>
 ${detail("Inspect all three periods and patient activity",history+'<p>Worksheet C charges can differ from G-2 revenue. Discharges measure activity, with no adjustment for case mix. File year is the CMS edition label. Exact periods appear below.</p>')}`;
}
function effects(mode){
 control("methods","mode",mode);
 const c=active,r=c.chain[1],m=info[c.ccn];
 const card=(key,name)=>{
  const x=c[key][mode],base=c[key].filed;
  return `<article class="stateResult"><h3>${name}</h3><p><strong>${rate(x.rate)}</strong> <span>${points(x.rate-base.rate)} vs filed</span></p><div class="track"><i style="width:${x.rate}%"></i></div>
  <p>${fmt(x.loss)} of ${fmt(x.n)} hospitals lost money on patient services.</p>
  <dl><dt>Pooled service margin</dt><dd>${rate(x.pooled)}</dd><dt>Overall net losses</dt><dd>${fmt(x.overall)}</dd><dt>Service loss, overall surplus</dt><dd>${fmt(x.recovery)}</dd></dl></article>`;
 };
 const cue=mode==="filed"?"All eligible reports, using the original amounts.":mode==="omit"?"Remove only this hospital’s flagged year from both numerator and denominator.":"Illustration only. "+m.test;
 by("effectsBody").innerHTML=`<p class="modeNote">${cue}</p><div class="twoResults">${card("state",m.state)}${card("us","United States")}</div>`;
}
function sourceRecords(c){
 const row=(r,archive=false)=>{
  const src=(archive?D.archives:D.worksheets).find(v=>v.year===r.year);
  const cells=Object.entries(r.cells).sort(([a],[b])=>a.localeCompare(b));
  const intro=archive?"The archived values agree with the current report for every selected cell. The archive carries the same report ID.":"Period "+r.begin+" through "+r.end+" · "+esc(r.status)+" · processed "+r.processed+" · CMS summary record "+fmt(r.csv_record)+".";
  return detail((archive?"NBER archive · ":"CMS · ")+r.year+" · CCN "+r.ccn+" · report "+r.report+" · "+cells.length+" cells",
   `<p>${intro}</p><p>${anchor(src.url,"Source ZIP")} · RPT row ${fmt(r.record)} · One-based records within each file.</p>`+table(["Worksheet / line / column","Value","File","Record"],cells.map(([k,v])=>[esc(k),esc(v.file==="nmrc"?fmt(Number(v.value)):v.value),v.file.toUpperCase(),fmt(v.record)])));
 };
 return c.chain.map(v=>row(v)).join("")+D.archive_rows.filter(x=>x.ccn===c.ccn).map(v=>row(v,true)).join("")+
 (c.ccn==="670102"?D.secondary.map(v=>row(v)).join(""):"")+
 c.context.sources.map(s=>detail(esc(s.publisher)+" · "+esc(s.title),`<p>${anchor(s.url,"Publisher record ↗")} · ${esc(s.locator)}</p><p>${esc(s.finding)}</p><p>${esc(s.scope)}</p><p class="small">${s.published?"Published "+esc(s.published)+" · ":""}Reviewed ${esc(s.checked)} · ${s.path?"Captured "+esc(s.captured_at)+" · "+size(s.bytes):"Reviewed externally"}${s.sha256?" · SHA-256 "+esc(s.sha256):""}</p>`)).join("");
}
function render(code){
 active=D.cases.find(c=>c.ccn===code)||D.cases[0];
 const c=active,m=info[c.ccn],r=c.chain[1];
 control("hospitalTabs","code",c.ccn);
 by("story").innerHTML=`<div><p class="eyebrow">${m.name} &nbsp; / &nbsp; ${r.year}</p><h2>${m.lead}</h2><p>${m.hook}</p><div class="bigLine">${dollars(r.amount)}<small>G‑2 · Line 27 · ${esc(r.label)}</small></div></div>
 <div class="chartBox"><h3>Patient-service margin</h3><div id="chart"></div><label><input type="checkbox" id="overlay" checked> Show the illustrative scenario</label></div>`;
 by("overlay").onchange=plot;plot();
 by("shortcuts").innerHTML=`<span>${r.begin} to ${r.end} &nbsp; · &nbsp; CCN ${c.ccn}</span><a href="history.html?ccn=${c.ccn}#report-${r.year}-${r.csv_record}">Report ${r.report} ↗</a><a href="../docs/${c.slug}.md">Case notes ↗</a><a href="integrity.html?ccn=${c.ccn}">Direct link</a>`;
 by("reading").innerHTML=treatment(c);
 by("groupNote").textContent=`FY ${r.year} · ${r.kind==="STH"?"Short-term":"Critical access"} hospitals. Compare the percentage reporting a loss on patient services with and without the ${m.state} entry.`;
 by("mapLink").href=`index.html?year=${r.year}&type=${r.kind}&state=${r.state}&q=${c.ccn}#hospitals`;
 effects("filed");
 by("sourceHeading").textContent=m.name+" · evidence";
 by("sourceList").innerHTML=sourceRecords(c);
}
const Rch=D.reach,t=D.timeline;
const matched=(title,q)=>[title,q.n,points(q.change),q.matched.n,points(q.matched.difference),num(q.matched.lo)+" to "+num(q.matched.hi),num(q.matched.p,3)];
const headings={margin:"Patient-service margin",benefit:"Community benefit",mortality:"Heart failure mortality",readmission:"Heart failure readmission",issuer:"Issuer benefit only"};
by("studyImpact").innerHTML=`<p class="context"><strong>The three reports never enter the shared CEO pay comparison.</strong> We checked both the hospitals that first reported shared pay and the comparison hospitals. The 2024 study of ${Rch.current} hospitals and the county analysis of ${Rch.county} also have no overlap with these three providers.</p>
 ${table(["Margin comparison","Paired hospitals","Mean change","Matched hospitals","Beyond peers","95% interval, pp","Raw p"],[matched("As filed",Rch.baseline),matched("Omit these three",Rch.withoutThree),matched("Also omit Loma Linda",Rch.withoutFour)])}
 <p>Removing Loma Linda reverses the direction of the estimated change relative to peers. Both intervals include zero. These estimates describe changes around pay disclosures. They cannot tell us what a new CEO caused.</p>
 ${detail("See which hospitals and peer groups contributed",table(["Outcome","Cases","Distinct peers","Affected by these three"],Rch.scope.map(x=>[headings[x.metric],x.n,x.peers||"—",x.hits]))+'<p>The issuer-only comparison does not use hospital margins or peer matching. Removing Loma Linda here applies only to the margin outcome. It removes a link between groups of related hospitals, so the number of independent groups increases from 11 to 12.</p>')}
 <h3 class="spikeHeading">Three peak years produced six alerts</h3><p>Each spike affects two annual comparisons. Under the three illustrations, five of the six movements fall below 30 points. The comparison between 2023 and 2024 at AD Hospital East remains above the threshold.</p>
 ${table(["National screen","Consecutive pairs","Margin alerts","Revenue alerts"],[["As filed",t.filed],["Omit the three reports",t.omit],["Test all three scenarios",t.test]].map(([label,v])=>[label,fmt(v.n),fmt(v.jumps),fmt(v.divergent)]))}
 ${detail("Compare all six annual movements",table(["Hospital","File years","Filed movement","Scenario movement","Still ≥30 pp"],t.pairs.map(p=>[info[p.ccn].name,(p.year-1)+"–"+p.year,points(p.filed),points(p.test),p.testJump?"Yes":"No"]))+'<p>We compare unrounded absolute changes. At Muscogee the first scenario movement is 29.968 points, narrowly below 30. Revenue alerts require net patient revenue to double or halve while expenses stay within 25% of their prior positive value. Removing a report leaves a gap. It never creates a new pair across that gap.</p>')}`;
by("hospitalTabs").querySelectorAll("button").forEach(b=>b.onclick=()=>render(b.dataset.code));
by("methods").querySelectorAll("button").forEach(b=>b.onclick=()=>effects(b.dataset.mode));
render(url.get("ccn"));
})();
