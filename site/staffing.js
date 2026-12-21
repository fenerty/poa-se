"use strict";
(()=>{
 const d=window.POA_STAFFING;
 const sources=Object.fromEntries(d.sources.map(e=>[e.id,e.url]));
 for(const a of document.querySelectorAll("[data-ref]"))a.href=sources[a.dataset.ref]+(a.dataset.page?"#page="+a.dataset.page:"");
 const signed=x=>(x<0?"−":x>0?"+":"")+Math.abs(x).toFixed(1)+"%";
 const table=(columns,rows)=>'<div class="iScroll" tabindex="0" role="region" aria-label="Evidence table"><table><thead><tr>'+
  columns.map(v=>'<th scope="col">'+esc(v)+'</th>').join("")+'</tr></thead><tbody>'+
  rows.map(r=>'<tr><th scope="row">'+r[0]+'</th>'+r.slice(1).map(v=>'<td>'+v+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
 function example(ccn){
  document.querySelectorAll("[data-hospital]").forEach(btn=>btn.setAttribute("aria-pressed",String(btn.dataset.hospital===ccn)));
  const rows=d.validation.examples.filter(r=>r.ccn===ccn);
  const [a,b]=rows,top=Math.max(...rows.flatMap(r=>[r.core,r.rnhr]));
  by("exampleName").textContent=ccn==="230024"?"Sinai-Grace Hospital, Detroit":"Holy Family Memorial, Manitowoc";
  by("hourBars").innerHTML=[["core","Listed worksheet lines"],["rnhr","Registered nurse hours"]].map(([key,label])=>
   '<div class="peBand"><div><b>'+label+'</b><strong>'+signed((b[key]/a[key]-1)*100)+'</strong></div>'+
   rows.map(r=>'<div class="peBar"><span>'+r.year+'</span><div><i style="width:'+100*r[key]/top+'%"></i></div><b>'+fmt(r[key])+'</b></div>').join("")+'</div>').join("");
  const lines=["00200","00300","00400","00401","00500","00700","00701","01100","01300","01500","01600","03800","04000"];
  by("hourDetails").innerHTML='<p>CCN '+ccn+' · Each cell shows hours and the physical CMS row. A dash is a missing cell. Survey links open the wage file ZIPs.</p>'+
   table(["S-3 II","2013","2016"],[
    ["Report",...rows.map(r=>'<a href="profile.html?ccn='+ccn+'&amp;report='+r.report+'#profileDetail">'+r.report+'</a>')],
    ...lines.map(k=>[String(Number(k)/100),...rows.map(r=>r[k]==null?"—":fmt(r[k])+"<small>NMRC "+fmt(r["nmrc"+k])+"</small>")]),
    ["RN survey",...rows.map(r=>'<a href="'+esc(sources["mix"+r.year])+'">'+fmt(r.rnhr)+'</a><small>Row '+fmt(r.row)+'</small>')]
   ])+(ccn==="230024"?'<p>Line 11, direct care contracts, was blank in 2013. It carries 447,082 hours in 2016, more than the net rise in the 13-line sum. A blank cannot tell us how much of that change came from reporting.</p>':"");
 }
 document.querySelectorAll("[data-hospital]").forEach(btn=>btn.onclick=()=>example(btn.dataset.hospital));
 example("230024");
 const {timeline,fixed}=d.followup;
 const options={...d.study,majority:timeline["2012"].model,extend:timeline["2014"].model,
  inside:timeline["2014"].inside,only:fixed.only,original_design:fixed.original_design,synchronized:fixed.synchronized};
 const notes={
  majority:"Restore just two years of the largest deal. Retain every other public-listing exclusion. This adds 370 usable observations to the published joint model.",
  extend:"Follow the largest deal through year eight. This also includes time after the investor group lost its majority.",
  inside:"Follow only the 96 targets observed again after listing and their original comparisons. All 96 share one transaction.",
  only:"All 52 contribute before purchase and in both later periods. Usable data from 44 distinct comparison hospitals cover 51 of their matches.",
  original_design:"Keep the same 52 private equity targets. Add back all 45 other private acquisition pairs so they also inform common time trends and adjustments.",
  synchronized:"Require both hospitals in the same event years, with observations in all three windows. Four matches drop out.",
  separate:"These are the two published comparisons. The later regression excludes the early years. The hospitals contributing after purchase change between windows.",
  core:"One model compares both windows with the same pre-deal years. The later estimate combines the initial change and the additional change, including their covariance.",
  shared:"Both hospitals in each of 68 pairs contributed in all three periods. I kept only years observed for both. This subset contains 48 private equity pairs.",
  follow:"Including observations after public listing brings the late target count to 148. This tests longer follow-up of the original acquisitions.",
  follow_without_2006:"Removing the whole 2006 cohort greatly reduces the late shortfall. Shared transactions make the conventional confidence intervals harder to interpret.",
  broad:"Same sample, broader outcome. Subtracting administrative FTEs leaves clinicians and many support workers. This tests sensitivity to the boundary."
 };
 function model(control,chart){
  const key=by(control).value,split=key==="separate";
  const obj=split?options.core:options[key],fit=obj.both||obj;
  const estimates=split?[obj.early.pe,obj.late.pe]:[fit.pe,fit.late];
  const at=x=>(x+40)*1.25;
  by(chart).innerHTML='<p>'+notes[key]+'</p>'+estimates.map((r,i)=>
   '<div class="peBand"><div><b>Years '+(i?"5–8":"0–4")+'</b><strong>'+signed(r.pct)+'</strong></div>'+
   '<div class="peCI"><i style="left:'+at(r.lo)+'%;width:'+(r.hi-r.lo)*1.25+'%"></i><b style="left:'+at(r.pct)+'%"></b></div>'+
   '<p class="iSmall">95% interval &nbsp; '+signed(r.lo)+' to '+signed(r.hi)+'</p></div>').join("")+
   '<div class="peScale"><span>−40%</span><span>0</span><span>+40%</span></div>'+
   (split?'<p class="iSmall">Table 5A · 3,691 and 2,231 rows before dropping one isolated observation in each window.</p>':
    '<p class="iSmall">'+fmt(fit.n)+' observations · '+fmt(fit.clusters)+' hospital IDs<br>Change from early to late &nbsp; '+signed(fit.rebound.pct)+' · p = '+fit.rebound.p.toFixed(3)+
    '<br>95% interval for change &nbsp; '+signed(fit.rebound.lo)+' to '+signed(fit.rebound.hi)+'</p>');
 }
 for(const control of ["model","fixedModel"]){
  const select=by(control);
  select.onchange=()=>model(control,select.getAttribute("aria-controls"));
  select.onchange();
 }
 by("omitYear").innerHTML=table(["Omit","Removed","Early","Late","Change","p"],
  fixed.omissions.map(r=>[r.year,r.removed,signed(r.early),signed(r.late),signed(r.change),r.p.toFixed(3)]));
 const paired=d.external.matched[0];
 by("omit").innerHTML=paired.tests.map((t,i)=>'<option value="'+i+'">'+(t.omit?"Omit "+t.omit+" · "+(12-t.n)+" removed":"All five transactions")+'</option>').join("");
 function showDeals(){
  const rec=paired.tests[Number(by("omit").value)];
  by("dealChart").innerHTML='<p>'+rec.n+' acquired hospitals · Early to late change relative to peers</p>'+
   [["Listed worksheet lines",rec.lines],["Registered nurse hours",rec.rn]].map(([label,v])=>
    '<div class="peBand"><div><b>'+label+'</b><strong>'+signed(v)+'</strong></div>'+
    '<div class="peDiff"><i style="left:'+(50+Math.min(0,v)*1.25)+'%;width:'+Math.abs(v)*1.25+'%"></i></div></div>').join("")+
    '<p>'+(rec.lines*rec.rn<0?"The two measures now point in opposite directions.":"Both measures rise relative to peers. Try removing D-038, a transaction covering three Michigan hospitals.")+'</p>';
 }
 by("omit").onchange=showDeals;
 showDeals();
 by("peerList").innerHTML=table(["Deal","CMS ID","Baseline¹","Comparison IDs"],paired.links.map(r=>[
    r.deal,r.ccn,r.waves[0],r.peers.join("<br>")]))+'<p>¹ 2008 denotes July 2007 through June 2008. 2010 covers the calendar year. I chose peers by pre-deal RN paid hours per day across the country.</p>';
})();
