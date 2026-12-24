/* Select the evidence beside a rendered financial or Medicare chapter.
 * Call pairedEvidence() after catalogLinks() on each render. It returns a
 * fresh URLSearchParams for catalog.html, without a leading ? or any SQL.
 * The paired shell owns navigation. This script neither runs a query nor
 * reads free-form text from the editor or the hospital search box.
 */
function pairedEvidence() {
  "use strict";
  const story = document.getElementById("story");
  const step = story.className;
  const route = link => new URL(link.href).searchParams;
  // The briefing already resolves the selected year, release-backed IDs,
  // and resume token. In claims lineage the displayed exception year can
  // legitimately differ from the year previously selected in the explorer.
  const params = route(document.querySelector("header [data-catalog]"));
  const metric = selector => {
    const link = story.querySelector(selector);
    return link && route(link);
  };
  const example = key => {
    params.set("example",key);
    return params;
  };
  // Where there is no matching runnable preset, open the original CREATE
  // statement in the reviewed project bundle. Check these line anchors
  // against the models whenever pipeline.workspace is regenerated.
  const model = (name,line) => {
    params.delete("example");
    params.set("panel","files");
    params.set("file","warehouse/"+name+".sql");
    params.set("line",String(line));
    return params;
  };

  if (params.get("from")==="financial") {
    switch (step) {
      case "dashboard":
        // A missing cohort has no KPI. Show the eligibility definition
        // instead of falling back to a result for a different population.
        return metric('.kpis [data-metric="pooled_margin"]') || model("financial_gold",4);
      case "ranking":
        params.set("source",story.querySelector('[data-set="source"][aria-pressed="true"]')?.value==="1"
          ? "state" : "published");
        return example("maine");
      case "filing": return example("cells");
      case "decision":
        return metric('.kpis [data-metric="pooled_margin"]') || model("financial_gold",64);
      case "lineage":
        return metric('.filing-trace [data-metric="revenue"]') || model("financial_views",11);
      case "further": return example("bridge");
      case "research": return model("financial_research",8);
      case "california": return model("financial_gold",34);
      case "start": return example("maine");
    }
  }
  if (params.get("from")==="claims") {
    switch (step) {
      case "coverage":
        // Ignore the historical links in the expandable comparison table.
        return metric('[data-metric="discharges"]:not(table *)') || model("inpatient_history",44);
      case "mix": return model("inpatient_history",72);
      case "hospital":
      case "lineage": {
        // The lineage exception has its own provider and year. When the
        // search has no current match, show the join rather than an old row.
        const ccn = step==="hospital" ? story.querySelector("#ccn")?.value :
          story.querySelector("[data-hospital][data-year]")?.dataset.hospital;
        if (!ccn) return model("inpatient_history",17);
        params.delete("example");
        params.set("ccn",ccn);
        return params;
      }
      case "payment":
        // The FY2019 payment scenario does not use the calendar-year picker.
        params.delete("year");
        return model("claims_payment",53);
      case "bayonne":
      case "income":
        // A study may switch both the calculation and its evidence file.
        // The header carries the active source when the ZIP has no live SQL.
        return metric("[data-study-primary]") || params;
      case "checks":
        // Deep links open the active experiment's R or Python source.
        // The separate label totals still open their own SQL.
        return metric('details[open] [data-withdrawal="widths"]') ||
          metric('details[open] [data-withdrawal="roster"]') ||
          metric('details[open] [data-withdrawal="joins"]') ||
          metric('details[open] [data-withdrawal="order"]') || metric("[data-metric]") || params;
      case "research":
        // The annual comparison has a separate source and a fixed cutoff.
        // Its offline route opens the annual Python calculation.
        if (story.querySelector("#outpatientStudy")) return metric('[data-metric="relative_pct"]') || params;
        if (story.querySelector("#annualStudy")) return metric('.yearFigures [data-metric$="_mix"]') || params;
        // Only the live warehouse has both FY and CY study rows. With the
        // offline calendar option, show the model instead of an FY result.
        return metric('.major [data-metric]') || model("inpatient_research",39);
    }
  }
  // An unmapped chapter must not silently launch the default ranking.
  throw new Error("No paired evidence is defined for this chapter.");
}
