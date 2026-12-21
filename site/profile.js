"use strict";
(()=>{
 const D=window.MOC_NATIONAL;
 const message=by("profileMessage"),body=by("profileBody");
 function notice(text){
   message.hidden=!text;
   message.textContent=text;
 }
 if(!D?.providers||!D.rules||!D.years||!window.MOC_PROFILES){
   notice("The local financial screening data are unavailable. Check the source editions below.");
   by("profileSearch").disabled=true;
   return;
 }
 const status={"1":"As submitted","2":"Settled without audit","3":"Settled with audit","4":"Reopened","5":"Amended"};
 const labels={focus:"Focus flag",contextual:"Context flag",clear:"No selected signal",limited:"Limited checks",gap:"No report"};
 const ruleMap=new Map(D.rules.map(r=>[r.id,r]));
 const number=Number.isFinite;
 const money=n=>number(n)?(n<0?"−$":"$")+fmt(Math.abs(n)):"—";
 const margin=(n,d=2)=>number(n)?(n<0?"−":"")+Math.abs(n).toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d})+"%":"—";
 const date=x=>x||"Unavailable";
 const stateName=r=>status[r.status]||"Status unavailable";
 const plural=(n,s)=>fmt(n)+" "+s+(n===1?"":"s");
 const normalized=v=>String(v||"").normalize("NFKD").replace(/[\u0300-\u036f]/g,"").toUpperCase().replace(/[^A-Z0-9]/g,"");
 const title=s=>(s||"Unnamed facility").replace(/[A-Z]+/g,w=>/^(VA|US|USA|USAF|HCA|UCLA|UCSF|UPMC|NYU|UT|UNC|UAB|LLC|LP|LLP|II|III|IV|IHS|CHRISTUS|CHI)$/.test(w)?w:w.slice(0,1)+w.slice(1).toLowerCase()).replace(/\b(Of|And|At|For|The)\b/g,(s,i)=>i?s.toLowerCase():s);
 const locationLabel=r=>[title(r.city||"Unknown city"),r.state].filter(Boolean).join(", ");
 const glyph=type=>'<i aria-hidden="true" class="glyph '+type+'"></i>';
 const linkTo=(href,text)=>'<a href="'+esc(href)+'">'+esc(text)+'</a>';
 const params=(ccn,report)=>"profile.html?"+new URLSearchParams(report?{ccn,report}:{ccn});
 const highlighted={"121300":"627251","370057":"664093","670102":"820416","050327":"742827",
   "330198":"813015","200033":"800403","191326":"605672"};
 const investigations={"121300":"integrity.html?ccn=121300","370057":"integrity.html?ccn=370057",
   "670102":"integrity.html?ccn=670102","050327":"signals.html","200033":"national.html#maine","330198":"national.html#revision"};
 const review=window.MOC_PROOF?.inputs?.national===D.id?window.MOC_PROOF:null;
 const caseLink=r=>{
   const links=[];
   if(r.ccn==="030138"&&["818621","798767"].includes(String(r.report)))
     links.push(linkTo("arizona.html","Compare the $805 million entry with two tax returns →"));
   if(highlighted[r.ccn]===String(r.report)&&investigations[r.ccn])
     links.push(linkTo(investigations[r.ccn],"Read the case investigation →"));
   if(review?.review.rows.some(t=>t.report===r.report))
     links.push(linkTo("proof.html?report="+r.report,"Check outside evidence →"));
   const campus=window.MOC_CAMPUS;
   if(campus?.inputs.national===D.id&&campus.groups.some(g=>g.members.some(m=>m.report===r.report)))
     links.push(linkTo("campus.html?report="+r.report+"#register","Compare providers →"));
   const group=review?.flips.find(g=>g.drivers.some(t=>t.report===r.report));
   if(group)links.push(linkTo("reversals.html?case="+group.id,"Test state reversal →"));
   return links.join(" ");
 };
 const directory=D.providers.map(([ccn,name,city,state])=>({ccn,name,city,state,token:normalized([name,city,state].join(" "))}));
 const lookup=new Map(directory.map(p=>[p.ccn,p]));
 const screen=(r)=>!number(r.margin)||r.disposition!=="Included"||!r.checks.length;
 function type(r){
   if(!r)return "gap";
   if(r.flags.some(f=>ruleMap.get(f.id)?.tier==="focus"))return "focus";
   if(r.flags.length)return "contextual";
   return screen(r)?"limited":"clear";
 }
 const rank={focus:0,contextual:1,clear:2,limited:3};
 function preferred(rows){
   return rows.slice().sort((a,b)=>rank[type(a)]-rank[type(b)]||b.year-a.year||String(b.processed).localeCompare(String(a.processed)))[0];
 }
 const search=by("profileSearch"),results=by("profileResults");
 let active=-1;
 function hide(){
   results.hidden=true;
   search.setAttribute("aria-expanded","false");
   search.removeAttribute("aria-activedescendant");active=-1;
 }
 function suggest(){
   const token=normalized(search.value);
   const parts=search.value.trim().split(/\s+/).map(normalized).filter(Boolean);
   const candidates=directory.filter(p=>parts.every(t=>p.token.includes(t)||p.ccn.includes(t))||p.ccn===token);
   const score=p=>p.ccn===token?0:p.ccn.startsWith(token)?1:p.token.startsWith(token)?2:3;
   candidates.sort((a,b)=>score(a)-score(b)||a.ccn.localeCompare(b.ccn));
   results.innerHTML=candidates.slice(0,30).map(p=>
     '<div role="option" aria-selected="false" id="profileHit'+esc(p.ccn)+'" data-ccn="'+esc(p.ccn)+'">'+esc(title(p.name))+
     '<small>CCN '+esc(p.ccn)+' · '+esc(locationLabel(p))+'</small></div>').join("")||
     '<div role="option" aria-disabled="true">No matching provider number. Try a city or a shorter name.</div>';
   by("profileSearchStatus").textContent=(candidates.length>30?"First 30 of ":"")+fmt(candidates.length)+(candidates.length===1?" match":" matches");
   results.hidden=false;results.scrollTop=0;active=-1;
   search.removeAttribute("aria-activedescendant");search.setAttribute("aria-expanded","true");
 }
 function choose(ccn){
   if(!lookup.has(ccn))return;
   search.value="";hide();load(ccn);
 }
 search.oninput=suggest;
 search.onclick=()=>{if(results.hidden)suggest()};
 search.onkeydown=e=>{
   if(e.key==="Escape"&&!results.hidden){e.preventDefault();hide();return}
   if(e.key==="Tab"){hide();return}
   if(!["ArrowDown","ArrowUp","Enter"].includes(e.key))return;
   e.preventDefault();
   if(results.hidden)suggest();
   const options=results.querySelectorAll("[data-ccn]");
   if(!options.length)return;
   if(e.key==="Enter"){choose(options[Math.max(0,active)].dataset.ccn);return}
   active=e.key==="ArrowDown"?(active+1)%options.length:(active<1?options.length:active)-1;
   options.forEach((el,j)=>el.setAttribute("aria-selected",String(j===active)));
   search.setAttribute("aria-activedescendant",options[active].id);
   options[active].scrollIntoView({block:"nearest"});
 };
 results.onmousedown=e=>e.preventDefault();
 results.onclick=e=>{
   const id=e.target.closest("[data-ccn]")?.dataset.ccn;
   if(id){search.focus({preventScroll:true});choose(id)}
 };
 for(const event of ["focusin","pointerdown"])document.addEventListener(event,e=>{if(!e.target.closest(".profile-find"))hide()});

 const loaded=new Map();
 let id,rows,years,sequence=0;
 function shard(prefix){
   if(window.MOC_PROFILES[prefix])return Promise.resolve(window.MOC_PROFILES[prefix]);
   if(!loaded.has(prefix))loaded.set(prefix,new Promise((resolve,reject)=>{
     const script=document.createElement("script");
     script.src="national/"+encodeURIComponent(D.id)+"/"+encodeURIComponent(prefix)+".js";
     script.onload=()=>window.MOC_PROFILES[prefix]?resolve(window.MOC_PROFILES[prefix]):reject();
     script.onerror=()=>reject();
     document.head.append(script);
   }));
   return loaded.get(prefix);
 }
 async function load(ccn,report){
   const request=++sequence,p=lookup.get(ccn);
   body.hidden=true;
   if(!p){
     by("profileName").textContent="Provider number unavailable";
     by("profileIdentity").textContent="";
     notice("No local profile for CCN "+ccn+". Choose a hospital from the search results.");
     return;
   }
   by("profileName").textContent=title(p.name);
   by("profileIdentity").textContent="CCN "+ccn+"  ·  "+locationLabel(p);
   document.title=title(p.name)+" · Financial reliability · Present on Admission: Standard Error";
   notice("Opening the local reports…");
   const prefix=ccn.slice(0,2);
   let source;
   try{source=await shard(prefix)}catch{loaded.delete(prefix)}
   if(request!==sequence)return;
   if(!source?.[ccn]?.length){
     notice("The local file for CCN "+ccn+" could not be opened. Check the source editions or choose another hospital.");
     return;
   }
   id=ccn;
   rows=source[id].slice().sort((a,b)=>a.year-b.year||String(a.begin).localeCompare(String(b.begin))||String(a.report).localeCompare(String(b.report)));
   years=new Map(D.years.map(y=>[y,rows.filter(r=>r.year===y)]));
   const exact=rows.find(r=>String(r.report)===report);
   const explicit=request===1&&!report&&years.has(+url.get("year"))?+url.get("year"):null;
   const item=exact||rows.find(r=>String(r.report)===highlighted[id])||preferred(rows);
   notice(report&&!exact?"Report "+report+" does not appear under CCN "+id+". Showing report "+item.report+" instead.":"");
   drawTimeline();
   drawTable();
   body.hidden=false;
   if(explicit)select(explicit);else select(item.year,item);
   if(request===1&&["#profileDetail","#revisions","#profileSources","#reportList","#screening","#figures"].includes(location.hash)){
     if(location.hash==="#reportList")by("reportList").open=true;
     by(location.hash.slice(1)).scrollIntoView();
   }
 }
 function drawTimeline(){
   const margins=rows.map(r=>r.margin).filter(number);
   const hi=Math.max(0,...margins),lo=Math.min(0,...margins);
   const space=(hi-lo||1)*.07;
   const scale=100/(hi-lo+2*space),zero=(hi+space)*scale;
   const series=by("profileTimeline");
   series.style.setProperty("--zero",zero+"%");
   by("profileKey").innerHTML=Object.entries(labels).map(([k,v])=>'<span>'+glyph(k)+v+'</span>').join("");
   series.innerHTML=D.years.map(y=>{
     const records=years.get(y),n=records.length;
     const bars=records.map(r=>{
       if(!number(r.margin))return '<i class="blank"></i>';
       const height=Math.abs(r.margin)*scale;
       return '<i class="'+type(r)+'" style="top:'+(r.margin>0?zero-height:zero)+'%;height:'+height+'%"></i>';
     }).join("");
     const icons=n?records.map(r=>glyph(type(r))).join(""):glyph("gap");
     const label=n===0?"—":n>1?plural(n,"report"):number(records[0].margin)&&Math.abs(records[0].margin)>999?"See below":margin(records[0].margin,1);
     const description="FY "+y+" · "+(n?records.map(r=>"Report "+r.report+", "+(number(r.margin)?margin(r.margin):"margin unavailable")+", "+labels[type(r)]).join(". "):"No report");
     return '<button data-year="'+esc(y)+'" aria-label="'+esc(description)+'" title="'+esc(description)+'">'+
       '<small>'+esc(label)+'</small><span class="bar-box" aria-hidden="true">'+bars+'</span><b>'+esc(y)+'</b><span class="year-icons">'+icons+'</span></button>';
   }).join("");
   const gaps=D.years.filter(y=>!years.get(y).length).length;
   const flagged=rows.filter(r=>r.flags.length).length;
   const coverage=rows.filter(screen).length;
   by("profileCounts").textContent=plural(rows.length,"report")+" · "+fmt(flagged)+" flagged · "+fmt(coverage)+" with limited coverage · "+plural(gaps,"missing year");
   by("timelineGuide").textContent="Choose a CMS file year. Bars show each report’s margin relative to 0%. "+(rows.some(t=>!number(t.margin))?"A dashed outline means the margin is unavailable. ":"")+
    (margins.some(n=>Math.abs(n)>999)?"An extreme margin compresses other bars. See the table for exact values.":"");
   const compared=rows.filter(t=>t.revision),changed=compared.filter(t=>t.revision.changed);
   by("periodChanges").innerHTML=compared.length?esc(plural(compared.length,"report")+(compared.length===1?" has":" have")+" an earlier comparison. ")+
     (changed.length?"Financial figures changed in "+changed.map(t=>linkTo(params(id,t.report)+"#revisions","FY "+t.year+(years.get(t.year).length>1?" · "+t.report:""))).join(", ")+".":"The compared financial fields were unchanged."):"";
   series.onclick=e=>{
     const b=e.target.closest("[data-year]");
     if(b){notice("");select(Number(b.dataset.year))}
   };
 }
 function drawTable(){
   const header=["File year","Report","Period","Hospital as reported","Margin","Screening","Earlier edition"];
   by("profileTable").innerHTML='<caption>Current CMS reports under CCN '+esc(id)+'. Select a report to inspect its evidence. File years can include more than one period.</caption>'+
    '<thead><tr>'+header.map(h=>'<th scope="col">'+h+'</th>').join("")+'</tr></thead><tbody>'+
    D.years.map(y=>{
      const entries=years.get(y);
      if(!entries.length)return '<tr><th scope="row">'+esc(y)+'</th><td colspan="6">No current report</td></tr>';
      return entries.map(r=>'<tr><th scope="row">'+esc(y)+'</th><td><a href="'+esc(params(id,r.report))+'#profileDetail" data-row="'+esc(r.report)+'">'+esc(r.report)+'</a></td><td>'+
        esc(date(r.begin)+" to "+date(r.end))+'</td><td>'+esc(r.name)+'</td><td>'+esc(margin(r.margin))+'</td><td>'+
        esc(labels[type(r)]+(r.flags.length&&screen(r)?" · limited":""))+'</td><td>'+
        (r.revision?(r.revision.changed?"Financial change":r.revision.beds_changed?"Beds changed":"No financial change"):"Unavailable")+'</td></tr>').join("");
    }).join("")+'</tbody>';
 }

 function lead(r){
   const n=r.flags.length,code=type(r);
   const identity=[r.name,r.city,r.state,r.kind].filter(Boolean).join(" · ");
   const extreme=number(r.margin)&&Math.abs(r.margin)>999;
   const revised=r.revision?'<a href="#revisions">'+(r.revision.flip?"Service loss status changed":r.revision.changed?"Financial figures changed":"Compare earlier file")+' ↓</a>':"";
   const reviewed=caseLink(r);
   const summary=String(r.report)==="818621"?"The original checks passed. A later review found a likely duplicate across worksheets.":n?plural(n,"rule")+" matched. "+(code==="focus"?"Inspect the matching worksheet entries.":"Check the financial context before comparing reports."):
     code==="limited"?"This report has limited coverage. See which checks could run.":"No selected rule flagged this report. Some checks may require other records.";
   return '<div><div class="status-row"><span id="profileStatus" class="'+code+'">'+esc(labels[code])+'</span>'+
    '<span>FY '+esc(r.year)+' · Report '+esc(r.report)+(n&&screen(r)?" · Limited coverage":"")+'</span></div>'+
    '<h2 id="profileHeading">'+esc(date(r.begin)+" to "+date(r.end))+'</h2>'+
    '<p>'+esc(identity)+'</p><p>'+esc(summary)+'</p>'+
    (revised||reviewed?'<div class="lead-links">'+revised+reviewed+'</div>':"")+'</div>'+
    '<div class="lead-number"><small>Patient service margin</small><strong class="'+(extreme?"extreme":"")+'">'+esc(margin(r.margin))+'</strong>'+
    '<p>'+esc(number(r.service)?money(r.service)+" service income":"Service income unavailable")+
    (extreme?'<br>'+money(r.net)+' net patient revenue':"")+'</p></div>';
 }
 function select(year,item){
   const reports=years.get(year);
   const r=item||preferred(reports);
   by("selectedYear").textContent="FY "+year+" · "+(r?(number(r.margin)?margin(r.margin):"No margin")+" · "+labels[type(r)]:labels.gap)+" ↓";
   for(const el of by("profileTimeline").querySelectorAll("button"))el.setAttribute("aria-pressed",String(+el.dataset.year===year));
   for(const a of by("profileTable").querySelectorAll("[data-row]")){
     if(r&&String(r.report)===a.dataset.row)a.setAttribute("aria-current","true");else a.removeAttribute("aria-current");
   }
   const controls=by("profileReports");
   controls.innerHTML=reports.length>1?'<strong>FY '+esc(year)+' periods</strong>'+reports.map(t=>'<button data-report="'+esc(t.report)+'" aria-pressed="'+(t===r)+'">'+
     esc("Report "+t.report+" · "+labels[type(t)])+'<small>'+esc(date(t.begin)+" to "+date(t.end))+'</small></button>').join(""):"";
   controls.onclick=e=>{
     const target=e.target.closest("[data-report]");
     if(!target)return;
     const i=reports.findIndex(t=>String(t.report)===target.dataset.report);
     if(i<0)return;
     select(year,reports[i]);controls.querySelectorAll("button")[i].focus({preventScroll:true});
   };
   by("profileEvidence").hidden=!r;
   const args=r?{ccn:id,report:r.report}:{ccn:id,year};
   try{history.replaceState(null,"","?"+new URLSearchParams(args)+location.hash)}catch{}
   if(!r){
     by("profileLead").innerHTML='<div><div class="status-row"><span id="profileStatus">No report</span>FY '+esc(year)+'</div>'+
       '<h2 id="profileHeading">A gap in the current files</h2><p>This file year has no report under CCN '+esc(id)+'. The gap alone cannot establish a closure or a change of ownership.</p></div>'+
       '<div class="lead-number">'+linkTo("history.html?ccn="+id,"Review provider history →")+'</div>';
     for(const key of ["profileChecks","profileFacts","profileRevision","profileScope"])by(key).replaceChildren();
     by("profileSources").innerHTML='<p>'+linkTo("tracker.html#fy"+year,"Inspect the FY "+year+" source edition")+'</p>';
     return;
   }
   by("profileLead").innerHTML=lead(r);
   showChecks(r);
   showFacts(r);
   showRevision(r);
   showSources(r);
 }
 function evidence(f,year){
   const links=[];
   if(f.id==="cluster"){
     const other=f.note.match(/CCN (\d{6})/i)?.[1];
     if(other&&lookup.has(other))links.push(linkTo(params(other)+"&year="+encodeURIComponent(year),"Open CCN "+other+" for this file year"));
   }
   if(["jump","carry"].includes(f.id)){
     const prior=f.note.match(/report (\d+)/i)?.[1];
     if(prior&&rows.some(r=>String(r.report)===prior))links.push(linkTo(params(id,prior),"Open preceding report "+prior));
   }
   return '<p class="reason">'+esc(f.note)+'</p><table><thead><tr><th scope="col">Evidence</th><th scope="col">Value</th></tr></thead><tbody>'+
     f.cells.map(([k,v])=>{
       const display=number(v)?(k.includes("(%)")?margin(v,4):money(v)):v??"—";
       return '<tr><th scope="row"><code>'+esc(k)+'</code></th><td>'+esc(display)+'</td></tr>';
     }).join("")+'</tbody></table>'+links.join(" ");
 }
 function showChecks(r){
   const limits=[];
   if(!number(r.margin))limits.push("The margin needs reported service income and positive net patient revenue.");
   if(!r.disposition)limits.push("No exact match to an atlas summary.");
   else if(r.disposition!=="Included")limits.push("Outside the atlas comparison ("+r.disposition+").");
   if(r.checks.length<D.rules.length)limits.push("A check can be unavailable when a required entry or comparison is absent.");
   by("profileScope").textContent=r.checks.length+" of "+D.rules.length+" checks ran. "+limits.join(" ");
   const flags=new Map(r.flags.map(f=>[f.id,f]));
   const bucket=rule=>flags.has(rule.id)?(rule.tier==="focus"?0:1):r.checks.includes(rule.id)?2:3;
   const ordered=D.rules.slice().sort((a,b)=>bucket(a)-bucket(b));
   by("profileChecks").innerHTML=ordered.map(rule=>{
     const hit=flags.get(rule.id),ran=r.checks.includes(rule.id);
     const code=hit?(rule.tier==="focus"?"focus":"contextual"):ran?"clear":"limited";
     const outcome=hit?labels[code]:ran?"Checked · no flag":"Not evaluated";
     return '<details data-rule="'+esc(rule.id)+'" class="'+code+'"'+(hit?" open":"")+'><summary>'+
       '<span class="review-state">'+glyph(code)+esc(rule.name)+'</span><small>'+esc(outcome)+'</small></summary>'+
       '<div class="check-body">'+(hit?evidence(hit,r.year):"")+
       '<p><strong>'+(rule.tier==="focus"?"Focus rule":"Context rule")+'</strong> · '+esc(rule.description)+'</p></div></details>';
   }).join("")+'<p class="small checked">A focus flag identifies entries to reconcile. A context flag calls for comparison with other records. Neither proves a reporting error or intent. A report without flags can still contain errors.</p>';
 }
 function showFacts(r){
   const fields=[["Gross patient revenue","gross",1],["Deductions","allowances",2],["Net patient revenue","net",3],
    ["Operating expenses","expenses",4],["Patient service income","service",5],["Other income","other_income",25],
    ["Other expenses","other_expense",28],["Net income","income",29]];
   by("profileFacts").innerHTML='<table><thead><tr><th scope="col">Worksheet G-3</th><th scope="col">Amount</th></tr></thead><tbody>'+
     fields.map(([k,field,line])=>'<tr'+(["net","service","income"].includes(field)?' class="emphasis"':"")+'><th scope="row">'+esc(k)+' <small>· '+line+'</small></th><td>'+money(r[field])+'</td></tr>').join("")+
     '</tbody></table><p class="small checked">Margin divides reported patient service income by positive net patient revenue. A dash marks an unavailable value. All amounts remain as reported.</p>';
 }
 function showRevision(r){
   const v=r.revision;
   if(!v){
     by("profileRevision").innerHTML='<p>No comparable earlier edition is linked to this period. We cannot determine whether the figures changed.</p>';return;
   }
   const reason=v.flip?"Patient services moved from "+(r.service<0?"a surplus to a loss.":"a loss to a surplus."):
     v.changed?"At least one financial field changed.":"The compared financial fields were unchanged.";
   const extra={other_income:"Other income",other_expense:"Other expenses"};
   const optional=Object.keys(extra).filter(k=>Object.hasOwn(v,k));
   const displayed=["gross","allowances","net","expenses","service","income",...optional];
   const changeElsewhere=v.changed&&!displayed.some(k=>v[k]!==r[k]);
   const context=[v.id_changed?"The report number changed.":"The report number stayed the same.",
     v.beds_changed?"The bed count changed.":"",v.income_flip?"Overall loss status changed.":"",
     changeElsewhere?"The change falls outside the fields shown here. Check both archives.":"",
     number(v.margin_delta)&&v.flip?"The margin "+(v.margin_delta<0?"fell":"rose")+" by "+Math.abs(v.margin_delta).toFixed(2)+" percentage points.":"",
     !v.comparable?"The two editions do not provide comparable service margins.":""].filter(Boolean).join(" ");
   const attributes=[["Report",t=>t.report],["Status",stateName],["Processed",t=>date(t.processed)],
      ["Gross revenue",t=>money(t.gross)],["Deductions",t=>money(t.allowances)],["Net revenue",t=>money(t.net)],
      ["Operating expenses",t=>money(t.expenses)],["Service income",t=>money(t.service)],["Margin",t=>margin(t.margin)],
      ...optional.map(k=>[extra[k],t=>money(t[k])]),["Net income",t=>money(t.income)],["Beds",t=>number(t.beds)?fmt(t.beds):"—"]];
   by("profileRevision").innerHTML='<p><strong>'+esc(reason)+'</strong> '+esc(context)+'</p>'+
     '<table><thead><tr><th scope="col">Measure</th><th scope="col">Earlier</th><th scope="col">Current</th></tr></thead><tbody>'+
     attributes.map(([k,format])=>{
       const a=format(v),b=format(r);
       return '<tr'+(a!==b?' class="emphasis"':"")+'><th scope="row">'+esc(k)+'</th><td>'+esc(a)+'</td><td>'+esc(b)+'</td></tr>';
     }).join("")+'</tbody></table><p>Same provider and reporting period. Earlier FY '+esc(v.old_year)+' RPT record '+esc(fmt(v.rpt_row))+
       ', current FY '+esc(r.year)+' RPT record '+esc(fmt(r.rpt_row))+'. Dates show CMS processing, separate from archive publication. A dash means unavailable.</p>'+
     (v.url?linkTo(v.url,"Open earlier archive ↗"):"");
 }
 function showSources(r){
   const raw=D.sources.find(s=>s.year===r.year);
   const summary=R.editions.find(s=>s.year===r.year);
   const exact=r.record!=null;
   const links=[];
   if(raw?.url)links.push(linkTo(raw.url,"CMS FY "+r.year+" worksheets ↗"));
   if(exact&&summary?.url)links.push(linkTo(summary.url,"CMS summary CSV ↗"));
   if(exact&&r.disposition==="Included"&&["CAH","STH"].includes(r.kind)){
     const query=new URLSearchParams({year:r.year,state:r.state,type:r.kind,q:id});
     links.push(linkTo("index.html?"+query+"#hospitals","Reported atlas"));
   }
   links.push(linkTo("history.html?ccn="+id+(exact?"#report-"+r.year+"-"+r.record:""),"Ownership history"));
   if(caseLink(r))links.push(caseLink(r));
   links.push(linkTo(params(id,r.report),"Direct link to this report"));
   const filing="FY "+r.year+" · CCN "+id+" · Report "+r.report+" · "+stateName(r)+" · Processed "+date(r.processed);
   const locator=exact?"The atlas summary matches this provider, year, report number and period at CSV row "+fmt(r.record)+".":"No exact atlas summary matches the provider, file year, report number and period. We display only the current worksheet data here.";
   by("profileSources").innerHTML='<h2>Trace this report</h2><p><strong>'+esc(filing)+'</strong></p>'+
      '<p>Start at RPT record '+esc(number(r.rpt_row)?fmt(r.rpt_row):r.rpt_row??"unavailable")+'. Evidence labels identify the worksheet, line (L), column (C) and numeric (NMRC) or text (ALPHA) record. '+esc(locator)+'</p>'+
      '<p>A Medicare provider number can span changes in ownership, location or name. Compare the exact dates and identity before drawing conclusions across reports.</p>'+
      '<div class="toolbar">'+links.join("")+'</div><small>Publisher downloads require an internet connection.</small>';
 }
 by("profileVersion").textContent="Local financial screening release "+D.id+" · "+fmt(D.providers.length)+" Medicare provider numbers";
 document.querySelector('a[href="#reportList"]').onclick=()=>{by("reportList").open=true};
 load(url.get("ccn")||"121300",url.get("report"));
})();
