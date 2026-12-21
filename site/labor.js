"use strict";
(()=>{
 const d=window.MOC_LABOR;
 const src=Object.fromEntries(d.sources.map(s=>[s.id,s]));
 const linkTo=(key,label)=>'<a href="'+esc(src[key].url)+'">'+esc(label)+'</a>';
 for(const a of document.querySelectorAll("[data-ref]"))a.href=src[a.dataset.ref].url+(a.dataset.hash||"");
 const dollars=n=>n==null?"—":"$"+fmt(n);
 const million=(n,places=1)=>n==null?"—":"$"+(n/1e6).toFixed(places)+"M";
 const delta=(a,b)=>(b<a?"−":b>a?"+":"")+percent(Math.abs(b/a-1));
 const grid=(labels,rows,title)=>'<div class="iScroll" tabindex="0" role="region" aria-label="'+esc(title)+'"><table><thead><tr>'+
  labels.map(label=>'<th scope="col">'+label+'</th>').join("")+'</tr></thead><tbody>'+
  rows.map(row=>'<tr><th scope="row">'+row[0]+'</th>'+row.slice(1).map(v=>'<td>'+v+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
 const report=r=>'<a href="profile.html?ccn='+r.ccn+'&amp;report='+r.report+'#profileDetail">'+r.report+'</a>';
 const records=(rows,old=false)=>'<p class="iSmall">Dashes mark missing values. Row numbers start at one in the linked CMS archive. IV and V use column 1. II uses line 11, column 2.</p>'+
  grid(["Provider / CMS report","Dates / days","Profile field","IV · 24<br>Benefits","V · 1<br>Contract","II · 11<br>Contract","G-3 · 3<br>Net revenue","CMS file<br>RPT / ALPHA"],rows.map(r=>[
   esc(r.name)+'<small>'+r.ccn+' · '+(old?r.report:report(r))+'</small>',r.begin+'<br>'+r.end+' · '+r.days,
   r.source?linkTo(r.source,r.prism==null?"Blank":dollars(r.prism)):"No profile check",
   ...["benefits","contract","wage","net"].map(k=>dollars(r[k])+'<small>'+(r[k+"_row"]?"row "+fmt(r[k+"_row"]):"")+'</small>'),
   linkTo((old?"nber-hcris-":"hcris-")+r.file,"FY"+r.file)+'<small>'+fmt(r.rpt)+' / '+fmt(r.alpha)+'</small>']),"Original cost reports, dollar values and worksheet rows");
 const names={"390006":"Danville","390270":"Wyoming Valley","390001":"Community Medical Center","390048":"Lewistown","390003":"Bloomsburg","393047":"Encompass rehabilitation"};
 const profileSelect=by("provider");
 profileSelect.innerHTML='<option value="">All six providers</option>'+Object.entries(names).map(([c,n])=>'<option value="'+c+'">'+n+' · '+c+'</option>').join("");
 function compare(){
  const c=profileSelect.value;
  const rows=c?d.profiles.filter(r=>r.ccn===c&&r.year>=2021):d.trend;
  const a=rows[1],b=rows[3],max=Math.max(...[a,b].flatMap(r=>[r.benefits,r.contract]));
  by("change").innerHTML=["benefits","contract"].map((k,i)=>
   '<div class="lMetric '+(i?"lContract":"")+'"><div><b>'+(i?"Direct care contract labor":"Core benefits")+'</b><strong>'+delta(a[k],b[k])+'</strong></div>'+
   [a,b].map(r=>'<div class="lBar"><span>'+r.year+'</span><div><i style="width:'+(r[k]/max*100)+'%"></i></div><b>'+million(r[k],c?2:1)+'</b></div>').join("")+'</div>').join("");
  by("years").innerHTML=grid(["FY","Benefits","Contract labor","Share of net revenue¹"],rows.map(r=>[c?report(r)+" · "+r.year:r.year,dollars(r.benefits),dollars(r.contract),percent(r.contract/r.net)]),"July to June reports")+
   '<p>¹ Direct care contract labor divided by net patient revenue. The full series shows how the choice of starting year affects the comparison.</p>';
 }
 profileSelect.onchange=compare;
 compare();
 const [start,end]=d.trend.filter(r=>[2022,2024].includes(r.year));
 by("crosscheck").innerHTML=grid(["S-3","2022","2024","Change"],[["Part V","contract"],["Part II","wage"]].map(([name,k])=>[name,million(start[k]),million(end[k]),delta(start[k],end[k])]),"Two distinct measures of contract labor");
 const groups=d.systems[0].results;
 function bridge(group){
  const fixed=group==="fixed",rows=groups.flatMap(g=>g.rows).filter(r=>!fixed||d.panel.includes(r.ccn));
  const a=fixed?start:groups[0],b=fixed?end:groups[1];
  document.querySelectorAll("[data-cohort]").forEach(btn=>btn.setAttribute("aria-pressed",String(btn.dataset.cohort===group)));
  by("bridge").innerHTML=grid(["Measure","FY2022","FY2024"],[
   ["Reports",fixed?6:8,fixed?6:9],["Benefits",dollars(a.benefits),dollars(b.benefits)],
   ["Net patient revenue",dollars(a.net),dollars(b.net)],
   ...(fixed?[["Contract labor",dollars(a.contract),dollars(b.contract)],["Contract share",percent(a.contract/a.net),percent(b.contract/b.net)]]:
     [["Benefits share",percent(a.benefits/a.net),percent(b.benefits/b.net)]])],"Reconciliation by provider group")+
   (fixed?'<p>Only these six had both measures for both full July–June periods. Their direct care contract share fell from 5.69% to 1.04%. The denominator changes with the group.</p>':
    '<p>Seven providers reported benefits in each year. The sums round to $237M and $298M. All reports with net patient revenue contribute to the denominator.</p>')+
   '<p class="iSmall">Muncy had a short 2022 report and no 2024 Part V value. Jersey Shore and the Northeast behavioral hospital had neither amount in the reports shown for the full group. No missing amount was filled with zero.</p>';
  by("geoRows").innerHTML=records(rows);
 }
 document.querySelectorAll("[data-cohort]").forEach(btn=>btn.onclick=()=>bridge(btn.dataset.cohort));
 bridge("all");
 function publication(version){
  const {rows,counts}=d.press[version];
  const old=version==="mirror";
  document.querySelectorAll("[data-print]").forEach(btn=>btn.setAttribute("aria-pressed",String(btn.dataset.print===version)));
  by("rankTotals").innerHTML='<div class="iHero"><strong>'+counts.either+' of 20</strong><p>Match at least one contract labor line</p></div>'+
    '<div class="matchDots" aria-hidden="true">'+rows.map(r=>'<i class="'+(r.matches.length?"hit":"")+'"></i>').join("")+'</div>'+
    '<dl><div><dt>Part II · Wage reporting</dt><dd>'+counts.wage+'</dd></div><div><dt>Part V · Direct care total</dt><dd>'+counts.contract+'</dd></div><div><dt>Part IV · Core benefits</dt><dd>'+counts.benefits+'</dd></div></dl>'+
    '<p>A hospital can match both contract measures. Dots follow the original ranking. The '+(old?"February 2023 mirror":"October 2026 release")+' postdates the November 2022 data access.</p>';
  const alt=rows[11].adjacent;
  by("ranking").innerHTML='<p>All figures are in millions. Highlighted values match at the precision printed by the article. Each row uses a fiscal year ending in 2021.</p>'+
   grid(["Rank / provider","Article","Part II","Part V","Benefits"],rows.map(r=>[r.rank+'. '+esc(r.name),r.published,
    ...["wage","contract","benefits"].map(k=>r[k]===null?"—":'<span class="'+(r.matches.includes(k)?"equals":"")+'">'+(r[k]/1e6).toFixed(2)+'</span>')]),"All twenty published figures and Medicare comparisons")+
   '<p>Separate check for Saint Vincent · The report ending January 2022 has '+dollars(alt.wage)+' in Part II. It stays outside the 2021 results.</p>'+
   records([...rows,alt],old);
 }
 document.querySelectorAll("[data-print]").forEach(btn=>btn.onclick=()=>publication(btn.dataset.print));
 publication("mirror");
 const national=d.national;
 const included=national.same+national.flat+national.up_down+national.down_up;
 by("nationalTest").innerHTML=[["Benefits up · contracts down",national.up_down],["Benefits down · contracts up",national.down_up],["Same direction",national.same],["At least one unchanged",national.flat]].map(([label,n])=>
  '<div class="lShare"><div><span>'+label+'</span><b>'+fmt(n)+'</b></div><div><i style="width:'+100*n/included+'%"></i></div></div>').join("");
 function filter(){
  const kind=by("filter").value;
  const rows=d.profiles.filter(r=>kind==="all"||(kind==="blank"?r.prism===null:kind==="both"?r.contract!==null:r.prism!==null&&r.contract===null));
  by("sampleRows").innerHTML='<p>'+rows.length+' records · scroll the table for row numbers</p>'+records(rows)+
   '<p>Pages with no annual rows in this window · '+d.empty.map(id=>linkTo(id,src[id].title)).join(" · ")+'</p>';
 }
 by("filter").onchange=filter;
 filter();
 by("caseList").innerHTML='<div><span>System</span><span>Brief</span><span>Benefits</span></div>'+d.systems.map(s=>{
   const r=s.results.at(-1);
   return '<button data-case="'+s.id+'" aria-controls="caseDetail"><span>'+esc(s.name)+'</span><b>$'+r.published+'M</b><span>'+million(r.benefits,0)+'</span></button>';
 }).join("");
 function select(key){
  const s=d.systems.find(v=>v.id===key),r=s.results.at(-1);
  document.querySelectorAll("[data-case]").forEach(btn=>btn.setAttribute("aria-pressed",String(btn.dataset.case===key)));
  by("caseDetail").innerHTML='<p class="eyebrow">'+(r.match?r.direct===r.providers?"Profile totals match":"Roster estimate matches":"Unresolved")+' · FY2024</p><h2>'+esc(s.name)+'</h2>'+
   '<p>'+esc(s.comment)+'</p>'+
   grid(["FY","Published","IV · Benefits","V · Contract¹"],s.results.map(t=>[t.year,"$"+t.published+"M",million(t.benefits),million(t.contract)+'<small>'+t.rows.filter(x=>x.contract!==null).length+' of '+t.providers+' reports</small>']),"Published amounts and available dollars")+
   '<p class="iSmall">¹ Only reported direct care dollars. Partial coverage can vary by year. '+r.direct+' of '+r.providers+' FY2024 reports checked against individual profiles. A match to the nearest million cannot establish historical membership.</p>'+
   '<div class="iLinks">'+linkTo(s.id,"AI summary ↗")+(s.roster&&s.roster!==key?linkTo(s.roster,"Roster ↗"):"")+'</div>'+
   '<details id="caseRecords"><summary>Provider numbers, periods and cells</summary>'+records(s.results.flatMap(t=>t.rows))+
   (s.results.some(t=>t.alternatives.length)?'<h3>Separate filings excluded from the sums</h3>'+records(s.results.flatMap(t=>t.alternatives)):"")+
   '<p><a href="../config/labor.lock.json">Full mapping including unassigned campuses</a></p></details>';
 }
 document.querySelectorAll("[data-case]").forEach(btn=>btn.onclick=()=>select(btn.dataset.case));
 select("no");
})();
