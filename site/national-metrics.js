/* The older national map selects reports in DuckDB, then groups them in
   Python. Run its original input SELECT verbatim, and expose the equivalent
   aggregate alongside the actual Python source in the workspace. */
"use strict";

// Only the two exclusion screens need the national rule hits. Read the
// reviewed JSON payload as data, without executing a downloaded script.
async function nationalScreens(parents, model) {
  const digest = "3c29be108478b4a08181df2dae57111fe39f1b39ec1da010e45ccd2ca5fa4ddd";
  const response = await fetch("national-data.js?v="+digest.slice(0,8),
    {mode:"same-origin",credentials:"omit",redirect:"error"});
  if (!response.ok) throw Error("The national review flags could not be loaded.");
  const bytes = await response.arrayBuffer();
  const hash = new Uint8Array(await crypto.subtle.digest("SHA-256",bytes));
  if (Array.from(hash,b=>b.toString(16).padStart(2,"0")).join("") !== digest)
    throw Error("The national review flags failed verification. Refresh and try again.");
  const release = JSON.parse(new TextDecoder().decode(bytes).split("window.MOC_NATIONAL = ")[1].slice(0,-2));
  if (release.id!==parents.national || release.inputs.atlas!==parents.atlas ||
      release.inputs.files[model.path]!==model.sha256)
    throw Error("The national review flags and financial release use different editions.");
  return release;
}

async function nationalMetric(params) {
  if (params.get("from")!=="national" || params.get("step")!=="dashboard") return;
  const metrics = new Map([
    ["reports",["Hospitals","count(*) AS reports",113]],
    ["revenue",["Net patient revenue","sum(net)::BIGINT AS revenue",119]],
    ["loss_rate",["Losing on patient care",
      "round(100 * (count_if(service < 0) / count(*)), 1) AS loss_rate",114]],
    ["pooled_margin",["Pooled margin",
      "round(100 * sum(service) / nullif(sum(net), 0), 2) AS margin_pct",118]]
  ]);
  const screens = new Map([["4","All eligible as filed"],["5","Omit focused flags"],["6","Omit all flags"]]);
  const choice = metrics.get(params.get("metric")), screen = params.get("screen") ?? "4";
  if (!choice || !screens.has(screen)) return;
  // Resolve all SQL literals from the release. A national total includes
  // every eligible row once, with no state filter or worksheet join.
  const finance = window.POA_FINANCE;
  const group = finance.view.dashboard.find(row=>String(row.file_year)===params.get("year") &&
    row.kind===params.get("kind") && row.region===params.get("region"));
  if (!group) return;
  const {file_year:year,kind,region} = group;
  const model = window.POA_WORKSPACE.find(file=>file.path==="pipeline/national.py");
  const query = model.text.match(/def effects\([\s\S]*?rows=list\(stream\(db\.execute\("""([\s\S]*?)"""/);
  if (!query) throw Error("Review the national dashboard source before running this query.");
  const [label,expression,line] = choice;
  const filters = [`year = ${year}`,`kind = '${kind}'`];
  if (region!=="US") filters.push(`state = '${region}'`);
  if (screen!=="4") {
    const national = await nationalScreens(finance.manifest.parents,model);
    // Follow bucket() and effects() in national.py. Count a filing with
    // several hits once. A focused hit takes precedence over contextual hits.
    const focus = new Set(national.rules.filter(r=>r.tier==="focus").map(r=>r.id));
    const reports = national.hits.filter(([,y,,,state,type,status,,ids])=>
      y===year && type===kind && (region==="US" || state===region) && status==="Included" &&
      (screen==="6" || ids.some(id=>focus.has(id)))).map(hit=>hit[2]).sort();
    const original = national.map.find(row=>row[0]===year && row[1]===kind && row[2]===region);
    if (!original || group.reports!==original[4][0] || reports.length!==group.reports-original[screen][0] ||
        new Set(reports).size!==reports.length || reports.some(id=>!/^\d+$/.test(id)))
      throw Error("The reviewed exclusion list does not match the national dashboard.");
    if (reports.length) {
      const lines = [];
      for (let i=0;i<reports.length;i+=7)
        lines.push(reports.slice(i,i+7).map(id=>`'${id}'`).join(", "));
      filters.push("report NOT IN (\n    "+lines.join(",\n    ")+"\n  )");
    }
  }
  return {name:label,table:"warehouse.financial_reports",
    source:[model.path,screen==="4" ? line : screen==="5" ? 125 : 126,105,133],
    note:`${region} · ${year} · ${kind} · ${screens.get(screen)}. Original input SQL with the Python aggregate expressed in DuckDB.`+
      (screen==="4" ? "" : " Change filters on the dashboard to refresh exclusions."),
    sql:`WITH fin AS (SELECT * FROM warehouse.financial_reports),
eligible AS (
  -- Original selection from pipeline/national.py
  ${query[1]}
)
SELECT ${expression}
FROM eligible
WHERE ${filters.join("\n  AND ")};`};
}
