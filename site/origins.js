"use strict";
(()=>{
 const data=window.MOC_ORIGINS,ph=window.MOC_PHC4,hr=window.MOC_340B;
 if(!data||!ph||!hr||ph.filing.oid!==data.filing.oid||ph.filing.benefit!==data.filing.net){
   by("main").innerHTML="<h1>Check the selected source editions</h1><p>The hospital and filing evidence do not match. <a href='tracker.html#origins'>Inspect the register</a></p>";return;
 }
 const provider=by("oCCN"),metric=by("oMetric"),toMoney=n=>(n<0?"−$":"$")+fmt(Math.abs(n));
 const labels=["Poverty","Uninsured under 65","Unemployment"];
 const pct=x=>x.toFixed(2)+"%",pp=(x,n=2)=>(x<0?"−":x>0?"+":"")+Math.abs(x).toFixed(n);
 const sh=x=>x>0&&x<.001?"<0.1%":percent(x);
 const stats=(a,b,c)=>`<div><span>${esc(a)}</span><b>${esc(b)}</b><small>${esc(c)}</small></div>`;
 const pair=(a,b)=>`<div class="pPair"><span>${esc(a)}</span><strong>${esc(b)}</strong></div>`;
 const methods={cases:"Published discharges",days:"Days in hospital",dominant:"Largest county per ZIP",single:"Only ZIPs in one county",low:"One case per hidden cell",high:"Ten cases per hidden cell",state:"Cluster uncertainty by state",calendar:"Exact calendar periods only",allVisible:"Any visible coverage",strict:"At least 99% mapped"};
 const palette=["#e6eafa","#b4c7ff","#7293f6","#395aca","#152c78"],limits=[0,.01,.05,.15];
 const bin=x=>limits.filter(v=>x>v).length;
 const display=k=>k.replace(" County","");
 const f=ph.filing;
 by("oReceipt").innerHTML=`<p class="eyebrow">2024 · EIN 24-0795959</p><h3>Community benefit, net of offsets</h3>
   ${pair("Reported cost",toMoney(f.cost))}${pair("Less offsetting revenue",toMoney(f.offset))}
   ${pair("Net community benefit",toMoney(f.benefit))}${pair("Financial assistance included",toMoney(f.assistance))}
   <a href="${esc(f.url)}">Review the original tax return ↗</a>`;
 by("oCSV").href="../data/origins/"+data.id+"/comparisons.csv";
 for(const key of ["390006","390270","390003","390048","391300","390337","390332"])provider.add(new Option(data.examples[key].name+" · "+key,key));
 if(Object.hasOwn(data.examples,url.get("ccn")))provider.value=url.get("ccn");
 function compareProviders(k){
   const a=data.examples["390006"],b=data.examples["390270"];
   const rows=[["Hospital county",a.home.values[k],b.home.values[k]],...Object.keys(a.methods).map(id=>
     [methods[id],a.methods[id].values[k],b.methods[id].values[k]])];
   const gap=([_,x,y])=>Math.abs(x-y).toFixed(2);
   by("oGap").textContent=`${labels[k]} differs by ${gap(rows[0])} percentage points between Montour and Luzerne counties. Weighting by published discharges gives ${pct(rows[1][1])} for Danville and ${pct(rows[1][2])} for Wyoming Valley, a gap of ${gap(rows[1])} points.`;
   by("oPairs").innerHTML=rows.map(([name,x,y])=>pair(name,`Danville ${pct(x)} · Wyoming Valley ${pct(y)}`)).join("");
 }
 for(const el of by("oDuo").querySelectorAll("[data-key]"))el.onclick=e=>{
   if(e.ctrlKey||e.shiftKey||e.altKey||e.metaKey)return;
   e.preventDefault();provider.value=el.dataset.key;draw();provider.focus({preventScroll:true});
   by("geisinger").scrollIntoView({block:"start"});
 };
 function draw(){
   const key=provider.value,g=data.examples[key],m=g.methods.cases,dist=m.distribution,k=metric.selectedIndex;
   compareProviders(k);
   by("oLink").href="origins.html?ccn="+key+"#geisinger";
   by("oScore").innerHTML=stats(display(g.home.county)+" County",pct(g.home.values[k]),labels[k]+" · hospital location")+
    stats("By patient origin",pct(m.values[k]),pp(m.values[k]-g.home.values[k])+" percentage points")+
    stats("From hospital county",percent(m.homeShare),"Of mapped discharges")+
    stats("Visible discharges",fmt(g.visible),fmt(g.hidden)+" ZIP counts withheld");
   const indexed=Object.fromEntries(dist.map(v=>[v.fips,v]));
   const current=key=>indexed[key]?.share||0;
   function hover(fips){
     const target=indexed[fips],name=by("paMap").querySelector('[data-fips="'+fips+'"]')?.dataset.name||target?.county;
     by("oHint").textContent=(name||"")+" · "+(target?sh(target.share)+" of mapped discharges · "+labels[k]+" "+pct(target.values[k]):"No mapped discharges in the visible counts");
     for(const node of by("geisinger").querySelectorAll("[data-fips]"))node.classList.toggle("picked",node.dataset.fips===fips);
   }
   const ids=Object.keys(data.map).sort((a,b)=>Number(a===g.home.fips)-Number(b===g.home.fips));
   by("paMap").innerHTML=`<svg viewBox="0 0 622 405" aria-label="Pennsylvania. Share of mapped discharges by estimated county. Full values follow below." role="group">${ids.map(id=>{
     const name=indexed[id]?.county||data.names[id];
     return `<path data-fips="${id}" data-name="${esc(name)}" d="${data.map[id]}" class="${id===g.home.fips?"home":""}" fill="${palette[bin(current(id))]}" fill-rule="evenodd"><title>${esc(name)} · ${current(id)?sh(current(id)):"No visible share"}</title></path>`
   }).join("")}</svg>`;
   by("oLegend").innerHTML=palette.map((p,i)=>`<span><i style="background:${p}"></i>${["None mapped","Up to 1%","1–5%","5–15%","Over 15%"][i]}</span>`).join("")+'<span><i class="marker"></i>Hospital county</span>';
   by("oList").innerHTML=dist.slice(0,6).map(v=>`<button data-fips="${v.fips}"><span>${esc(display(v.county))}, ${v.state}</span><b>${sh(v.share)}</b><i style="width:${v.share/dist[0].share*100}%"></i></button>`).join("");
   by("oCoverage").textContent=`${fmt(g.cells-g.hidden)} published ZIP counts. ${percent(m.coverage)} of their discharges map to a county with all three measures. The map shows Pennsylvania. The calculations include all mapped states.`;
   by("oReport").href="profile.html?ccn="+key+"&report="+g.report;
   by("oAll").innerHTML=dist.map(r=>pair(r.county+", "+r.state,sh(r.share)+" of discharges · "+pct(r.values[k])+" "+labels[k].toLowerCase())).join("");
   by("oSensitivity").innerHTML=Object.entries(g.methods).map(([id,v])=>pair(methods[id],v?pct(v.values[k])+" · "+percent(v.coverage)+" mapped":"No usable counties")).join("");
   for(const el of by("geisinger").querySelectorAll("[data-fips]")){
    el.onpointerenter=el.onfocus=el.onclick=()=>hover(el.dataset.fips);
   }
   hover(g.home.fips);
 }
 provider.onchange=metric.onchange=draw;draw();
 const test=by("oTest"),variable=by("oVariable");
 for(const [id,label] of Object.entries(methods))test.add(new Option(label,id));
 function model(){
   const k=variable.selectedIndex,t=data.models[test.value],r=t.estimates[k],z=r.difference;
   const entries=[data.original[k],r.home,r.origin,z];
   const scale=Math.ceil(Math.max(...entries.map(v=>Math.max(Math.abs(v.lo),Math.abs(v.hi))))*2)/2;
   const position=x=>50+50*x/scale;
   by("oForest").innerHTML=entries.map((v,i)=>`<div class="oEstimate"><div class="line">
    <span>${["Original county study · 451","Hospital county · "+t.n,"Patient origins · "+t.n,"Change on same sample"][i]}</span>
    <b>${pp(v.beta,3)} <small>[${pp(v.lo)}, ${pp(v.hi)}]</small></b></div>
    <div class="oRail"><i style="left:${position(v.lo)}%;width:${position(v.hi)-position(v.lo)}%"></i><em style="left:${position(v.beta)}%"></em></div></div>`).join("")+
    `<div class="line small"><span>−${scale}</span><span>0</span><span>+${scale}</span></div>`;
   by("oResult").innerHTML=`<div class="eyebrow">${t.n} hospitals · ${t.groups} clusters</div>
    <h3>${esc(labels[k])} and community benefit</h3>
    <p>For a ${r.step}-point increase in the area rate, the estimated difference in benefit share moves from ${pp(r.home.beta,3)} to ${pp(r.origin.beta,3)} percentage points.</p>
    <p>${z.lo<=0&&z.hi>=0?"The interval for that change includes zero.":"This interval excludes zero before adjustment for exploring multiple comparisons."} The adjusted p-value for the change is ${z.acrossTests.toFixed(3)} across all 30 contrasts.</p>
    <p class="small">The gray reference uses the original 451 hospitals. The other estimates use exactly the same ${t.n} hospitals within this test. The benefit dollars stay fixed.</p>`;
 }
 test.onchange=variable.onchange=model;model();
 const chooser=by("oHospital");
 for(const v of [...data.comparisons].sort((a,b)=>a.hospital.localeCompare(b.hospital)))chooser.add(new Option(v.state+" · "+v.hospital+" · "+v.ccn,v.ccn));
 chooser.value="390332";
 function local(){
   const v=data.comparisons.find(d=>d.ccn===chooser.value);
   by("oLocal").innerHTML=`<p>${esc(v.reason)} · ${v.begin} to ${v.end} · <a href="mission.html?filing=${v.oid}#facilities">Community benefit ${pct(v.benefit)}</a></p>
     ${labels.map((a,k)=>pair(a,pct(v.home[k])+" → "+(v.origin?pct(v.origin[k]):"Unavailable"))).join("")}
     <p class="small">${fmt(v.visible)} visible discharges · ${fmt(v.hidden)} hidden ZIP counts · ${v.mapped?percent(v.mapped/v.visible):"—"} mapped. This lookup always uses published discharges.</p>`;
 }
 chooser.onchange=local;local();

 const parent=by("oParent");
 for(const r of hr.parents.filter(p=>p.active))parent.add(new Option(r.name+" · "+r.id,r.id));
 parent.value="DSH390006";
 function inspectParent(){
   const item=hr.parents.find(r=>r.id===parent.value),locs=new Map();
   for(const r of hr.sites.filter(r=>r.active&&r.parent===item.id))locs.set(r.address_key,(locs.get(r.address_key)||0)+1);
   by("o340").innerHTML=pair("Participating child registrations",item.active_children)+pair("Normalized address labels",item.addresses)+pair("Distinct ZIPs",item.zips)+
    (locs.size?`<details><summary>Registrations by street and city</summary>${[...locs].sort((a,b)=>b[1]-a[1]).map(([a,n])=>pair(a,n)).join("")}</details>`:"")+
    `<p class="small"><a href="${esc(hr.source.url)}">HRSA daily export ↗</a> · ${hr.as_of} · Row ${fmt(item.record)}. We group address labels without suites or ZIPs. These labels do not verify separate properties.</p>`;
 }
 parent.onchange=inspectParent;inspectParent();
 function state(){
   const a=ph.rows.find(v=>v.year===+by("oPA").value);
   by("oState").innerHTML=`<div class="auditBand"><div>CMS patient-service margin<b>${pct(a.cms_margin)}</b></div>
    <div>PHC4 operating margin<b>${pct(a.phc4_operating)}</b></div><div>Audit including other operations<b>${pct(a.audit_operating_margin)}</b></div></div>
    <p>The audit’s patient revenue of ${toMoney(a.audit_net)} less ${toMoney(a.audit_expenses)} of operating expenses gives ${pct(a.audit_patient_margin)} of patient revenue. That reproduces the PHC4 percentage to two decimals. The all-operating calculation includes additional revenue. This numerical agreement cannot establish how PHC4 classified each entry.</p>
    <div class="pLinks"><a href="profile.html?ccn=391306&amp;report=${a.report}">CMS ${a.report}</a><a href="${esc(a.url)}#page=${a.margin_page}">PHC4 FY ${a.phc4_year} ↗</a><a href="${esc(a.audit_url)}#page=${a.audit_page}">Audit schedule ↗</a></div>`;
 }
 by("oPA").onchange=state;state();
 by("oHold").innerHTML=`<p>PHC4 footnote 1 points to reporting periods that end before June 30. The available CMS candidates below end June 30. A common file year alone cannot establish a common period.</p>`+
   ph.unmatched.map(a=>pair(a.name+" · PHC4 FY "+a.phc4_year,"CMS "+a.report+" · "+a.begin+" to "+a.end)).join("");
})();
