/* A stay, an outpatient facility service, and a surgeon's submission
 * are three different units. The controls compare their scale. They never
 * join patients or treat both sides of a bill as two operations. */
const outpatient = (() => {
  "use strict";
  const data=window.POA_SETTINGS;
  const extra=s=>s.careExtra===1 && (s.careSource===1 || s.careYear>=2020);
  const rounded=(x,places=100)=>studyReplay.rounded(x,places);

  // Fail on missing required observations. Pre-coverage rows are absent,
  // and an undisclosed count must never become a reported zero.
  function estimate(state) {
    const year=state.careYear, professional=state.careSource===1, expanded=extra(state);
    if (!data || year<2018 || year>2024) return;
    let result;
    if (professional) {
      const count=(y,setting)=>data.psps.find(r=>r[0]===y && r[1]===setting)?.[2];
      const other=y=>count(y,"OP")+(expanded?count(y,"ASC"):0);
      result={baseline:count(2017,"IP"), inpatient:count(year,"IP"),
        growth:other(year)-other(2017), outpatient:count(year,"OP"), centers:count(year,"ASC")};
    } else {
      const source=y=>data.rows.filter(r=>r.year===y);
      const rows=source(year), base=source(2017).find(r=>r.code==="470");
      const ip=rows.filter(r=>r.code==="470" || (expanded && r.code==="522"));
      const op=rows.filter(r=>r.code==="27130" || r.code==="27447");
      if (!base || ip.length!==(expanded?2:1) || op.length!==(year<2020?1:2)) return;
      const units=list=>list.reduce((total,r)=>total+r.units,0);
      const price=list=>rounded(list.reduce((total,r)=>total+r.units*Number(r.unit_payment),0)/units(list));
      const match=data.aligned?.find(t=>t.year===year && t.expanded===expanded);
      if (!match) return;
      result={aligned_pct:match.aligned_pct, adjusted_gap:match.adjusted_gap, lower_count:match.lower_count,
        baseline:base.units, inpatient:units(ip), outpatient:units(op), growth:units(op),
        base_payment:rounded(Number(base.unit_payment)), inpatient_payment:price(ip),
        outpatient_payment:price(op), blended:price([...ip,...op])};
    }
    result.decline=result.baseline-result.inpatient;
    result.relative_pct=rounded(100*result.growth/result.decline,10);
    return Object.values(result).every(Number.isFinite) ? result : undefined;
  }

  function render(state,{heading,choose,detail,fmt,cents,studyMetric,warehouse}) {
    const r=estimate(state);
    if (!r) return '<p role="alert">The care setting files are incomplete. Reload the current release.</p>';
    const professional=state.careSource===1, year=state.careYear, expanded=extra(state);
    const value=(key,format=fmt)=>warehouse?studyMetric(r,key,format(r[key])):format(r[key]);
    const scale=Math.max(r.decline,r.growth);
    const bar=(label,key)=>'<div class="careBar"><span>'+label+'</span><b>'+value(key)+'</b>'+
      '<div><i style="width:'+(100*r[key]/scale)+'%"></i></div></div>';
    const opts=[2024,2023,2022,2021,2020,2019,2018].map(y=>
      '<option'+(year===y?' selected':'')+'>'+y+'</option>').join("");
    const interpretation=professional ?
      '<p class="yearNote">Surgeons submitted '+value("outpatient")+' hospital outpatient services and '+
      value("centers")+' surgery center services in '+year+'. '+
      (r.relative_pct>100?"Growth exceeded the inpatient decline. Total volume and disclosure can change too.":
        "The comparison subtracts the disclosed 2017 counts.")+'</p>'+
      '<p class="caption">These bills can include denials. Small cells are hidden, including all 2017 surgery center hip counts. Never add this series to facility bills.</p>' :
      '<p class="yearNote">Medicare paid '+value("inpatient_payment",cents)+' per inpatient stay and '+
      value("outpatient_payment",cents)+' per outpatient service. Counting both gives <b>'+value("blended",cents)+
      '</b> per billing unit, compared with '+value("base_payment",cents)+' per stay in 2017.</p>'+
      '<p class="caption">This is a comparison of billing units in nominal dollars. Hospital files combine different outpatient surgeries, so we can’t repeat the 100-stay comparison across settings.</p>';
    const grouping=professional ? ["Hospitals only","+ surgery centers"] : ["DRG 470","+ hip fractures"];
    return '<div id="outpatientStudy">'+heading("Medicare joint replacement  /  Site of care","Where did the missing stays go?")+
      '<p class="intro">'+(professional ?
        "Follow the same two procedure codes on orthopedic surgeons’ bills. How much did submissions grow outside inpatient hospitals?" :
        "Medicare began covering outpatient knee replacements in 2018 and hip replacements in 2020. How large is that activity compared with the inpatient decline?")+'</p>'+
      '<div class="careControls">'+choose("careSource",["Facilities","Surgeons"],"Billing source")+
        '<label>2017 to <select id="careYear" aria-label="End year">'+opts+'</select></label></div>'+
      '<section class="yearCard careCard" aria-label="Change in disclosed activity">'+
      '<div class="careLead" aria-live="polite"><strong>'+value("relative_pct",x=>x.toFixed(1)+"%")+
      '</strong><span>'+(professional ? (expanded ? "Outpatient and surgery center growth" : "Hospital outpatient growth") : "Hospital outpatient volume")+
        ' relative to the inpatient decline</span></div>'+
      bar(professional?"Fewer inpatient submissions":"Fewer inpatient stays","decline")+
      bar(professional?(expanded?"More outpatient and center submissions":"More outpatient submissions"):
        year<2020?"Outpatient knee replacements":"Outpatient hip and knee replacements","growth")+
      '<p class="caption">'+(professional?"Inpatient submissions":"National DRG "+(expanded?"470 and 522":"470")+" stays")+
      ' fell from '+value("baseline")+' to '+value("inpatient")+'. This comparison cannot track individual patients.</p>'+
      (professional || year>=2020 ? '<div class="careVariant">'+choose("careExtra",grouping,"Comparison scope")+'</div>':'')+
      (expanded && !professional ? '<p class="caption">DRG 522 separates some hip fractures from 470 starting in October 2020. Adding it broadens the comparison.</p>':'')+
      '</section>'+interpretation+
      (professional ? "" : detail("What changes if we match the states?",
        '<p>Maryland is outside the outpatient payment system. Using state totals for the other 49 states and D.C., outpatient volume is '+
        value("aligned_pct",x=>x.toFixed(1)+"%")+' of the inpatient decline. State totals can differ slightly from the published national counts.</p>'+
        '<p>Outpatient payments averaged less in '+value("lower_count")+' of those 50 jurisdictions. Giving each location the same weight in both groups puts the outpatient average '+
        value("adjusted_gap",cents)+' below inpatient in '+year+'. The weights reflect combined stays and outpatient services. Patient needs can still differ.</p>'))+
      detail("Can we redo the 100-stay study?",
        '<p>We can still compare inpatient hospitals. We lose the hospital identifier when we isolate outpatient hips and knees. The hospital file groups those procedures with other surgeries.</p>'+
        '<p>In 2024, the whole outpatient billing group contained 364,964 services. Just 317,419 were the two procedures. Using the full group would add 47,545 other services.</p>'+
        '<p>We would need procedure counts and payments by hospital to regroup hospitals at 100 and test the payment gap across settings.</p>')+
      detail("Which numbers belong together?",
        '<p>The facility comparison uses national Medicare fee-for-service summaries. It compares DRG 470 with hospital outpatient codes 27130 and 27447 in APC 5115. The 2017 file has neither outpatient procedure in this group. Surgery centers bill separately.</p>'+
        '<p>The earlier chart adds disclosed hospitals. CMS also publishes national totals. In 2024 those totals include 5,298 more inpatient stays.</p>'+
        '<p>The surgeon comparison holds the two procedure codes fixed across settings. It provides an independent check on the trend. A professional bill and a facility bill can cover the same operation.</p>')+
      '<div class="usage"><a href="../docs/outpatient-sources.md">Facility sources and checks</a>'+
      '<a href="../docs/psps.md">Surgeon billing methods</a></div></div>';
  }
  return {estimate,extra,render};
})();
