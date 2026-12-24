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
  // The last two investigations live in financial.html. Keep this order
  // in sync with the chapter picker so a jump and a Next click agree.
  const investigations = ["research","bayonne","income","checks"];
  const investigateNext = ["Bayonne billing","Hospital income","Medicare cross-checks","Replicate profit figures"];
  const storyDefaults = hospitalStories.defaults();
  const checks = ["quality","enrollment","spending"];
  const onward = ["Compare the Maine hospitals","Explore hospital records","Model reimbursement","Inspect the lineage","Test a published study"];
  const state = {pair:"maine", stage:0, drg:0, ccn:"200033", scope:"all", query:"", rule:0, az:"030024",
    year:2024, ...studyReplay.paper, studyMode:0, edition:"FY2014", seriesUnit:1,
    careYear:2024, careSource:0, careExtra:0,
    checkMode:0, checkYear:2024, spendYear:2024, rateBase:0, intervalTrial:0, intervalRounding:1, intervalScope:0, includeDays:0,
    ...storyDefaults,
    get seriesClock() { return this.edition.startsWith("CY") ? 1 : 0; }};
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

  // The article reports its two means to whole dollars. Use its printed
  // product as a fixed reference, independent of the warehouse calculation.
  const published = 70516410;
  const millions = n=>Math.abs(n)<50000 ? dollars(n) : (n<0?"−$":"$")+(Math.abs(n)/1e6).toFixed(1)+" million";
  const cents = n=>(n<0?"−$":"$")+Math.abs(studyReplay.rounded(n,100))
    .toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});
  const signedGap = n=>(n>0?"+":"")+cents(n);
  const isOriginal = ()=>Object.entries(studyReplay.paper).every(([key,value])=>state[key]===value);
  // The offline catalog has hospital rows for FY2014 only. Never let a
  // calendar-year estimate launch the superficially similar fiscal query.
  function studyMetric(row,key,text) {
    if (main.className==="research" && state.period && !warehouse) return text;
    // The interval diagnostics display three decimal places, including small correlations.
    const expected=key.endsWith("_adjacent") ? row[key] : studyReplay.rounded(row[key],100);
    return '<a class="metric" href="catalog.html" data-catalog data-metric="'+key+'" data-expected="'+expected+
      '" title="Inspect this value in SQL">'+text+'</a>';
  }

  function studyResult(r) {
    const key = studyReplay.metric(state);
    const delta = r[key]-published;
    const baseline = isOriginal() && r[key]===published;
    const change = baseline ? "Payment estimate matched" : delta===0 ? "Same total as the paper" :
      (delta<0?"":"+")+millions(delta).replace(" million","M")+" vs. paper";
    return '<div class="studyEstimate"><div><span class="caption">Hypothetical payment difference</span>'+
      '<p class="major '+(r[key]<0?"negative":"blue")+'">'+studyMetric(r,key,millions(r[key]))+'</p></div>'+
      '<div class="studyBenchmark"><span class="caption">Paper · $70.5 million</span><strong class="'+
      (baseline?"positive":"")+'">'+change+'</strong></div></div>'+
      '<p class="calculation">'+(state.rounding ? "Full payment gap" : dollars(studyReplay.rounded(r.gap)))+
      ' × '+fmt(r.low_cases)+' stays = <b>'+(state.rounding ? cents(r[key]) : dollars(r[key]))+'</b></p>';
  }

  function studyInterpretation(r) {
    const total=r.low_hospitals+r.high_hospitals;
    const coverage=fmt(total)+" hospitals · "+fmt(r.low_cases+r.high_cases)+" disclosed stays · "+
      studyReplay.period(state)+"2014 · "+(state.weighting?"Equal weight per stay":"Equal weight per hospital");
    let point;
    if (state.subset) {
      const all=studyReplay.current({...state,subset:0});
      point = "Matching cost report dates leaves "+fmt(total)+" of "+fmt(all.low_hospitals+all.high_hospitals)+
        " hospitals. At this cutoff, the gap per stay is <b>"+signedGap(r.gap)+"</b> here and <b>"+
        signedGap(all.gap)+"</b> across all hospitals. "+
        (r.gap<0 ? "Here, Medicare paid more per stay at the busier hospitals." :
          "Matching dates helps compare finances, but it changes which hospitals count.");
    } else if (state.period) {
      point = "Calendar 2014 starts three months later. Some hospitals move across the cutoff. The two files overlap, so I keep their stays separate.";
    } else if (state.cutoff!==100) {
      const diff = Math.abs(r.low_cases-60895);
      point = state.cutoff===99 ? "The abstract says fewer than 100. That moves 11 hospitals and 1,100 stays into the higher-volume group. Table 2 includes them in the lower group." :
        "Moving the cutoff changes both the payment gap and the number of stays it applies to. The lower group now has "+fmt(diff)+(r.low_cases<60895?" fewer":" more")+" stays than in Table 2.";
    } else if (state.weighting) {
      point = "Same hospitals, same stays. Giving each discharge equal weight narrows the gap from $1,158 to $939 per stay. That one choice takes about $13.3 million off the estimate.";
    } else if (state.rounding) {
      point = "Keeping the full payment gap through the multiplication changes the result by "+cents(Math.abs(r.unrounded-published))+". The choice of weights matters much more.";
    } else {
      point = "A hospital with 20 stays counts just as much as one with 500. Try “Each discharge” to see what that means for a Medicare budget.";
    }
    return '<p class="caption studyScope">'+coverage+'</p><p class="studyTake">'+point+'</p>';
  }

  // Separate three decisions. Which stays changed sides? Which states are
  // still represented on both sides? How much weight does each state get?
  // The two state figures link to the exact comparison run by datavibes.
  function studySelection(r) {
    const mix=studyReplay.stateMix(state);
    if (!mix) return "";
    const gapRow=(title,key)=>'<div><span>'+title+'</span><b>'+
      studyMetric(mix,key,signedGap(mix[key]))+'</b></div>';
    const shift=state.cutoff!==100 ? studyReplay.bands(state) : null;
    const showBands=shift && shift[1].hospitals>0;
    const example=!state.period && state.cutoff===225;
    const common=mix.low_cases+mix.high_cases;
    const direction=mix.common_gap*mix.same_mix<0;
    return '<section class="mixCheck" aria-label="How the comparison changes">'+
      (example ? '<p><b>Why 225?</b> I picked it after seeing the reversal. No matched hospital had exactly 225 stays. The gap is negative at 166–172 and 206–250. Across all 2,702 hospitals it stays positive at every cutoff tested.</p>' : "")+
      (showBands ? '<h2>Who changed groups?</h2><p>Moving from 100 to '+r.cutoff+' shifts '+fmt(shift[1].hospitals)+
        ' hospitals and '+fmt(shift[1].stays)+' stays into the '+(r.cutoff>100?'lower':'higher')+'-volume group.</p>'+
        '<table class="studyTable"><thead><tr><th scope="col">Hospital volume</th><th scope="col">Stays</th><th scope="col">Paid per stay</th></tr></thead><tbody>'+
        shift.map((g,i)=>'<tr'+(i===1?' class="moved"':'')+'><th scope="row">'+g.label+
          '</th><td>'+fmt(g.stays)+'</td><td>'+cents(g.mean)+'</td></tr>').join("")+'</tbody></table>'+
        (example ? '<p>Medicare paid less per stay in the middle group than in either neighboring group. Moving those stays pulls the lower group’s mean down and pushes the higher group’s mean up.</p>' : "") : "")+
      '<h2>What if both groups had the same state mix?</h2>'+
      '<p>Only '+mix.common_states+' states have hospitals on both sides of this cutoff. Keep the same '+fmt(common)+
      ' stays in those states for both calculations.</p>'+
      '<div class="mixGaps"><span class="caption">Lower minus higher volume · Medicare per stay</span>'+
      gapRow("Actual state mix","common_gap")+gapRow("Same state mix","same_mix")+'</div>'+
      '<p>'+(direction ? "The gap changes direction. " : "The gap keeps its direction. ")+
      'Medicare paid more per stay at lower-volume hospitals in '+mix.positive_states+' of the '+mix.common_states+' states.</p>'+
      (example ? '<p>Take Massachusetts. Among these 29 states, it accounts for 7.9% of stays in the lower group and 15.5% in the higher group. Its payments run above both group averages.</p>' : "")+
      note("I gave each state the same weight in both groups, using its share of their combined stays. Differences in patients, hospitals, and local payment rates can still matter.")+
      (example ? '<a class="details-link" href="../docs/claims-research.md#can-the-direction-change">Check all 226 cutoffs and the exclusion rules</a>' : "")+
      '</section>';
  }

  function studyGroups(r) {
    const amount = key=>studyMetric(r,key,cents(r[key]));
    const count = key=>studyMetric(r,key,fmt(r[key]));
    const pair = (label,key,format)=>'<tr><th scope="row">'+label+'</th><td>'+format("low_"+key)+'</td><td>'+format("high_"+key)+'</td></tr>';
    return '<table class="studyTable"><thead><tr><th scope="col">Group</th><th scope="col">≤ '+r.cutoff+' stays</th>'+
      '<th scope="col">&gt; '+r.cutoff+' stays</th></tr></thead><tbody>'+
      pair("Hospitals","hospitals",count)+pair("Stays","cases",count)+pair("Medicare per stay","mean",amount)+
      (state.subset ? pair("Service margin","margin",key=>pct(r[key])) : "")+'</tbody></table>'+
      '<p class="gapRow">Payment gap per stay <strong>'+amount("gap")+'</strong></p>'+
      (state.subset ? note("<b>All-payer patient service margin.</b> I matched each provider to a single eligible cost report with the same state and dates. This margin covers the whole hospital. It can’t tell us whether a joint replacement was profitable.") : "")+
      note("A positive gap means Medicare paid more per stay at lower-volume hospitals. The estimates use disclosed inpatient stays. Moving patients could change the payments, the case mix, and the hospitals’ capacity.");
  }

  // Let the native range retain pointer capture, keyboard focus, and its
  // accessibility semantics throughout a drag. Only the figures change.
  function paintStudy() {
    const r=studyReplay.current(state);
    document.getElementById("studyResult").innerHTML=studyResult(r);
    document.getElementById("studyInterpretation").innerHTML=studyInterpretation(r);
    document.getElementById("studySelection").innerHTML=studySelection(r);
    document.getElementById("studyGroups").innerHTML=studyGroups(r);
    document.getElementById("limitValue").textContent=r.cutoff+" stays";
    document.getElementById("volumeLimit").setAttribute("aria-valuetext",r.cutoff+" stays or fewer");
    document.getElementById("cutoff").value=r.cutoff===100 ? "0" : r.cutoff===99 ? "1" : "custom";
    studyReplay.position(state);
  }

  function research() {
    if (!studyReplay.ready) return '<p role="alert">The study and warehouse releases differ. Refresh to load a matching edition.</p>';
    const modes='<div class="studyViews">'+choose("studyMode",["2014 replay","Across years","Outpatient"],"Study view")+'</div>';
    if (state.studyMode===2) return modes+outpatient.render(state,{
      heading,choose,detail,fmt,cents,studyMetric,warehouse
    });
    if (state.studyMode) return modes+studyYears.render(state,{
      heading,choose,detail,fmt,cents,signedGap,studyMetric,warehouse
    });
    const r=studyReplay.current(state);
    const label = state.cutoff===100 ? 0 : state.cutoff===99 ? 1 : "custom";
    const preset = [[0,"100 or fewer · Table 2"],[1,"Fewer than 100 · abstract"],["custom","Custom · slider"]];
    const period=studyReplay.period(state);
    return modes+heading("Medicare study replay  /  Joint replacement","Would you budget for $70.5 million in savings?")+
      intro("Courtney and colleagues asked what Medicare might save if lower-volume hospitals received the same average payment as busier hospitals. I rebuilt their 2014 comparison.")+
      '<div class="studyActions"><div><span class="caption">What gets equal weight?</span>'+
      choose("weighting",["Each hospital","Each discharge"],"What gets equal weight?")+'</div>'+
      '<button id="paperReset">Reset to paper</button></div>'+
      '<section class="studyCard" aria-label="How the payment estimate changes">'+
      '<div id="studyResult" role="status" aria-atomic="true">'+studyResult(r)+'</div>'+
      '<label class="volumeLabel" for="volumeLimit">Low-volume cutoff <output id="limitValue" for="volumeLimit">'+state.cutoff+' stays</output></label>'+
      studyReplay.plot(state)+
      '<div class="volumeScale"><input type="range" min="25" max="250" step="1" value="'+state.cutoff+
        '" aria-valuetext="'+state.cutoff+' stays or fewer" id="volumeLimit">'+
        '<div aria-hidden="true"><span>25</span><span>100 · Paper</span><span>250</span></div></div>'+
      '<div id="studyInterpretation">'+studyInterpretation(r)+'</div></section>'+
      '<div id="studySelection">'+studySelection(r)+'</div>'+
      '<details id="study-options"><summary>Test the cutoff, dates, financial match, and rounding</summary>'+
        '<div class="studySettings"><label>Published cutoff<select id="cutoff">'+preset.map(([key,text])=>
          '<option value="'+key+'"'+(key===label?" selected":"")+(key==="custom"?" disabled":"")+'>'+text+'</option>').join("")+'</select></label>'+
        select("period","Source edition",[[0,"Federal FY2014"],[1,"Calendar 2014"]])+
        select("subset","Financial match",[[0,"All disclosed hospitals"],[1,"Exact report dates only"]])+
        select("rounding","Round the gap",[[0,"Before multiplying"],[1,"Keep full precision"]])+'</div>'+
        '<h2>What does the financial match leave out?</h2>'+
        '<p>Only 428 hospitals have an eligible cost report covering the same fiscal year. That matters for a margin comparison. The Medicare payment question can use all 2,702.</p>'+
        '<p>Start at the paper’s cutoff of 100. I chose 225 after seeing the gap reverse. Try it to see how the mix of hospitals can change an answer. Both examples give each FY2014 stay equal weight.</p>'+
        '<div class="studyPresets"><button id="studyMatched">428 hospitals at 100</button>'+
        '<button id="studyStress">Explore 225 stays</button></div></details>'+
      '<div id="studyGroups">'+studyGroups(r)+'</div>'+
      detail("How did I reproduce the paper?",
        '<p><b>1. Find the same stays.</b> I kept MS-DRG 470 in the federal FY2014 file, from October 2013 through September 2014. The 2,702 hospitals and 458,259 disclosed stays match the authors’ counts. CMS omits groups with ten or fewer stays.</p>'+
        '<p><b>2. Rebuild Table 2.</b> The authors chose 100 using their plot of payment against hospital volume. The lower group includes 100 stays. Its 1,263 hospitals averaged $13,289 per stay. The other 1,439 averaged $12,131. Each hospital got one vote.</p>'+
        '<p><b>3. Check the arithmetic.</b> The rounded $1,158 difference times 60,895 stays gives $70,516,410. Those stays are 13.29% of the total, although the paper reports 12%. The dollar calculation uses the count.</p>'+
        '<p>The payment comparison is reproducible. I can’t infer what Medicare would actually save or reproduce the study’s clinical outcomes from these summaries.</p>'+
        '<div class="usage"><a href="https://www.nickfrischmd.com/pdf/improving-value-in-total-hip-and-knee-arthroplasty.pdf#page=4" target="_blank" rel="noopener">Read Table 2 ↗</a>'+
        '<a href="https://doi.org/10.1016/j.arth.2017.07.040" target="_blank" rel="noopener">Courtney et al. · 2018 ↗</a></div>')+
      detail("Follow the source records through the warehouse",
        '<p><b>Bronze.</b> I kept the fiscal and calendar files separate. Among '+fmt(annual.crosswalk.shared)+' providers in both, '+
        annual.crosswalk.switched+' switch groups at the paper’s cutoff.</p>'+
        '<p><b>Silver.</b> Hospital 010016 has 101 stays on fiscal CSV row 132,403 and 99 on calendar row 572. The financial match also requires the hospital’s reporting dates to agree exactly.</p>'+
        '<p><b>Gold.</b> Within each group I average the hospital payments, or weight them by discharges. I multiply the difference by the lower group’s disclosed stays.</p>'+
        '<div class="usage"><a href="../warehouse/inpatient_research.sql">Reproduction SQL</a><a href="../docs/claims-research.md">Research notes and next studies</a></div>')+
      receipts("legacy-service-2014","service-2014")+
      detail("How do other studies compare?",'<p>Next, try Bayonne’s payment ranking and the national extension of Bai and Anderson’s markup study. Park, Kim, and Werner studied what hospitals charge for the same conditions.</p>'+
        '<a class="details-link" href="../docs/claims-research.md">See the evidence and missing inputs</a>')+
      '<div class="usage">'+(state.period && !warehouse ? '<span class="caption">Calendar-year SQL needs the hosted warehouse. This ZIP includes the fiscal-year rows.</span>' :
      '<a class="query-link" data-catalog data-metric="'+studyReplay.metric(state)+'" href="catalog.html">Run this '+period+'2014 comparison in SQL</a>')+
      '<a href="library.html">Browse the full archive</a></div>';
  }

  // Only known internal destinations can be return links. Direct visitors
  // get an explicitly labeled home route, never an invented previous slide.
  const from = new URLSearchParams(location.search).get("from");
  const routes = new Map([["start","financial.html#start"],["further","financial.html#further"],
    ["cases","financial.html#further"],["checks","financial.html#further"],
    ["bayonne","financial.html#further"],["income","financial.html#further"],
    ["library","library.html"],["guide","guide.html#claims"],
    ["tracker","tracker.html#claims"]]);
  const entry = routes.get(from);
  const pages = [coverage,mix,hospital,payment,lineage];

  // Retain the selected provider, cohort, and controls on the return trip.
  // Never send text entered into the search box to the catalog or a URL.
  // The year browser follows a separate series from both the claims roster
  // year and the editable 2014 assumptions. Returning restores all three.
  const keys = ["year","pair","stage","drg","ccn","scope","rule","az","weighting","cutoff","period","subset","rounding",
    "studyMode","edition","seriesUnit","careYear","careSource","careExtra",
    "checkMode","checkYear","spendYear","rateBase","intervalTrial","intervalRounding","intervalScope","includeDays",
    ...Object.keys(storyDefaults)];
  const snapshot = ()=>keys.map(key=>state[key]).join(".");
  const defaults = snapshot();
  // Keep all the claims controls when crossing into financial.html.
  function nextInvestigation() {
    const params = new URLSearchParams();
    if (entry) params.set("studyFrom",from);
    if (snapshot()!==defaults) params.set("studyResume",snapshot());
    return "financial.html"+(params.size ? "?"+params : "")+"#research";
  }
  function catalogLinks() {
    const step = main.className;
    const example = investigations.includes(step) ? "study" : ["hospital","lineage"].includes(step) ? "bridge" : "volume";
    const params = new URLSearchParams({from:"claims",step,example});
    if (entry) params.set("origin",from);
    // The lineage chapter can show a different year if the selected year
    // had no exception. Use the displayed year for SQL, then restore both.
    if (example!=="study") params.set("year",step==="lineage"?lineageRecord().year:state.year);
    if (snapshot()!==defaults) params.set("resume",snapshot());
    for (const link of document.querySelectorAll("[data-catalog]")) {
      const route = new URLSearchParams(params);
      if (step==="bayonne" || step==="income") {
        route.delete("example");
        hospitalStories.route(step,state,route,link,warehouse);
      } else if (step==="checks") {
        // Use the opening figure for the standalone SQL button too. A
        // metric link can ask for a different column of the same result.
        const metric = link.dataset.metric || main.querySelector("[data-metric]")?.dataset.metric;
        route.delete("example");
        if (link.hasAttribute("data-withdrawal")) {
          const files={
            widths:["pipeline/interval_width.R","5"],roster:["pipeline/roster.R","8"],joins:["pipeline/interval_join.R","12"],
            order:["pipeline/withdrawal_order.py","159"]
          };
          const [file,line]=files[link.dataset.withdrawal] || ["pipeline/withdrawal.py","51"];
          route.set("panel","files");
          route.set("file",file);
          route.set("line",line);
        } else if (link.hasAttribute("data-simulation")) {
          route.set("panel","files");
          route.set("file","pipeline/interval_order.py");
          route.set("line","53");
        } else if (warehouse && metric) {
          route.set("scope",checks[state.checkMode]);
          if (state.checkMode===0 && /^(?:ci_|wd_)/.test(metric)) {
            route.set("trial",state.intervalTrial);
            route.set("rounded",state.intervalRounding);
          }
          route.set("year",state.checkMode===2 ? state.spendYear : state.checkYear);
          route.set("scenario",String(state.rateBase));
          route.set("metric",metric);
        } else {
          route.set("panel","files");
          route.set("file",state.checkMode===0 ? (state.intervalScope ? "warehouse/withdrawal_replay.sql" : "warehouse/interval_replay.sql") : "warehouse/medicare_checks.sql");
          route.set("line","1");
        }
      } else if (step==="research" && state.studyMode===2) {
        route.delete("example");
        if (warehouse) {
          route.set("scope",state.careSource ? "psps" : "settings");
          route.set("year",state.careYear);
          route.set("scenario",outpatient.extra(state) ? "expanded" : "base");
          route.set("metric",link.dataset.metric || "relative_pct");
        } else {
          route.set("panel","files");
          route.set("file",state.careSource ? "pipeline/psps.py" : "warehouse/joint_activity.sql");
          route.set("line",state.careSource ? "87" : "1");
        }
      } else if (step==="research" && state.studyMode) {
        const row=studyYears.lookup(state.edition);
        route.delete("example");
        if (warehouse && row) {
          route.set("scope","years");
          route.set("period",row.period);
          route.set("year",row.year);
          route.set("cutoff","100");
          route.set("metric",link.dataset.metric || studyYears.metric(state));
        } else {
          route.set("panel","files");
          route.set("file","pipeline/study_years.py");
          route.set("line","55");
        }
      } else if (step==="research" && state.period && !warehouse) {
        route.delete("example");
        route.set("panel","files");
        route.set("file","warehouse/inpatient_research.sql");
      } else if (link.dataset.metric || step==="research") {
        route.set("metric",link.dataset.metric || studyReplay.metric(state));
        if (link.dataset.year) route.set("year",link.dataset.year);
        if (step==="research") {
          route.set("period",state.period?"CY":"FY");
          route.set("scope","replay");
          route.set("cutoff",state.cutoff);
          route.set("cohort",state.subset?"aligned":"all");
          route.set("weighting",state.weighting?"stay":"hospital");
        }
      }
      if (example==="study" && window===parent) route.set("v","rosters2");
      link.href="catalog.html?"+route;
    }
  }
  function resumeBriefing() {
    const params = new URLSearchParams(location.search);
    const token = params.get("resume")?.split(".");
    if (!token && params.get("study")==="years") state.studyMode=1;
    if (!token && params.get("study")==="outpatient") state.studyMode=2;
    if (!token && params.get("study")==="markup") state.bayView=2;
    if (!token && checks.includes(params.get("study"))) state.checkMode=checks.indexOf(params.get("study"));
    // Earlier return links used a binary cutoff index and no rounding key.
    if (token?.length===12) {
      token[9]=token[9]==="1"?"99":"100";
      token.push("0");
    }
    if (token?.length===13) token.push("0","FY2014","1");
    if (token?.length===16) token.push("2024","0","0");
    if (token?.length===19) token.push("0","2024","2024","0");
    if (token?.length===23) token.push("0","1");
    if (token?.length===25) token.push("0","0");
    // Links created before the two hospital studies still carry 27 values.
    if (token?.length===27) token.push(...Object.values(storyDefaults).map(String));
    // The original national view had only our independently ranked hospitals.
    if (token?.length===37) token.push("1");
    if (!token && ["withdrawals","order","joins","roster","widths"].includes(params.get("study"))) state.intervalScope=1;
    // Deep links open the requested experiment once.
    // Further changes to the label scenario behave like any other visit.
    if (!token && ["order","joins","roster","widths"].includes(params.get("study")) && location.hash==="#checks") {
      render();
      const control=main.querySelector({order:"#orderAdjustment",joins:"#joinTarget",roster:"#rosterMeasure",widths:"#widthCondition"}[params.get("study")]);
      const section=control.closest("details");
      section.open=true;
      if (control.id==="orderAdjustment") {
        control.value="2";
        control.dispatchEvent(new Event("change",{bubbles:true}));
      }
      document.fonts.ready.then(()=>{
        if (section.isConnected && section.open) section.scrollIntoView({block:"start"});
      });
      return;
    }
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
      const cutoff=Number(choice.cutoff);
      if (Number.isInteger(cutoff) && cutoff>=25 && cutoff<=250) state.cutoff=cutoff;
      if (studyYears.lookup(choice.edition)) {
        state.edition=choice.edition;
        state.seriesUnit=choice.seriesUnit==="0"?0:1;
        state.studyMode=choice.studyMode==="2"?2:choice.studyMode==="1"?1:0;
        if (/^20(1[89]|2[0-4])$/.test(choice.careYear)) state.careYear=Number(choice.careYear);
        state.careSource=choice.careSource==="1"?1:0;
        state.careExtra=choice.careExtra==="1"?1:0;
      }
      // Quality and enrollment share a calendar. Spending has a longer
      // series, so changing one selection must not move the other.
      if (/^[0-2]$/.test(choice.intervalTrial)) state.intervalTrial=Number(choice.intervalTrial);
      if (choice.intervalRounding==="0") state.intervalRounding=0;
      if (choice.intervalScope==="1") state.intervalScope=1;
      if (choice.includeDays==="1") state.includeDays=1;
      if (/^[0-2]$/.test(choice.checkMode)) state.checkMode=Number(choice.checkMode);
      if (/^[0-2]$/.test(choice.rateBase)) state.rateBase=Number(choice.rateBase);
      if (/^20(1[89]|2[0-4])$/.test(choice.checkYear)) state.checkYear=Number(choice.checkYear);
      if (/^20(1[4-9]|2[0-4])$/.test(choice.spendYear)) state.spendYear=Number(choice.spendYear);
      hospitalStories.restore(state,choice);
      for (const key of ["rule","weighting","period","subset","rounding"]) {
        if (choice[key]==="1") state[key]=1;
      }
    });
  }
  function render(move=false) {
    const step = location.hash.slice(1);
    const studyIndex = investigations.indexOf(step);
    const investigating = studyIndex>=0;
    const isStudy = step==="research";
    const index = Math.max(0,chapters.indexOf(step));
    const exploring = isStudy && main.querySelector("#study-options")?.open;
    main.className = investigating ? step : chapters[index];
    const content = isStudy ? research() : step==="checks" ? medicareChecks.render(state,{
      heading,choose,detail,fmt,cents,studyMetric,warehouse
    }) : investigating ? hospitalStories.render(step,state,{warehouse,heading,choose,detail,fmt}) : pages[index]();
    main.innerHTML = '<section>'+content+'</section>';
    if (isStudy && !state.studyMode && studyReplay.ready) {
      studyReplay.position(state);
      if (exploring) main.querySelector("#study-options").open=true;
    }
    catalogLinks();
    const position = investigating ? studyIndex+1 : index+1;
    const total = investigating ? investigations.length+2 : chapters.length;
    document.querySelector("#progress").style.width = position*100/total+"%";
    // A shortcut returns to its source only on that chapter. Direct bookmarks
    // and ordinary navigation use the previous investigation in the picker.
    const previous = isStudy ? (["cases","guide","tracker"].includes(from)?entry:"#lineage") :
      investigating ? (from===step ? entry : "#"+investigations[studyIndex-1]) :
      (index ? "#"+chapters[index-1] : entry || "financial.html");
    const next = investigating ? (studyIndex===investigations.length-1 ? nextInvestigation() : "#"+investigations[studyIndex+1]) :
      index===chapters.length-1 ? "#research" : "#"+chapters[index+1];
    const label = investigating ? investigateNext[studyIndex] : onward[index];
    const action = index===1 && state.stage===0 ?
      '<button class="next" data-choice="stage" value="3">Hold the mix fixed</button>' :
      '<a class="next" href="'+esc(next)+'">'+label+'</a>';
    const back = !investigating && index===0 && !entry ? "Warehouse" : "Back";
    steps.innerHTML = '<a href="'+previous+'">← '+back+'</a><span class="caption">'+
      '0'+position+' / 0'+total+'</span>'+action;
    if (move) {
      const title = main.querySelector("h1");
      title.tabIndex = -1;
      title.focus({preventScroll:true});
      window.scrollTo(0,0);
    }
  }
  // Keep keyboard focus in the search box while filtering the local roster.
  main.addEventListener("input",({target})=>{
    if (target.id==="rosterCount") return intervalJoin.changeRoster(target.closest(".rosterReplay"));
    if (target.id==="volumeLimit") {
      state.cutoff=target.valueAsNumber;
      paintStudy();
      catalogLinks();
      return;
    }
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
    if (target.id==="widthCondition") {
      target.closest(".widthGuide").querySelector(".widthResult").innerHTML=intervalJoin.widths(target.value);
      return;
    }
    if (target.id==="rosterMeasure") return intervalJoin.changeRoster(target.closest(".rosterReplay"));
    if (target.closest(".joinReplay")) return intervalJoin.change(target.closest(".joinReplay"));
    if (target.id==="orderAdjustment") {
      // The ordering test has its own fixed August cohort. Its control
      // should never rerun the SQL or reset the open disclosures.
      for (const panel of target.closest(".wdTest").querySelectorAll("[data-control]"))
        panel.hidden=panel.dataset.control!==target.value;
      return;
    }
    if (target.id==="year") return changeYear(Number(target.value));
    if (target.id==="cutoff") state.cutoff=target.value==="1"?99:100;
    else state[target.id] = ["drg","bayDrg","incomeProvider","period","subset","rounding","careYear","checkYear","spendYear","intervalTrial","intervalRounding","intervalScope","includeDays"].includes(target.id)
      ? Number(target.value) : target.value;
    if (target.id==="pair") state.drg=0;
    if (target.id==="careYear" && !state.careSource && state.careYear<2020) state.careExtra=0;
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
    const year=event.target.closest("[data-edition]");
    if (year && studyYears.lookup(year.dataset.edition)) {
      state.edition=year.dataset.edition;
      render();
      main.querySelector('.yearPlot [aria-pressed="true"]').focus({preventScroll:true});
      return;
    }
    const preset = event.target.closest("#paperReset,#studyMatched,#studyStress");
    if (preset) {
      Object.assign(state,studyReplay.paper);
      if (preset.id!=="paperReset") Object.assign(state,{weighting:1,subset:1,cutoff:preset.id==="studyStress"?225:100});
      render();
      const focus = preset.id!=="paperReset" ? "volumeLimit" : "paperReset";
      document.getElementById(focus).focus({preventScroll:true});
      document.getElementById("studyResult").scrollIntoView({block:"nearest"});
      return;
    }
    const button = event.target.closest("[data-choice]");
    if (button) {
      const key = button.dataset.choice;
      // Each calendar has its own anchor. Never infer an overlapping
      // fiscal year from a calendar selection with the same printed date.
      if (key==="careSource" && state.careSource!==Number(button.value)) state.careExtra=0;
      if (key==="seriesClock") {
        const calendar=button.value==="1"?"CY":"FY";
        if (!state.edition.startsWith(calendar)) state.edition=calendar==="CY"?"CY2024":"FY2014";
      } else state[key] = Number(button.value);
      render();
      main.querySelector('[data-choice="'+key+'"][aria-pressed="true"]').focus({preventScroll:true});
      if (key==="bayView" || key==="incomeView") main.scrollIntoView({block:"start"});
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
