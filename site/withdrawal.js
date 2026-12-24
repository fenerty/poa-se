/* Could the same problem affect other hospital comparisons?
 * The build verifies the full withdrawal against the archived September
 * file. Keep the signed excess-days study visibly separate from rates.
 * Only counts by measure can run against the public tables that omit facility IDs.
 */
"use strict";
function withdrawalReport(state,{heading,detail,metric,fmt}) {
  const data=window.POA_WITHDRAWAL;
  const trial=state.intervalTrial, rounded=state.intervalRounding;
  const historical=trial===2, days=state.includeDays===1;
  const scope=days?"all":"rates";
  const match=r=>r.trial===trial && r.rounded===rounded;
  const total=data.totals.find(r=>match(r) && r.scope===scope);
  const extra=data.totals.find(r=>match(r) && r.scope==="days");
  const measures=data.measures.filter(r=>match(r) && (days || r.family!=="days"));
  const value=(group,field,n)=>{
    const key="wd_"+group.toLowerCase()+"_"+field;
    return metric({[key]:n},key);
  };
  const sum=(group,field)=>value(group,field,measures.reduce((count,r)=>
    count+((group===scope || r.family===group)?r[field]:0),0));
  const select=(key,label,options)=>'<label>'+label+'<select id="'+key+'">'+
    options.map((name,i)=>'<option value="'+i+'"'+(state[key]===i?' selected':'')+'>'+name+'</option>').join("")+
    '</select></label>';
  const p=body=>'<p class="checkText">'+body+'</p>';
  const source=(name,title)=>'<a href="../docs/'+name+'.md">'+title+' ↗</a>';
  const families={mortality:"Mortality",readmission:"Readmissions",complication:"Hip and knee complications",
    hybrid:"Hospital-wide mortality",days:"Excess days"};
  const condition={AMI:"Heart attack",CABG:"Bypass surgery",COPD:"COPD",HF:"Heart failure",PN:"Pneumonia",
    STK:"Stroke",HIP_KNEE:"Hip and knee"};
  const name=m=>condition[m.split("_30_")[1]] || (m==="Hybrid_HWM"?"Hospital-wide":"Hip and knee");
  const groups=Object.keys(families).filter(f=>measures.some(m=>m.family===f));
  // Bar lengths show shares of each family's own disclosed comparisons,
  // independent of how many measures happen to be included in a family.
  const bars=groups.map(f=>{
    const subset=measures.filter(m=>m.family===f);
    const fraction=subset.reduce((n,m)=>n+m.changed,0)/subset.reduce((n,m)=>n+m.labels,0);
    return '<tr><th scope="row">'+families[f]+'</th><td>'+sum(f,"changed")+'</td>'+
      '<td><span class="wdTrack" aria-hidden="true"><i style="width:'+100*fraction+'%"></i></span>'+
      (100*fraction).toFixed(1)+'%</td></tr>';
  }).join("");
  const rows=groups.map(f=>'<tr class="wdGroup"><th colspan="3" scope="colgroup">'+families[f]+'</th></tr>'+
    measures.filter(m=>m.family===f).map(m=>'<tr><th scope="row">'+name(m.measure)+'</th><td>'+
      value(m.measure,"labels",m.labels)+'</td><td>'+value(m.measure,"changed",m.changed)+'</td></tr>').join("")).join("");
  // These are independent stress tests on the same August hospitals. In
  // particular, removing the provider trend can erase the modeled signal.
  const august=data.order.filter(r=>r.target==="2026-08-13" && !/^(OP_|EDAC_)/.test(r.measure));
  const mechanisms=[
    ["","Compare as published","Rank won none of the 13 May rate comparisons or four August outpatient checks. For three of the 12 August wins, assigning the highest score first fit even better."],
    ["within_","Compare within states","Provider IDs cluster by state. Subtracting state averages removes geographic differences and can hide an ordering error that follows state lines."],
    ["trend_","Remove the provider order trend","Both hip and knee measures still favor rank. The bypass readmission result is weak. Heart failure flips after the curve removes 89.9% of the variation in its rank simulation."],
    ["trend_","Remove trend and reverse ties","CMS publishes rounded rates. I kept the same draws and put the last hospital first within each tie. The same three still favor rank, and bypass mortality barely joins them."]
  ];
  const examples=[
    ["READM_30_HIP_KNEE","Hip and knee readmission"],["COMP_HIP_KNEE","Hip and knee complications"],
    ["READM_30_CABG","Bypass readmission"],["MORT_30_CABG","Bypass mortality"],
    ["READM_30_HF","Heart failure readmission"]
  ];
  // Each measure gets one vote, even when hospital counts differ. Average
  // the middle pair after sorting, then round once for the readout.
  const medianRemoved=(prefix,series)=>{
    const shares=august.map(r=>r[prefix+"removed_"+series]).sort((a,b)=>a-b);
    const mid=shares.length/2;
    return ((shares[Math.ceil(mid)-1]+shares[Math.floor(mid)])/2).toFixed(1)+"%";
  };
  const result=([prefix,_,note],i)=>{
    const rank=prefix+(i===3?"reverse_ties":"ascending");
    const own=prefix+"own";
    const stronger=r=>r[rank]>r[own];
    const dots=august.map(r=>'<i class="'+(stronger(r)?'byRank':'byHospital')+'"></i>').join("");
    const correlation=n=>(n<0?"−":"+")+Math.abs(n).toFixed(3);
    const cells=examples.map(([code,label])=>{
      const r=august.find(m=>m.measure===code);
      const cell=key=>'<td'+(r[key]>r[key===own?rank:own]?' class="closer"':'')+'>'+correlation(r[key])+'</td>';
      return '<tr><th scope="row">'+label+'</th>'+cell(own)+cell(rank)+'</tr>';
    }).join("");
    // The variance shares describe the original simulation, so keep them
    // off the alternate tie-order comparison and the unadjusted view.
    const removed=prefix && i!==3?'<div class="wdRemoved">'+
      '<strong>How much variation did we remove?</strong>'+
      '<dl>'+[["ascending","By rank"],["own","Own"],["actual","Published"]].map(([key,label])=>
        '<div><dt>'+label+'</dt><dd>'+medianRemoved(prefix,key)+'</dd></div>').join("")+'</dl>'+
      '<span>Median share of variance in log interval widths across 14 measures.</span></div>':"";
    return '<div data-control="'+i+'"'+(i?' hidden':'')+'><b>'+august.filter(stronger).length+
      ' of 14 rates favor rank</b><div class="wdDots" aria-hidden="true">'+dots+'</div>'+
      '<table class="checkTable wdTable"><thead><tr><th>Five examples</th><th>Own</th><th>By rank</th></tr></thead>'+
      '<tbody>'+cells+'</tbody></table>'+removed+p(note)+'</div>';
  };
  const link='<a data-catalog href="catalog.html" data-withdrawal="ids">'+fmt(total.affected)+'</a>';
  return heading("Care Compare · 18 measures",historical?"How close do we get on May’s labels?":"Which labels could change?")+
    p(historical?"I estimated May 2026 intervals from April 2025, then checked the answers against CMS. The reporting windows overlap.":
      "CMS withdrew the comparisons and kept the scores. I tested what happens if uncertainty follows the pattern in an earlier release.")+
    '<div class="ciControls">'+select("intervalTrial","Estimate intervals using",
      ["May ’26 → Aug ’26","Apr ’25 → Aug ’26","Test on May ’26"])+
      select("intervalRounding","Compare endpoints",["Before rounding","To one decimal"])+'</div>'+
    '<div class="wdModes">'+select("includeDays","Include",["Rates only","Rates and excess hospital days"])+'</div>'+
    '<div class="ciReport wdReport" role="status" aria-atomic="true">'+
      '<div class="ciHeadline"><strong>'+sum(scope,"changed")+'</strong><div><b>of '+sum(scope,"labels")+
      (historical?' labels disagree':' labels could change')+'</b><p class="caption">'+link+' distinct hospital IDs · '+
      total.measures+' measures</p></div></div>'+
      '<p class="caption">'+(historical?"Historical check · methodology changed":"Scenario only · official corrections unknown")+'</p>'+
      '<table class="checkTable wdTable"><thead><tr><th>Measure</th><th>'+ (historical?"Misses":"Changes")+
      '</th><th>Share of labels</th></tr></thead><tbody>'+bars+'</tbody></table>'+
      p(historical?"The estimates missed "+sum(scope,"lost")+" published flags and added "+
        sum(scope,"better")+" favorable and "+sum(scope,"worse")+" adverse flags.":
        sum(scope,"better")+" comparisons would become more favorable and "+sum(scope,"worse")+
        " less favorable. "+sum(scope,"lost")+" would return to average.")+
      '</div>'+
    p(days?"Excess days alone account for "+value("days","changed",extra.changed)+" differences. These intervals can cross zero and need a separate model. CMS changed methods between April and May. Treat this result with extra caution.":
      "The three excess-days measures use a different scale. Add them above to see how much they change the estimate.")+
    p(trial===0?"Hospital-wide readmission had no August intervals. There’s no comparison to recreate for that measure.":
      "April had neither hybrid measure. Compare the same 13 rates across models before judging the difference.")+
    detail("Could one coding problem explain several measures?",
      p("Three CMS packages share an R notebook. Could a hospital have received another hospital’s uncertainty because of where it fell in a sorted list?")+
      p("In 1,000 resamples, I compared each hospital’s own predicted interval width with one assigned by score rank. The first provider gets the lowest scorer’s width, and so on. Higher correlations fit August better.")+
      '<div class="wdTest"><label>Test the August pattern<select id="orderAdjustment">'+
      mechanisms.map((m,i)=>'<option value="'+i+'">'+m[1]+'</option>').join("")+'</select></label>'+
      '<div aria-live="polite">'+mechanisms.map(result).join("")+'</div></div>'+
      p("If the code mixed up hospitals by position, a smooth curve through the provider list could capture the error itself. Removing that curve tests what the finer details have in common. We still need the production code to explain what happened.")+
      '<div class="usage"><a data-catalog href="catalog.html" data-withdrawal="order">Inspect the simulation</a>'+
      source("withdrawal-order","Review all 41 tests")+'</div>')+
    detail("Which measures contribute the most?",
      '<table class="checkTable wdTable"><thead><tr><th>Condition</th><th>Labels</th><th>Different</th></tr></thead><tbody>'+
      rows+'</tbody></table>'+p("Each facility can appear once per measure. I counted distinct IDs before removing identifiers from the public tables."))+
    detail("What can we verify directly?",
      p("The August and September files match on all 43,489 published scores and case counts. National totals include 779 more comparisons than we can see in hospital files. I left those out.")+
      p("Using the printed August endpoints reproduces every rate label. Six excess-days labels disagree where a rounded endpoint touches zero. I used the archived comparisons as the baseline.")+
      p("Of the hospital-wide mortality intervals, 117 missed the hospital’s own published estimate. That deserves a closer look, though a percentile interval can legitimately exclude the original estimate.")+
      '<div class="usage">'+source("withdrawal","Check the math and sources")+source("edac","Why excess days differ")+'</div>');
}
