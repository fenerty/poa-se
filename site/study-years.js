/* Out-of-year check of Courtney et al. Keep the published threshold fixed.
 * The small chart reads signed, pre-verified gaps. Clicking a figure on the
 * hosted site runs a separate aggregation over that year's provider rows.
 * Only one clock is plotted at a time because FY and CY overlap.
 */
const studyYears = (() => {
  "use strict";
  const data=window.POA_STUDY_YEARS, history=window.POA_INPATIENT;
  const ready=!!data && data.release===history?.id && data.cutoff===100 &&
    data.claims===history.manifest.claims && data.financial===history.manifest.financial;
  const code = r=>r.period+r.year;
  const lookup = name=>ready && data.rows.find(r=>code(r)===name);
  const unit = state=>state.seriesUnit ? "stay" : "hospital";
  const metric = state=>unit(state)+"_mix";
  const sources = '<a href="https://www.cms.gov/priorities/innovation/media/document/cjr-model-faqs-py6-8#page=19" target="_blank" rel="noopener">CMS outpatient rules ↗</a>'+
    '<a href="https://www.cms.gov/files/document/covid-vax-ifc-4.pdf#page=110" target="_blank" rel="noopener">CMS coding changes ↗</a>';

  function trend(rows,selected,key,signed) {
    // The common scale keeps the sign and magnitude comparable when the
    // reader switches exposure units or goes from fiscal to calendar years.
    const keys=["hospital_gap","hospital_mix","stay_gap","stay_mix"];
    const extent=Math.ceil(Math.max(...data.rows.flatMap(r=>keys.map(k=>Math.abs(r[k]))))/250)*250;
    const x=i=>100*(i+.5)/rows.length;
    const y=v=>50-50*v/extent;
    const path=suffix=>rows.map((r,i)=>(i?"L":"M")+x(i).toFixed(2)+" "+y(r[key+suffix]).toFixed(2)).join(" ");
    // Full-height buttons put the actual year under each point, with a
    // generous pointer target and a spoken value for keyboard navigation.
    const buttons=rows.map(r=>{
      const name=code(r), actual=r[key+"_gap"], adjusted=r[key+"_mix"];
      const label=name+", observed "+signed(actual)+", same state mix "+signed(adjusted);
      return '<button data-edition="'+name+'" title="'+label+'" aria-label="'+label+'" aria-pressed="'+
        (name===code(selected))+'"><i class="observed" style="top:'+y(actual)+'%"></i>'+
        '<i class="balanced" style="top:'+y(adjusted)+'%"></i><span><small>20</small>'+String(r.year).slice(2)+'</span></button>';
    }).join("");
    const ticks=(n)=>"$"+n.toLocaleString("en-US");
    return '<div class="yearKey"><span>Observed</span><span>Same state mix</span></div>'+
      '<div class="yearPlot" role="group" aria-label="Choose a year to compare payments">'+
      '<div class="yearAxis" aria-hidden="true"><span>'+ticks(extent)+'</span><span>$0</span><span>−'+ticks(extent)+'</span></div>'+
      '<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'+
        '<path class="yearZero" d="M0 50 H100"/><path class="observed" d="'+path("_gap")+'"/>'+
        '<path class="balanced" d="'+path("_mix")+'"/></svg>'+buttons+'</div>';
  }

  function takeaway(r,key) {
    if (code(r)==="FY2014") return "The paper’s direction holds. North Dakota and D.C. have no disclosed lower-volume hospital. The other 49 states let us compare both groups.";
    if (key==="stay" && code(r)==="CY2023")
      return "This year is close to a tie. Move just one South Dakota hospital with exactly 100 stays to the higher group, as the abstract suggests, and the adjusted gap becomes +$2.23.";
    if (code(r)==="CY2024" && key==="stay")
      return "The sign flips. In the 34 shared states, New York accounts for 21.3% of higher-volume stays and just 4.2% of lower-volume stays. Payments there are above average in both groups.";
    if (r[key+"_gap"]<0 && r[key+"_mix"]>0)
      return "The busier hospitals received more per stay overall. When both groups have the same state mix, the lower-volume hospitals come out ahead.";
    if (r.period==="FY" && r.year<2014)
      return "CMS published only the 100 most common diagnosis groups that year. Joint replacement made the list, so we can still compare its disclosed stays.";
    return "Medicare paid more per stay at lower-volume hospitals. Giving each state the same share in both groups preserves that direction.";
  }

  function render(state,helpers) {
    const r=lookup(state.edition);
    if (!r) return '<p role="alert">The study files have different release dates. Reload to get a matching edition.</p>';
    const {heading,choose,detail,fmt,signedGap,studyMetric,warehouse}=helpers;
    const key=unit(state), byStay=key==="stay";
    const rows=data.rows.filter(row=>row.period===r.period);
    const phase = r.period==="FY" ? "fiscal" : "calendar";
    const figure=(title,suffix)=>{
      const field=key+suffix, value=signedGap(r[field]);
      const linked=warehouse ? studyMetric(r,field,value) : value;
      return '<div><span>'+title+'</span><b>'+linked+'</b></div>';
    };
    const population=fmt(r.hospitals)+' hospitals · '+fmt(r.stays)+' disclosed stays';
    const method=byStay ? "I average payments across discharges. A state’s weight is its share of all stays in the shared states." :
      "Each hospital’s average gets one vote, as in the paper. A state’s weight is its share of all hospitals in the shared states.";
    return '<div id="annualStudy">'+heading("Medicare joint replacement  /  MS-DRG 470","Does the gap hold up over time?")+
      '<p class="intro">In the 2014 study, Medicare paid more per stay at hospitals with 100 or fewer stays. I kept that cutoff and included every hospital reporting this group each year.</p>'+
      '<div class="yearControls">'+choose("seriesClock",["Fiscal 2011–17","Calendar 2013–24"],"Choose a reporting calendar")+
        choose("seriesUnit",["Each hospital","Each stay"],"What gets equal weight?")+'</div>'+
      '<section class="yearCard" aria-label="Payment gap in dollars per stay">'+
        '<div class="yearCaption"><b>'+code(r)+'</b><span>'+population+'</span></div>'+
        '<p class="yearDef">Medicare per stay · Lower minus higher volume</p>'+
        '<div class="yearFigures" role="status" aria-atomic="true">'+figure("Observed","_gap")+
          figure("Shared states","_common")+figure("Same state mix","_mix")+'</div>'+
        trend(rows,r,key,signedGap)+
        '<p class="yearNote">'+takeaway(r,key)+'</p>'+
        '<p class="caption">Both groups appear in '+r.common_states+' of '+r.states+' jurisdictions, covering '+
          fmt(r.common_hospitals)+' hospitals and '+fmt(r.common_stays)+' stays.'+
          (byStay?' The gap is positive in '+r.positive_states+' of those '+r.common_states+'.':'')+'</p>'+
      '</section>'+
      '<p class="yearFinding">'+(byStay ?
        'After adjusting for geography, the gap stays positive in all seven fiscal files and 11 of 12 calendar files. The lone exception is 2023 at −$4.39 per stay.' :
        'The unadjusted hospital comparison turns negative in 2022–24. With a common state mix, all seven fiscal and all 12 calendar files show a positive gap.')+'</p>'+
      (warehouse?'':'<p class="caption">This ZIP includes the annual results and Python source. Running each year’s SQL requires the <a href="https://apf.fyi/poa-se/site/paired.html?demo=years&amp;v=interval1">hosted warehouse</a>.</p>')+
      '<button type="button" class="details-link" data-choice="studyMode" value="2">Where did the missing inpatient stays go? →</button>'+
      detail("How do the three numbers differ?",
        '<p><b>Observed.</b> Use every hospital that disclosed this diagnosis group. There is no financial reporting date filter. '+method+'</p>'+
        '<p><b>Shared states.</b> Keep only states with a hospital in both groups, including D.C. when eligible. Each group still has its own geographic distribution.</p>'+
        '<p><b>Same state mix.</b> Compute each state’s payment gap, then weight it by the state’s combined share across both groups. Both sides now have the same state shares. Patients and local payment rates can still differ.</p>'+
        '<p>A positive amount means Medicare paid more per stay in the lower-volume group. This comparison cannot establish what moving a patient would save.</p>')+
      detail("Who is in "+code(r)+"?",
        '<p>This '+phase+' file covers '+(r.period==="FY"?'October '+(r.year-1)+' through September '+r.year:'January through December '+r.year)+
        '. The editions overlap. I keep them separate and compare nominal dollars within each edition.</p>'+
        '<table class="studyTable"><thead><tr><th>Volume</th><th>Hospitals</th><th>Stays</th><th>Per stay</th></tr></thead><tbody>'+
        ["low","high"].map((side,i)=>'<tr><th scope="row">'+(i?'> 100':'≤ 100')+'</th><td>'+fmt(r[side+"_hospitals"])+'</td><td>'+
          fmt(r[side+"_cases"])+'</td><td>'+helpers.cents(r[side+"_"+key+"_mean"])+'</td></tr>').join("")+'</tbody></table>'+
        '<p>CMS suppresses groups with ten or fewer stays. The comparison includes the disclosed inpatient records for this year. Hospitals can enter, leave, or change groups.</p>')+
      detail("Why might recent years look different?",
        '<p>In calendar 2017, the files disclosed 513,699 stays in this inpatient group. By 2024, they disclosed 59,121. A hospital can perform many joint replacements and still have few inpatient stays in this file.</p>'+
        '<p>Medicare allowed outpatient payment for total knee replacements in 2018 and total hip replacements in 2020. In October 2020, some hip fracture cases moved into separate billing groups. These changes limit comparisons over time. The summaries cannot tell us how much each change explains.</p>'+
        '<div class="usage">'+sources+'</div>')+
      detail("Compare every year side by side",
        '<p>Lower minus higher volume, in dollars per stay. Each '+(byStay?'stay':'hospital')+' has equal weight. Fiscal and calendar files overlap.</p>'+
        ["FY","CY"].map(p=>'<table class="studyTable"><thead><tr><th scope="col">'+(p==="FY"?"Fiscal":"Calendar")+
          '</th><th scope="col">Observed</th><th scope="col">Shared states</th><th scope="col">Same mix</th></tr></thead><tbody>'+
          data.rows.filter(row=>row.period===p).map(row=>'<tr'+(r===row?' class="selectedEdition"':'')+'><th scope="row">'+row.year+
            '</th>'+["_gap","_common","_mix"].map(field=>'<td>'+signedGap(row[key+field])+'</td>').join("")+'</tr>').join("")+
          '</tbody></table>').join(""))+
      '<div class="usage"><a href="../docs/claims-research.md#does-the-payment-gap-hold-up-over-time">Methods and sensitivity checks</a>'+
        '<a href="../pipeline/study_years.py">Read the Python calculation</a></div></div>';
  }
  return {lookup,metric,render};
})();
