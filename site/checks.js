/* One investigation, three questions. The portable reader gets a checked
 * projection of the same Gold views that datavibes runs against Parquet.
 * No publisher text, URL parameters, or free-form SQL enter this markup.
 */
const medicareChecks = (() => {
  "use strict";
  const data=window.POA_CHECKS;
  const percent=n=>n.toFixed(1)+"%";
  const years=(id,value,start)=>'<label>Calendar year<select id="'+id+'">'+
    Array.from({length:2025-start},(_,i)=>2024-i).map(y=>
      '<option'+(value===y?' selected':'')+'>'+y+'</option>').join("")+'</select></label>';
  const text=s=>'<p class="checkText">'+s+'</p>';
  const caption=s=>'<p class="caption">'+s+'</p>';
  const stat=(label,value)=>'<div><small>'+label+'</small><strong>'+value+'</strong></div>';
  const source=(path,label)=>'<a href="../docs/'+path+'.md">'+label+' ↗</a>';
  const notice=n=>'<a href="https://www.qualityreportingcenter.com/globalassets/listserves/2026/iqr/2026-'+
    n+'-ip-508.pdf" target="_blank" rel="noopener">CMS notice 2026-'+n+'-IP ↗</a>';

  // The controls choose an earlier fit and the precision of the endpoint
  // comparison. The rate, benchmark, and case count stay as CMS printed them.
  function replay(state,{heading,metric,detail}) {
    const trial=state.intervalTrial, rounded=state.intervalRounding;
    const row=window.POA_INTERVALS.rows.find(r=>r.trial===trial && r.rounded===rounded);
    const historical=trial===2, earlier=trial===0?"May 2026":"April 2025";
    const target=historical?"May":"August";
    // Prefix the URL metric so the editor can distinguish a modeled result
    // from a field of the original archive audit, even for duplicate names.
    const value=(field,format)=>{
      const key="ci_"+field;
      return metric({[key]:row[field]},key,format);
    };
    const select=(key,label,choices)=>'<label>'+label+'<select id="'+key+'">'+choices.map((name,i)=>
      '<option value="'+i+'"'+(state[key]===i?' selected':'')+'>'+name+'</option>').join("")+'</select></label>';
    const cell=(field,variant)=>'<td><div class="ciBar '+variant+'"><i aria-hidden="true" style="--fraction:'+
      (row[field]/40)+'"></i>'+value(field)+'</div></td>';
    const pair=(label,key)=>'<tr><th scope="row">'+label+'</th>'+cell("prior_"+key,"oldFlag")+cell("new_"+key,"modeledFlag")+'</tr>';
    return heading("Hip and knee complications · Care Compare",historical?
      "How close do we get on an earlier release?" : "Could the same rates tell a different story?")+
      text(historical?
        'I used April 2025 to estimate May 2026 intervals, then checked the labels against what CMS published. The two periods overlap.':
        'CMS withdrew 1,706 hospital comparisons but kept the complication rates. What if confidence intervals still narrowed as hospitals treated more cases?')+
      '<div class="ciControls">'+select("intervalTrial","Estimate intervals using",
        ["May ’26 → Aug ’26","Apr ’25 → Aug ’26","Test on May ’26"])+
        select("intervalRounding","Compare endpoints",["Before rounding","To one decimal"])+'</div>'+
      '<div class="ciReport" role="status" aria-atomic="true">'+
        '<div class="ciHeadline"><strong>'+value("different")+'</strong><div><b>'+
        (historical?'labels disagree with CMS':'hospital labels would change')+'</b>'+
        caption(historical?'Historical check · overlapping periods':'Scenario only · official corrections unknown')+'</div></div>'+
        '<table class="ciChart"><thead><tr><th>vs. '+value("national",percent)+'</th><th>'+target+
          (historical?' · CMS':' · withdrawn')+'</th><th>Estimated</th></tr></thead><tbody>'+
          pair("Better","better")+pair("Worse","worse")+'</tbody></table>'+
        text(historical?'The model recovered '+value("retained")+' of the 40 published flags. It missed '+value("lost")+
          ' and added '+value("gained_better")+'. A high overall match rate can hide errors among the hospitals that stand out.':
          'All '+value("retained")+' original flags remain. Among hospitals labeled “no different,” '+value("gained_better")+
          ' would move to better and '+value("gained_worse")+' to worse. Hospitals with at least 200 cases account for '+
          value("large_changes")+' of these changes.')+'</div>'+
      detail("Could one line of R mix up hospitals’ uncertainty?",
        text('I found a revealing edit in a Databricks notebook published by CMS. In R, an ID can look like a number but behave like a position in a sorted list.')+
        '<div class="ciCode"><code>as.integer(grp)</code><span aria-hidden="true">→</span><code>as.integer(as.character(grp))</code></div>'+
        text('Imagine the model sorts hospitals into the order 2, 3, 1. Hospital 2 sits in position 1. A join on position could give hospital 1 the uncertainty meant for hospital 2. Reading the actual ID keeps them straight.')+
        text('I tried both assignments in 1,000 resamples. In August, the published widths tracked the rank assignment much more closely. In May, the opposite happened.')+
        '<table class="checkTable"><thead><tr><th>Width correlation</th><th>May</th><th>August</th></tr></thead><tbody>'+
        '<tr><th>Keep own width</th><td>+0.948</td><td>−0.003</td></tr>'+
        '<tr><th>Assign by score rank</th><td>−0.028</td><td>+0.773</td></tr></tbody></table>'+
        text('I used published scores to stand in for the model’s hidden effects. The simulation missed a sharp drop in the file, and the code change is undated. We don’t know which version ran in production.')+
        '<a href="catalog.html" data-catalog data-simulation>Inspect the Python simulation</a>'+
        '<div class="usage">'+source("interval-order","Check the simulation")+
        '<a href="https://qualitynet.cms.gov/inpatient/measures/complication/resources" target="_blank" rel="noopener">CMS R package ↗</a></div>')+
      detail("How much should I trust this estimate?",
        text('I used '+value("train_n")+' hospital intervals from '+earlier+' to estimate how precision varied with case count and complication rate. I kept each '+target+' rate fixed, estimated a new interval around it, and compared both ends with the national rate.')+
        text('The original CMS model needs individual admissions, risk factors, and fitted hospital effects. We have rounded summaries. Medicare Advantage coverage, the reporting window, and the risk model changed in August. Try “Test on May ’26” to see where this shortcut fails.')+
        text('One clue is the order of the rows. In '+earlier+', neighboring hospitals in the file had an interval width correlation of '+
          value("train_adjacent",n=>n.toFixed(3))+'. In '+target+' 2026 it was '+value("target_adjacent",n=>n.toFixed(3))+
          '. The file is organized by provider ID, which also groups hospitals geographically.')+
        '<div class="usage">'+source("benchmark","See the math and evidence")+'</div>');
  }

  function quality(state,helpers) {
    const {detail,metric,warehouse}=helpers;
    const a=data.audit;
    const value=(key,format)=>metric(a,key,format);
    // Use the same zero and maximum on both sides. A full bar is 150%
    // of the published rate. Each cell carries its own SQL band selector.
    const bar=(row,edition)=>{
      const field=edition+"_width", key=field+"_"+row.band, width=row[field];
      return '<td><div class="intervalBar"><i aria-hidden="true" style="width:'+(width/1.5)+
        '%"></i>'+metric({[key]:width},key,percent)+'</div></td>';
    };
    const bands=["25–49","50–99","100–199","200–499","500+"];
    const scope='<label class="studyScope">Investigation<select id="intervalScope">'+
        '<option value="0"'+(!state.intervalScope?' selected':'')+'>Hip and knee complications</option>'+
        '<option value="1"'+(state.intervalScope?' selected':'')+'>All 18 withdrawn measures</option></select></label>';
    if (state.intervalScope) return scope+withdrawalReport(state,helpers);
    return scope+replay(state,helpers)+
      detail("What changed between the original CMS files?",
      text('CMS compared '+value("unchanged")+' hospitals with the national rate in August 2026 and withdrew the comparisons in September.')+
      '<div class="checkStats">'+stat("Hospital records paired",value("matched"))+
      stat("Intervals removed",value("removed"))+stat("Rates or counts changed",value("changed"))+'</div>'+
      '<figure class="widthChart"><figcaption><b>Did more cases mean a narrower interval?</b>'+
      caption('Median interval width as a share of each hospital’s rate. Shorter bars mean less relative uncertainty.')+'</figcaption>'+
      '<table><thead><tr><th scope="col">Cases</th><th scope="col">May 2026</th><th scope="col">August · withdrawn</th></tr></thead><tbody>'+
      data.widths.map((row,i)=>'<tr><th scope="row">'+bands[i]+'</th>'+bar(row,"may")+bar(row,"august")+'</tr>').join("")+
      '</tbody></table></figure>'+
      text('In May, intervals narrowed as case counts rose. In August, they barely budged. The methods and reporting window changed, too. I’d keep the rates and leave the comparisons out of any ranking.'))+
      detail("Could the labels simply be wrong?",text('Compare the entire interval with the national rate of '+value("benchmark",percent)+
        '. Below it means better, above it means worse, and overlap means no detectable difference. I found '+value("inconsistent")+
        ' mismatches in '+value("unchanged")+' published rates at displayed precision. '+value("touching")+
        ' intervals touched the boundary. A label can agree with a faulty interval.')+
        text('I matched each hospital and measure for April 2023 through March 2025. Of the '+value("labels")+
        ' labels that disappeared, '+value("small")+' said there were too few cases. Those hospitals never had published rates for this period.'))+
      detail("What did CMS say went wrong?",text('On September 11, CMS reported duplicate complication rows, eligibility errors, conflicting counts, and date issues in hospital-specific reports. CMS said those corrections left the results intact. '+notice(84))+
        text('A week later, CMS announced the withdrawal of national comparisons and intervals across 18 measures. CMS did not link the two problems or identify the calculation error. '+notice(89)))+
      detail("Did this happen beyond joint replacements?",
        text('I checked readmission and mortality measures, too. The link between case count and interval width weakened across those measures. Four outpatient measures kept nearly identical patterns and still had intervals in September.')+
        text('That points beyond a hip and knee reporting glitch. The outpatient measures cover different patients and dates, so the comparison can’t isolate a cause.')+
        (warehouse ? '<a data-catalog data-metric="other_measures" href="catalog.html">Compare rates and outpatient controls in SQL ↗</a>' :
          source("benchmark","Compare the other measures")))+
      detail("Check the comparison across releases",text('May covers three years through March 2024. August covers two through March 2025 and includes Medicare Advantage. I divided the difference between the interval endpoints by the hospital’s published rate, then took the median within each group.')+
        text('Among the 35 hospitals with at least 500 cases in both files, median relative width rose from 71.0% to 132.4%. The public summaries cannot recover the corrected intervals.')+
        source("benchmark","See the archives, counts, and methods"));
  }

  function enrollment(state,{heading,choose,detail,metric}) {
    const y=state.checkYear, base=state.rateBase;
    const row=data.coverage.find(r=>r.year===y && r.scenario===base);
    const value=(key,format)=>metric(row,key,format);
    const grew=row.fewer<0;
    const rate=["the 2017 rate","the "+y+" rate","the average of both rates"][base];
    return heading("Joint replacement stays · DRG 470","How much of the decline could enrollment explain?")+
      text('What if only the number of people with Original Medicare Part A coverage changed? Try holding the stay rate at either year’s level.')+
      '<div class="checkChoices">'+years("checkYear",y,2018)+'<div><span>Hold the stay rate fixed at</span>'+
        choose("rateBase",["2017",String(y),"Average"],"Fixed stay rate")+'</div></div>'+
      '<div class="checkResult" role="status"><strong>'+value("share",percent)+'</strong><div>'+
        (grew?'Enrollment grew slightly. Using '+rate+' adds '+value("fewer",n=>Math.abs(n).toLocaleString("en-US"))+' stays, moving against the decline.':
         'At '+rate+', the enrollment change accounts for '+value("fewer")+' of the '+value("decline")+' fewer stays in '+y+'.')+'</div></div>'+
      '<table class="checkTable"><thead><tr><th>Original Medicare</th><th>2017</th><th>'+y+'</th></tr></thead><tbody>'+
        '<tr><th>Part A person-years</th><td>'+value("part_a_2017")+'</td><td>'+value("part_a")+'</td></tr>'+
        '<tr><th>Stays</th><td>'+value("baseline")+'</td><td>'+value("stays")+'</td></tr>'+
        '<tr><th>Stays per 100,000</th><td>'+value("rate_2017")+'</td><td>'+value("rate_now")+'</td></tr></tbody></table>'+
      text('Even after accounting for enrollment, the stay rate fell '+value("rate_drop",percent)+
        '. The inpatient file alone can’t tell us who had outpatient surgery instead.')+
      detail("Why does changing the rate matter?",text('Stays equal enrollment times the stay rate. Both changed. Using the earlier or later rate assigns their interaction to different parts of the decline. Averaging the rates splits that interaction evenly.')+
        text('I divided 12 monthly Part A counts by 12 to measure coverage in person-years. Including Medicare Advantage in the denominator would mix populations. Never add this percentage to the outpatient comparison. The same people could contribute to both.')+
        source("enrollment","Check the monthly CMS counts"));
  }

  function spending(state,{heading,detail,metric,cents}) {
    const y=state.spendYear, row=data.spending.find(r=>r.year===y);
    const value=(key,format)=>metric(row,key,format);
    const gap=key=>value(key,n=>(n>0?"+":"")+cents(n));
    const rank=(st,kind,order)=>'<td>'+value(st+"_"+kind,cents)+'<small>Rank '+value(st+"_"+order)+'</small></td>';
    return heading("Original Medicare · Spending per beneficiary",
      row.actual_gap>0?"Why does Florida pass California at standardized prices?":"Florida stays ahead of California. How much does the gap change?")+
      '<div class="checkChoices">'+years("spendYear",y,2014)+
        '<div>'+value("moved")+' of '+value("jurisdictions")+' ranks change after CMS standardizes payments.</div></div>'+
      '<table class="checkTable"><thead><tr><th>Residence</th><th>Actual</th><th>Standardized</th></tr></thead><tbody>'+
      '<tr><th>California</th>'+rank("ca","actual","before")+rank("ca","standard","after")+'</tr>'+
      '<tr><th>Florida</th>'+rank("fl","actual","before")+rank("fl","standard","after")+'</tr>'+
      '<tr><th>CA minus FL</th><td>'+gap("actual_gap")+'</td><td>'+gap("standard_gap")+'</td></tr></tbody></table>'+
      text('CMS adjusts for differences in what Medicare pays for the same service. Florida residents also had more inpatient stays per 1,000 beneficiaries, '+value("fl_stays")+' versus '+value("ca_stays")+' in California.')+
      text('The comparison reverses in every year from 2015 through 2024. Only 2014 breaks the pattern.')+
      detail("Does spending variation disappear?",text('Across the 50 states and DC, the standard deviation as a share of the mean went from '+
        value("actual_spread",n=>n.toFixed(2)+"%")+' to '+value("standard_spread",n=>n.toFixed(2)+"%")+
        '. Each jurisdiction counts once. Ranks can move even when the spread barely changes.')+
        text('This is all-age spending by beneficiary residence. Standardization leaves differences in health needs, service use, and care mix. It cannot establish that a state delivers better value.')+
        source("geography","Check the CMS spending definitions"));
  }

  function render(state,api) {
    const tabs=api.choose("checkMode",["Quality","Enrollment","Spending"],"Medicare cross-checks");
    // Offline readers see the same numbers with a source link. Only the
    // hosted edition can execute these comparisons against all four tables.
    const metric=(row,key,format=api.fmt)=>api.warehouse ?
      api.studyMetric(row,key,format(row[key])) : format(row[key]);
    const helpers={...api,metric};
    return '<div class="checkTabs">'+tabs+'</div>'+
      (state.checkMode===0 ? quality(state,helpers) : state.checkMode===1 ?
        enrollment(state,helpers) : spending(state,helpers))+
      '<div class="usage">'+(api.warehouse ? 'Select a figure to run its SQL.' :
        '<a data-catalog href="catalog.html">Inspect the original SQL</a>')+'</div>';
  }
  return {render};
})();
