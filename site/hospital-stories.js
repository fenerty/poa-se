/* Two investigations share the same handoff to the SQL editor. The slide
 * reads the checked display projection. Selecting a number asks DuckDB to
 * run its original model on public Parquet, using only bounded selectors.
 * The offline ZIP opens the same model in the project file browser. */
const hospitalStories = (() => {
  "use strict";
  const data=window.POA_HOSPITAL_STUDIES;
  const markup=window.POA_MARKUP;
  const defaults=()=>({
    bayView:0, bayDrg:192, bayMeasure:0, bayYear:2024, markupMode:0, markupMeasure:0,
    incomeView:0, incomeYear:2020, incomeExact:0, incomeProvider:0, markupRoster:0
  });
  function restore(state, saved) {
    // Resume tokens can come from earlier editions. A stale provider or
    // DRG must not select an unrelated row by position in an array.
    for (const [key,max] of Object.entries({bayView:2,bayMeasure:2,markupMode:1,markupMeasure:2,
                                           incomeView:2,incomeExact:1,markupRoster:1})) {
      if (/^[0-2]$/.test(saved[key]) && +saved[key]<=max) state[key]=+saved[key];
    }
    if (data.groups.some(row=>+row.drg===+saved.bayDrg)) state.bayDrg=+saved.bayDrg;
    if (data.timeline.some(row=>row.year===+saved.bayYear)) state.bayYear=+saved.bayYear;
    if (data.income.some(row=>row.year===+saved.incomeYear)) state.incomeYear=+saved.incomeYear;
    if (data.funding.some(row=>+row.ccn===+saved.incomeProvider)) state.incomeProvider=+saved.incomeProvider;
  }
  const paths={
    groups:["warehouse/bayonne.sql",1], timeline:["warehouse/bayonne.sql",40],
    filings:["warehouse/bayonne.sql",66], forefront:["warehouse/bayonne.sql",96],
    markup:["warehouse/markup_study.sql",1], roster:["pipeline/markup_study.py",1],
    income:["warehouse/hospital_income.sql",1], funding:["warehouse/hospital_income.sql",61]
  };
  function route(step,state,params,link,warehouse) {
    const target=link.dataset.model ? link : document.querySelector("#story [data-study-primary]");
    if (!target) return;
    const {model,metric,filter,year}=target.dataset;
    params.delete("example");
    if (warehouse && metric) {
      params.set("scope",model);
      params.set("metric",metric);
      if (filter) params.set("scenario",filter);
      if (year) params.set("year",year);
    } else {
      const [file,line]=paths[model];
      params.set("panel","files");
      params.set("file",file);
      params.set("line",line);
    }
  }
  const esc=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
  const num=n=>n.toLocaleString("en-US");
  const money=n=>(n<0?"−":"")+"$"+num(Math.round(Math.abs(n)));
  const compact=n=>Math.abs(n)<100000 ? money(n) :
    (n<0?"−":"")+"$"+(Math.abs(n)/1e6).toFixed(1)+"M";
  const pct=(n,digits=2)=>(n<0?"−":n>0?"+":"")+Math.abs(n).toFixed(digits)+"%";
  const ordinal=n=>num(n)+((n%100>=11 && n%100<=13) ? "th" : ({1:"st",2:"nd",3:"rd"}[n%10]||"th"));
  const color=n=>n<0?"negative":n>0?"positive":"";
  const link=(url,title)=>'<a href="'+url+'" target="_blank" rel="noopener">'+title+' ↗</a>';
  const source=(model,label,primary=false)=>'<a href="catalog.html" data-catalog data-model="'+model+'" '+
    (primary?'data-study-primary':'')+'>'+label+' ↗</a>';
  const notes=(api,model,label,body)=>api.detail(label,body+
    '<div class="usage">'+source(model,"Open the model")+
    link(model==="markup"?"../docs/markup-study.md":"../docs/hospital-studies.md","Methods and sources")+'</div>');
  const hints=(api,model)=>'<p class="hsHint">'+(api.warehouse ?
    'Select an underlined figure to run its SQL.' : source(model,"Inspect the SQL",true)+' · Offline results')+'</p>';
  // Each linked figure identifies a single output column. Keep the unrounded
  // number for the comparison badge, even when the label shows millions.
  function numbers(api,model,row,filter="",year="") {
    return (key,format=num,primary=false)=>{
      const value=row[key];
      if (value==null) return "Unavailable";
      const label=esc(format(value));
      if (!api.warehouse) return label;
      return '<a class="metric" href="catalog.html" data-catalog data-model="'+model+'" data-metric="'+key+
        '" data-expected="'+value+'" data-filter="'+esc(filter)+'" data-year="'+year+'" '+
        (primary?'data-study-primary':'')+'>'+label+'</a>';
    };
  }
  const control=(key,value,selected,label,attrs="")=>
    '<button type="button" data-choice="'+key+'" value="'+value+'" aria-pressed="'+(value===selected)+'" '+attrs+'>'+label+'</button>';
  const next=(key,value,label)=>'<button class="hsMore" data-choice="'+key+'" value="'+value+'">'+label+' →</button>';
  const bar=(n,den)=>'<i class="hsBar"><i style="width:'+Math.min(100,n/den*100)+'%"></i></i>';
  const fact=(label,value,cls="")=>'<div><span>'+label+'</span><b class="'+cls+'">'+value+'</b></div>';
  const article=link("https://www.chron.com/news/nation-world/article/N-J-hospital-leads-list-for-highest-billing-rates-4526553.php","New York Times");
  const paper=link("https://jamanetwork.com/journals/jama-health-forum/fullarticle/2792401","JAMA Health Forum");

  function billing(state,api) {
    const selected=data.groups.find(g=>+g.drg===state.bayDrg);
    const val=numbers(api,"groups",selected,selected.drg);
    const types=[
      ["Billed charges","charge_usd","charge_rank","first_charges","the hospital billed"],
      ["Total payment","total_usd","total_rank","first_total","the hospital received in total"],
      ["Medicare share","medicare_usd","medicare_rank","first_medicare","Medicare itself paid"]
    ];
    const [,usd,rank,first,meaning]=types[state.bayMeasure];
    const fraction=(selected[rank]-1)/Math.max(1,selected.reporting_providers-1);
    const previous=document.querySelector(".hsTrack i")?.style.left || fraction*100+"%";
    const filing=data.filings.find(x=>x.file_year===2011);
    const filed=numbers(api,"filings",filing,"",2011);
    const study=numbers(api,"forefront",data.forefront[0]);
    const tia=numbers(api,"groups",data.groups.find(g=>g.drg==="069"),"069");
    const special={"192":"COPD without a qualifying complication or comorbidity","069":"Transient ischemia","292":"Heart failure and shock with complications"};
    const options=data.groups.map(g=>'<option value="'+Number(g.drg)+'" '+(g===selected?"selected":"")+'>'+
      g.drg+' · '+esc(special[g.drg]||g.drg_desc)+'</option>').join("");
    return '<p class="hsLead">The '+article+' found that Bayonne Medical Center billed more than any other hospital for several types of care. Switch to payments to see what it actually received for the same type of stay.</p>'+
      '<label class="hsSelect">Type of stay · Federal FY2011<select id="bayDrg">'+options+'</select></label>'+
      '<div class="hsChoices" role="group" aria-label="Rank hospitals by">'+types.map(([label,key],i)=>
        control("bayMeasure",i,state.bayMeasure,'<span>'+label+'</span><b>'+money(selected[key])+'</b>')).join("")+'</div>'+
      '<div class="hsRank" aria-live="polite"><div class="hsRankLine"><div><strong>'+val(rank,ordinal,true)+'</strong> of '+val("reporting_providers")+
        '</div><span>'+val(usd,money)+' per stay</span></div>'+
        '<div class="hsTrack" aria-hidden="true"><i style="--previous:'+previous+';left:'+fraction*100+'%"></i></div>'+
        '<div class="hsScale"><span>Highest</span><span>Lowest</span></div>'+
        '<p>'+(state.bayMeasure===0 ?
          'Bayonne billed the most in <b>'+val(first)+' of '+val("disclosed_groups")+'</b> groups with published data. How often did it get paid the most?' :
          'Bayonne led on charges in '+val("first_charges")+' groups. Ranked by what '+meaning+', it came first in <b>'+val(first)+'</b> but still placed in the top half in <b>all '+val(state.bayMeasure===1?"high_total":"high_medicare")+'</b>.')+'</p></div>'+
      '<div class="hsNext">'+next("bayView",1,"Did those charges translate into profit?")+'</div>'+
      hints(api,"groups")+
      notes(api,"groups","What’s included in each payment?",
        '<p>Total payments include Medicare’s share, patient responsibility, and any primary payer contribution. The Medicare share isolates the program’s payment. These are average amounts for '+val("discharges")+' stays at Bayonne, provider 310025, row '+num(selected.source_row)+'. CMS omits groups with fewer than 11 stays.</p>'+
        '<p>For transient ischemia (069), the article’s 24× figure works with total payments ('+tia("times_total")+'×). Using Medicare’s portion gives '+tia("times_medicare")+'×. '+
        link("https://www.hhs.gov/guidance/document/inpatient-charge-data-fy-2011","HHS added that field in 2014")+', after publication. The story also explored private contracts. Public Medicare records cannot tell us what those insurers paid.</p>'+
        '<p>Private insurance can work differently. In 2015, '+link("https://www.beckershospitalreview.com/finance/bayonne-medical-center-charges-patient-17k-for-5-stitches/","Becker’s reported")+' that an insurer paid most of a $17,000 out-of-network bill at Bayonne for five stitches. One emergency visit can’t tell us what insurers typically paid.</p>'+
        '<p>The calendar 2011 filing reports '+filed("patient_service_income",money)+' of patient-service income, matching the article’s $9.3 million. Check that separately. The fiscal claims file and the financial report overlap for nine months.</p>'+
        '<p>Using the same claims, I reproduced the '+link("https://www.healthaffairs.org/content/forefront/types-hospitals-have-high-charge-to-reimbursement-ratios","Health Affairs Forefront")+
        ' mean of '+study("mean_ratio")+'× charges relative to reimbursement. Switching the denominator to Medicare’s share moves the count of hospitals below 1× from '+study("below_one")+' to '+study("below_one_medicare")+'. This is a partial check of the published summary.</p>');
  }

  function timeline(state,api) {
    const row=data.timeline.find(r=>r.year===state.bayYear);
    const val=numbers(api,"timeline",row,"",row.year);
    const peak=Math.max(...data.timeline.map(r=>Math.abs(r.service_income)));
    const counts=data.timeline.filter(r=>r.service_income<0).length;
    // Use one dollar scale above and below the zero line. A transparent
    // minimum touch target surrounds the true height of even the tiny bars.
    const years=data.timeline.map(r=>{
      const positive=r.service_income>=0;
      const bar='<span class="hsStem"><i class="'+color(r.service_income)+'" style="'+
        (positive?"bottom:84%":"top:16%")+';height:'+Math.abs(r.service_income)/peak*78+'%"></i></span>';
      const label=r.year+' · '+money(r.service_income)+' income from care';
      return control("bayYear",r.year,row.year,bar+'<small>'+String(r.year).slice(2)+'</small>',
        'aria-label="'+label+'" title="'+label+'"');
    }).join("");
    const last=data.filings.find(x=>x.file_year===2024);
    const end=numbers(api,"filings",last,"",2024);
    const first=numbers(api,"filings",data.filings.find(x=>x.file_year===2011),"",2011);
    return '<p class="hsLead">Bayonne earned '+first("patient_service_income",compact)+' on patient care in 2011. It lost money on care in '+counts+' of the '+data.timeline.length+' years shown below. Pick a year to compare the bills with the books.</p>'+
      '<div class="hsYearHead"><span>Patient-service income · All payers</span><b class="'+color(row.service_income)+'">'+row.year+' &nbsp; '+val("service_income",compact,true)+'</b></div>'+
      '<div class="hsYears" role="group" aria-label="Choose a calendar year, 2013 through 2024">'+years+'</div>'+
      '<div aria-live="polite"><div class="hsStatRow">'+fact("Medicare inpatient charges",val("charges",compact))+
      fact("Total payments for those stays",val("total_payment",compact))+fact("Charges ÷ payments",val("charge_to_total")+'×')+'</div>'+
      '<p class="hsLead">That ratio ranked '+val("ratio_rank",ordinal)+' of '+val("peers_including_self")+
        ' providers. Across <strong>all payers and services</strong>, Bayonne reported '+val("net_patient_revenue",compact)+
        ' in net patient revenue against '+val("expense",compact)+' in operating expenses.</p></div>'+
      (row.year===2024 ? '<p class="hsNote">Bayonne’s operator entered '+link("https://document.epiq11.com/document/getdocumentbycode?docId=4457528&amp;projectCode=CPX&amp;source=DM#page=3","Chapter 11")+' in November 2024. These accounts can’t establish what caused the bankruptcy.</p>' : "")+
      '<div class="hsNext">'+next("bayView",2,"Try the national comparison")+'</div>'+hints(api,"timeline")+
      notes(api,"timeline","Trace the dollars to the filing",
        '<p>The Medicare ratio uses complete annual inpatient totals for '+val("discharges")+' Original Medicare stays. It cannot explain an all-payer profit or loss. This follow-up uses a different ranking from the 2011 story.</p>'+
        '<p>Report '+esc(row.report_id)+' · '+esc(row.starts)+' to '+esc(row.ends)+' · '+(row.worksheet_status==="exact"?"The summary and worksheet IDs match.":"The worksheet ID differs. I used the financial summary for this year.")+
        ' Net income including other activity was '+val("net_income",money)+'. A provider number may outlast a change in ownership or facilities.</p>'+
        '<p>For a direct check of the 2024 filing, subtract '+end("expense",money)+' in expenses from '+end("revenue",money)+' of net patient revenue. The difference is '+end("calculated_service_income",money)+', matching line 5 of Worksheet G-3, row '+num(last.source_row)+'.</p>');
  }
  // The appendix gives ranks and names. CMS supplies the IDs and stays.
  // Keep the paper's 50 visible even if a hospital has no disclosed rows.
  function rosterTable(rows) {
    const rank=n=>n==null ? "—" : num(n);
    const body=rows.map(r=>'<tr><th scope="row">'+esc(r.name)+
      '<small>'+esc(r.state)+' · '+esc(r.ccn)+'</small></th><td>'+rank(r.rank)+
      '</td><td>'+rank(r.independentRank)+'</td><td>'+(r.stays==null?"Unknown":num(r.stays))+'</td></tr>').join("");
    return '<table class="hsRoster"><thead><tr><th scope="col">Hospital</th><th scope="col">Paper</th>'+
      '<th scope="col">Ours</th><th scope="col">Stays</th></tr></thead><tbody>'+body+'</tbody></table>';
  }

  function national(state,api) {
    const published=state.markupRoster===0;
    const matched=state.markupMode===0;
    // Preserve the original two mode keys so saved independent comparisons
    // keep their meaning. All four cells use the same FY2012 claims release.
    const mode=(published?"published_":"")+(matched?"matched":"pooled");
    const row=markup.rows.find(r=>r.mode===mode);
    const val=numbers(api,"markup",row,mode);
    const [key,title]=[["charge","Billed charges"],["medicare","Medicare payment"],["total","Total payment"]][state.markupMeasure];
    const peer="peer_"+key, diff=key+"_pct";
    const max=Math.max(row[key],row[peer]);
    const compare=(name,field)=>'<div class="hsCompare"><span>'+name+'</span>'+bar(row[field],max)+'<b>'+val(field,money)+'</b></div>';
    const {roster,extras}=markup.published;
    const changes=roster.filter(r=>r.independentRank==null || r.independentRank>50).concat(extras);
    const appendix=link("https://www.murphy.senate.gov/imo/media/doc/50%20Hospitals%20with%20Highest%20Markups.pdf#page=1","Appendix A");
    return '<p class="hsLead">Bai and Anderson found 50 hospitals billing about ten times their costs. I rebuilt the list from CMS filings and matched <strong>'+markup.overlap+' of 50</strong>. Do the other two change the answer?</p>'+
      '<div class="hsSwitch">'+api.choose("markupRoster",["Published 50","Our 50"],"Which high-markup hospitals to compare")+'</div>'+
      '<p class="hsNote hsCoverage">'+val("leaders")+' hospitals · '+val("stays")+' stays. '+
        (published?'CMS published no stays here for Texas General.':'All 50 appear in the claims file.')+'</p>'+
      '<div class="hsSwitch">'+api.choose("markupMeasure",["Charges","Medicare share","Total paid"],"Compare amounts per stay")+'</div>'+
      '<div class="hsNational" aria-live="polite"><div class="hsYearHead"><span>'+title+' per stay</span><b>'+val(diff,pct,true)+'</b></div>'+
      compare(published?"Published list":"Our list",key)+compare("Other hospitals",peer)+'</div>'+
      '<div class="hsSwitch">'+api.choose("markupMode",["Same mix of stays","Each group’s mix"],"How to weight the comparison hospitals")+'</div>'+
      '<p class="hsLead">'+(matched?'With the same mix of states and diagnoses, these hospitals':'With each group’s own mix of stays, these hospitals')+
        ' billed '+val("charge_pct",n=>n.toFixed(2)+"%")+' more per stay. Medicare paid '+val("medicare_pct",n=>Math.abs(n).toFixed(2)+"%")+' less.</p>'+
      hints(api,"markup")+
      api.detail("Which hospitals changed?",'<p>Bayonne ranked second in '+appendix+' and third in our filings. Four hospitals account for the difference in membership.</p>'+
        rosterTable(changes)+
        '<p>Texas General’s five-month filing fell outside our screen. Its missing claims stay unknown. Lake Granbury missed our cutoff by one place. A dash means no rank on that list.</p>'+
        '<details><summary>See all 50 hospitals in publication order</summary>'+rosterTable(roster)+'</details>')+
      notes(api,"markup","What do the numbers tell us?",
        '<p>The choice of peers matters more than the two changes in membership. On the published list, the Medicare gap shrinks from 16.05% to 3.03% when we compare the same mix of states and diagnoses.</p>'+
        '<p>The '+link("https://www.healthaffairs.org/doi/abs/10.1377/hlthaff.2014.1414","Health Affairs study")+
        ' compared hospital-wide charges with Medicare-allowable costs. This follow-up asks what Medicare paid for inpatient stays. The two questions use different data.</p>'+
        '<p>I matched the appendix to CMS provider numbers. Our separate ranking used Worksheet C, line 202, columns 8 and 5 for 3,538 hospitals. The study included 4,483. Only '+val("aligned")+' of the selected filings cover the exact claims dates.</p>'+
        '<p>In federal FY2012, CMS reported the 100 most common inpatient diagnosis groups and omitted small counts. This comparison uses '+val("peers")+' peers'+
          (matched?' across '+val("cells")+' state and diagnosis pairs':' with their own mix of stays')+'. Wages, teaching payments, and patient needs can still differ. These figures cannot tell us what private insurers paid.</p>'+
        '<p>'+source("roster","Check the provider selection")+'</p>');
  }

  const filter=(s,api)=>'<div class="hsSwitch hsFilter">'+api.choose("incomeExact",
    ["All linked reports","Matching worksheet IDs"],"Require exact worksheet IDs for both years")+'</div>'+
    (s.incomeExact?'<p class="hsNote">Keep only reports with matching worksheet IDs in both years. The group can change each year.</p>':"");
  const transition=(state,year)=>data.income.find(d=>d.year===year && d.exact_only===state.incomeExact);
  const figures=(state,api,year)=>numbers(api,"income",transition(state,year),String(state.incomeExact),year);

  function margins(state,api) {
    const row=transition(state,2020), val=figures(state,api,2020);
    const series=(label,from,to,delta)=>'<div class="hsCurveRow"><b>'+label+'</b><span>'+from+'</span><span>'+to+'</span><strong>'+delta+'</strong></div>';
    return '<p class="hsLead">In '+paper+', Wang and colleagues found that hospitals earned less on patient care in 2020, yet overall profit margins held up. I matched cost reports with five years of Original Medicare stays.</p>'+
      '<div class="hsCurve" aria-live="polite">'+series("Mean margin","2019","2020","Change")+
      series("Paper · 1,378","−1.0%","−7.4%","−6.4 pts")+
      series("Ours · "+val("providers"),val("prior_margin_pct",pct),val("margin_pct",pct),
        val("change_points",n=>"−"+Math.abs(n).toFixed(2)+" pts",true))+'</div>'+
      '<p class="hsNote">Patient-service income ÷ net patient revenue. Each hospital counts once.</p>'+
      filter(state,api)+
      '<p class="hsLead">The starting margins differ. '+(state.incomeExact?
        'With tighter matching, the decline shrinks to '+Math.abs(row.change_points).toFixed(2)+' points.':
        'The declines agree within a tenth of a percentage point.')+' But what happened to the bottom line?</p>'+
      '<div class="hsNext">'+next("incomeView",1,"See whose net income rose")+'</div>'+hints(api,"income")+
      notes(api,"income","Who made it into each group?",
        '<p>The authors used an earlier RAND edition of hospital cost reports. Their January group had 1,378 hospitals from 2016 through 2020. They also studied a separate July group. I used a different sample of short-term providers with matching calendar dates and Medicare claims in all five years.</p>'+
        '<p>I joined by provider number, state, filing, and dates. For this selection, inpatient fee-for-service stays fell from '+val("prior_stays")+' to '+val("stays")+'. Each filing includes all payers. Hospital ownership and facilities can change even when a provider number stays the same.</p>');
  }

  function outcomes(state,api) {
    const y=state.incomeYear, val=figures(state,api,y);
    const years=[2017,2018,2019,2020].map(year=>{
      const row=transition(state,year);
      return control("incomeYear",year,y,'<span>'+year+'</span>'+bar(row.share_pct,100)+'<b>'+row.share_pct.toFixed(1)+'%</b>');
    }).join("");
    return '<p class="hsLead">I looked for hospitals where both Original Medicare inpatient stays and all-payer income from patient care fell from the prior year. How often did total net income still rise?</p>'+
      '<div class="hsOutcomes" role="group" aria-label="Share reporting higher net income, by year">'+years+'</div>'+
      '<div class="hsHighlight" aria-live="polite"><b>'+val("higher_net_income",num,true)+' of '+val("both_declined")+'</b> in '+y+
      '<p>That’s '+val("share_pct",n=>n.toFixed(1)+"%")+' of the hospitals with both declines. A smaller loss also counts as an improvement.</p></div>'+
      filter(state,api)+
      '<div class="hsNext">'+next("incomeView",2,"Trace the 2020 funding")+'</div>'+hints(api,"income")+
      notes(api,"income","What changes from year to year?",
        '<p>Of '+val("providers")+' providers in this comparison, '+val("both_declined")+' had both declines from '+(y-1)+' to '+y+'. The bars use each year’s qualifying group as the denominator. Different hospitals can meet the two conditions each year. The inpatient claims do not cover Medicare Advantage.</p>'+
        '<p>Patient-service income excludes other income and expenses. Net income includes them. In 2020, the cost reports identify several types of pandemic funding on a separate line.</p>');
  }

  function funding(state,api) {
    const val=figures(state,api,2020);
    const hospitals=data.funding.filter(r=>!state.incomeExact ||
      (r.worksheet_status==="exact" && r.prior_worksheet_status==="exact"));
    const item=hospitals.find(r=>+r.ccn===state.incomeProvider) || hospitals[0];
    const usd=numbers(api,"funding",item,item.ccn);
    const options=hospitals.map(r=>'<option value="'+Number(r.ccn)+'" '+(r===item?"selected":"")+'>'+
      esc(r.state+' · '+r.name+' · '+r.ccn)+'</option>').join("");
    const entry=item.funding!=null;
    const readout=!entry ? (item.worksheet_status!=="exact" ?
      'The worksheet ID differs from the summary. I withheld the amount.' :
      'The matched worksheet has no recorded amount here. A blank tells us nothing about how much the hospital received.') :
      item.funding<=0 ? 'This entry is nonpositive. It stays outside the positive-funding comparison.' :
      item.funding>=item.change_net_income ? 'Reported funding was at least as large as the increase in net income.' :
      'The increase in net income exceeded the reported funding.';
    const line=(name,prior,current,format)=>'<tr><th scope="row">'+name+'</th><td>'+usd(prior,format)+'</td><td>'+usd(current,format)+'</td></tr>';
    return '<p class="hsLead">Of the '+val("higher_net_income")+' hospitals with rising net income despite both declines, '+val("positive_funding")+
      ' had a matching worksheet and positive pandemic funding. For '+val("funding_at_least_increase")+' of those '+val("positive_funding")+', funding equaled or exceeded the increase in net income.</p>'+
      '<label class="hsSelect">Inspect a hospital · 2019 to 2020<select id="incomeProvider">'+options+'</select></label>'+
      '<div class="hsStatRow hsPair" aria-live="polite">'+fact("Net income increase",usd("change_net_income",money,!entry))+
      fact("Pandemic funding",entry?usd("funding",money,true):"Unknown")+'</div>'+
      '<p class="hsLead">'+readout+'</p>'+
      '<table class="hsLedger"><thead><tr><th>Provider '+esc(item.ccn)+'</th><th>2019</th><th>2020</th></tr></thead><tbody>'+
      line("Medicare stays","prior_stays","stays",num)+line("Patient-service income","prior_service_income","service_income",compact)+
      line("Net income","prior_net_income","net_income",compact)+'</tbody></table>'+
      '<p class="hsNote">These amounts show scale. We can’t know how the hospital would have operated without the funding.</p>'+
      filter(state,api)+hints(api,"funding")+
      notes(api,"funding","Follow the funding to Worksheet G-3",
      '<p>Report '+esc(item.report_id)+' · '+(entry?'HOSP10_2020_nmrc.csv, row '+num(item.source_row)+'.':'No usable funding amount.')+
      ' The '+link("https://www.cms.gov/files/document/r18p240ipdf.pdf#page=357","CMS instructions for line 24.50")+
      ' include multiple forms of support, including Provider Relief Fund payments and qualifying loan forgiveness.</p>'+
      '<p>Of '+val("higher_net_income")+' reports, '+val("same_report")+' had matching 2020 worksheet IDs, '+val("line_recorded")+
      ' recorded a value on the funding line, and '+val("positive_funding")+' recorded a positive amount. Missing entries stay unknown. I used the reported change in net income, without subtracting support or assuming the hospital would have made the same decisions.</p>');
  }

  function render(step,state,api) {
    const bay=step==="bayonne";
    const view=bay ? state.bayView : state.incomeView;
    const pages=bay?[billing,timeline,national]:[margins,outcomes,funding];
    const titles=bay ? ["Most expensive for whom?","Did high charges mean high profits?","Did Medicare pay more?"] :
      ["How did hospital profits hold up in 2020?","Who earned more as stays fell?","How much of the increase could funding cover?"];
    const labels=bay?["The ranking","The finances","National test"]:["The study","Net income","Funding"];
    const eyebrow=bay ? (view===2?"Extreme markup / FY2012":"Bayonne, NJ / Hospital billing") : "Hospital income / JAMA Health Forum";
    return '<div class="hs">'+api.heading(eyebrow,titles[view])+
      '<div class="hsSections">'+api.choose(bay?"bayView":"incomeView",labels,"Investigation sections")+'</div>'+
      pages[view](state,api)+'</div>';
  }
  return {defaults,restore,render,route};
})();
