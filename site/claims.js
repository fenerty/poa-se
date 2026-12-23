/* Public Medicare claims briefing. The release is read-only. Form controls
 * select reconciled rows instead of recalculating the underlying joins.
 * All provider names, descriptions and external locators are escaped.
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
  const totals = manifest.checks.bridge;
  const hospitals = new Map(view.providers.map(row => {
    const h = Object.fromEntries(view.fields.map((field,i)=>[field,row[i]]));
    return [h.ccn,h];
  }));
  const chapters = ["coverage","mix","hospital","payment","lineage"];
  const onward = ["Compare the Maine hospitals","Explore hospital records","Model reimbursement","Inspect the lineage","More investigations"];
  const state = {pair:"maine", stage:0, drg:0, ccn:"200033", scope:"all", query:"", rule:0, az:"030024"};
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
    ["offset","Different dates"],["unavailable","No eligible report"]];
  const scopeOptions = scopes.map(([key,label])=>[key,label+" ("+
    [...hospitals.values()].filter(h=>key==="all" || cohort(h)===key).length.toLocaleString("en-US")+")"]);
  const esc = text => String(text).replaceAll("&","&amp;").replaceAll("<","&lt;")
    .replaceAll(">","&gt;").replaceAll('"',"&quot;");
  const fmt = n => n==null ? "Unavailable" : n.toLocaleString("en-US");
  const dollars = n => n==null ? "Unavailable" : (n<0?"−$":"$")+fmt(Math.round(Math.abs(n)));
  const pct = ratio => (ratio*100).toFixed(1)+"%";
  const heading = (label,title) => '<p class="eyebrow">'+label+'</p><h1>'+title+'</h1>';
  const intro = s => '<p class="intro">'+s+'</p>';
  const note = s => '<p class="caption space">'+s+'</p>';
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
      const file = manifest.sources.find(r=>r.id===key);
      const path = file.path.split("/").pop();
      return '<div class="data"><a href="'+esc(file.url)+'">'+esc(path)+'</a>'+
        note(fmt(file.bytes)+' bytes · Captured '+esc(file.captured_at))+
        '<code>SHA-256 '+esc(file.sha256)+'</code></div>';
    }).join(""));
  }

  function coverage() {
    const x = hospitals.get("110209");
    return heading("Medicare claims  /  Calendar 2024","Where did 1.95 million discharges go?")+
      intro("I counted inpatient discharges two ways. Adding up the diagnosis groups misses more than a quarter of the volume in CMS’s hospital totals.")+
      '<div class="split block"><div><h2>Original Medicare · Short-term inpatient care</h2><div class="block">'+
      meter("Provider totals",totals.discharges,fmt(totals.discharges),totals.discharges)+
      meter("Published diagnosis groups",totals.disclosed,fmt(totals.disclosed),totals.discharges,"positive")+
      '</div>'+note("CMS withholds hospital and diagnosis combinations with ten or fewer discharges. Provider totals include those stays.")+
      '</div><div class="well"><h2>Net difference between the files</h2><p class="major blue">'+fmt(totals.net_gap)+'</p>'+
      '<p>'+pct(totals.net_gap/totals.discharges)+' of reported volume. '+fmt(totals.no_detail)+' hospitals have no rows in the detailed file.</p>'+
      note("I use the provider file for overall payments and the detailed file for comparisons within diagnosis groups.")+'</div></div>'+
      detail("One hospital has more detail than total. How?",'<p>At CCN '+x.ccn+', the provider file reports '+fmt(x.discharges)+
        ' discharges on row '+fmt(x.source_row)+'. The three public service rows add to '+fmt(x.visible_cases)+
        '. Suppression alone cannot explain that direction. The cause remains open.</p><div class="ledger">'+
        view.exceptions.map(r=>line("MS-DRG "+esc(r.drg)+" · Row "+fmt(r.source_row),fmt(r.discharges))).join("")+
        '</div><a href="#hospital" data-hospital="'+x.ccn+'">Inspect the hospital and cost report</a>')+
      query("coverage")+receipts("provider-2024","service-2024","service-methodology");
  }

  function mix() {
    const m = view.mixes.find(r=>r.pair===state.pair && r.stage===state.stage+1);
    const groups = view.groups.filter(g=>g.pair===state.pair);
    const g = groups[state.drg];
    const [a,b] = state.pair==="maine" ? ["Eastern Maine","Maine Medical"] : ["Danville","Wyoming Valley"];
    const original = view.mixes.find(r=>r.pair===state.pair && r.stage===1);
    const common = view.mixes.find(r=>r.pair===state.pair && r.stage===3);
    const fixed = view.mixes.find(r=>r.pair===state.pair && r.stage===4);
    const definitions = [
      "Use all discharges in the CMS provider file, including groups missing from the service file.",
      "Use each hospital’s own disclosed diagnosis groups and their discharge counts.",
      "Keep only the "+m.groups_shared+" groups both hospitals disclose. Each hospital still has its own mix.",
      "Give both hospitals the same mix. Each shared group’s weight is its share of both hospitals’ combined discharges."
    ];
    return heading("Case mix  /  Calendar 2024","How much of the payment gap survives a fairer comparison?")+
      '<div class="controls block">'+select("pair","Hospital pair",[["maine","Maine · Bangor and Portland"],["pennsylvania","Pennsylvania · Geisinger"]])+'</div>'+
      choose("stage",["All stays","Disclosed","Shared groups","Same mix"],"Payment comparison")+
      note(definitions[state.stage])+
      '<div class="split block" aria-live="polite"><div><h2>Medicare payment per discharge</h2><div class="block">'+
      meter(a,m.left_payment,dollars(m.left_payment),20000)+meter(b,m.right_payment,dollars(m.right_payment),20000,"positive")+
      '</div>'+note(a+" · "+fmt(m.left_cases)+" stays ("+pct(m.left_share)+")<br>"+b+" · "+fmt(m.right_cases)+" stays ("+pct(m.right_share)+")")+
      '</div><div class="well"><h2>'+(m.gap>0?b:a)+' is higher by</h2><p class="major blue">'+dollars(Math.abs(m.gap))+'</p>'+
      '<p>Per discharge · '+m.groups_shared+' shared Medicare Severity Diagnosis Related Groups (MS-DRGs)</p>'+
      note("The all-stay gap is "+dollars(Math.abs(original.gap))+". Restricting to shared groups leaves "+dollars(Math.abs(common.gap))+
        ". Reweighting those groups leaves "+dollars(Math.abs(fixed.gap))+".")+'</div></div>'+
      note("The remaining difference can reflect payment rules and differences within a diagnosis group. It cannot establish relative efficiency or quality.")+
      '<details id="groups"><summary>Inspect the shared diagnosis groups</summary>'+
      select("drg","MS-DRG",groups.map((row,i)=>[i,row.drg+" · "+row.drg_desc]))+
      '<div class="ledger space">'+line(a+" · "+fmt(g.left_cases)+" stays · Row "+fmt(g.left_row),dollars(g.left_mean))+
      line(b+" · "+fmt(g.right_cases)+" stays · Row "+fmt(g.right_row),dollars(g.right_mean))+
      line("Share of combined common stays",pct(g.weight))+'</div></details>'+
      detail("Read the tested SQL · Maine pooled mix",'<pre><code>'+esc(view.sql.mix)+'</code></pre>');
  }

  // A hospital can be in the Medicare roster without an eligible fiscal report.
  // The summary fields stay unavailable in that case. Never substitute zero.
  function hospitalBody(h) {
    if (!h) return '<p class="well block">No matching hospitals. Try another name, city or six-digit provider number.</p>';
    const amount = h.medicare/h.discharges;
    const alignment = {aligned:"The report covers the same calendar dates. Definitions can still differ.",
      offset:"This fiscal period differs from the claims year. A direct volume or dollar reconciliation would mix periods.",
      unavailable:"No unique eligible short-term report in the 2024 financial file for this provider and state."};
    const visible = h.detail_status==="review" ? "Review · detail exceeds total" :
      (h.visible_cases===null ? "None disclosed" : fmt(h.visible_cases)+" · "+pct(h.visible_cases/h.discharges));
    const money = h.report_id ? '<div class="ledger space">'+line("Net patient revenue",dollars(h.net_patient_revenue))+
      line("Operating expense",dollars(h.expense))+line("Service income",dollars(h.service_income))+
      line("Title XVIII discharges",fmt(h.title_xviii))+line("All discharges",fmt(h.all_discharges))+'</div>'+
      note("Report "+h.report_id+" · Summary row "+fmt(h.csv_row)+" · "+(h.worksheet_status==="exact"?"Exact filing link":"No exact worksheet link"))+
      '<a class="details-link" href="profile.html?ccn='+encodeURIComponent(h.ccn)+'&amp;report='+encodeURIComponent(h.report_id)+'">Inspect the financial report</a>' : "";
    const delta = h.fiscal_status==="aligned" && h.title_xviii!=null ? h.discharges-h.title_xviii : null;
    return '<div class="split block"><div><p class="eyebrow">CMS claims  /  CCN '+esc(h.ccn)+'</p>'+
      '<h2>Original Medicare · Jan–Dec 2024</h2><div class="ledger space">'+line("Inpatient discharges",fmt(h.discharges))+
      line("Visible in service detail",visible)+line("Covered charges",dollars(h.charges))+
      line("Total payments",dollars(h.total_payment))+line("Medicare payments",dollars(h.medicare))+
      line("Medicare per discharge",dollars(amount))+'</div>'+note("Provider CSV row "+fmt(h.source_row)+
      ". Total payments include Medicare and other payer or patient amounts. Charges are billed amounts.")+'</div>'+
      '<div class="well"><p class="eyebrow">Financial warehouse  /  All payers</p><h2>'+
      (h.report_id?h.starts+" – "+h.ends:"Report unavailable")+'</h2>'+money+note(alignment[h.fiscal_status])+'</div></div>'+
      (delta===null?"":'<p class="pairFig">'+(delta===0?"Both files report the same number of discharges.":
        "The claims file reports "+fmt(Math.abs(delta))+(delta>0?" more":" fewer")+" discharges than the cost report’s Title XVIII count.")+'</p>')+
      note("Title XVIII is the cost report’s Medicare category. A hospital cost report covers a broader set of services and payers. Its revenue is a different measure from Medicare inpatient payments.")+
      detail("Compare the separate patient-origin file",'<p>'+fmt(h.origin_disclosed)+' disclosed discharges · '+
        fmt(h.origin_hidden)+' suppressed ZIP rows · '+fmt(h.origin_mapped)+' estimated mapped discharges.</p>'+
        note("The Hospital Service Area file includes fee-for-service and applicable Medicare Advantage activity. It cannot tell us which diagnoses went with each ZIP. Unavailable values remain unknown.")+
        '<a href="origins.html">Explore the original geography analysis</a>')+
      detail("How often do matching dates produce matching counts?",'<p>'+fmt(totals.aligned)+" of "+fmt(totals.providers)+
        " hospitals have an eligible report for exactly January through December. "+fmt(totals.equal_counts)+
        " have the same Title XVIII and claims discharge counts. Different definitions and reporting rules warrant investigation before calling a mismatch an error.</p>")+
      query("dates")+receipts("provider-2024","bcddce31-68ff-4475-9024-77f6eb3a1e96","hsa");
  }
  function matches() {
    const needle = state.query.trim().toLowerCase();
    return [...hospitals.values()].filter(h=>(state.scope==="all" || cohort(h)===state.scope) &&
      [h.name,h.city,h.ccn,h.state].some(v=>v && v.toLowerCase().includes(needle)));
  }
  const hospitalOptions = rows => rows.map(h=>[h.ccn,h.ccn+" · "+h.name+" ("+h.state+")"]);
  function hospital() {
    return heading("Hospital explorer  /  "+fmt(totals.providers)+" providers","Do the claims agree with the cost report?")+
      '<div class="lookup block">'+select("scope","Compare discharge counts",scopeOptions)+
      '<label>Find a hospital<input type="search" id="find" placeholder="Name, city, state or CCN" value="'+esc(state.query)+'"></label>'+
      select("ccn","Hospital",hospitalOptions(matches()))+'</div>'+
      '<div class="usage"><a data-hospital="200033" href="#hospital">Bangor</a><a data-hospital="200009" href="#hospital">Portland</a>'+
      '<a data-hospital="110209" href="#hospital">Investigate 539 vs. 540</a></div>'+
      '<div id="facts" aria-live="polite">'+hospitalBody(hospitals.get(state.ccn))+'</div>';
  }

  function payment() {
    const s = view.audit[state.rule];
    const az = view.arizona.find(r=>r.ccn===state.az);
    const paired = view.volume;
    const reason = {off_floor:"Outside the affected wage floor",no_impact:"No Impact file row",modeled:"Included"};
    // The selector changes only the statewide sensitivity. The hospital
    // detail below always uses v36 and labels that assumption explicitly.
    return heading("Reimbursement model  /  Arizona","How far can one hospital’s wage error travel?")+
      intro("Medicare uses a shared wage floor. I estimated how much higher FY2019 base payments would have been if the wage data at St. Joseph’s had gone uncorrected.")+
      choose("rule",["FY2019 groups · v36","FY2018 groups · v35"],"Transfer-adjusted case mix")+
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
        ' hospitals with annual reports starting in federal FY2017. Holding the hospitals, rates and v36 weights fixed, switching volume sources raises the estimate by <b>'+
        dollars(paired.difference)+'</b>.</p><div class="ledger space">'+
      line("MedPAR · "+fmt(paired.medpar_cases)+" discharges",dollars(paired.medpar_dollars))+
      line("Title XVIII · "+fmt(paired.report_cases)+" discharges",dollars(paired.report_dollars))+'</div>'+
      note("I excluded CCN 030001 from both sums because its filing covers four months. Reporting periods and definitions differ. The audit used older reports for 11 hospitals, so this test cannot reproduce its exact inputs.")+
      '<pre><code>'+esc(view.sql.volume)+'</code></pre></details>'+
      detail("How the model works",'<p>Hold case volume and rates fixed. Change the corrected wage index from 1.0528 to a hypothetical 1.0627. Apply the operating labor rate and the capital adjustment to each hospital’s transfer-adjusted case mix and discharge count.</p>'+
        '<p class="space">Changing grouper versions varies the case weights on the same historical volume. The model omits claim-specific adjustments. Nine providers are outside the floor and three lack volume.</p>'+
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
  function lineage() {
    const tables = manifest.tables;
    return heading("Medallion architecture  /  DuckDB and Parquet","Can I get back to the source row?")+
      intro("Follow one hospital through the warehouse. I keep each file at its published level of detail until I know what I can safely combine.")+
      '<div class="split block"><div><h2>Bronze · Preserve original files</h2>'+
      note(fmt(manifest.sources.length)+" locked source records. Each keeps its URL, download time and SHA-256 digest.")+
      '<h2 class="block">Silver · Keep the reporting periods</h2>'+
      note(fmt(tables.claims_service.rows)+" hospital and diagnosis rows. "+fmt(tables.claims_utilization.rows)+" cost reports. Provider numbers stay text to retain leading zeros.")+
      '<h2 class="block">Gold · Compare at hospital level</h2>'+
      note("Aggregate the detail first. Keep one row per provider and year, including hospitals without service detail. Check total discharges and dollars again.")+'</div>'+
      '<div class="well"><h2>One record through all three layers</h2><div class="ledger space">'+
      line("CMS provider CSV","Row "+fmt(hospitals.get("110209").source_row))+
      line("claims_provider","110209 · 539 stays")+line("claims_service","3 rows · 540 stays")+
      line("claims_finance","Review · coverage withheld")+'</div><a class="details-link" href="#hospital" data-hospital="110209">Trace this record</a></div></div>'+
      detail("Where this fits in Databricks",'<p>On Databricks I would land source files in cloud storage, materialize typed Silver and Gold tables in Delta Lake and orchestrate the checks with Lakeflow Jobs. Unity Catalog would expose table lineage. Source row numbers and fiscal dates still belong in the tables.</p>'+
        '<a href="financial.html#lineage">Compare the local and enterprise stacks</a>')+
      detail("Inspect all "+Object.keys(tables).length+" local claims tables",note("Claims "+id+" · Financial parent "+manifest.financial)+
        '<div class="ledger">'+Object.entries(tables).map(([name,t])=>line('<code>'+esc(name)+'</code>',fmt(t.rows)+" rows")).join("")+'</div>')+
      '<div class="usage"><a href="../docs/claims.md">Rebuild instructions</a><a href="../warehouse/claims_bridge.sql">Join SQL</a>'+
      '<a href="guide.html#claims">Field guide</a><a href="tracker.html#claims">Build evidence</a></div>';
  }

  const pages = [coverage,mix,hospital,payment,lineage];
  function render(move=false) {
    const index = Math.max(0,chapters.indexOf(location.hash.slice(1)));
    main.innerHTML = '<section>'+pages[index]()+'</section>';
    document.querySelector("#progress").style.width = (index+1)*100/chapters.length+"%";
    const previous = index ? "#"+chapters[index-1] : "financial.html#further";
    const next = index===chapters.length-1 ? "library.html" : "#"+chapters[index+1];
    const action = index===1 && state.stage===0 ?
      '<button class="next" data-choice="stage" value="3">Hold the mix fixed</button>' :
      '<a class="next" href="'+next+'">'+onward[index]+'</a>';
    steps.innerHTML = '<a href="'+previous+'">← Back</a><span class="caption">0'+(index+1)+' / 05</span>'+action;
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
  });
  main.addEventListener("change",({target})=>{
    if (!target.matches("select")) return;
    state[target.id] = target.id==="drg" ? Number(target.value) : target.value;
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
      state[key] = Number(button.value);
      render();
      main.querySelector('[data-choice="'+key+'"][aria-pressed="true"]').focus();
    }
    const link = event.target.closest("[data-hospital]");
    if (link) {
      state.ccn = link.dataset.hospital;
      state.query = "";
      state.scope = "all";
      if (location.hash==="#hospital") render(true);
    }
  });
  window.addEventListener("hashchange",()=>render(true));
  document.querySelector("#version").textContent = "Claims release · "+id;
  render();
})();
