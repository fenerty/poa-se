"use strict";
const M=window.MOC_MISSION;
if(!M||M.inputs.finance!==R.id){
  by("main").innerHTML='<h1>Evidence needs a rebuild</h1><a href="../docs/mission.md">Check the finance and mission releases</a>';
  throw Error("Missing or stale mission release");
}
const S=M.stats, $=v=>v==null?"Unreported":(v<0?"−$":"$")+fmt(Math.abs(v));
const ein=v=>v.slice(0,2)+"-"+v.slice(2);
const text=s=>String(s||"").toUpperCase().replace(/[^A-Z0-9]/g,"");
const head=(a,b)=>'<div class="line datum"><span>'+a+'</span><strong>'+b+'</strong></div>';
const more=(title,html)=>'<details><summary>'+title+'</summary><div class="receipt">'+html+'</div></details>';
const nccs=k=>M.inputs.nonprofit.editions.find(e=>e.id===k);
const table=(num,lbl)=>'<div class="tile"><b>'+fmt(num)+'</b><span>'+lbl+'</span></div>';
const directory=new Map(M.filings.map(f=>[f.oid,{...f,sites:[],networks:new Set()}]));
const network=new Map(), reverse=new Map();
for(const row of M.sites){
  const file=directory.get(row.oid);
  if(!file)continue;
  file.sites.push(row);
  if(!row.ccn)continue;
  if(!reverse.has(row.ccn))reverse.set(row.ccn,new Set());
  reverse.get(row.ccn).add(file.oid);
  for(const [id,name] of M.systems[row.ccn]||[]){
    file.networks.add(id);
    if(!network.has(id))network.set(id,{id,name,reports:new Set(),returns:new Set()});
    network.get(id).reports.add(row.ccn);
    network.get(id).returns.add(file.oid);
  }
}
const system=by("sys");
for(const g of [...network.values()].sort((a,b)=>a.name.localeCompare(b.name))){
  system.add(new Option(g.name+" · "+g.returns.size,g.id));
}
const filings=[...directory.values()];
for(const f of filings){
  f.pay=M.pay.by_filing[f.oid];
  f.tokens=[f.oid,f.filer,f.ein,...f.sites.flatMap(s=>[s.name,s.city,s.ccn,s.identity_ccn,
    ...s.proof.filter(r=>r.source==="NPPES"&&r.use!=="conflict").map(r=>r.npi)]),
    ...[...f.networks].flatMap(id=>[id,network.get(id).name])].map(text);
  if(f.oid===M.lancaster.object_id)f.tokens.push(text(M.lancaster.parent),M.lancaster.parent_ein);
}
const toSystem=([id,name])=>'<a href="?system='+encodeURIComponent(id)+'">'+esc(name)+'</a>';
const supported=s=>["both","street","name"].includes(s.qies);
const exception=s=>s.ccn&&s.rule!=="direct"&&!supported(s);
const titleNames={matched:"Matched",review:"Review",unmatched:"No match"};
function siteCard(s){
  const p=s.ccn?M.providers[s.options[0]]:null;
  const links=M.systems[s.ccn]||[];
  const name=esc(s.name||"Unnamed facility");
  const city=esc([s.city,s.state,s.zip].filter(Boolean).join(" "));
  let line='<p class="small">'+esc(s.address)+' · '+city+'</p>';
  if(p){
    line+='<div class="hop"><span>CMS hospital</span> <b>CCN '+s.ccn+'</b> · '+esc(p.name)+'</div>';
    line+='<div class="hop"><span>2023 system</span> '+(links.length?links.map(toSystem).join(" · "):"No named system in the extract")+'</div>';
    line+=head("Patient service income",$(p.service))+head("Overall net income",$(p.net))+'<p class="small">Atlas cohort · '+esc(p.disposition)+'</p>';
    if(["STH","CAH"].includes(p.kind)&&p.disposition!=="Outside 50 states and DC"){
      line+='<a href="index.html?year=2024&amp;state='+p.state+'&amp;type='+p.kind+'&amp;q='+p.ccn+
        (p.disposition==="Included"?"":"&amp;show=out")+'#hospitals">Open financial report ↗</a>';
    }
    const shared=reverse.get(s.ccn).size;
    if(shared>1)line+='<p><a href="?ccn='+s.ccn+'">'+shared+' returns link to this CCN</a>. Check revisions and overlapping filers before comparing amounts.</p>';
  }else if(s.identity_ccn){
    line+='<div class="hop"><span>Candidate</span> CCN '+esc(s.identity_ccn)+' · '+(s.provisional?"Preliminary FY 2025 record":esc(s.gate))+'</div>';
    line+='<p class="small">'+(s.provisional?"Dates and street agree with a raw CMS report. ":"")+'Excluded from financial and system comparisons.</p>';
    if(s.review)line+='<p>'+esc(s.review.note)+' <a href="'+esc(s.review.url)+'">Read the disclosure ↗</a></p>';
  }else{
    line+='<p>'+ (s.begin>="2024-10-01"?"The matching CMS fiscal year is outside this release. ":
      s.status==="review"?"Name, address or date evidence is incomplete or ambiguous. ":"No qualifying location and identity match. ")+'No provider number assigned.</p>';
  }
  let proof='<p>Part V · data record '+fmt(s.record)+' · '+esc(s.listing)+' · '+esc(s.license||"License not supplied")+'</p>';
  if(p)proof+='<p>'+esc(s.evidence)+'. '+(p.zip.slice(0,5)!==s.zip.slice(0,5)?"The report ZIP differs. The cities agree.":"")+'</p>';
  if(s.gate)proof+='<p>'+esc(s.gate)+'.</p>';
  if(s.provisional){
    const r=s.provisional;
    proof+='<p>CMS FY 2025 · preliminary report '+esc(r.report)+' · '+r.begin+' to '+r.end+' · RPT row '+fmt(+r.record)+' · status '+esc(r.status)+'<br>'+esc(r.name+' · '+r.address+' · '+r.city+' '+r.state+' '+r.zip)+'<br>S-2 name and address · ALPHA records '+fmt(+r.name_record)+' and '+fmt(+r.address_record)+'</p>';
  }
  if(!p&&s.options.length)proof+='<p>Other records considered for review. No financial link was accepted.</p>';
  for(const i of s.options){
    const v=M.providers[i];
    proof+='<p><b>'+esc(v.ccn+" · "+v.name)+'</b><br>'+esc([v.address,v.city,v.state,v.zip].join(" "))+'<br>'+
      (v.basis==="cost"?'CMS FY 2024 · '+v.begin+' to '+v.end+' · report '+esc(v.report):"CMS directory · November 2026")+
      ' · record '+fmt(v.record)+'</p>';
  }
  for(const r of s.proof){
    const registry=r.source==="NPPES",label=r.source.startsWith("cms-hgi")?"CMS hospital directory":r.source;
    const type={validation:"Provider check · "+({both:"name and street",name:"name",street:"street",outside:"outside period",inconclusive:"inconclusive"}[s.qies]||"unknown"),registry:"Later registry check",identity:"In-period identity",alias:"Registry alias",location:"In-period location",conflict:"Different candidate"}[r.use];
    proof+='<p class="proof"><b>'+type+' · '+esc(label)+' · '+esc(r.as_of)+'</b><br>'+
      esc(r.ccn+' · '+r.name)+'<br>'+esc([r.address,r.address2,r.city,r.state,r.zip].filter(Boolean).join(" "))+
      (r.npi?'<br>NPI '+esc(r.npi)+' · '+esc(r.npi_role)+' · '+esc(r.name_kind.toUpperCase())+
        (+r.shared_ccns>1?" · shared across CCNs":"")+'<br>Enrollment '+esc(r.enrollment_id)+' · PECOS row '+fmt(+r.enrollment_record):"")+
      (registry?'<br>Registry row '+fmt(+r.npi_record)+(r.name_created?' · other name row '+fmt(+r.source_record)+' · added '+esc(r.name_created):' · updated '+esc(r.updated))+
        (r.additional_record?' · additional NPI row '+fmt(+r.additional_record):""):!r.npi?" · row "+fmt(+r.source_record):"")+'</p>';
  }
  const events=window.MOC_STUDY?.inputs.mission===M.id?MOC_STUDY.overlaps[s.record]:null;
  if(events)line+='<p class="note"><strong>Transaction in this reporting period</strong><br>'+
    events.map(e=>esc(e.date+' · '+e.kind+' · CMS row '+e.record)).join('<br>')+
    '<br>The matching report identifies a provider. Ownership across the full period is uncertain. Excluded from the Research Lab models.</p>';
  if(p)line+='<p><a href="history.html?ccn='+s.ccn+'">Trace names and ownership ↗</a></p>';
  if(exception(s))line+='<p class="note">The separate December 2024 CMS check was '+(s.qies==="absent"?"missing this CCN":"inconclusive")+'. Inspect the underlying records before drawing conclusions.</p>';
  if(p&&s.rule!=="direct")proof+='<p>November 2026 directory check · '+esc(s.audit)+'. A later record cannot establish ownership.</p>';
  if(links.length)proof+='<p>Historical lead · '+esc(links[0][2])+' · '+esc(links[0][0])+'. The extract does not establish legal control.</p>';
  const tag=s.provisional?"FY 2025 preview":s.rule==="nppes"?"NPPES alias":p&&s.rule!=="direct"?"Dated match":titleNames[s.status];
  return '<section class="facility"><div class="line"><h3>'+name+'</h3><span class="tag '+(p?"":"pending")+'">'+tag+'</span></div>'+
    line+more("Inspect the identity evidence",proof)+'</section>';
}
function profile(f){
  const special=f.oid===M.lancaster.object_id,c=M.lancaster;
  const notes=M.notes[f.oid]||[];
  let context="";
  if(special){
    context='<section class="lineage"><h3>Who controls the filer?</h3><p>In Schedule H, Part VI, line 6, Lancaster General Hospital names <b>'+c.parent+'</b> (EIN '+ein(c.parent_ein)+') as its parent and <b>'+c.affiliate+'</b> as an affiliate. Schedule R confirms the parent’s EIN.</p>'+
      '<p>Both listed facilities report Pennsylvania license 120801. Only the Duke Street listing meets the exact CMS match rule. Both share the return’s total.</p></section>';
  }
  const parts=[["Financial assistance","assistance"],["Unreimbursed Medicaid","medicaid"],["Other means-tested programs","other_means_tested"],["Community health","community_health"],["Education","education"],["Subsidized services","subsidized"],["Research","research"],["Contributions","contributions"]];
  const incomes=parts.map(([k,j])=>head(k,$(f[j]))).join("");
  const role=f.pay.role;
  const study=window.MOC_STUDY?.inputs.mission===M.id?window.MOC_STUDY:null;
  const flags=study?.leadership.by_filing[f.oid];
  const sample=study?.rows.find(r=>r.oid===f.oid);
  const relatedRoles=flags?.components?Object.entries(study.leadership.by_filing).filter(([id,r])=>id!==f.oid&&r.component_cluster===flags.component_cluster):[];
  const leadership=flags?more("Check for shared leadership",
    '<p>'+(flags.components?'The same name, total and five compensation components appear on '+flags.component_eins+' distinct EINs. This suggests a shared role. Each return may report the same pay.':flags.repeat?'A name recurs without a full component match. Leadership is unclassified.':'This name appears once in the 563 qualifying returns. Other organizations may still share the role.')+'</p>'+
    relatedRoles.map(([id])=>'<p><a href="?filing='+id+'#role">'+esc(directory.get(id).filer)+'</a></p>').join("")+
    (sample?'<a href="study.html?ccn='+sample.ccn+'#sample">See this filing in the CEO study →</a>':'<a href="study.html">How I compared CEO pay →</a>')):"";
  const comp='<div id="role"><div class="minor part">CEO role · Calendar 2024</div>'+(role?
    head("Reportable from filer",$(role.org))+head("Reportable from related organizations",$(role.related))+
    head("Other compensation",$(role.other))+head("Combined for this role",$(role.total))+
    '<p class="small">'+(special?"CEO of LG Health. ":"")+'The role may span multiple organizations. '+(f.comparison==="Comparable"?"Included in the pay comparison.":"Outside the pay comparison.")+'</p>'+
    more("Reconcile Part VII and Schedule J",'<p>Part VII · '+esc(role.part_vii_id)+'<br>Schedule J · '+esc(role.schedule_j_id)+'</p>'+
    head("Schedule J total from filer",$(role.j_org))+head("Schedule J total from related organizations",$(role.j_related))+
    '<p>Schedule J includes other compensation. The two schedules reconcile to the same total. Count it once.</p>'+
    (special?'<p>Separately, Part IX line 5 reports '+$(c.part_ix_line_5)+' for current officers, directors, trustees and key employees in the fiscal year ending June 2025.</p>':"")):
    '<p class="small">'+esc(f.pay.status)+'. No amount assigned. This does not imply zero pay.</p>')+
    leadership+'<div class="toolbar"><a href="#pay">Compare CEO disclosures ↓</a><a href="transitions.html?ein='+f.ein+'#filers">See earlier years →</a></div></div>';
  const filingsAtEIN=filings.filter(g=>g.ein===f.ein&&g.oid!==f.oid);
  const versions=filingsAtEIN.length?'<p class="small">Other returns for this EIN · '+filingsAtEIN.map(g=>'<a href="?filing='+g.oid+'">'+g.submitted.slice(0,10)+(g.amended?" amendment":" original")+'</a>').join(" · ")+'</p>':"";
  const cluster=notes.length?more("Filer’s system disclosure · Part VI, line 6",
    '<p>First words of the selected disclosures. Read the linked return for context. A response can also describe no affiliation.</p>'+
    notes.map(([ref,words,n])=>'<p><b>'+esc(ref)+'</b> · data record '+fmt(n)+'<br>'+esc(words)+'…</p>').join("")+
    '<a href="'+esc(f.xml)+'">Read original XML ↗</a>'):'<p class="small">No separate Part VI line 6 text identified in the selected extract.</p>';
  const banner='<div class="banner file-banner"><div><p class="eyebrow">Filing organization · EIN '+ein(f.ein)+'</p><h2>'+esc(f.filer)+'</h2><p>'+f.starts+' to '+f.ends+' · '+(f.amended?"Amended":"Original")+(f.group_return?" group":"")+' return</p></div>'+
    '<div><p class="eyebrow">Net community benefit</p><h2>'+$(f.net)+'</h2><p>'+(f.expense_fraction==null?"Expense share unavailable":percent(f.expense_fraction)+" of total expenses")+'</p></div></div>';
  const identity= '<div class="line align" id="facilities"><h2>Hospital listings</h2><span class="small">'+f.listings+' listed · '+f.linked_ccns+' distinct matched CCNs</span></div>'+
    '<p class="small">A provider’s income belongs to its CMS reporting scope. The nonprofit’s benefit dollars stay with its filing.</p>';
  const benefits='<div class="minor">Schedule H · Part I</div>'+head("Gross expenditure",$(f.gross))+head("Direct offsets",$(f.offsets))+head("Net community benefit",$(f.net))+
    (f.gross!=null&&f.offsets!=null&&f.net!=null&&f.gross-f.offsets!==f.net?'<p class="note">Gross less offsets differs from the reported net by '+$(f.gross-f.offsets-f.net)+'. This return stays out of the comparison.</p>':'')+
    '<div class="minor part">Reported net components</div>'+incomes+
    '<p class="small">Blank fields remain unreported. Component sums can differ from the reported total.</p>'+
    (special?more("Filer revenue and expenses",head("Total revenue",$(c.revenue))+head("Total expenses",$(c.total_expenses))+head("Revenue less expenses",$(c.surplus))+
    '<p>Form 990 Part I and the hospital cost report have distinct accounting definitions. Their bottom lines are not interchangeable.</p>'):"")+comp;
  const evidence='<p class="small">Comparison status · '+esc(f.comparison)+'<br>Part I data record '+fmt(f.source_record)+' · '+esc(f.oid)+'</p>'+
    '<div class="line"><a href="'+esc(f.xml)+'">Original XML ↗</a><a href="tracker.html#nonprofit">Source evidence ↗</a></div>';
  const sequence=[["1","Form 990"],[f.listings,"Part V listings"],[f.linked_ccns,"Matched CCNs"],[f.networks.size,"2023 systems"]];
  const trail='<div class="trail" aria-label="Filing relationships">'+sequence.map(([n,k])=>'<div><strong>'+n+'</strong> '+k+'</div>').join("")+'</div>';
  return banner+trail+versions+context+'<div class="file-grid"><aside class="tile">'+benefits+'</aside><section>'+identity+
    (by("status").value==="exceptions"?[...f.sites].sort((a,b)=>Number(!!exception(b))-Number(!!exception(a))):f.sites).map(siteCard).join("")+cluster+evidence+'</section></div>';
}
let results=[],idx=0;
function update(preferred){
  const token=text(by("lookup").value),filter=by("status").value;
  const sys=network.get(system.value);
  results=filings.filter(f=>(!token||f.tokens.some(t=>t.includes(token)))&&(!sys||sys.returns.has(f.oid))&&
    (!filter||filter==="one"&&f.listings===1||filter==="many"&&f.listings>1||filter==="amended"&&f.amended||
      filter==="comparable"&&f.comparison==="Comparable"||filter==="pay"&&f.pay.role||filter==="related"&&f.pay.role?.related>0||
      f.sites.some(s=>s.status===filter||filter==="added"&&s.ccn&&s.rule!=="direct"||filter==="nppes"&&s.rule==="nppes"||
        filter==="exceptions"&&exception(s)||filter==="later"&&s.provisional||filter==="pending"&&s.identity_ccn&&!s.provisional)));
  const box=by("filing");
  box.replaceChildren(...results.map(f=>new Option(f.filer+" · "+ein(f.ein)+" · "+f.submitted.slice(0,10)+(f.amended?" · amended":""),f.oid)));
  idx=Math.max(0,results.findIndex(f=>f.oid===preferred));
  by("systemCard").innerHTML=sys?'<div class="note"><b>'+esc(sys.name)+'</b> · '+esc(sys.id)+' · 2023 extract. Across this release, '+sys.reports.size+' matched provider IDs connect to '+sys.returns.size+' distinct returns. The list includes only filings with at least one matched 2024 provider. It cannot establish the system’s total spending.</div>':"";
  if(sys){
    const members=[...sys.returns].map(id=>{
      const f=directory.get(id);
      const entities=f.sites.filter(s=>M.systems[s.ccn]?.some(v=>v[0]===sys.id));
      return '<div class="member"><a href="?system='+sys.id+'&amp;filing='+id+'">'+esc(f.filer)+' · '+ein(f.ein)+'</a><p class="small">'+
        esc(f.starts+' to '+f.ends+' · '+(f.amended?'Amended':'Original')+' · '+f.comparison)+'</p>'+
        entities.map(s=>'<div>'+esc(s.ccn+" · "+s.name)+'</div>').join("")+'</div>';
    }).join("");
    by("systemCard").insertAdjacentHTML("beforeend",more("See every matched return and hospital in this system",members));
  }
  draw();
}
function draw(){
  const f=results[idx];
  by("back").disabled=idx<=0;
  by("forward").disabled=idx+1>=results.length;
  by("filing").disabled=!f;
  by("found").textContent=f?(idx+1)+" of "+fmt(results.length)+" returns":"No returns";
  if(f)by("filing").value=f.oid;
  by("profile").innerHTML=f?profile(f):'<p class="note">No exact return in this selection. Try the organization or hospital name. NPI searches cover corroborating registry records only.</p>';
  const state=new URLSearchParams();
  if(f)state.set("filing",f.oid);
  if(system.value)state.set("system",system.value);
  if(by("status").value)state.set("status",by("status").value);
  if(by("lookup").value)state.set("q",by("lookup").value);
  try{history.replaceState(null,"","?"+state+location.hash)}catch{}
}
by("filing").onchange=e=>{idx=e.target.selectedIndex;draw()};
by("back").onclick=()=>{idx--;draw()};by("forward").onclick=()=>{idx++;draw()};
by("lookup").oninput=()=>update();
by("status").onchange=system.onchange=()=>update();
by("clear").onclick=()=>{by("lookup").value="";system.value="";by("status").value="";update(M.lancaster.object_id)};
system.value=url.get("system")||"";
by("lookup").value=url.get("ccn")||url.get("q")||"";
by("status").value=url.get("status")||"";
update(url.get("filing")||M.lancaster.object_id);
function compare(key){
  const cohort=S[key],net=cohort.net;
  by("all").setAttribute("aria-pressed",String(key==="all"));
  by("single").setAttribute("aria-pressed",String(key==="single"));
  const mix=[["Financial assistance",cohort.assistance,"#214cce"],["Unreimbursed Medicaid",cohort.medicaid,"#da4b20"],
    ["Remaining reported net",net-cohort.assistance-cohort.medicaid,"#788999"]];
  by("mix").innerHTML='<div class="line"><h3>'+fmt(cohort.n)+' qualifying filings</h3><span>'+$(net)+' in net benefits</span></div>'+
    '<div class="split">'+mix.map(([k,v,c])=>'<span style="background:'+c+';width:'+(100*v/net)+'%"></span>').join("")+'</div>'+
    mix.map(([k,v,c])=>head('<i style="background:'+c+'"></i> '+k,percent(v/net)+' · '+$(v))).join("");
}
by("all").onclick=()=>compare("all");by("single").onclick=()=>compare("single");compare("all");
const eligible=filings.filter(f=>f.comparison==="Comparable");
const uniqueGroup=eligible.filter(f=>f.sites.length===1&&f.sites[0].ccn);
const repeats=new Map();
for(const {ccn:id} of eligible.flatMap(f=>f.sites).filter(s=>s.ccn)){
  repeats.set(id,(repeats.get(id)||0)+1);
}
const pairs=uniqueGroup.map(f=>[f,M.providers[f.sites[0].options[0]]])
  .filter(([f,p])=>repeats.get(p.ccn)===1&&p.disposition==="Included"&&f.expense_fraction!=null);
function paired(){
  const field=by("sign").value,mode=by("confirmation").value;
  const subset=pairs.filter(([f])=>mode==="full"||(mode==="qies"?supported(f.sites[0]):f.sites[0].rule==="direct"));
  by("pairStats").innerHTML=[false,true].map(nonneg=>{
    const group=subset.filter(([f,p])=>(p[field]>=0)===nonneg);
    const mid=fetchValue=>{
      const values=group.map(([f])=>fetchValue(f)).sort((a,b)=>a-b);
      return percent((values[Math.floor((values.length-1)/2)]+values[Math.floor(values.length/2)])/2);
    };
    return '<div class="tile"><h3>'+(nonneg?"Break-even or positive":"Loss")+' · '+group.length+' hospitals</h3>'+
      head("Benefits / total expenses",mid(f=>f.expense_fraction))+
      head("Assistance / net benefits",mid(f=>f.assistance/f.net))+
      head("Medicaid / net benefits",mid(f=>f.medicaid/f.net))+'</div>';
  }).join("");
  by("studyNote").textContent="Separate matched sample of "+subset.length+" filings. The figures are medians, one observation per matched filing. We require one listing, a provider used only once across all qualifying filings, a reported expense share and an eligible CMS report. Differences may reflect hospital type, community need or other factors. This comparison cannot establish causation.";
}
by("sign").onchange=by("confirmation").onchange=paired;paired();
by("rules").innerHTML='<p>For each EIN and reporting period, retain a single filing or the sole explicit amendment. Exclude unresolved repeats, group returns, partial periods and durations outside 365–366 days. Require a facility listing, positive reported net benefits and explicit gross and offset amounts that reconcile to the dollar. Assistance and Medicaid must both be present, nonnegative and together no more than net benefits. Blanks are never zero-filled.</p><p>One exclusion reason per return, evaluated in that order. The dollar-weighted comparison does not require a hospital match. The single-listing view counts returns with one Part V record, which may represent more than one campus.</p>'+
  Object.entries(S.reasons).map(([k,v])=>head(esc(k),fmt(v))).join("");
const P=M.pay.stats,E=S.enrichment;
const cash=v=>"$"+v.toLocaleString("en-US",{minimumFractionDigits:Number.isInteger(v)?0:2});
const meter=(n,base,added=0)=>'<div class="meter" aria-hidden="true"><i style="width:'+100*n/base+'%"></i><i style="width:'+100*added/base+'%"></i></div>';
by("payIntro").textContent="Part VII and Schedule J reconcile for "+fmt(P.matched)+" of "+fmt(P.filings)+" hospital filings. Among the "+fmt(P.comparable)+" that qualify for the community benefit comparison, "+fmt(P.all.n)+" have one reconciled CEO role. A system can pay that role on behalf of several organizations.";
function payPanel(key){
  const a=P[key],skip=key==="no_repeats",single=key==="single";
  for(const b of document.querySelectorAll("[data-pay]"))b.setAttribute("aria-pressed",String(b.dataset.pay===key));
  const caption=skip?a.n+" retained after excluding "+P.all.repeated_name_filings+" filings with recurring names":
    a.n+" of "+fmt(single?P.comparable_single:P.comparable)+" qualifying filings";
  by("payResult").innerHTML='<div class="paygrid"><div><div class="minor">Median combined compensation</div>'+
    '<div class="figure">'+cash(a.median)+'</div><p>'+caption+'</p>'+
    head("25th percentile",cash(a.p25))+head("75th percentile",cash(a.p75))+'</div><div><h3>Who reported the pay?</h3>'+
    head("Positive related-organization pay",a.related_positive+" · "+percent(a.related_positive/a.n))+meter(a.related_positive,a.n)+
    head("Zero reportable pay from filer",a.org_zero+" · "+percent(a.org_zero/a.n))+meter(a.org_zero,a.n)+
    '<p class="small">The two groups overlap. Zero from the filer can coexist with pay from a related organization.</p></div></div>';
  if(!skip){
    const roles=eligible.filter(f=>f.pay.role&&(!single||f.listings===1));
    const band=(label,group)=>{
      const shares=group.map(f=>f.assistance/f.net).sort((a,b)=>a-b);
      const n=shares.length;
      return head(label+" · "+fmt(n)+" returns",n?percent((shares[Math.floor((n-1)/2)]+shares[Math.floor(n/2)])/2):"—");
    };
    by("payResult").insertAdjacentHTML("beforeend",'<h3>How much of net community benefit is financial assistance?</h3>'+
      '<p class="small">Median share within each compensation range. Ties at the cutoffs stay together. Hospital size and system structure can affect both measures. The differences do not establish cause.</p>'+
      band("At or below "+cash(a.p25),roles.filter(f=>f.pay.role.total<=a.p25))+
      band("Between the cutoffs",roles.filter(f=>f.pay.role.total>a.p25&&f.pay.role.total<a.p75))+
      band("At or above "+cash(a.p75),roles.filter(f=>f.pay.role.total>=a.p75)));
  }
}
by("payDetail").innerHTML=more("How the roles reconcile and why some are excluded",
  '<p>Require one explicit current CEO officer with the same name and title on both schedules. Check reportable pay from each source and other compensation against Schedule J. Combined compensation includes more than base pay. Return totals and pay can cover different periods. No hospital link is required.</p>'+
  '<p>Outcomes for all '+fmt(P.filings)+' filings before community benefit screening</p>'+
  Object.entries(P.reasons).map(([k,v])=>head(esc(k),fmt(v))).join("")+
  '<a href="../docs/pay.md">Methods and ten XML checks ↗</a>');
for(const b of document.querySelectorAll("[data-pay]"))b.onclick=()=>payPanel(b.dataset.pay);
payPanel("all");
by("lift").textContent=fmt(S.decisions.matched)+" of "+fmt(S.listings)+" linked to financial reports ↓";
by("progress").innerHTML='<div class="line"><h3>Listings linked to a same-period FY 2024 report</h3><b>'+percent(E.rules.direct/S.listings)+' → '+percent(S.decisions.matched/S.listings)+'</b></div>'+
  meter(E.rules.direct,S.listings,E.added)+head("Original name, street and period match",fmt(E.rules.direct))+
  head("Dated identity and same report street","+"+E.rules.address)+head("Dated identity and minor street variation","+"+E.rules.name)+
  head("NPPES alias and dated enrollment","+"+E.rules.nppes)+head("Total with a financial link",fmt(S.decisions.matched)+" / "+fmt(S.listings))+
  '<p>All '+fmt(E.added)+' additions retain both fiscal dates. Medicare enrollment and archived CMS directories supply most of the new identities. A registry name and location also agree on '+fmt(E.registry_added)+' additions, including the '+E.rules.nppes+' that needed an NPPES alias. These counts overlap.</p>'+
  '<div class="toolbar"><a href="?status=added#results">See new links</a><a href="?status=nppes#results">See alias matches</a><a href="?status=later#results">Inspect preliminary reports</a></div>';
const qa=E.validation;
const evidenceRate=a=>fmt(a.agree)+" of "+fmt(a.n)+" · "+percent(a.agree/a.n);
by("validation").innerHTML='<p>'+fmt(E.later)+' listings start outside the FY 2024 file. Of those, '+fmt(E.provisional)+' have dated identity evidence and a preliminary FY 2025 report with the same CCN, dates, city, state and street. They contribute no financial amounts here.</p>'+
  '<h3>Cross-check against a separate CMS file</h3>'+
  '<p>For the same CCN in the December 2024 Provider of Services file, we checked state, city and either the name or street. Missing or out-of-period evidence counts against agreement. This check was kept separate from matching.</p>'+
  head("Original links",evidenceRate(qa.direct))+head("New links",evidenceRate(qa.added))+
  '<p class="small">Agreement cannot tell us the true error rate. Among the additions, '+qa.added.both+' agree on both name and street, '+qa.added.street+' on street only and '+qa.added.name+' on name only. '+(qa.added.n-qa.added.agree)+' lack confirmation by this test. <a href="?status=exceptions#facilities">Review these exceptions ↗</a></p>'+
  more("How reliable are the new links?",'<p>In the November 2026 CMS directory, '+E.audit["same identity"]+' new matches have the same unique name, location and CCN. Another '+E.audit["same location"]+' agree on a unique CCN at that location. The remaining '+E.audit.inconclusive+' are inconclusive. '+E.held+' other candidates were held after review. Directory agreement cannot measure the true error rate.</p>'+
  '<p>'+fmt(M.inputs.npi.counts.shared_npis)+' NPIs appear under more than one CCN. A shared NPI cannot supply the alias that qualifies a new match. A CCN can cover several campuses.</p>'+
  '<p><a href="../docs/alias-audit.md">Review all alias candidates</a> · <a href="?filing=OID-202523179349302617#facilities">Ownership change example</a></p>'+
  '<h3>Why listings remain outside the financial comparison</h3>'+Object.entries(E.gates).map(([k,v])=>head(esc(k),fmt(v))).join(""));
by("counts").innerHTML='<div class="tiles">'+table(S.filings,"Returns in Part I")+table(S.listings,"Listings in Part V")+
  table(S.ccns,"Distinct matched CCNs")+table(S.systems,"Systems in matched paths")+'</div>'+
  '<p>Of '+fmt(S.listings)+' listings, '+fmt(S.decisions.matched)+' meet the financial linkage rules, '+fmt(S.decisions.review)+' have candidates for review and '+fmt(S.decisions.unmatched)+' have no qualifying candidate. One Part V listing has no Part I total in the extract.</p>'+
  '<p>'+fmt(S.linked)+' distinct returns have at least one matched provider. '+fmt(S.mapped)+' lead to a named system in the 2023 extract. Part VI responses from '+fmt(S.notes)+' returns provide separate evidence, including responses such as “N/A.”</p>';
