"use strict";
(()=>{
 const data=window.MOC_INVESTIGATIONS;
 if(!data||data.atlas!==R.id)throw Error("Missing or mismatched investigation edition");
 const money=n=>(n<0?"−":"")+"$"+fmt(Math.abs(n));
 const pct=(n,d=1)=>(n<0?"−":"")+Math.abs(n).toFixed(d)+"%";
 const dollarsM=n=>"$"+(n/1e6).toFixed(1)+"M";
 const profile=(ccn,id)=>'<a href="profile.html?ccn='+ccn+'&amp;report='+id+'#profileDetail">'+id+'</a>';
 const ref=id=>data.sources.find(x=>x.id===id);
 function sources(ids){
   by("iRefs").innerHTML=ids.split(" ").map(id=>{
     const s=ref(id);
     return '<a href="'+esc(s.url)+(s.page?"#page="+s.page:"")+'"><b>'+esc(s.publisher)+' ↗</b><span>'+esc(s.title)+" · "+esc(s.locator)+'</span></a>';
   }).join("");
   by("iVersion").textContent="Local edition · "+data.id;
 }
 function table(head,body){
   return '<div class="iScroll" tabindex="0" role="region" aria-label="'+esc(head[0])+'"><table><thead><tr>'+head.map(h=>'<th scope="col">'+h+'</th>').join("")+'</tr></thead><tbody>'+body.map(r=>'<tr><th scope="row">'+r[0]+'</th>'+r.slice(1).map(x=>'<td>'+x+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
 }
 function ledger(rows){
   return '<dl>'+rows.map(([label,value])=>'<div><dt>'+label+'</dt><dd>'+value+'</dd></div>').join("")+'</dl>';
 }
 function choose(initial,draw){
   const buttons=[...document.querySelectorAll("[data-mode]")];
   function set(key){
     for(const b of buttons)b.setAttribute("aria-pressed",String(b.dataset.mode===key));
     draw(key);
   }
   buttons.forEach(b=>b.onclick=()=>set(b.dataset.mode));
   set(initial);
 }
 function result(label,figure,note,bad){
   return '<div class="iHero"><span>'+label+'</span><strong class="'+(bad?"iLoss":"")+'">'+figure+'</strong><p>'+note+'</p></div>';
 }
 function publicationCheck(p){
   const {original,omitted,paired,indiana}=p;
   const buttons=[...document.querySelectorAll("[data-basis]")];
   const labels={
    original:"4,361 incomes and 4,360 revenues. Holy Family contributes income only.",
    omitted:"4,360 incomes and 4,360 revenues. Only the numerator changes.",
    paired:"The same 4,360 hospitals supply both values. The net margin matches the omission test."
   };
   function show(key){
     buttons.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.basis===key)));
     const r=p[key];
     by("nationalReplay").innerHTML=result("National net margin · workbook replay",pct(r.net,4),labels[key],false)+
       ledger([["Net income",money(r.income)],["Patient revenue",money(r.revenue)],["Change in income",money(r.income-original.income)]]);
   }
   buttons.forEach(b=>b.onclick=()=>show(b.dataset.basis));
   show("original");
   const base=indiana.state.net;
   function compare(label,value){
     const gap=100*(Number(base.toFixed(1))/Number(value.toFixed(1))-1);
     return [label,pct(value),pct(gap,0),pct(100*(base/value-1))];
   }
   by("efiRates").innerHTML=table(["My calculation","US margin","Gap using displayed rates","Gap before rounding"],[
     compare("Separate sums",original.net),compare("Omit Holy Family",omitted.net),compare("Paired records",paired.net)]);
   for(const key of ["efi","incap","ipm","houston","medstudy","prism"]){
     const s=ref(key==="prism"?"Prism":key);
     by(key+"Link").href=s.url+(s.page?"#page="+s.page:"");
   }
 }
 function recovery(prism){
   const [a,b]=prism.years;
   const labels={"520107":"Holy Family Memorial","520177":"Froedtert Hospital",
     "520063":"West Bend","520103":"Menomonee Falls","520021":"Pleasant Prairie","520213":"New Berlin"};
   const select=by("omitProvider");
   for(const row of prism.omissions)select.add(new Option(labels[row.omitted],row.omitted));
   select.value="520107";
   const limit=Math.max(Math.abs(b.service-a.service),...prism.omissions.map(r=>Math.abs(r.change)));
   function comparison(title,first,last){
     const delta=last-first,loss=delta<0;
     const width=50*Math.abs(delta)/limit;
     return '<div class="iMovement"><div><b>'+esc(title)+'</b><strong class="'+(loss?"iLoss":"")+'">'+
       (loss?"−":"+")+money(Math.abs(delta))+'</strong></div><div class="iAxis" aria-hidden="true"><i style="left:'+
       (loss?50-width:50)+'%;width:'+width+'%"></i></div><div><span>'+a.year+' &nbsp;'+money(first)+
       '</span><span>'+b.year+' &nbsp;'+money(last)+'</span></div></div>';
   }
   function show(){
     const r=prism.omissions.find(v=>v.omitted===select.value);
     by("recoveryResult").innerHTML=comparison("All six",a.service,b.service)+
       comparison("Without "+labels[r.omitted],r.prior,r.latest)+
       '<p class="iSmall">'+(r.change<0?"The five remaining hospitals lost ground. This is the only omission that reverses the trend.":"The total still rose. Try leaving out Holy Family Memorial.")+'</p>';
   }
   select.onchange=show;
   show();
   const cell=r=>money(r.service)+'<small>Report '+profile(r.ccn,r.report)+'</small>';
   by("recoveryTable").innerHTML=table(["Hospital · CCN",String(a.year),String(b.year)],
     a.records.map(r=>[esc(labels[r.ccn])+'<small>'+r.ccn+'</small>',cell(r),cell(b.records.find(v=>v.ccn===r.ccn))])
       .concat([["All six",money(a.service),money(b.service)]]));
 }
 function wisconsin(){
   const w=data.family,p=w.policy,[,total,others]=p.system;
   const income=w.original.income;
   publicationCheck(w.publications);
   recovery(w.publications.prism);
   choose("filed",mode=>{
     const filed=mode==="filed",omit=mode==="omit";
     const value=omit?0:filed?income:w.test.income;
     const ranked=p.bars.map((b,i)=>({...b,value:i===0?others+value:b.total})).sort((a,b)=>b.value-a.value);
     const position=1+ranked.findIndex(b=>b.code==="HSI00000386");
     by("iPositions").innerHTML=table(["Our sort · 2024","Net income"],ranked.map((b,i)=>[(i+1)+". "+esc(b.name)+'<small>Reports · '+(i===position-1&&omit?4:b.rows)+' · Numeric · '+(i===position-1&&omit?4:b.n)+'</small>',money(b.value)]));
     by("iPositions").querySelectorAll("tbody tr")[position-1].classList.add("iSelected");
     by("iResult").innerHTML=result(filed?"Published · 5 hospitals":omit?"Sensitivity · 4 hospitals":"Scenario · 5 hospitals",
       money(others+value),(position===1?"First":position===ranked.length?"Last":String(position))+" of "+p.bars.length+" Wisconsin groups. "+(filed?"All 23 dashboard totals match the workbook to the dollar.":"The other 22 groups stay fixed."),others+value<0)+
       ledger([["Other four hospitals",money(others)],["Holy Family Memorial",omit?"Excluded":money(value)],["Change from published",money(others+value-total)]]);
   });
   by("iMath").innerHTML=table(["Dollars","Medicare","One zero removed","WHA"],[["Gross revenue","gross"],["Net patient revenue","net"],["Net income","income"]].map(([label,k])=>[label,...[w.original,w.test,w.wha].map(r=>money(r[k]))]))+
     ledger([["Separate charges on worksheet C",money(w.charges)],["Gross revenue gap in scenario",money(w.screen.gap)],["Net income gap vs. WHA",money(Math.abs(w.test.income-w.wha.income))]]);
   const counts=w.screen.counts;
   by("sweep").textContent="I chose this test after spotting Holy Family. Of "+fmt(counts.all)+" reports, "+fmt(counts.positive)+" had positive outpatient revenue, gross revenue and charges. In "+fmt(counts.gap)+", gross exceeded charges by at least $100 million. I tried every distinct single-zero removal in the "+fmt(counts.tested)+" qualifying entries with a zero. The next closest gap was "+money(w.screen.runner_up[0])+". This search cannot tell us the chance of an error.";
   by("decline").innerHTML=[["Published",w.original.net],["One-zero scenario",w.test.net]].map(([label,base])=>{
     const change=100*(w.later.net/base-1);
     return '<div class="iSlope"><div><b>'+label+'</b><strong>'+pct(change)+'</strong></div><div class="iRail"><i style="width:'+Math.abs(change)+'%"></i></div><small>Starting revenue '+money(base)+'</small></div>';
   }).join("");
   by("flags").textContent="NASHP and Rice University mark Holy Family’s net patient revenue and net margin invalid. Yet net income remains. Of "+fmt(p.numeric)+" numeric net incomes, this is the largest and the only one without numeric patient revenue. I checked the workbook’s rows, including those with incomplete data.";
   by("memberRows").innerHTML=table(["Hospital · CCN","Row","Net income"],p.members.map(m=>[esc(m.name)+'<small>'+m.ccn+'</small>',m.row,money(m.income)]).concat([["Five hospitals","",money(total)]]));
   by("commercial").textContent="Net income plus operating expenses less other income and expense gives "+money(p.implied)+" in implied patient revenue. The workbook also shows "+money(Math.round(p.bp))+" in commercial operating profit and a "+pct(100*p.au,2)+" commercial margin. The profit is fifth among "+fmt(p.bp_n)+" numeric values in my sort. The payer amounts reconcile to that implied revenue within a cent. I could not verify the publisher’s intermediate calculations.";
   by("aggregate").innerHTML='<p id="stateProof"></p>'+table(["My workbook sums","Rows","Including","Omitting"],[["Wisconsin",p.wisconsin],["United States",p.national]].map(([label,r])=>[label,fmt(r[0]),money(r[1]),money(r[2])]))+'<p>Row counts include Holy Family. The national overview gives approximately $120 billion. That rounded number alone cannot establish whether the hospital was included.</p>';
   by("stateProof").textContent="I summed numeric values in the net income column. The national figures below are sensitivity checks.";
   const ch=w.chartis;
   by("chartis").innerHTML='<p>The Wisconsin provider table lists a 95.3% operating margin for Holy Family. The national table excludes outliers. I tested whether its state figures used the same hospitals across four dollar columns.</p>'+
     table(["Wisconsin","Negative","Median"],[["Printed provider rows","11 / 71",pct(ch.numeric.median)],["Without Holy Family","11 / 70",pct(ch.kept.median)],["State summary","15.7%","7.5%"]])+
     '<p>Only one subset matched all four dollar totals within rounding and the negative share. It left out six blank margins and Holy Family. The median still differs, so exclusion looks likely under those assumptions but remains unconfirmed.</p>';
   sources("comparison capture-froedtert-ax.txt hct home five all efi incap ipm Prism froe menomonee west holy pleasant berlin houston medstudy yield hfa wha ha24 chart nat definitions hcris-2022 hcris-2023 capture-discharges-ax.txt");
 }
 function replay(){
   const a=data.paper, labels=["Jul 2015","Nov 2015","Feb 2023","Oct 2026"];
   let active=0, version=3;
   function detail(){
     const r=a.rows[active], v=r.versions[version], old=r.versions[0], current=r.versions[3];
     by("iName").textContent=r.name+", "+r.state;
     by("who").textContent="Provider "+r.ccn+" · "+fmt(r.beds)+" beds · "+v.begin+" to "+v.end;
     const delta=v.profit-old.profit;
     by("whatChanged").textContent=labels[version]+" gives "+money(v.profit)+". "+(v.match?"This rounds to the published "+dollarsM(r.amount*1e6)+".":"This differs from July 2015 by "+money(Math.abs(delta))+".");
     by("hospitalLinks").innerHTML="Current Medicare report "+profile(r.ccn,current.report);
     const base=version===0?3:0;
     by("profitTable").innerHTML=table(["G-3 dollars",labels[base],labels[version]],[[1,"Gross"],[2,"Deductions"],[3,"Net revenue"],[4,"Expenses"],[23,"Appropriations"],[0,"Patient-care profit"]].map(([k,label])=>[label,...[r.versions[base],v].map(d=>k?d.cells[k]?money(d.cells[k][0]):"Blank":money(d.profit))]));
     by("paperRows").innerHTML='<p>Each column lists the record number in the FY2013 numeric file for the indicated G-3 line. The report header is in the RPT file.</p>'+table(["Edition","ID","RPT","3","4","5","23"],r.versions.map((d,j)=>[labels[j],d.report,fmt(d.rpt),...[3,4,5,23].map(k=>d.cells[k]?fmt(d.cells[k][1]):"Blank")]));
   }
   choose("3",key=>{
     version=Number(key);
     by("iCount").textContent=a.matches[version]+" of 10 published figures match";
     by("iRanking").innerHTML='<div class="iHeader">Published &nbsp; / &nbsp; Replay ($ millions)</div>'+a.rows.map((r,i)=>{
       const v=r.versions[version];
       return '<button aria-controls="paperDetail" aria-pressed="'+(i===active)+'"><b>'+(i+1)+'. '+esc(r.name)+'</b><span>'+r.amount.toFixed(1)+'</span><span class="'+(v.match?"":"diff")+'">'+(v.profit/1e6).toFixed(1)+(v.match?"":" *")+'</span></button>';
     }).join("");
     const list=by("iRanking").querySelectorAll("button");
     list.forEach((b,i)=>b.onclick=()=>{
       active=i;list.forEach(x=>x.setAttribute("aria-pressed",String(b===x)));detail();
       by("paperDetail").scrollIntoView({block:"nearest"});
     });
     detail();
   });
   sources("study nber-2015-7 nber-2015-11 nber-2013 cms-2013 ha13");
 }
 function california(){
   const a=data.california;
   const ca=a.groups.find(g=>g.state==="CA"&&g.year===2018&&g.kind==="STH"),la=ca.changes[0];
   const measures=["Net patient revenue","Operating expenses","Patient services","Overall income"];
   function two(group){
     return table(["Medicare","Summary","Worksheets"],[["Net patient revenue",money(group.old_n),money(group.new_n)],["Patient services",money(group.old_s),money(group.new_s)],["Pooled margin",pct(100*group.old_s/group.old_n,4),pct(100*group.new_s/group.new_n,4)]]);
   }
   function records(r){
     return table(["Dollars",r.summary,profile(r.ccn,r.worksheet)],measures.map((m,i)=>[m,money(r.old[i]),r.new[i]===null?"Blank":money(r.new[i])]));
   }
   choose("old",mode=>{
     const control=mode==="control", newer=mode==="new";
     const service=newer?ca.new_s:ca.old_s-(control?la.old[2]:0);
     const net=newer?ca.new_n:ca.old_n-(control?la.old[0]:0);
     by("iResult").innerHTML=result(control?"Both editions · 247 reports":(newer?"Worksheets":"Summary")+" · 248 reports",
       (service>0?"+":"")+pct(service/net*100,2),control?"With this hospital removed the two results agree exactly.":"Patient services show a "+(service>0?"surplus.":"loss."),service<0)+
       ledger([["Net patient revenue",money(net)],["Operating expenses",money(net-service)],["Patient services",money(service)]]);
   });
   by("iMath").innerHTML=records(la)+'<p class="iSmall">Summary CSV row '+fmt(la.csv)+' including the header. Detailed report header row '+fmt(la.rpt)+'.</p>';
   const group=by("iGroup");
   a.groups.forEach((g,i)=>group.add(new Option(g.state+" · "+g.year+" · "+(g.kind==="STH"?"Short-term":"Critical access"),i)));
   group.value=a.groups.indexOf(ca);
   group.onchange=()=>{
     const g=a.groups[Number(group.value)];
     by("groupResult").innerHTML=two(g)+'<p>'+g.size+' eligible reports · '+g.ids+' ID changes · '+g.changes.length+' with dollar changes</p>';
     by("iRows").innerHTML=g.changes.map(r=>'<p><b>'+esc(r.name)+' · '+r.ccn+'</b><br>'+r.begin+' to '+r.end+'<br>Summary CSV row '+fmt(r.csv)+' · RPT row '+fmt(r.rpt)+'</p>'+records(r)).join("");
   };
   group.onchange();
   sources("summary-2018 hcris-2018 la ha19 lacounty reports");
 }
 if(page==="holy-family")wisconsin();
 if(page==="profitability")replay();
 if(page==="california")california();
 const target=by(location.hash.slice(1));
 if(target?.tagName==="DETAILS")target.open=true;
 document.querySelectorAll('a[href^="#"]').forEach(a=>a.addEventListener("click",()=>{const t=by(a.hash.slice(1));if(t?.tagName==="DETAILS")t.open=true}));
})();
