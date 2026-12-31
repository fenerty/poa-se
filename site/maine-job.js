/* Render the reviewed datavibes run separately from the live SQL exercise.
   Opening a record never executes a task or grants permission to reuse it. */
function createMaineView(options) {
  "use strict";
  const {live,run,stop,canRepair,taskSQL,source,lineage}=options;
  const {$,node} = window.datavibes;
  const record = window.POA_MAINE_RECORD;
  const root = $("maineJob");
  const amount = n=>"$"+n.toLocaleString("en-US");
  const names = ["Reports","Filing links","Source cells","Maine revenue","Exceptions","dbt assertion"];
  const datasets = ["financial_reports","financial_pairs","financial_cells","maine_revenue",
    "maine_worksheet_exceptions","maine_worksheet"];
  const labels = {passed:"Passed",failed:"Failed",reused:"Reused",running:"Running",waiting:"Waiting"};
  const graph = root.querySelector(".jobGraph");
  const records = [...root.querySelectorAll("[data-record]")];
  const tasks = names.map((name,i)=>{
    const b=node("button");
    b.id="jobTask"+i;
    b.append(node("strong",name),node("span"));
    graph.append(b);
    b.onclick=()=>inspect(i);
    return b;
  });
  let view, current, selected=5, working=false, locked=false;
  const recorded = status=>({...record.runs[status],status,record:true,
    mode:status==="failed" ? "duplicate" : status==="partial" ? "repair" : "baseline",
    reports:17,revenue:6783996949,exact:15,compareOnly:2,cells:86,sourceRow:7399703,
    amount:3664710590,g3Cells:status==="failed"?4:3,member:"HOSP10_2022_nmrc.csv",
    exceptions:status==="failed"?[{reportId:"800403"}]:[]});

  function controls() {
    const repairable = view===current && canRepair();
    $("jobActions").hidden=!live;
    $("jobStop").hidden=!working;
    $("jobRun").hidden=working;
    $("jobDuplicate").hidden=working || repairable;
    $("jobRepair").hidden=working || !repairable;
    for (const id of ["jobRun","jobDuplicate","jobRepair","jobViewSQL"]) $(id).disabled=locked;
    for (const b of records) {
      b.disabled=working;
      b.setAttribute("aria-pressed",String(!working && !!view?.record && b.dataset.record===view.status));
    }
    $("jobLatest").hidden=working || !current || view===current;
    $("jobViewSQL").hidden=!live || working || !view;
  }

  function mark(i,status) {
    const b=tasks[i];
    b.dataset.status=status;
    b.lastChild.textContent=labels[status];
    b.title=datasets[i]+" · "+labels[status];
  }

  function inspect(i) {
    selected=i;
    tasks.forEach((b,j)=>b.setAttribute("aria-pressed",String(i===j)));
    const failed=view.status==="failed", partial=view.status==="partial";
    const task=view.tasks[i];
    const time = task.status==="reused" ? "reused" : task.ms+" ms";
    $("jobDetail").textContent=names[i]+" · "+time;
    const fault=view.mode==="duplicate" ?
      "Report 800403 has four G-3 cells where the model expects three. The repeated gross revenue leaves the maximum and the total unchanged." :
      "The assertion found exceptions. Inspect the exception rows before relying on this result.";
    const detail = [
      "17 eligible Maine reports from CMS file year 2022. The fiscal year ends vary. The job checks unique report IDs and net patient revenue before the join.",
      view.exact+" exact report matches. Two more match on provider and dates only. Their summaries count, but the model withholds their worksheet values.",
      view.cells+" source cells across G-2 and G-3. Report 800403, G-3 line 00100, column 001 is "+amount(view.amount)+" at "+view.member+", row "+view.sourceRow.toLocaleString("en-US")+".",
      "Report 800403 has "+view.g3Cells+" G-3 cells. The model takes the maximum per line, so repeating a value can pass the arithmetic check.",
      failed ? fault : "The exception view returned zero rows. It checks the cohort, the links, and worksheet arithmetic. The separate investigation compares the filing with state accounts.",
      failed ? (view.mode==="duplicate" ? "Exercise only. " : "")+fault+
        (view.record ? " Compare the recorded repair below." : canRepair() ? " Choose Repair run to restore the model." : "") :
        partial ? "The restored model, exception view, and assertion passed. Three input checks were reused. A full run checks all six tasks again." :
        "No exception rows. Could the total still match if one worksheet cell appeared twice? "+
          (live ? "Choose Repeat one cell to test a copy." : "Choose Failed below to inspect the exercise.")
    ];
    $("jobExplanation").textContent=detail[i];
    $("jobReceipt").replaceChildren(
      node("p","Financial release "+record.release+" · "+datasets[i]),
      node("p",view.record ?
        "Recorded "+record.date+" in datavibes "+record.revision.slice(0,8)+" · Run "+view.id+". The project used a 120-row extract from the public tables." :
        "Read-only SQL replay in this tab against the verified public Parquet. The browser uses compiled SQL from dbt. It does not run dbt Core."),
      node("p","Only the exercise repeats a G-3 cell. The original filing, dashboard, and two separate G-2 entries are unchanged."));
  }

  function render(result,index=5) {
    view=result;
    root.dataset.state=view.record ? "recorded" : view.status;
    root.dataset.outcome=view.status;
    view.tasks.forEach(({status},i)=>mark(i,status));
    $("jobRevenue").textContent=amount(view.revenue);
    $("jobLinks").textContent=view.exact+" of "+view.reports;
    $("jobCount").textContent=view.exceptions.length;
    const count = state=>view.tasks.filter(t=>t.status===state).length;
    $("jobOutcome").textContent=["passed","failed","reused"].filter(count)
      .map(state=>count(state)+" "+state).join(" · ");
    $("jobOrigin").textContent=(view.record ? "Recorded in datavibes" :
      view.mode==="duplicate" ? "Duplicate exercise · This tab" :
      view.status==="partial" ? "Partial repair · This tab" : "Full run · This tab")+" · "+view.ms+" ms";
    tasks.forEach(b=>b.disabled=false);
    inspect(index);
    controls();
  }

  async function start(mode) {
    if (!live || working || locked) return;
    working=true;
    root.dataset.state="running";
    delete root.dataset.outcome;
    $("jobOrigin").textContent="DuckDB-Wasm · This tab";
    $("jobExplanation").textContent="Checking the public files in this browser. The dashboard keeps its original values.";
    $("jobDetail").textContent=mode==="repair"?"Restoring the original model":mode==="duplicate"?"Repeating one G-3 cell":"Checking all six tasks";
    for (const id of ["jobRevenue","jobLinks","jobCount"]) $(id).textContent="–";
    $("jobReceipt").replaceChildren();
    tasks.forEach((b,i)=>{ b.disabled=true; b.setAttribute("aria-pressed","false"); mark(i,"waiting"); });
    controls();
    try {
      current=await run(mode,(i,status)=>{
        mark(i,status);
        if (status==="running") $("jobOutcome").textContent=(i+1)+" of 6 · "+names[i];
      });
      working=false;
      render(current);
    } catch(error) {
      working=false;
      current=null;
      view=null;
      root.dataset.state="error";
      $("jobOutcome").textContent="Run incomplete";
      $("jobOrigin").textContent="No verified result";
      $("jobDetail").textContent="Run again to check all six tasks";
      $("jobExplanation").textContent=error.message;
      $("jobReceipt").replaceChildren();
      controls();
      $("jobViewSQL").hidden=true;
    }
  }
  for (const b of records) b.onclick=()=>render(recorded(b.dataset.record));
  $("jobLatest").onclick=()=>render(current);
  $("jobRun").onclick=()=>start("baseline");
  $("jobDuplicate").onclick=()=>start("duplicate");
  $("jobRepair").onclick=()=>start("repair");
  $("jobStop").onclick=stop;
  $("jobModel").onclick=()=>source("dbt/models/maine_revenue.sql");
  $("jobTest").onclick=()=>source("dbt/tests/maine_worksheet.sql");
  $("jobLineage").onclick=lineage;
  $("jobViewSQL").onclick=()=>taskSQL(view.mode,selected,names[selected]);
  render(recorded("passed"));
  return {busy(value){ locked=value; controls(); }};
}
