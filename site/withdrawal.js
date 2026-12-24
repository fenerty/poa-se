/* Could the same problem affect other hospital comparisons?
 * The build verifies the full withdrawal against the archived September
 * file. Keep the signed excess-days study visibly separate from rates.
 * Only counts by measure can run against the public tables that omit facility IDs.
 */
"use strict";
// R runs offline. The two controls only pool reviewed rows and never change
// the separate SQL label scenario or the reader's draft in datavibes.
const intervalJoin=(()=>{
  const labels={
    COMP_HIP_KNEE:"Hip and knee complications",MORT_30_AMI:"Heart attack mortality",
    MORT_30_CABG:"Bypass mortality",MORT_30_COPD:"COPD mortality",
    MORT_30_HF:"Heart failure mortality",MORT_30_PN:"Pneumonia mortality",
    READM_30_AMI:"Heart attack readmission",READM_30_CABG:"Bypass readmission",
    READM_30_COPD:"COPD readmission",READM_30_HF:"Heart failure readmission",
    READM_30_HIP_KNEE:"Hip and knee readmission",READM_30_PN:"Pneumonia readmission",
    MORT_30_STK:"Stroke mortality (extra check)"
  };
  const methods={earlier:"Earlier join",revised:"Revised join",descending:"Highest first",random:"Shuffle"};
  const count=n=>n.toLocaleString("en-US");
  function result(date,measure) {
    const data=window.POA_INTERVAL_JOIN;
    const rows=data.rows.filter(r=>r.target===date &&
      (measure==="all" ? r.measure!==data.control : r.measure===measure));
    const n=rows.reduce((total,r)=>total+r.n,0);
    // Sum the absolute deviations before dividing by the two endpoints
    // per interval. The R export stores units of 0.1 percentage point.
    const totals=Object.keys(methods).map(key=>{
      const sum=field=>rows.reduce((total,r)=>total+r[key][field],0);
      return {key,both:sum("both"),miss:sum("error_tenths")/(20*n)};
    });
    const closest=Math.min(...totals.map(t=>t.miss));
    const table=totals.map(t=>'<tr><th scope="row">'+methods[t.key]+'</th><td>'+count(t.both)+
      '<span> ('+(100*t.both/n).toFixed(2)+'%)</span></td><td'+(t.miss===closest?' class="closest"':'')+'>'+
      t.miss.toFixed(3)+'</td></tr>').join("");
    const earlier=totals[0], revised=totals[1];
    const title=measure==="all"?(date==="2026-08-13"?
      "Earlier beats revised on average error for all 12.":"Revised beats earlier on average error for all 12."):
      methods[totals.find(t=>t.miss===closest).key]+" has the smallest average miss.";
    const note=measure==="all"?(date==="2026-08-13"?
      "Even shuffling beats the revised join. The earlier join fits best on nine measures. Reversing the order wins the other three.":
      "The revised join beats all three alternatives here. These earlier reporting periods overlap."):
      earlier.both<revised.both && earlier.miss<revised.miss?
        "The earlier join comes closer on average, yet the revised join matches more pairs exactly.":
        "Matching both bounds after rounding can happen by chance. This comparison cannot identify the production code.";
    return '<h3>'+title+'</h3><p class="caption">'+count(n)+' published intervals · '+(date==="2026-08-13"?
      'Estimated from May 2026':'Estimated from April 2025')+'</p>'+
      '<table class="checkTable wdTable"><thead><tr><th>Assignment</th><th>Both match</th><th>Avg. miss</th></tr></thead>'+
      '<tbody>'+table+'</tbody></table>'+
      '<p class="caption">Both bounds must match to one decimal place. Average miss is the absolute error per endpoint in percentage points.</p>'+
      '<p class="checkText">'+note+'</p>';
  }
  function render() {
    return '<div class="joinReplay"><div class="joinPick"><label>Published in<select id="joinTarget">'+
      '<option value="2026-08-13">August 2026</option><option value="2026-05-13">May 2026</option></select></label>'+
      '<label>Measure<select id="joinMeasure"><option value="all">All 12 selected measures</option>'+
      Object.entries(labels).map(([k,v])=>'<option value="'+k+'">'+v+'</option>').join("")+
      '</select></label></div><div class="joinResult" aria-live="polite">'+result("2026-08-13","all")+'</div></div>';
  }
  function change(form) {
    form.querySelector(".joinResult").innerHTML=result(form.querySelector("#joinTarget").value,
      form.querySelector("#joinMeasure").value);
  }
  // Every scenario is scored against the same published endpoints. The
  // August-only slider selects a verified R run. It never imputes an
  // individual facility in the browser or refits the model on August.
  const august="2026-08-13";
  const setting=k=>k?k+(k===1?" case each":" cases each"):"Mix of 1–24";
  function compareRoster(measure,k) {
    const rows=window.POA_ROSTER.rows.filter(r=>r.target===august && (measure==="all" || r.measure===measure));
    const base=window.POA_INTERVAL_JOIN.rows.filter(r=>r.target===august && rows.some(x=>x.measure===r.measure));
    const sum=fn=>rows.reduce((total,r)=>total+fn(r),0);
    const n=sum(r=>r.n);
    const score=items=>({
      both:items.reduce((v,x)=>v+x.both,0),
      error:items.reduce((v,x)=>v+x.error_tenths,0)/(20*n)
    });
    const original=score(base.map(r=>r.earlier));
    const mixed=score(rows.map(r=>r.mixed));
    const trial=k?score(rows.map(r=>r.counts[k-1])):mixed;
    const delta=100*(trial.error/original.error-1);
    // Reposition the mixed cohort 12 times. Pool within each placement
    // before taking the range, so every point describes a single run.
    const range=values=>Math.min(...values).toFixed(3)+"–"+Math.max(...values).toFixed(3);
    const moved=rows[0].placements.map((_,i)=>score(rows.map(r=>r.placements[i])).error);
    const fixed=rows[0].counts.map((_,i)=>score(rows.map(r=>r.counts[i])).error);
    const better=moved.filter(error=>error<mixed.error).length;
    const difference=trial.both-original.both;
    const pairs=difference?count(Math.abs(difference))+(difference<0?" fewer":" more")+" exact matches":"the same number of exact matches";
    const line=(label,t,active=false)=>'<tr'+(active?' class="selectedRun"':'')+'><th scope="row">'+
      label+'</th><td>'+count(t.both)+'</td><td>'+t.error.toFixed(3)+'</td></tr>';
    return '<h3>'+Math.abs(delta).toFixed(1)+'% '+(delta<0?'less':'more')+' average error · '+pairs+'</h3>'+
      '<p class="caption">August 2026 · '+count(sum(r=>r.small))+' positions added · '+count(n)+' intervals tested</p>'+
      '<table class="checkTable wdTable"><thead><tr><th>Provider list</th><th>Both match</th><th>Avg. miss</th></tr></thead><tbody>'+
      line("Published only",original)+line("Added · mix of 1–24",mixed,!k)+(k?line("Added · "+setting(k),trial,true):"")+
      '</tbody></table><p class="caption">Both bounds must match to one decimal. Average miss is the absolute error in percentage points. Lower is closer.</p>'+
      '<p class="checkText">Average miss across 24 fixed counts was '+range(fixed)+
      '. When I shuffled only the added positions in the mixed run, '+better+' of 12 shuffles came closer than the public order. Their errors spanned '+range(moved)+'.</p>';
  }
  function roster() {
    return '<div class="rosterReplay"><label>Measure<select id="rosterMeasure"><option value="all">All 12 selected measures</option>'+
      Object.entries(labels).filter(([m])=>m!==window.POA_INTERVAL_JOIN.control)
        .map(([k,v])=>'<option value="'+k+'">'+v+'</option>').join("")+'</select></label>'+
      '<label for="rosterCount" class="volumeLabel">Simulated cases <output for="rosterCount">'+setting(0)+'</output></label>'+
      '<input type="range" id="rosterCount" min="0" max="24" step="1" value="0" aria-valuetext="'+setting(0)+'">'+
      '<div class="rosterTicks" aria-hidden="true"><span>Mix</span><span>6</span><span>12</span><span>18</span><span>24</span></div>'+
      '<div class="rosterResult" aria-live="polite">'+compareRoster("all",0)+'</div></div>';
  }
  function changeRoster(form) {
    const slider=form.querySelector("#rosterCount"), k=slider.valueAsNumber;
    form.querySelector("output").value=setting(k);
    slider.setAttribute("aria-valuetext",setting(k));
    form.querySelector(".rosterResult").innerHTML=compareRoster(form.querySelector("#rosterMeasure").value,k);
  }
  // Keep these fixed comparisons independent of the 24 slider settings.
  // A bar is the average span of an interval, never a hospital outcome rate.
  const conditions={HF:"Heart failure",AMI:"Heart attack",CABG:"Bypass surgery",
    COPD:"COPD",PN:"Pneumonia",HIP_KNEE:"Hip and knee replacement"};
  function widths(condition) {
    const joint=condition==="HIP_KNEE";
    const keys=[joint?"COMP_HIP_KNEE":"MORT_30_"+condition,"READM_30_"+condition];
    const rows=keys.map(id=>window.POA_WIDTHS.rows.find(r=>r.measure===id));
    const means=rows.map(r=>[r.earlier.observed_tenths,r.earlier.width_tenths,r.mixed.width_tenths]
      .map(value=>value/(10*r.n)));
    // One common scale for the two outcomes. Unlike the mean widths,
    // endpoint error is measured for each hospital before taking the mean.
    const scale=Math.ceil(Math.max(...means.flat()));
    return rows.map((r,i)=>{
      const [published,before,after]=means[i];
      const lookup=data=>data.rows.find(x=>x.target===august && x.measure===r.measure);
      const start=lookup(window.POA_INTERVAL_JOIN).earlier.error_tenths/(20*r.n);
      const end=lookup(window.POA_ROSTER).mixed.error_tenths/(20*r.n);
      const verdict=before>published?"Already too wide":Math.abs(after-published)>published-before?
        "Widened too far":"Started too narrow";
      const bars=["CMS","Before","With 1–24"].map((name,j)=>{
        const value=means[i][j];
        return '<div class="widthLine"><span>'+name+'</span><i aria-hidden="true" style="width:'+
          (100*value/scale)+'%"></i><b>'+value.toFixed(2)+'</b></div>';
      }).join("");
      return '<div class="widthPair"><h3>'+(i?"Readmission":joint?"Complications":"Mortality")+
        ' <span>· '+count(r.n)+' intervals</span></h3>'+bars+
        '<p><b>'+verdict+'.</b> Average endpoint error '+(end<start?"fell":"rose")+
        ' from '+start.toFixed(3)+' to '+end.toFixed(3)+'.</p></div>';
    }).join("");
  }
  function widthGuide() {
    return '<div class="widthGuide"><label>Compare outcomes for<select id="widthCondition">'+
      Object.entries(conditions).map(([id,label])=>'<option value="'+id+'">'+label+'</option>').join("")+
      '</select></label><p class="caption">August 2026 · Mean interval width in percentage points</p>'+
      '<div class="widthResult" aria-live="polite">'+widths("HF")+'</div></div>';
  }
  return {render,change,roster,changeRoster,widths,widthGuide};
})();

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
    detail("Can we recreate the published intervals in R?",
      p("I tried the earlier ID conversion described in CMS’s code on three imaginary hospitals. Every ID matched. Every adjustment went to the wrong hospital.")+
      p("In my R simulation, the earlier join assigns uncertainty by score rank. The revised join keeps it with each hospital. I tried both on 4,500 resamples per measure. Switch to May to see what changes.")+
      intervalJoin.render()+
      p("I chose these 12 measures because rank fit their August widths better in the first test. Patient records, the full provider list, and the production revision are missing. This is an approximation.")+
      '<div class="usage"><a data-catalog href="catalog.html" data-withdrawal="joins">Inspect the R code</a>'+
      source("interval-join","Check the results and sources")+'</div>')+
    detail("Do low-volume hospitals help us match CMS’s intervals?",
      p("CMS flags hospitals with fewer than 25 cases but hides their counts and scores. I put them back in provider order, assigned uncertainty by score rank, and checked the same published intervals.")+
      p("Start with a random mix of 1 to 24 cases. Move the slider to give every added entry the same count. Try hip and knee complications, then switch to readmissions.")+
      intervalJoin.roster()+
      p("I simulated the missing counts and scores in R with 4,500 resamples per measure. We still need the full provider list, patient histories, and original code to verify the cause.")+
      '<div class="usage"><a data-catalog href="catalog.html" data-withdrawal="roster">Inspect the R simulation</a>'+
      source("roster","Check the assumptions and results")+'</div>')+
    detail("Why did mortality and readmissions move in opposite directions?",
      p("I checked the CMS code for a different 25-case rule. Both packages sample hospitals the same way. Hospitals with fewer than 25 cases contribute to the calculation, even though CMS withholds their individual results.")+
      p("Adding hospitals with 1 to 24 simulated cases widened the average interval on all 12 measures. All five mortality measures started too narrow. Five of six readmission measures ended up farther off. Try bypass surgery to see the exception.")+
      intervalJoin.widthGuide()+
      p("I used May’s intervals to estimate August’s uncertainty. Some measures changed their patient populations and risk adjustments in between. The fit can change even when the code for sampling hospitals stays the same. We still need the original production run to verify the cause.")+
      '<div class="usage"><a data-catalog href="catalog.html" data-withdrawal="widths">Inspect the R calculation</a>'+
      source("interval-width","Trace the CMS code and all 12 results")+'</div>')+
    detail("Which measures contribute the most?",
      '<table class="checkTable wdTable"><thead><tr><th>Condition</th><th>Labels</th><th>Different</th></tr></thead><tbody>'+
      rows+'</tbody></table>'+p("Each facility can appear once per measure. I counted distinct IDs before removing identifiers from the public tables."))+
    detail("What can we verify directly?",
      p("The August and September files match on all 43,489 published scores and case counts. National totals include 779 more comparisons than we can see in hospital files. I left those out.")+
      p("Using the printed August endpoints reproduces every rate label. Six excess-days labels disagree where a rounded endpoint touches zero. I used the archived comparisons as the baseline.")+
      p("Of the hospital-wide mortality intervals, 117 missed the hospital’s own published estimate. That deserves a closer look, though a percentile interval can legitimately exclude the original estimate.")+
      '<div class="usage">'+source("withdrawal","Check the math and sources")+source("edac","Why excess days differ")+'</div>');
}
