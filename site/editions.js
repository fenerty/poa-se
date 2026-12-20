"use strict";
(()=>{
 const P=window.MOC_PERSISTENCE,N=window.MOC_NATIONAL;
 if(P.inputs.national!==N.id)throw Error("Mismatched financial editions");
 const providers=new Map(N.providers.map(r=>[r[0],r])),rules=new Map(N.rules.map(r=>[r.id,r]));
 const report=by("report"),period=by("period"),all=P.examples,main=P.periods[0];
 const cash=n=>n===null?"Blank":(n<0?"−":"")+"$"+fmt(Math.abs(n));
 const compare=(r,k)=>r["old_"+k]!==r[k]&&r.old_report;
 const versions=["","Submitted","Settled without audit","Settled with audit","Reopened","Amended"];
 const name=r=>providers.get(r.ccn)?.[1]||r.ccn;
 const href=r=>"editions.html?report="+r.report;
 const link=r=>"profile.html?ccn="+r.ccn+"&amp;report="+r.report;
 const items=[["gross","Gross revenue"],["allowances","Allowances"],["net","Net patient revenue"],["expenses","Operating expenses"],["income","Overall income"]];
 const park=r=>["260163","261315"].includes(r.ccn);
 const story=r=>{
   if(!r.old_report)return ["An earlier report is unavailable","The archive contains only 57 reports for FY2022. There is no matching provider and fiscal period for this record. We cannot say whether the repeated subtotal appeared in an earlier release."];
   if(park(r)){
     const pair=all.find(x=>park(x)&&x.ccn!==r.ccn&&x.year===r.year);
     const changed=r.ccn==="261315"?r:pair;
     return ["Two campuses, one revised expense",
       `Farmington and Bonne Terre reported identical totals for ${r.year} in the archive. In the later edition Bonne Terre’s operating expense rose by ${cash(changed.expenses-changed.old_expenses)} and its overall income fell by the same amount. Both revenues still agree. Farmington’s eight financial fields stayed the same.`];
   }
   if(r.old_flags.includes("blank"))return ["The later report includes allowances",
     `The earlier entry was blank. In the same fiscal period the later report lists ${cash(r.allowances)} in allowances. Net patient revenue moved from ${cash(r.old_net)} to ${cash(r.net)}.`];
   if(r.flags.includes("share")&&!r.old_checks.includes("share"))return ["The earlier concentration check was unavailable",
     "The current filing meets the line 27 concentration rule. The archive lacks a required input for that check, so this observation cannot establish a newly appearing signal."];
   if(r.old_flags.includes("carry")||r.flags.includes("carry"))return [r.flags.includes("carry")?"The latest figures repeat the prior year":"The later figures no longer repeat the prior year",
     "This check compares gross and net patient revenue with the preceding full year within each edition. The table holds the ending fiscal period fixed across the two releases."];
   return [r.changed_id?"A new report number, the same match":"The same match appears in both editions",
     "The worksheet check still finds the same dollar amount in the same fiscal period. The financial totals below show the context. Follow the hospital profile to inspect the individual cells."];
 };
 const list=(r,prefix)=>{
   if(!r[prefix+"report"])return "Report unavailable";
   return r[prefix+"flags"].map(k=>esc(rules.get(k).name)).join(" · ")||"No signal among checks run";
 };
 const pick=id=>{report.value=id;show()};
 function show(){
   const r=all.find(x=>x.report===report.value),[headline,detail]=story(r);
   by("caseLink").href=href(r);
   const presets=[["783847","Parkland"],["813015","South Nassau"],["742827","Loma Linda"],["800403","Eastern Maine"]];
   const buttons=park(r)?all.filter(x=>park(x)).map(x=>[x.report,(x.ccn==="261315"?"Bonne Terre":"Farmington")+" "+x.year]):[];
   const choose=(rows,what)=>`<div class="eChooser" role="group" aria-label="${what}">${rows.map(([id,label])=>`<button data-pick="${id}" aria-pressed="${r.report===id}">${label}</button>`).join("")}</div>`;
   const dates=(p)=>r[p+"report"]?`${esc(versions[r[p+"status"]])} · Processed ${r[p+"processed"]||"date unavailable"} · RPT row ${fmt(r[p+"rpt_row"])}`:"No matched record";
   const old=N.versions.editions.find(x=>x.year===r.year),latest=N.sources.find(x=>x.year===r.year);
   by("comparison").innerHTML=`<div class="eCompare"><div class="pLead">
    <p class="eyebrow">${esc(name(r))}</p><h2>${headline}</h2>
    <p class="eDates">CCN ${r.ccn} · ${r.begin} through ${r.end}</p><p>${detail}</p>
    ${buttons.length?choose(buttons,"Select Parkland hospital and year"):""}
    <div class="pLinks"><a href="${link(r)}">Hospital profile →</a>
    ${park(r)?'<a href="campus.html?report=783847">Compare the campuses →</a>':r.report==="800403"?'<a href="proof.html?report=800403">See the state comparison →</a>':""}</div>
    </div><div>
     <table class="eGrid eMoney" aria-label="Financial totals by release"><thead><tr><th scope="col">CMS G-3<small>Report ID</small></th>
     <th scope="col">Feb 2023<small>${r.old_report||"No match"}</small></th><th scope="col">Oct 2026<small>${r.report}</small></th></tr></thead>
     <tbody>${items.map(([k,label])=>`<tr><th scope="row">${label}</th><td>${r.old_report?cash(r["old_"+k]):"—"}</td><td class="${compare(r,k)?"eDiff":""}">${cash(r[k])}</td></tr>`).join("")}</tbody></table>
     <div class="eMarker"><b>Archived signals</b>${list(r,"old_")}</div><div class="eMarker"><b>Later signals</b>${list(r,"")}</div>
     <details class="eSources"><summary>Check report dates and source rows</summary>
      <p><a href="${esc(old.url)}">NBER archive ↗</a> · ${dates("old_")}</p>
      <p><a href="${esc(latest.url)}">CMS release ↗</a> · ${dates("")}</p>
      <p>Links open large ZIP files. RPT is the report index. G-3 lines 1, 2, 3, 4 and 29 carry these figures. A blank means no amount was reported in that cell.</p></details>
    </div></div><div class="dFoot"><b>More cases</b>${choose(presets,"Other reports")}</div>`;
   for(const b of by("comparison").querySelectorAll("[data-pick]"))b.onclick=()=>{const id=b.dataset.pick;pick(id);by("comparison").querySelector('[data-pick="'+id+'"]')?.focus({preventScroll:true})};
 }
 const tags=["Tested","Earlier","Later","Both","Ended","New","Unknown"];
 function showTotals(){
   const p=P.periods[+period.value],limited=period.value==="3";
   const body=p.rules.map(x=>{
     const cells=[x.comparable,x.old,x.current,x.both,x.cleared,x.appeared,x.old_unavailable+x.current_unavailable];
     return `<tr><th scope="row">${esc(rules.get(x.id).name)}</th>${cells.map((v,i)=>`<td data-label="${tags[i]}">${i>3&&!x.comparable&&!v&&i!==6?"—":fmt(v)}</td>`).join("")}</tr>`;
   }).join("");
   by("decisions").innerHTML=`<p><strong>${fmt(p.pairs)} matched periods</strong> · ${fmt(p.archived)} archived reports · ${fmt(p.current)} later reports. ${fmt(p.added)} appear only in the later edition and ${fmt(p.withdrawn)} only in the archive.</p>
    ${limited?'<div class="pCaution"><b>Sparse archive.</b> Only 57 of 6,069 reports have earlier matches. No paired report triggered these checks. Most of the year cannot be compared.</div>':
    `<p class="eSum">Of ${fmt(p.old_flagged)} matched reports with an earlier signal, <strong>${fmt(p.any_persistent)} retained at least one</strong> and ${fmt(p.same_flags)} retained exactly the same set. Report numbers changed for ${fmt(p.changed_id)} of all ${fmt(p.pairs)} pairs. Only ${fmt(p.changed_financial)} pairs changed any of the eight tracked G-3 fields.</p>`}
    <table class="eGrid eNumbers" aria-label="Signals on matched reports in ${p.label}"><thead><tr><th scope="col">Check</th>${tags.map(t=>`<th scope="col">${t}</th>`).join("")}</tr></thead><tbody>${body}</tbody></table>
    <p class="small"><b>Tested</b> counts periods with enough evidence on both sides. Earlier and later count signals among matched reports. <b>Both</b> counts the same signal in each edition. Ended and new require two completed tests. <b>Unknown</b> means one edition flagged a report and the other could not test that rule. A report can meet several rules.</p>
    ${p.rules.some(x=>x.current_unavailable)?'<p class="small">The two unknown concentration checks are for CCN 673058. The archive could not test line 27 for 2020 or 2021.</p>':""}
    <details><summary>What each rule tests</summary>${p.rules.map(x=>`<p class="small"><b>${esc(rules.get(x.id).name)}</b> · ${esc(rules.get(x.id).description)}</p>`).join("")}</details>`;
 }
 by("fixedStats").innerHTML=`<div><b>${fmt(main.pairs)}</b>Matched fiscal periods <small>FY2011–21</small></div>
  <div><b>${main.clusters.both} <small>of ${main.clusters.old}</small></b>Reports still matching peers</div>
  <div><b>${main.clusters.changed_id}</b>Kept a match under a new ID</div>
  <div><b>${main.focus.same_amount} <small>of ${main.focus.old}</small></b>Focused matches still present</div>`;
 for(const r of all)report.add(new Option(r.year+" · "+name(r)+" · "+r.report,r.report));
 const step=d=>{report.selectedIndex=(report.selectedIndex+d+report.length)%report.length;show()};
 by("older").onclick=()=>step(-1);by("newer").onclick=()=>step(1);report.onchange=show;
 by("csv").href="../data/persistence/"+P.id+"/persistence.csv";
 P.periods.forEach((p,i)=>period.add(new Option(p.label+[" · Main comparison"," · Earlier years"," · Single year"," · Sparse archive"][i],i)));
 period.onchange=showTotals;showTotals();
 pick(all.some(r=>r.report===url.get("report"))?url.get("report"):"783847");
})();
