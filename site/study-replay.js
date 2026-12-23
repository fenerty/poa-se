/* Courtney et al. (2018), Table 2. Each hospital contributes one DRG 470
 * mean, plus its count of disclosed Medicare stays. Bucket sums let the
 * chart follow a drag without fetching a file or running SQL per pixel.
 * The editor independently rebuilds the chosen comparison from hospital
 * rows. A change in population must never reuse the previous denominators.
 */
const studyReplay = (() => {
  "use strict";
  const data = window.POA_STUDY_REPLAY;
  const history = window.POA_INPATIENT;
  const ready = !!data && data.release===history?.id &&
    data.claims===history.manifest.claims && data.financial===history.manifest.financial;
  const curves = new Map();
  // SQL round() resolves ties away from zero, including negative gaps.
  const rounded = (x,scale=1)=>Math.sign(x)*Math.round(Math.abs(x)*scale)/scale;
  const paper = {period:0,subset:0,weighting:0,cutoff:100,rounding:0};
  const metric = state=>state.rounding ? "unrounded" : "round_first";
  const period = state=>state.period ? "CY" : "FY";
  const cohort = state=>state.subset ? "aligned" : "all";
  function curve(state) {
    const id = [period(state),cohort(state),state.weighting].join("-");
    if (curves.has(id)) return curves.get(id);
    const rows = data.bins[period(state)][cohort(state)];
    // Compress only the lookup key at the two ends. The original stay
    // counts (including hospitals above 250) always supply the weights.
    const totals = () => ({hospitals:0,cases:0,payments:0,income:0,revenue:0});
    function add(group,row) {
      group.hospitals+=row[1];
      group.cases+=row[2];
      group.payments+=state.weighting ? row[4] : row[3];
      if (state.subset) {
        group.income+=row[5];
        group.revenue+=row[6];
      }
    }
    const points = [];
    for (let cut=data.min;cut<=data.max;cut++) {
      const low=totals(), high=totals();
      for (const row of rows) add(row[0]<=cut ? low : high,row);
      const point = {cutoff:cut};
      for (const [prefix,group] of [["low",low],["high",high]]) {
        point[prefix+"_hospitals"]=group.hospitals;
        point[prefix+"_cases"]=group.cases;
        point[prefix+"_mean"]=group.payments/(state.weighting ? group.cases : group.hospitals);
        point[prefix+"_margin"]=group.revenue ? group.income/group.revenue : null;
      }
      point.gap=point.low_mean-point.high_mean;
      point.round_first=rounded(point.gap)*point.low_cases;
      point.unrounded=rounded(point.gap*point.low_cases,100);
      points.push(point);
    }
    curves.set(id,points);
    return points;
  }
  const current = state=>curve(state)[state.cutoff-data.min];
  // Plot the entire tested range. Keep zero in view when every point
  // is positive, and leave room below it for a reversal. Axis labels
  // update when switching populations, never while dragging the cutoff.
  function plot(state) {
    const key=metric(state), points=curve(state);
    const values=points.map(p=>p[key]);
    const top=Math.ceil(Math.max(...values)/1e6);
    const bottom=Math.floor(Math.min(0,...values)/1e6);
    const y=v=>100*(top-v/1e6)/(top-bottom);
    const x=i=>100*i/(points.length-1);
    const path=values.map((v,i)=>(i?"L":"M")+x(i).toFixed(2)+" "+y(v).toFixed(2)).join(" ");
    const baseline=y(0);
    return '<div class="sensitivity" aria-hidden="true">'+
      '<span class="scaleTop">$'+top+'M</span><span class="scaleBottom">'+(bottom?"−$"+Math.abs(bottom)+"M":"$0")+'</span>'+
      '<div class="plotArea"><svg viewBox="0 0 100 100" preserveAspectRatio="none">'+
      '<path class="replayFill" d="'+path+' L100 '+baseline+' L0 '+baseline+' Z"/>'+
      '<path class="replayZero" d="M0 '+baseline+' H100"/><path class="replayLine" d="'+path+'"/></svg>'+
      '<i class="paperMarker" style="left:'+x(100-data.min)+'%"></i>'+
      '<i id="studyCursor" data-top="'+top+'" data-bottom="'+bottom+'"><i></i></i></div></div>';
  }
  function position(state) {
    const cursor=document.getElementById("studyCursor");
    const value=current(state)[metric(state)]/1e6;
    const {top,bottom}=cursor.dataset;
    cursor.style.left=100*(state.cutoff-data.min)/(data.max-data.min)+"%";
    cursor.firstElementChild.style.top=100*(top-value)/(top-bottom)+"%";
  }
  return {ready,paper,metric,period,cohort,current,curve,rounded,plot,position};
})();
