/* Public Medicare claims briefing. The release is read-only. Form controls
 * select reconciled rows instead of recalculating the underlying joins.
 * All provider names, descriptions, and external locators are escaped.
 */
(() => {
  "use strict";
  const main = document.querySelector("#story");
  const steps = document.querySelector("#steps");
  if (!window.POA_CLAIMS) {
    main.textContent = "Missing claims release. Open the complete review edition.";
    return;
  }
  const {id, manifest, view} = window.POA_CLAIMS;
  const historyData = window.POA_INPATIENT;
  if (!historyData || historyData.manifest.claims!==id) {
    main.textContent = "This history belongs to another release. Open the complete review edition.";
    return;
  }
  const annual = historyData.view;
  // The portable review edition carries only the fiscal-year study rows.
  const warehouse = !!document.querySelector('meta[name="poa-warehouse"]');
  const chapters = ["coverage","mix","hospital","payment","lineage"];
  const onward = ["Compare the Maine hospitals","Explore hospital records","Model reimbursement","Inspect the lineage","Test a published study"];
  const state = {pair:"maine", stage:0, drg:0, ccn:"200033", scope:"all", query:"", rule:0, az:"030024",
    year:2024, weighting:0, cutoff:0, period:0, subset:0};
  let totals, hospitals, groupsForYear;
  function useYear(year,source) {
    // Replace the entire analytical context together. Never show the old
    // hospital roster underneath new totals while a file is loading.
    state.year = year;
    state.scope="all";
    state.query="";
    state.drg=0;
    totals = annual.years.find(d=>d.year===year);
    groupsForYear = source.groups;
    hospitals = new Map(source.providers.map(row => {
      const h = Object.fromEntries(source.fields.map((field,i)=>[field,row[i]]));
      return [h.ccn,h];
    }));
    if (!hospitals.has(state.ccn)) {
      // Preserve the missing provider as a search term. Never silently
      // substitute another hospital after a user changes years.
      state.query = state.ccn;
      state.ccn = state.query ? "" : "200033";
    }
  }
  useYear(2024,view);
  // Allow only years with a reviewed local artifact. This works under both
  // file:// and GitHub Pages and never requests a publisher resource.
  let pending=0;
  function changeYear(year,onReady) {
    const request = ++pending;
    const sha = historyData.manifest.shards[year];
    if (year!==2024 && !sha) return;
    const finish = data=>{
      if (request!==pending) return;
      if (!data || (year!==2024 && data.year!==year)) {
        render();
        main.insertAdjacentHTML("afterbegin",'<p role="alert">This year could not load. The last complete year is still selected.</p>');
        return;
      }
      useYear(year,data);
      if (onReady) onReady();
      render();
      if (!onReady) main.querySelector("#year")?.focus({preventScroll:true});
    };
    if (year===2024) return finish(view);
    const key="POA_YEAR_"+year;
    if (window[key]) return finish(window[key]);
    const script=document.createElement("script");
    script.src="inpatient/"+year+"-"+sha.slice(0,16)+".js";
    script.onload=()=>finish(window[key]);
    script.onerror=()=>finish(null);
    const control=main.querySelector("#year");
    if (control) control.disabled=true;
    document.head.append(script);
  }
  const yearPicker = ()=>select("year","Calendar year",annual.years.slice().reverse().map(d=>[d.year,d.year]));
  // A volume comparison is meaningful only after establishing a common
  // reporting period. Direction is descriptive. It cannot diagnose an error.
  function cohort(h) {
    if (h.fiscal_status!=="aligned") return h.fiscal_status;
    if (h.title_xviii==null) return "unknown";
    if (h.discharges===h.title_xviii) return "equal";
    return h.discharges>h.title_xviii ? "above" : "below";
  }
  const scopes = [["all","All providers"],["above","Same dates · claims higher"],
    ["below","Same dates · report higher"],["equal","Same dates · equal counts"],
    ["unknown","Same dates · missing count"],["offset","Different dates"],["unavailable","No eligible report"]];
  const scopeOptions = ()=>scopes.map(([key,label])=>[key,label+" ("+
    [...hospitals.values()].filter(h=>key==="all" || cohort(h)===key).length.toLocaleString("en-US")+")"]);
  const esc = text => String(text).replaceAll("&","&amp;").replaceAll("<","&lt;")
    .replaceAll(">","&gt;").replaceAll('"',"&quot;");
  const fmt = n => n==null ? "Unavailable" : n.toLocaleString("en-US");
  const dollars = n => n==null ? "Unavailable" : (n<0?"−$":"$")+fmt(Math.round(Math.abs(n)));
  const pct = ratio => (ratio*100).toFixed(1)+"%";
  const heading = (label,title) => '<p class="eyebrow">'+label+'</p><h1>'+title+'</h1>';
  const intro = s => '<p class="intro">'+s+'</p>';
  const note = s => '<p class="caption space">'+s+'</p>';
  const metric = (key,value,year=state.year) =>
    '<a class="metric" href="catalog.html" data-catalog data-metric="'+key+'" data-year="'+year+
    '" title="Inspect this value in SQL">'+value+'</a>';
  const line = (label,v) => '<div class="spread"><span>'+label+'</span><b>'+v+'</b></div>';
  const detail = (label,html) => '<details><summary>'+label+'</summary>'+html+'</details>';
  const query = key => detail("Read the tested SQL",'<pre><code>'+esc(view.sql[key])+'</code></pre>');
  function meter(label,value,printed,limit,tone="blue") {
    return line(label,printed)+'<div aria-hidden="true" class="meter"><i class="'+tone+
      '" style="width:'+(value/limit*100)+'%"></i></div>';
  }
  function options(key,items) {
    return items.map(([value,label])=>'<option value="'+esc(value)+'" '+
      (state[key]===value?"selected":"")+'>'+esc(label)+'</option>').join("");
  }
  function select(key,label,items) {
    return '<label>'+label+'<select id="'+key+'">'+options(key,items)+'</select></label>';
  }
  function choose(key,names,label) {
    return '<div class="tabs block" role="group" aria-label="'+label+'">'+names.map((s,i)=>
      '<button data-choice="'+key+'" value="'+i+'" aria-pressed="'+(state[key]===i)+'">'+s+'</button>'
    ).join("")+'</div>';
  }
  function receipts(...keys) {
    // Only links from the approved publication register are eligible.
    return detail("Inspect original sources",keys.map(key=>{
      const file = [...manifest.sources,...historyData.manifest.sources].find(r=>r.id===key);
      const path = file.path.split("/").pop();
      return '<div class="data"><a href="'+esc(file.url)+'">'+esc(path)+'</a>'+
        note(fmt(file.bytes)+' bytes · Captured '+esc(file.captured_at))+
        '<code>SHA-256 '+esc(file.sha256)+'</code></div>';
    }).join(""));
  }

  function coverage() {
    const x = annual.exceptions.find(row=>row.year===state.year);
    const issue = !x ? "" : detail("One hospital reports more detail than total. How?",
      '<p>At CCN '+x.ccn+', provider row '+fmt(x.source_row)+' reports '+fmt(x.discharges)+
      ' stays. The '+x.drgs+' diagnosis groups add to '+fmt(x.visible_cases)+
      '. The public files don’t explain the difference. I kept both counts and left the percentage blank.</p>'+
      note(x.ccn==="340168"?"The detail exceeds this hospital’s total in 2015, 2017, and 2021.":"No earlier year from 2013 to 2023 shows this pattern at this hospital.")+
      '<div class="ledger">'+(state.year===2024 ?
        view.exceptions.map(r=>line("MS-DRG "+esc(r.drg)+" · Row "+fmt(r.source_row),fmt(r.discharges))).join("") :
        line("Service rows "+fmt(x.first_row)+"–"+fmt(x.last_row),fmt(x.visible_cases)))+
      '</div><a href="#hospital" data-hospital="'+x.ccn+'">Inspect the hospital and cost report</a>');
    return heading("Medicare claims  /  Calendar "+state.year,"Where did "+(totals.net_gap/1e6).toFixed(2)+" million discharges go?")+
      intro("CMS publishes hospital totals and a breakdown by diagnosis. The breakdown leaves out small groups, so adding its rows misses "+pct(totals.net_gap/totals.discharges)+" of reported stays.")+
      '<div class="controls space">'+yearPicker()+'<span class="caption">Original Medicare · Short-term inpatient care</span></div>'+
      '<div class="split block"><div>'+
      meter("Provider totals",totals.discharges,metric("discharges",fmt(totals.discharges)),totals.discharges)+
      meter("Published diagnosis groups",totals.disclosed,metric("disclosed",fmt(totals.disclosed)),totals.discharges,"positive")+
      note("CMS omits groups with ten or fewer stays at a hospital. "+fmt(totals.no_detail)+" hospitals have no published groups.")+
      '</div><div class="well"><h2>Gap between the files</h2><p class="major blue">'+metric("net_gap",fmt(totals.net_gap))+'</p>'+
      '<p>Use hospital totals for overall volume. Use diagnosis groups to compare similar stays.</p></div></div>'+
      detail("Compare all 12 calendar years",note("Medicare payment per stay uses only providers reporting payments. Dollars are unadjusted for inflation. Hospital coverage and Medicare enrollment can change.")+
        '<table><thead><tr><th>Year</th><th>Stays</th><th>Visible</th><th>Paid per stay</th></tr></thead><tbody>'+
        annual.years.map(y=>'<tr><td>'+y.year+'</td><td>'+metric("discharges",fmt(y.discharges),y.year)+
          '</td><td>'+metric("visible_pct",pct(y.disclosed/y.discharges),y.year)+'</td><td>'+
          metric("payment_per_discharge",dollars(y.payment_per_discharge),y.year)+'</td></tr>').join("")+
        '</tbody></table>'+note("The 2011–17 archive uses federal fiscal years. The earliest files include only the 100 most common groups, so I keep that series separate."))+
      issue+detail("Read the tested SQL · 2024",'<pre><code>'+esc(view.sql.coverage)+'</code></pre>')+
      receipts("provider-"+state.year,"service-"+state.year,"service-methodology");
  }

  function mix() {
    const rows = annual.mixes.filter(r=>r.year===state.year && r.pair===state.pair);
    const [original,,common,fixed] = rows;
    const m = rows[state.stage];
    const groups = groupsForYear.filter(g=>g.pair===state.pair);
    const g = groups[state.drg];
    const [a,b] = state.pair==="maine" ? ["Eastern Maine","Maine Medical"] : ["Danville","Wyoming Valley"];
    const definitions = [
      "Use all discharges in the CMS provider file, including groups missing from the service file.",
      "Use each hospital’s own disclosed diagnosis groups and their discharge counts.",
      "Keep only the "+m.groups_shared+" groups both hospitals disclose. Each hospital still has its own mix.",
      "Give both hospitals the same mix. Each shared group’s weight is its share of both hospitals’ combined discharges."
    ];
    return heading("Case mix  /  Calendar "+state.year,"What if both hospitals treated the same mix of cases?")+
      '<div class="controls block">'+yearPicker()+select("pair","Hospital pair",[["maine","Maine · Bangor and Portland"],["pennsylvania","Pennsylvania · Geisinger"]])+'</div>'+
      choose("stage",["All stays","Disclosed","Shared groups","Same mix"],"Payment comparison")+
      '<div class="explain">'+note(definitions[state.stage])+'</div>'+
      '<div class="split block" aria-live="polite"><div><h2>Medicare payment per discharge</h2><div class="block">'+
      meter(a,m.left_payment,dollars(m.left_payment),20000)+meter(b,m.right_payment,dollars(m.right_payment),20000,"positive")+
      '</div>'+note(a+" · "+fmt(m.left_cases)+" stays ("+pct(m.left_share)+")<br>"+b+" · "+fmt(m.right_cases)+" stays ("+pct(m.right_share)+")")+
      '</div><div class="well"><h2>'+(m.gap>0?b:a)+' is higher by</h2><p class="major blue">'+dollars(Math.abs(m.gap))+'</p>'+
      '<p>Per discharge · '+m.groups_shared+' diagnosis groups appear at both hospitals</p>'+
      note("The all-stay gap is "+dollars(Math.abs(original.gap))+". Restricting to shared groups leaves "+dollars(Math.abs(common.gap))+
        ". Reweighting those groups leaves "+dollars(Math.abs(fixed.gap))+".")+'</div></div>'+
      note("The remaining difference can reflect payment rules and differences within a diagnosis group. It cannot establish relative efficiency or quality.")+
      '<details id="groups"><summary>Inspect the shared diagnosis groups</summary>'+
      select("drg","MS-DRG",groups.map((row,i)=>[i,row.drg+" · "+row.drg_desc]))+
      '<div class="ledger space">'+line(a+" · "+fmt(g.left_cases)+" stays · Row "+fmt(g.left_row),dollars(g.left_mean))+
      line(b+" · "+fmt(g.right_cases)+" stays · Row "+fmt(g.right_row),dollars(g.right_mean))+
      line("Share of combined common stays",pct(g.weight))+'</div></details>'+
      detail("Read the tested SQL · Maine, 2024",'<pre><code>'+esc(view.sql.mix)+'</code></pre>');
  }

  // A hospital can be in the Medicare roster without an eligible fiscal report.
  // The summary fields stay unavailable in that case. Never substitute zero.
  function hospitalBody(h) {
    if (!h) return '<p class="well block">No matching hospitals. Try another name, city, or six-digit provider number.</p>';
    const amount = h.medicare==null ? null : h.medicare/h.discharges;
    const alignment = {aligned:"The report covers the same calendar dates. Definitions can still differ.",
      offset:"This fiscal period differs from the claims year. A direct volume or dollar reconciliation would mix periods.",
      unavailable:"No unique eligible short-term report in the "+state.year+" financial file for this provider and state."};
    const visible = h.detail_status==="review" ? "Review · detail exceeds total" :
      (h.visible_cases===null ? "None disclosed" : fmt(h.visible_cases)+" · "+pct(h.visible_cases/h.discharges));
    const money = h.report_id ? '<div class="ledger space">'+line("Net patient revenue",dollars(h.net_patient_revenue))+
      line("Operating expense",dollars(h.expense))+line("Service income",dollars(h.service_income))+
      line("Title XVIII discharges",fmt(h.title_xviii))+line("All discharges",fmt(h.all_discharges))+'</div>'+
      note("Report "+h.report_id+" · Summary row "+fmt(h.csv_row)+" · "+(h.worksheet_status==="exact"?"Exact filing link":"No exact worksheet link"))+
      '<a class="details-link" href="profile.html?ccn='+encodeURIComponent(h.ccn)+'&amp;report='+encodeURIComponent(h.report_id)+'">Archive · Full financial report</a>' : "";
    const delta = h.fiscal_status==="aligned" && h.title_xviii!=null ? h.discharges-h.title_xviii : null;
    return '<div class="split block"><div><p class="eyebrow">CMS claims  /  CCN '+esc(h.ccn)+'</p>'+
      '<h2>Original Medicare · Jan–Dec '+state.year+'</h2><div class="ledger space">'+line("Inpatient discharges",fmt(h.discharges))+
      line("Visible in service detail",visible)+line("Covered charges",dollars(h.charges))+
      line("Total payments",dollars(h.total_payment))+line("Medicare payments",dollars(h.medicare))+
      line("Medicare per discharge",dollars(amount))+'</div>'+note("Provider CSV row "+fmt(h.source_row)+
      ". Total payments include Medicare and other payer or patient amounts. Charges are billed amounts.")+'</div>'+
      '<div class="well"><p class="eyebrow">Financial warehouse  /  All payers</p><h2>'+
      (h.report_id?h.starts+" – "+h.ends:"Report unavailable")+'</h2>'+money+note(alignment[h.fiscal_status])+'</div></div>'+
      (delta===null?"":'<p class="pairFig">'+(delta===0?"Both files report the same number of discharges.":
        "The claims file reports "+fmt(Math.abs(delta))+(delta>0?" more":" fewer")+" discharges than the cost report’s Title XVIII count.")+'</p>')+
      note("Title XVIII is the cost report’s Medicare category. A hospital cost report covers a broader set of services and payers. Its revenue is a different measure from Medicare inpatient payments.")+
      (state.year===2024 ? detail("Compare the separate patient-origin file",'<p>'+fmt(h.origin_disclosed)+' disclosed discharges · '+
        fmt(h.origin_hidden)+' suppressed ZIP rows · '+fmt(h.origin_mapped)+' estimated mapped discharges.</p>'+
        note("The Hospital Service Area file includes fee-for-service and applicable Medicare Advantage activity. It cannot tell us which diagnoses went with each ZIP. Unavailable values remain unknown.")+
        '<a href="origins.html">Archive · Original geography analysis</a>') : "")+
      detail("How often do matching dates produce matching counts?",'<p>'+fmt(totals.aligned)+" of "+fmt(totals.providers)+
        " hospitals have an eligible report for exactly January through December. "+fmt(totals.equal_counts)+
        " have the same Title XVIII and claims discharge counts. Different definitions and reporting rules warrant investigation before calling a mismatch an error.</p>")+
      (state.year===2024 ? query("dates") : "")+
      receipts("provider-"+state.year,manifest.sources.find(r=>r.year===state.year).id,...(state.year===2024?["hsa"]:[]));
  }
  function matches() {
    const needle = state.query.trim().toLowerCase();
    return [...hospitals.values()].filter(h=>(state.scope==="all" || cohort(h)===state.scope) &&
      [h.name,h.city,h.ccn,h.state].some(v=>v && v.toLowerCase().includes(needle)));
  }
  function hospitalOptions(rows) {
    const options = rows.map(h=>[h.ccn,h.ccn+" · "+h.name+" ("+h.state+")"]);
    if (!state.ccn && rows.length) options.unshift(["","Select a hospital"]);
    return options;
  }
  function hospital() {
    const issue = annual.exceptions.find(r=>r.year===state.year);
    const rows = matches();
    return heading("Hospital explorer  /  "+fmt(totals.providers)+" providers","Do the claims agree with the cost report?")+
      '<div class="lookup block">'+yearPicker()+select("scope","Compare discharge counts",scopeOptions())+
      '<label>Find a hospital<input type="search" id="find" placeholder="Name, city, state, or CCN" value="'+esc(state.query)+'"></label>'+
      select("ccn","Hospital",hospitalOptions(rows))+'</div>'+
      '<div class="usage"><a data-hospital="200033" href="#hospital">Bangor</a><a data-hospital="200009" href="#hospital">Portland</a>'+
      (issue?'<a data-hospital="'+issue.ccn+'" href="#hospital">Investigate '+fmt(issue.discharges)+' vs. '+fmt(issue.visible_cases)+'</a>':"")+'</div>'+
      '<div id="facts" aria-live="polite">'+(!state.ccn && rows.length ?
        '<p class="well block">Select a hospital to compare the two sources.</p>' : hospitalBody(hospitals.get(state.ccn)))+'</div>';
  }

  function payment() {
    const s = view.audit[state.rule];
    const az = view.arizona.find(r=>r.ccn===state.az);
    const paired = view.volume;
    const reason = {off_floor:"Outside the affected wage floor",no_impact:"No Impact file row",modeled:"Included"};
    // The selector changes only the statewide sensitivity. The hospital
    // detail below always uses v36 and labels that assumption explicitly.
    return heading("Reimbursement model  /  Arizona","How far can one hospital’s wage error travel?")+
      intro("A hospital’s wages help set a minimum payment adjustment for other hospitals in its state. I estimated how much more Medicare would have paid in FY2019 if the wage error at St. Joseph’s had gone uncorrected.")+
      choose("rule",["2019 weights · v36","2018 weights · v35"],"Transfer-adjusted case mix")+
      '<div class="split block"><div><h2>Modeled increase prevented</h2><p class="major blue">'+dollars(s.modeled_base)+'</p>'+
      note(fmt(s.cases)+" FY2017 MedPAR discharges · "+s.hospitals+" hospitals · FY2019 rates")+
      '<div class="ledger space">'+line("Operating",dollars(s.operating))+line("Capital",dollars(s.capital))+'</div></div>'+
      '<div class="well"><h2>'+s.elsewhere_pct.toFixed(1)+"% falls outside St. Joseph’s</h2><div class=\"space\">"+
      meter("St. Joseph’s",s.st_joseph,dollars(s.st_joseph),s.modeled_base)+
      meter("Other affected hospitals",s.elsewhere,dollars(s.elsewhere),s.modeled_base,"positive")+'</div></div></div>'+
      note("The federal audit estimated $11.6 million. This base-payment model is "+dollars(Math.abs(s.difference_from_rounded_audit))+
        " below that rounded estimate. Neither figure measures money paid in error.")+
      '<details id="volume"><summary>What changes if we use cost reports for volume?</summary>'+
      '<p>The auditors used Medicare discharges from cost reports. I matched '+paired.hospitals+
        ' hospitals with annual reports starting in federal FY2017. Holding the hospitals, rates, and v36 weights fixed, switching volume sources raises the estimate by <b>'+
        dollars(paired.difference)+'</b>.</p><div class="ledger space">'+
      line("MedPAR · "+fmt(paired.medpar_cases)+" discharges",dollars(paired.medpar_dollars))+
      line("Title XVIII · "+fmt(paired.report_cases)+" discharges",dollars(paired.report_dollars))+'</div>'+
      note("I excluded CCN 030001 from both sums because its filing covers four months. Reporting periods and definitions differ. The audit used older reports for 11 hospitals, so this test cannot reproduce its exact inputs.")+
      '<pre><code>'+esc(view.sql.volume)+'</code></pre></details>'+
      detail("How the model works",'<p>Hold case volume and rates fixed. Change the corrected wage index from 1.0528 to a hypothetical 1.0627. Apply the operating labor rate and the capital adjustment to each hospital’s transfer-adjusted case mix and discharge count.</p>'+
        '<p class="space">The buttons change how Medicare weights the same set of hospital stays. The model omits claim-specific adjustments. Nine providers are outside the floor and three lack volume.</p>'+
        '<a class="details-link" href="../docs/claims-methods.md">Check the formula and rate sources</a>')+
      '<details id="roster"><summary>Trace a hospital through the FY2019 model · v36</summary>'+
      select("az","Arizona provider",view.arizona.map(r=>[r.ccn,r.ccn+" · "+(r.name||"No Impact file row")]))+
      '<div class="ledger space">'+line("Eligibility",reason[az.decision])+line("FY2017 discharges",fmt(az.cases))+
      line("Transfer-adjusted case mix",az.tacmiv36?.toFixed(4)??"Unavailable")+
      line("Modeled increase",dollars(az.modeled_base))+line("Table 2 row",fmt(az.table2_row))+
      line("Impact row",fmt(az.impact_row))+'</div>'+
      (az.report_id ? '<h2 class="space">Substitute cost-report volume</h2>'+
        note(az.starts+" – "+az.ends+" · Report "+az.report_id+" · Row "+fmt(az.csv_row))+
        '<div class="ledger paired-report">'+line("Title XVIII discharges",fmt(az.title_xviii))+
        line("Modeled increase",az.report_base===null?esc(az.disposition):dollars(az.report_base))+'</div>' : "")+
      '</details>'+query("model")+receipts("az","impact","rates","t19","n19");
  }
  const lineageRecord = ()=>annual.exceptions.find(r=>r.year===state.year) || annual.exceptions.at(-1);
  function lineage() {
    const tables = {...manifest.tables,...historyData.manifest.tables};
    const row = lineageRecord();
    return heading("Medallion architecture  /  DuckDB and Parquet","Can I get back to the source row?")+
      intro("Follow one hospital through the warehouse. I keep each file at its published level of detail until I know what I can safely combine.")+
      '<div class="split block"><div><h2>Bronze · Preserve original files</h2>'+
      note("The two releases share the 2024 files. Each source has a URL, capture time, and SHA-256 digest.")+
      '<h2 class="block">Silver · Keep the reporting periods</h2>'+
      note(fmt(tables.inpatient_service.rows)+" diagnosis rows for calendar years 2013–24. "+fmt(tables.claims_utilization.rows)+" cost reports. Provider numbers stay text to retain leading zeros.")+
      '<h2 class="block">Gold · Compare at hospital level</h2>'+
      note("Aggregate the detail first. Keep one row per provider and year, including hospitals without service detail. Check total discharges and dollars again.")+'</div>'+
      '<div class="well"><h2>One record through all three layers</h2><div class="ledger space">'+
      line(row.year+" CMS provider CSV","Row "+fmt(row.source_row))+
      line("inpatient_provider",row.ccn+" · "+fmt(row.discharges)+" stays")+
      line("inpatient_service",row.drgs+" rows · "+fmt(row.visible_cases)+" stays")+
      line("inpatient_finance","Review · coverage withheld")+'</div><div class="usage">'+
      '<a href="#hospital" data-hospital="'+row.ccn+'" data-year="'+row.year+'">Trace this record</a>'+
      '<a class="query-link" data-catalog href="catalog.html">Join claims and cost reports in SQL</a></div></div></div>'+
      detail("Where this fits in Databricks",'<p>On Databricks I would land source files in cloud storage, materialize typed Silver and Gold tables in Delta Lake, and orchestrate the checks with Lakeflow Jobs. Unity Catalog would expose table lineage. Source row numbers and fiscal dates still belong in the tables.</p>'+
        '<a href="financial.html#lineage">Compare the local and enterprise stacks</a>')+
      detail("Inspect all "+Object.keys(tables).length+" local claims tables",note("History "+historyData.id+" · Claims "+id+" · Financial parent "+manifest.financial)+
        '<div class="ledger">'+Object.entries(tables).map(([name,t])=>line('<code>'+esc(name)+'</code>',fmt(t.rows)+" rows")).join("")+'</div>')+
      '<div class="usage"><a href="../docs/inpatient-history.md">Rebuild instructions</a><a href="../warehouse/inpatient_history.sql">Join SQL</a>'+
      '<a href="guide.html#claims">Archive · Field guide</a><a href="tracker.html#claims">Archive · Build evidence</a></div>';
  }

  function research() {
    // The study population, threshold, and weighting can vary independently.
    // No option mixes fiscal-year and calendar-year observations.
    const period = state.period ? "CY" : "FY";
    const cohort = state.subset ? "aligned" : "all";
    const cutoff = state.cutoff ? 99 : 100;
    const r = annual.study.find(s=>s.period===period && s.cohort===cohort && s.cutoff===cutoff &&
        s.weighting===(state.weighting?"stay":"hospital"));
    const dollarsM = n=>"$"+(n/1e6).toFixed(1)+" million";
    const percent = value=>(value*100).toFixed(1)+"%";
    const label = state.cutoff ? "Fewer than 100" : "100 or fewer";
    const margin = state.subset ? '<div class="well space"><h2>All-payer patient service margin</h2>'+
      '<div class="ledger">'+line("Lower volume",percent(r.low_margin))+line("Higher volume",percent(r.high_margin))+'</div>'+
      note("I kept only hospitals with a unique, eligible cost report covering the exact dates. These margins cover the whole hospital. They cannot tell us whether a joint replacement was profitable.")+'</div>' : "";
    return heading("Study replay  /  Joint replacement · 2014","How does a $70.5 million estimate become $57.2 million?")+
      intro("A study asked how much Medicare might save if lower-volume hospitals received the same average payment as higher-volume hospitals. Try changing what gets equal weight.")+
      choose("weighting",["Each hospital","Each discharge"],"What gets equal weight?")+
      '<div class="split block"><div><h2>Medicare payment per stay</h2><div class="ledger space">'+
      line(label+" stays",dollars(r.low_mean))+line("More than "+cutoff+" stays",dollars(r.high_mean))+
      line("Difference",dollars(r.gap))+'</div>'+
      note(fmt(r.low_hospitals+r.high_hospitals)+" hospitals · "+fmt(r.low_cases+r.high_cases)+" disclosed stays · "+period+"2014"+(state.subset?" · Exact dates only":""))+
      '</div><div class="well" aria-live="polite"><h2>Hypothetical difference</h2>'+
      '<p class="major blue">'+(state.period && !warehouse ? dollarsM(r.round_first) : metric("round_first",dollarsM(r.round_first)))+'</p>'+
      '<p>'+fmt(r.low_cases)+' lower-volume stays × '+dollars(r.gap)+'</p>'+
      note(state.weighting?"Hospitals with more stays have more influence.":"A hospital with 20 stays counts as much as one with 500.")+'</div></div>'+
      note("The study used the rounded gap per stay. Neither calculation proves that moving patients would save money.")+
      '<details id="study-options"><summary>Change the cutoff, time period, or financial match</summary>'+
      '<div class="controls space">'+select("cutoff","Lower volume",[[0,"100 or fewer · Table 2"],[1,"Fewer than 100 · abstract"]])+
      select("period","Source edition",[[0,"Federal FY2014"],[1,"Calendar 2014"]])+
      select("subset","Financial match",[[0,"All disclosed hospitals"],[1,"Exact report dates only"]])+'</div>'+
      note("Eleven hospitals reported exactly 100 stays in the original fiscal year. Including them reproduces Table 2. The calendar file starts three months later. Among "+fmt(annual.crosswalk.shared)+" hospitals in both files, "+annual.crosswalk.switched+" cross the 100-or-fewer cutoff.")+
      margin+'</details>'+
      detail("Check the paper and the calculation",'<p>I reproduced Table 2’s payment comparison for Medicare diagnosis group 470. The original file omits small groups. The study’s quality and patient outcomes require other data.</p>'+
        note("Multiplying before rounding gives "+dollars(r.unrounded)+". This selection uses "+fmt(r.low_hospitals)+" lower-volume hospitals and "+fmt(r.high_hospitals)+" higher-volume hospitals.")+
        '<div class="usage"><a href="https://doi.org/10.1016/j.arth.2017.07.040">Courtney et al. · 2018</a>'+
        '<a href="../warehouse/inpatient_research.sql">Reproduction SQL</a><a href="../docs/claims-research.md">Research notes and next studies</a></div>')+
      detail("Two more studies to investigate",'<p>Which hospitals charge the most relative to cost? Bai and Anderson’s ranking gives us a way to test the worksheet definitions behind one published result.</p>'+
        '<p class="space">Park, Kim, and Werner studied how much hospitals charge for the same conditions. The early fiscal-year files give us a starting population.</p>'+
        '<a class="details-link" href="../docs/claims-research.md">See the evidence and missing inputs</a>')+
      '<div class="usage"><a class="query-link" data-catalog '+(warehouse ? 'data-metric="round_first" ' : '')+
      'href="catalog.html">Query the '+(warehouse ? period : "FY")+'2014 study in SQL</a>'+
      '<a href="library.html">Browse the full archive</a></div>';
  }

  // Only known internal destinations can be return links. Direct visitors
  // get an explicitly labeled home route, never an invented previous slide.
  const from = new URLSearchParams(location.search).get("from");
  const routes = new Map([["start","financial.html#start"],["further","financial.html#further"],
    ["cases","financial.html#further"],["library","library.html"],["guide","guide.html#claims"],
    ["tracker","tracker.html#claims"]]);
  const entry = routes.get(from);
  const pages = [coverage,mix,hospital,payment,lineage];

  // Retain the selected provider, cohort, and controls on the return trip.
  // Never send text entered into the search box to the catalog or a URL.
  const keys = ["year","pair","stage","drg","ccn","scope","rule","az","weighting","cutoff","period","subset"];
  const snapshot = ()=>keys.map(key=>state[key]).join(".");
  const defaults = snapshot();
  function catalogLinks() {
    const step = main.className;
    const example = step==="research" ? "study" : ["hospital","lineage"].includes(step) ? "bridge" : "volume";
    const params = new URLSearchParams({from:"claims",step,example});
    if (entry) params.set("origin",from);
    // The lineage chapter can show a different year if the selected year
    // had no exception. Use the displayed year for SQL, then restore both.
    if (example!=="study") params.set("year",step==="lineage"?lineageRecord().year:state.year);
    if (snapshot()!==defaults) params.set("resume",snapshot());
    for (const link of document.querySelectorAll("[data-catalog]")) {
      const route = new URLSearchParams(params);
      if (link.dataset.metric) {
        route.set("metric",link.dataset.metric);
        if (link.dataset.year) route.set("year",link.dataset.year);
        if (step==="research") {
          route.set("period",state.period?"CY":"FY");
          route.set("cutoff",state.cutoff?"99":"100");
          route.set("cohort",state.subset?"aligned":"all");
          route.set("weighting",state.weighting?"stay":"hospital");
        }
      }
      link.href="catalog.html?"+route;
    }
  }
  function resumeBriefing() {
    const token = new URLSearchParams(location.search).get("resume")?.split(".");
    if (token?.length!==keys.length) return render();
    const choice = Object.fromEntries(keys.map((key,i)=>[key,token[i]]));
    const year = annual.years.find(y=>String(y.year)===choice.year)?.year;
    if (!year) return render();

    // Only a loaded, verified year can supply valid providers and group
    // indices. A stale or malformed choice falls back to that year's defaults.
    changeYear(year,()=>{
      if (["maine","pennsylvania"].includes(choice.pair)) state.pair=choice.pair;
      if (/^[0-3]$/.test(choice.stage)) state.stage=Number(choice.stage);
      const groups = groupsForYear.filter(row=>row.pair===state.pair);
      if (/^\d+$/.test(choice.drg) && groups[Number(choice.drg)]) state.drg=Number(choice.drg);
      const hospital = hospitals.get(choice.ccn);
      // A zero-result search has no selected provider. Do not substitute
      // Bangor when the visitor returns without a search string.
      state.ccn = hospital?.ccn ?? "";
      if (hospital && cohort(hospital)===choice.scope) state.scope=choice.scope;
      if (view.arizona.some(row=>row.ccn===choice.az)) state.az=choice.az;
      for (const key of ["rule","weighting","cutoff","period","subset"]) {
        if (choice[key]==="1") state[key]=1;
      }
    });
  }
  function render(move=false) {
    const isStudy = location.hash==="#research";
    const index = Math.max(0,chapters.indexOf(location.hash.slice(1)));
    main.className = isStudy ? "research" : chapters[index];
    main.innerHTML = '<section>'+(isStudy?research():pages[index]())+'</section>';
    catalogLinks();
    document.querySelector("#progress").style.width = (isStudy?100:(index+1)*100/chapters.length)+"%";
    const previous = isStudy ? (["cases","guide","tracker"].includes(from)?entry:"#lineage") :
      (index ? "#"+chapters[index-1] : entry || "financial.html");
    const next = isStudy ? (from==="cases"?"claims.html?from=further":"financial.html") :
      index===chapters.length-1 ? "#research" : "#"+chapters[index+1];
    const action = index===1 && state.stage===0 && !isStudy ?
      '<button class="next" data-choice="stage" value="3">Hold the mix fixed</button>' :
      '<a class="next" href="'+next+'">'+(isStudy?(from==="cases"?"Explore Medicare claims":"Return to the warehouse"):onward[index])+'</a>';
    const back = !isStudy && index===0 && !entry ? "Warehouse" : "Back";
    steps.innerHTML = '<a href="'+previous+'">← '+back+'</a><span class="caption">'+
      (isStudy?"Study replay":"0"+(index+1)+" / 05")+'</span>'+action;
    if (move) {
      const title = main.querySelector("h1");
      title.tabIndex = -1;
      title.focus({preventScroll:true});
      window.scrollTo(0,0);
    }
  }
  // Keep keyboard focus in the search box while filtering the local roster.
  main.addEventListener("input",({target})=>{
    if (target.id!=="find") return;
    state.query = target.value;
    const rows = matches();
    if (!rows.some(h=>h.ccn===state.ccn)) state.ccn = rows[0]?.ccn || "";
    document.querySelector("#ccn").innerHTML = options("ccn",hospitalOptions(rows));
    document.querySelector("#facts").innerHTML = hospitalBody(hospitals.get(state.ccn));
    catalogLinks();
  });
  main.addEventListener("change",({target})=>{
    if (!target.matches("select")) return;
    if (target.id==="year") return changeYear(Number(target.value));
    state[target.id] = ["drg","period","subset","cutoff"].includes(target.id) ? Number(target.value) : target.value;
    if (target.id==="pair") state.drg=0;
    if (target.id==="scope") {
      const rows=matches();
      if (!rows.some(h=>h.ccn===state.ccn)) state.ccn=rows[0]?.ccn || "";
    }
    render();
    const control = document.getElementById(target.id);
    const panel = control.closest("details");
    if (panel) panel.open=true;
    control.focus({preventScroll:true});
  });
  document.addEventListener("click",event=>{
    const button = event.target.closest("[data-choice]");
    if (button) {
      const key = button.dataset.choice;
      const exploring = main.querySelector("#study-options")?.open;
      state[key] = Number(button.value);
      render();
      if (exploring) main.querySelector("#study-options").open = true;
      main.querySelector('[data-choice="'+key+'"][aria-pressed="true"]').focus();
    }
    const link = event.target.closest("[data-hospital]");
    if (link) {
      if (link.dataset.year==="2024" && state.year!==2024) useYear(2024,view);
      state.ccn = link.dataset.hospital;
      state.query = "";
      state.scope = "all";
      if (location.hash==="#hospital") render(true);
    }
  });
  window.addEventListener("hashchange",()=>{pending++; render(true);});
  document.querySelector("#version").textContent = "Claims · "+id+" · History · "+historyData.id;
  resumeBriefing();
})();
