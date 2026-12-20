"use strict";
const study=window.MOC_STUDY;
if(!study||study.inputs.atlas!==R.id)throw Error("The study needs the selected atlas");
const fx=n=>n==null?"—":(n<0?"−":"")+Math.abs(n).toFixed(2);
const signed=n=>n==null?"—":(n>0?"+":"")+fx(n);
const pv=n=>n==null?"Withheld":n<.001?"&lt;0.001":n.toFixed(3);
const fact=(label,value)=>'<div class="line fact"><span>'+label+'</span><strong>'+value+'</strong></div>';
const ci=m=>fx(m.lo)+" to "+fx(m.hi);
const xs={shared:"Shared role vs. name seen once",pay:"Twice the CEO compensation",margin:"5 points higher margin",related:"Any related pay vs. none"};
const ys={benefit:"Community benefit / expenses",assistance:"Assistance / net benefit",readmission:"30-day readmission",mortality:"30-day mortality",margin:"Patient-service margin"};
const checks={history:"With preceding report",confirmed:"With separate CMS confirmation",split:"Same payer breakdown",clipped:"Limit extremes to 1st and 99th percentiles"};
function state(key,val){
 const params=new URLSearchParams(location.search);
 params.set(key,val);
 try{history.replaceState(null,"","?"+params+location.hash)}catch{}
}
function forest(key){
 for(const b of document.querySelectorAll("[data-x]"))b.setAttribute("aria-pressed",String(b.dataset.x===key));
 const shared=key==="shared";
 const estimates=study.models.followup.filter(r=>r.x===key);
 const titles=["Hospital size, type, rural status and region","Also account for "+(shared?"CEO pay":"the shared role")+" and recorded system affiliation","Also account for the prior year’s margin"];
 const step=shared?5:2;
 const lower=Math.floor(Math.min(0,...estimates.map(r=>r.lo))/step)*step;
 const upper=Math.ceil(Math.max(0,...estimates.map(r=>r.hi))/step)*step;
 const pos=v=>(v-lower)*100/(upper-lower);
 const ticks=[];
 for(let v=lower;v<=upper;v+=step)ticks.push('<span style="left:'+pos(v)+'%">'+(v>0?"+":"")+v+'</span>');
 by("contrast").textContent="Estimated difference in patient-service margin, in percentage points, "+(shared?"for a shared role compared with a name seen once.":"per doubling of CEO compensation.");
 by("forest").innerHTML=estimates.map((r,i)=>'<div class="forest-line '+(i===2?"final-step":"")+'">'+
   '<div>'+titles[i]+'</div><div class="track" aria-hidden="true" style="--lo:'+pos(r.lo)+'%;--hi:'+(100-pos(r.hi))+'%;--at:'+pos(r.beta)+'%;--zero:'+pos(0)+'%"><i></i><b></b></div>'+
   '<div class="estimate"><b>'+signed(r.beta)+'</b><small>95% CI &nbsp; '+ci(r)+'</small></div></div>').join("")+
   '<div class="forest-line axis" aria-hidden="true"><span></span><div class="ticks">'+ticks.join("")+'</div></div>';
 const last=estimates.at(-1);
 by("meaning").innerHTML='<strong>With prior margin included, the difference is '+signed(last.beta)+' points.</strong> The interval includes zero. These estimates compare hospitals with different histories. We have no leadership start dates and cannot infer an effect of changing '+(shared?"leadership.":"pay.")+' All three estimates use the same '+last.n+' hospitals in '+last.g+' connected groups.';
}
function drawFamily(key){
 for(const b of document.querySelectorAll("[data-family]"))b.setAttribute("aria-pressed",String(b.dataset.family===key));
 const tests=study.models[key];
 by("models").innerHTML='<p class="small">'+tests.filter(r=>r.adj!=null&&r.adj<.05).length+' of '+tests.length+' below 0.05 after adjustment in this family. Differences are percentage points.</p>'+
 '<div class="result-row header"><span>Comparison and outcome</span><span>Hospitals</span><span>Estimate · 95% interval</span><span>Holm p</span></div>'+
 tests.map(r=>{
   const groups=r.groups?.map((g,i)=>(i?(r.x==="shared"?"Shared role":"Related pay"):(r.x==="shared"?"Name seen once":"No related pay"))+' · '+g.n+' hospitals, mean '+fx(g.mean)+'%').join("<br>");
   const rows=r.checks.map(z=>fact(checks[z.mode]+' · '+z.n,z.reason||signed(z.beta)+' ('+ci(z)+')')).join("");
   const detail=r.reason?esc(r.reason):
    '<p>'+r.n+' hospitals in '+r.g+' connected groups. The largest group has '+r.largest+' observations.</p>'+
    (groups?'<p>'+groups+'</p>':"")+
    fact("Unadjusted difference",signed(r.raw))+fact("After hospital controls",signed(r.beta))+
    fact("Cluster-robust standard error",fx(r.se))+fact("Two-sided p before correction",pv(r.p))+
    fact("Holm-adjusted p",pv(r.adj))+
    '<p><strong>Sensitivity checks</strong> · estimate and 95% interval</p>'+rows+
    '<p>Omitting one connected group at a time produced estimates from '+signed(r.omit_min)+' to '+signed(r.omit_max)+' points across '+r.omissions+' runs.</p>';
   return '<details><summary class="result-row"><strong>'+xs[r.x]+'<small>'+ys[r.y]+'</small></strong>'+
    '<span class="sample-n">'+r.n+'</span><span>'+signed(r.beta)+'<small>'+ci(r)+'</small></span><span class="'+(r.adj!=null&&r.adj<.05?'sig':'')+'">p '+pv(r.adj)+'<small>'+(r.reason?'Insufficient data':r.adj<.05?'Below threshold':'Above threshold')+'</small></span></summary>'+
    '<div class="receipt">'+detail+'</div></details>';
 }).join("");
}
for(const b of document.querySelectorAll("[data-x]"))b.onclick=()=>{forest(b.dataset.x);state("focus",b.dataset.x)};
for(const b of document.querySelectorAll("[data-family]"))b.onclick=()=>{drawFamily(b.dataset.family);state("family",b.dataset.family)};
forest(url.get("focus")==="pay"?"pay":"shared");
drawFamily(url.get("family")==="secondary"?"secondary":"primary");
const stats=study.stats, ls=study.leadership.stats;
by("funnel").innerHTML=[[stats.pairs,"Single-facility pairs"],[stats.n,"After ownership and size checks"],[stats.pay,"Positive reconciled CEO pay"],[stats.shared+stats.other,"Classifiable leadership roles"]]
 .map(([n,k])=>'<div class="tile"><b>'+n+'</b><span>'+k+'</span></div>').join("");
by("limits").textContent="The comparison includes "+stats.shared+" hospitals reporting a shared role and "+stats.other+" with a name seen once. Missing pay, ambiguous roles and unavailable patient outcomes reduce coverage. These results describe selected nonprofit filings.";
const rows=[...study.rows].sort((a,b)=>a.hospital.localeCompare(b.hospital));
const accepted=r=>r.eligible&&r.shared!=null;
const subset={shared:r=>accepted(r)&&r.shared,unique:r=>accepted(r)&&!r.shared,history:r=>accepted(r)&&r.prior_ok,
 readmission:r=>accepted(r)&&r.readmission!=null,mortality:r=>accepted(r)&&r.mortality!=null,excluded:r=>!r.eligible};
const choice=by("hospital");
function observe(){
 const r=rows.find(r=>r.ccn===choice.value);
 state("ccn",choice.value);
 if(!r){by("observation").innerHTML="<p>Try another name or sample.</p>";return}
 const role=study.leadership.by_filing[r.oid];
 const clinic=k=>fact(ys[k],r[k]==null?esc(r[k+"_status"]):fx(r[k])+"% · "+fmt(r[k+"_denominator"])+" cases");
 const label=r.shared==null?"Unclassified":r.shared?"Shared reporting on "+role.component_eins+" EINs":"Name seen once";
 by("observation").innerHTML='<div class="tile"><div class="line"><h3>'+esc(r.hospital)+' · '+esc(r.state)+'</h3><span class="tag">'+esc(r.eligible?label:r.reason)+'</span></div>'+
 '<p>CCN '+esc(r.ccn)+' · '+r.begin+' to '+r.end+' · '+(r.beds?fmt(r.beds)+' beds':'Bed count unavailable')+'</p>'+
 (r.eligible?"":'<p class="note">Excluded from every model. Figures below are source observations.</p>')+
 '<div class="pair"><div>'+fact("Combined CEO pay",r.pay?"$"+fmt(r.pay):"No positive match")+
 fact("Patient-service margin",fx(r.margin)+"%")+fact("Preceding margin",r.prior_ok?fx(r.prior_margin)+"%":"No qualifying history")+'</div><div>'+
 fact("Community benefit / expenses",fx(r.benefit)+"%")+clinic("readmission")+clinic("mortality")+'</div></div>'+
 '<p class="small">FY 2024 report '+r.report+' · '+esc(r.oid)+' · CMS readmission / mortality data rows '+(r.readmission_record||"—")+' / '+(r.mortality_record||"—")+'</p>'+
 '<div class="toolbar"><a href="history.html?ccn='+r.ccn+'">Provider history →</a><a href="mission.html?filing='+r.oid+'#role">Compensation evidence →</a>'+
 '<a href="index.html?year=2024&amp;state='+r.state+'&amp;type='+r.kind+'&amp;q='+r.ccn+'#hospitals">Financial report →</a></div></div>';
}
function filter(prefer){
 const key=by("subset").value,q=by("search").value.trim().toUpperCase();
 const filtered=rows.filter(r=>(!key||subset[key](r))&&(!q||r.ccn.includes(q)||r.state===q||r.hospital.toUpperCase().includes(q)));
 choice.replaceChildren(...filtered.map(r=>new Option(r.ccn+" · "+r.hospital,r.ccn)));
 if(filtered.some(r=>r.ccn===prefer))choice.value=prefer;
 choice.disabled=!filtered.length;
 by("found").textContent=filtered.length+" hospitals";
 observe();
}
choice.onchange=observe;
by("search").oninput=by("subset").onchange=()=>filter();
filter(url.get("ccn")||"380060");
by("methods").innerHTML='<p>Of '+ls.n+' comparable returns with a reconciled role, '+ls.repeat+' had a recurring name. Matching a positive total and the five pooled compensation components left '+ls.components+' returns in '+ls.component_groups+' groups. Requiring the same breakdown by payer left '+ls.same_split+'. None of these counts sums compensation across returns.</p>'+
 '<p>We excluded one hospital with an ownership event in its report and one with missing beds. The separate outcome filters also exclude changes during a clinical window. Blank or flagged CMS rates remain unavailable.</p>'+
 Object.entries(stats.clinical).map(([k,counts])=>'<h3>'+ys[k]+'</h3>'+Object.entries(counts).map(([c,n])=>fact(c,n)).join("")).join("")+
 '<p>Each hospital counts once. Regressions control for log bed count, critical access status, rural status and region. Observations sharing a reported 2023 system or recurring executive name are grouped together for uncertainty estimates. System records are incomplete. Hospital resources, market and payer mix can affect the results.</p>'+
 '<p>The follow-up uses hospitals with a preceding full report, matching normalized name and street, adjacent dates and no recorded transaction across the two periods. It accounts for the presence of a historical system link, which cannot identify every affiliation. These additional models were chosen after the initial tests.</p>';
