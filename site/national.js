"use strict";
(()=>{
const D=window.MOC_NATIONAL,m=D.maine,s=D.stats,n=D.nassau,v=D.versions.counts.main;
const cash=x=>x==null?"—":(x<0?"−":"")+"$"+fmt(Math.abs(x));
const f=(x,d=2)=>x==null?"—":x.toFixed(d).replace("-","−");
const pct=x=>x==null?"—":f(x)+"%";
const pp=x=>x==null?"—":(x>0?"+":"")+f(x)+" pp";
const p=x=>x==null?"—":x<.001?"<0.001":f(x,3);
const ratio=r=>r[5]>0?100*r[4]/r[5]:null;
const t=(heads,rows)=>`<div class="nt" tabindex="0" role="region" aria-label="${esc(heads[0])} results"><table><thead><tr>${heads.map(h=>'<th scope="col">'+h+'</th>').join("")}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map((x,i)=>i?'<td>'+x+'</td>':'<th scope="row">'+x+'</th>').join("")+'</tr>').join("")}</tbody></table></div>`;
const stat=(value,label)=>`<div><b>${fmt(value)}</b><span>${label}</span></div>`;
const detail=(title,body)=>`<details><summary>${title}</summary><div class="receipt">${body}</div></details>`;
const link=(ccn,r,label)=>`<a href="profile.html?ccn=${ccn}&report=${r}">${esc(label)}</a>`;
const provider=r=>link(r[0],r[2],r[3])+'<small>'+esc(r[4])+' · '+r[0]+' · Report '+r[2]+'</small>';
const choices=[["base","As filed"],["omit","Omit hospital"],["test","Subtract once"]];
function story(key){
 const x=m[key];
 by("maineChoice").querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.case===key)));
 by("mainePlot").innerHTML=choices.map(([id,label])=>{
   const val=ratio(m[id]);
   return `<div class="dbars ${id===key?"lit":""}"><span>${label}</span><div><i style="width:${Math.abs(val)*4}%;${val<0?"right:10%;background:#ca4317":"left:90%"}"></i></div><b>${pct(val)}</b></div>`;
 }).join("");
 by("maineSummary").innerHTML=`<b>${x[1]} of ${x[0]} ${key==="test"?"would show service losses under this assumption":"reported service losses"}.</b><br>Combined service income &nbsp; ${cash(x[4])}${key==="test"?"<br>Illustration only.":""}`;
}
by("maineChoice").querySelectorAll("button").forEach(b=>b.onclick=()=>story(b.dataset.case));story("base");
by("reconcile").innerHTML=t(["Bangor · 2022","Medicare","Subtract once","Maine"],[["Gross revenue","gross"],["Net patient revenue","net"],["Operating expenses","expenses"],["Overall income","income"]].map(([label,key])=>[label,cash(m.case[key]),cash(m.illustration[key]),cash(m.outside.figures[key==="net"?"patient":key])]))+'<p class="small">October 1, 2021 – September 30, 2022 · Report 800403 · Form 2552-10 · As submitted</p>';
by("score").innerHTML=`<div class="scores">${stat(s.reports,"Medicare reports screened") +stat(s.flagged,"reports with a flag") +stat(s.additional,"new to the review list")+stat(s.focus,"reports with focused flags")}</div>`;
const testName=new Map(D.rules.map(q=>[q.id,q.name]));
by("scopeNotes").innerHTML=`<p class="context"><strong>${s.moreExact} additional exact matches.</strong> The earlier dollar checks found ${s.oldExact} reports. The expanded checks found ${s.focus} across ${s.focusCCNs} provider numbers. Of the ${s.moreExact} additions, two were already on the wider list. A report can trigger several checks.</p>`+
 detail("View all ten tests and their denominators",t(["Review test","Tier","Testable","Flagged","Atlas eligible"],D.rules.map(q=>[esc(q.name),q.tier==="focus"?"Focused":"Context",fmt(q.checked),fmt(q.count),fmt(q.eligible)]))+
 `<p>Of ${fmt(D.rules.find(q=>q.id==="bridge").checked)} reports with at least one testable accounting identity, none crossed the discrepancy threshold. A repeated amount can flow through each subsequent calculation correctly.</p><p>The earlier screens together identified ${fmt(s.previous)} distinct reports. Another ${s.additional} bring the combined list to ${fmt(s.union)}. The current screen includes ${fmt(s.flagged)} across ${fmt(s.distinct)} provider numbers. It can only apply the old annual change check where the ending report matches the current archive. Historical alerts remain available in the <a href="signals.html#search">original list</a>.</p>`+
 D.rules.map(q=>'<p><b>'+esc(q.name)+'</b> · '+esc(q.description)+'</p>').join(""));
for(const r of D.rules)by("rule").add(new Option(r.name,r.id));
for(const y of D.years.slice().reverse()){by("fileYear").add(new Option(y,y));by("mapYear").add(new Option(y,y))}
const focus=new Set(D.rules.filter(r=>r.tier==="focus").map(r=>r.id));
function paginate(id,rows,heads,template){
 let cursor=0;
 const draw=()=>{
   const slice=rows.slice(cursor,cursor+8);
   by(id).innerHTML=`<div class="pager"><span role="status">${rows.length?fmt(cursor+1)+"–"+fmt(cursor+slice.length)+" of "+fmt(rows.length)+" reports":"No matching reports"}</span>
   <span><button ${cursor?"":"disabled"}>Previous</button> <button ${cursor+8>=rows.length?"disabled":""}>Next</button></span></div>`+(slice.length?t(heads,slice.map(template)):"");
   const [back,more]=by(id).querySelectorAll("button");
   back.onclick=()=>{cursor-=8;draw()};more.onclick=()=>{cursor+=8;draw()};
 };
 draw();
}
function search(){
 const q=by("query").value.toLowerCase().trim(),k=by("rule").value,yr=by("fileYear").value,tier=by("tier").value;
 const a=D.hits.filter(r=>(!q||r.slice(0,5).join(" ").toLowerCase().includes(q))&&(!k||r[8].includes(k))&&(!yr||Number(yr)===r[1])&&
   (tier==="all"||(tier==="new"?r[9]:r[8].some(v=>focus.has(v)))));
 paginate("queue",a,["Hospital","File year","Service margin","Reason to review"],r=>[provider(r),r[1],pct(r[7]),r[8].map(id=>esc(testName.get(id))).join("<br>")]);
}
by("rule").onchange=()=>{by("tier").value="all";search()};
by("query").oninput=by("tier").onchange=by("fileYear").onchange=search;search();
by("nassau").innerHTML=t(["South Nassau · 2021","As submitted","Settled without audit"],[
 ["Report",n.revision.report,n.report],["Processed",n.revision.processed,n.processed],["Gross revenue",cash(n.revision.gross),cash(n.gross)],["Allowances","Blank",cash(n.allowances)],["Service income",cash(n.revision.service),cash(n.case.service)],["Service margin",pct(n.revision.margin),pct(n.margin)]]);
by("revisionCounts").innerHTML=`<div class="scores">${stat(v.paired,"periods matched · 2011–21")+stat(v.id_changed,"report IDs changed")+stat(v.financial_changed,"reports with financial changes")+stat(v.loss_flip,"service loss status reversals")}</div>
<p class="context">We compared the February 2023 NBER archive with the selected CMS release, requiring the same provider and both fiscal dates. Of ${fmt(v.comparable)} pairs with comparable margins, ${v.margin_5pp} moved at least five points. ${v.to_loss} switched to a loss and ${v.from_loss} moved out of loss. A new report number alone tells you very little.</p>`+
 detail("What was available in each year?",t(["File year","Archived","Current","Paired","Financial changes","Service reversals"],D.versions.counts.annual.map(r=>[r.year,fmt(r.archived),fmt(r.current),fmt(r.paired),fmt(r.financial_changed),r.loss_flip]))+
 '<p>Changes include blank-to-value transitions across eight G-3 fields. Of 418 financial changes, 414 changed at least one populated dollar amount. Only 57 reports were available in the 2022 archive, so 2022 is separate. The 2021 archive was also still maturing. Absence from one snapshot cannot establish closure or withdrawal.</p>');
function revisions(){
 const q=by("revSearch").value.toLowerCase().trim(),k=by("revType").value;
 const a=D.changed.filter(r=>(!q||r.slice(0,6).join(" ").toLowerCase().includes(q))&&
  (k==="all"||k==="moves"&&Math.abs(r[11])>=5||k==="flip"&&r[9]||k==="overall"&&r[10])).sort((a,b)=>Math.abs(b[8]||0)-Math.abs(a[8]||0));
 paginate("revList",a,["Hospital","File year","Earlier margin","Later margin","Service income change"],r=>[provider(r),r[1],pct(r[6]),pct(r[7]),cash(r[8])]);
}
by("revSearch").oninput=by("revType").onchange=revisions;revisions();
const stateGroups=D.map.filter(g=>g[2]!=="US");
const flips=i=>stateGroups.filter(g=>g[4][4]*g[i][4]<0).length;
by("mapNote").textContent=`Excluding focused reports changes the sign of the pooled margin in ${flips(5)} state, type and year combinations — Hawaii critical access in 2015 and Maine short-term in 2022. The wider screen reverses ${flips(6)} of ${fmt(stateGroups.length)} combinations with reports. Compare a location below.`;
for(const st of ["US",...new Set(stateGroups.map(g=>g[2]).sort())])by("geo").add(new Option(st==="US"?"United States":st,st));
function map(){
 const y=Number(by("mapYear").value),st=by("geo").value,k=by("kind").value;
 const g=D.map.find(g=>g[0]===y&&g[1]===k&&g[2]===st);
 if(!g){by("mapEffect").textContent="No eligible reports for this combination.";return}
 const line=(label,a)=>[label,fmt(a[0]),fmt(a[1]),a[0]?pct(100*a[1]/a[0]):"—",pct(ratio(a)),cash(a[4]),fmt(a[2])];
 const head=["Comparison","Reports","Service losses","Loss rate","Pooled margin","Service income","Overall losses"];
 by("mapEffect").innerHTML=`<p><a href="index.html?year=${y}&state=${st}&type=${k}">Original atlas ↗</a> &nbsp; ${fmt(g[3])} of ${fmt(g[4][0])} eligible reports match the worksheet version. Unmatched reports stay in the totals.</p>`+
 t(head,[line("As filed",g[4]),line("Omit focused flags",g[5]),line("Omit all flags",g[6])])+
 (g[7][0]?detail("Compare archive and current values for the same periods",t(head,[line("Current paired",g[7]),line("Archived paired",g[8])])+'<p>Restricted to exact, comparable period pairs with overall income in both releases. No change of membership between these two rows.</p>'):"");
}
function preset(s){const [st,k,y]=s.split(",");by("geo").value=st;by("kind").value=k;by("mapYear").value=y;map()}
by("geo").onchange=by("mapYear").onchange=by("kind").onchange=map;
by("examples").querySelectorAll("button").forEach(b=>b.onclick=()=>preset(b.dataset.preset));preset("ME,STH,2022");
const label={pay:"Double CEO compensation",benefit:"Benefit share",assistance:"Assistance share",margin:"Service margin",shared:"Shared pay reporting",related:"Related pay",readmission:"Readmission",mortality:"Mortality",unemployment_pct:"Unemployment",poverty_pct:"Poverty",uninsured_pct:"Uninsured under 65"};
function impact(){
 const base=D.models.baseline,next=D.models[by("subset").value],how=by("policy").value;
 const current=next.study[how],original=base.study.dependent;
 const val=(a,b)=>f(a,3)+" → "+f(b,3);
 const ci=q=>q.lo==null?"—":f(q.lo)+" to "+f(q.hi);
 const models=(title,from,to)=>t([title,"Original → test (pp)","Test n","Test 95% interval","Holm p"],to.map((q,i)=>[q.key?label[q.key]+" +"+q.step+" pp":(q.x==="margin"?"Margin +5 pp":label[q.x])+" → "+label[q.y],val(from[i].beta,q.beta),q.n,ci(q),p(q.adj)]));
 const orig=base.leadership.dependent,after=next.leadership[how];
 const line=(title,q)=>[title,q.n,pp(q.change),q.matched.n,pp(q.matched.difference),ci(q.matched),p(q.matched.p)];
 const os=base.mission.dependent,ns=next.mission[how];
 let body=`<p class="context">This test sets aside ${fmt(next.flagged)} exact report matches. ${next.study.current_hits} current and ${next.study.prior_hits} preceding reports overlap the 478-hospital study. ${how==="complete"?"We also drop linked observations when an outcome comes from another source.":"The financial test leaves independently measured outcomes in place."}</p>
 <h3>Before and after shared CEO pay reporting</h3>`+
 t(["Patient-service margin","Cases","Raw change","Matched","Beyond peers","95% interval, pp","Raw p"],[line("Published",orig.margin),line("Sensitivity",after.margin)])+
 `<p class="small">Each retained matched case keeps its original peer group. Where an excluded observation affects any member, we drop that matched set and rebuild the uncertainty groups. First shared disclosure may differ from the date a role changed.</p>
 <h3>2024 hospital comparisons</h3>`+models("Association",original.primary,current.primary)+
 `<p class="small">Each row shows the adjusted difference in the outcome per change in the predictor, in percentage points. Intervals are nominal. Holm p-values account for multiple comparisons within the original family. Clinical outcomes concern heart failure. These estimates cannot establish cause.</p>`+
 detail("Secondary outcomes and assistance",models("Association",original.secondary,current.secondary))+
 detail("Historical community benefit and heart failure outcomes",t(["Outcome","Published n","Test n","Mean change, pp","Matched test n","Beyond peers, pp"],["benefit","mortality","readmission"].map(k=>[label[k],orig[k].n,after[k].n,val(orig[k].change,after[k].change),after[k].matched.n,f(after[k].matched.difference)]))+'<p>These small samples do not support reliable statistical tests.</p>')+
 detail("County needs and community benefit",models("Local rate → benefit",base.county.dependent,next.county[how])+'<p>County rates and Form 990 outcomes are independent of patient revenue. Whole-observation omission changes the population.</p>')+
 detail("Form 990 benefit by financial status",t(["Hospital subgroup","Original n","Test n","Median benefit, %","Median assistance, %"],["service","net"].flatMap(k=>["loss","nonnegative"].map(g=>{const a=os[k][g],b=ns[k][g];return [(k==="net"?"Overall":"Patient services")+" · "+g,a.n,b.n,val(a.benefit,b.benefit),val(a.assistance,b.assistance)]})))+'<p>Benefit is a share of expenses. Assistance is a share of net community benefit. We retain the original 480 one-to-one matches as the starting cohort.</p>');
 by("results").innerHTML=body;
}
by("subset").onchange=by("policy").onchange=impact;impact();
})();
