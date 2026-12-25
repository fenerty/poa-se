/* The outermost page owns the modal, so opening help never resizes an
 * editor or changes a slide. Only the two shortcuts talk to the workspace.
 * The template is fixed project markup. No query or URL enters the HTML. */
function createStackGuide(onAction, local) {
  "use strict";
  const warehouse = !local && !!document.querySelector('meta[name="poa-warehouse"]');
  const template = document.createElement("template");
  template.innerHTML = `
  <dialog id="stackGuide" aria-labelledby="helpTitle" aria-describedby="stackSession">
    <form method="dialog">
      <img src="datavibes.svg?v=routes1" width="29" height="29" alt="">
      <h2 id="helpTitle">How would this run in the cloud?</h2>
      <button aria-label="Close guide">×</button>
    </form>
    <div class="guideBody">
      <p id="stackSession">Offline ZIP · SQLite runs 11 read-only views in your browser.</p>
      <h3>Medallion architecture</h3>
      <ol class="stackLayers" aria-label="From source filings to the Maine ranking">
        <li class="bronze"><strong>Bronze</strong>Original filings</li>
        <li class="silver"><strong>Silver</strong>Matched reports</li>
        <li class="gold"><strong>Gold</strong>Maine ranking</li>
      </ol>
      <div class="cloudChoices" role="group" aria-label="Compare the open-source stack with">
        <button type="button" data-cloud="databricks" aria-pressed="true">Databricks</button>
        <button type="button" data-cloud="snowflake" aria-pressed="false">Snowflake</button>
        <button type="button" data-cloud="google" aria-pressed="false">Google Cloud</button>
      </div>
      <table class="stackMap" aria-label="Current open-source warehouse and proposed cloud design">
        <thead>
          <tr><th scope="col">Open source <span>In use</span></th><th scope="col"><b id="cloudName" aria-live="polite">Databricks</b> <span>Proposed</span></th></tr>
        </thead>
        <tbody>
          <tr>
            <td>I archive the filings locally. <strong>DuckDB</strong> aligns IDs and dates, then exports <strong>Parquet</strong> tables.</td>
            <td data-design="databricks">Keep filings in object storage and publish versioned <strong>Delta Lake</strong> tables.</td>
            <td data-design="snowflake" hidden>Stage filings and use <strong>COPY INTO</strong> to load Snowflake tables.</td>
            <td data-design="google" hidden>Archive filings in <strong>Cloud Storage</strong> and load Parquet into <strong>BigQuery</strong>.</td>
          </tr>
          <tr>
            <td><strong>Python</strong> checks each release. A separate <strong>dbt</strong> test reconciles Maine’s worksheet totals.</td>
            <td data-design="databricks">Use <strong>Lakeflow Jobs</strong> to run the build and dbt checks before publishing.</td>
            <td data-design="snowflake" hidden>Schedule the dbt build and reconciliation test with <strong>Snowflake tasks</strong>.</td>
            <td data-design="google" hidden>Check the same worksheet totals with a <strong>Dataform</strong> assertion in BigQuery.</td>
          </tr>
          <tr>
            <td><strong>DuckDB-Wasm</strong> reads public Parquet files on demand in the browser. The offline ZIP uses <strong>SQLite</strong>.</td>
            <td data-design="databricks">Run queries and dashboards on a shared <strong>Databricks SQL warehouse</strong>.</td>
            <td data-design="snowflake" hidden>Query the tables in <strong>Snowsight</strong> using a virtual warehouse.</td>
            <td data-design="google" hidden>Run GoogleSQL in <strong>BigQuery Studio</strong> using managed compute.</td>
          </tr>
          <tr>
            <td><strong>Lineage</strong> shows links I reviewed. I screen fields before export because anyone can download the public files.</td>
            <td data-design="databricks">Grant access and capture table and column lineage with <strong>Unity Catalog</strong>.</td>
            <td data-design="snowflake" hidden>Grant access through roles. View <strong>lineage in Snowsight</strong> with Enterprise Edition or higher.</td>
            <td data-design="google" hidden>Grant access with <strong>IAM</strong> and enable lineage for BigQuery in <strong>Knowledge Catalog</strong>.</td>
          </tr>
        </tbody>
      </table>
      <p class="sourceCell">On any platform, I’d keep the report ID, worksheet, line, and column. That’s how I can trace a dollar back to its source.</p>
      <div class="stackActions">
        <button type="button" id="stackLineage" disabled>Explore table lineage</button>
        <button type="button" id="stackDbt" disabled>View Maine’s dbt test</button>
      </div>
      <details>
        <summary>What can I query here?</summary>
        <p id="stackScope">This snapshot includes selected rows and columns. Its Bronze view keeps worksheet values and source coordinates.</p>
        <p>Choose a table, inspect its sample, and select <b>Query table</b>. Run one read-only <code>SELECT</code> or <code>WITH</code> statement. The grid shows up to 200 rows. SQL stays on your device.</p>
        <p>On the public site, <b>Query plan</b> reruns your last successful query to measure how DuckDB scans, joins, and groups rows. Run any edits first. The offline ZIP and private local session omit profiling.</p>
        <p>Open <b>Project files</b> to read the source. Return to <b>SQL editor</b> for your draft and results. Closing the workspace clears your edits.</p>
        <p>The Medicare tables count discharges. One patient can have several stays. Suppressed values remain missing.</p>
      </details>
      <p class="credit">This workspace uses the editor from <a href="https://apf.fyi/datavibes/">datavibes</a>, an open-source project by Austin P. Fenerty. POA:SE connects it to the hospital records, project files, and dbt test.</p>
      <div id="stackNotes"><a href="../docs/catalog.md">Build and validation notes</a><a href="vendor/dm-sans-license.md">Font license</a></div>
    </div>
  </dialog>
  `;
  const guide = template.content.firstElementChild;
  document.body.append(guide);
  const $ = id => guide.querySelector("#" + id);
  // Compare one proposed architecture at a time. All content is local and
  // changing this column never changes execution, permissions, or the draft.
  const platforms = guide.querySelectorAll("[data-cloud]");
  for (const choice of platforms) choice.onclick = ()=>{
    for (const button of platforms) button.setAttribute("aria-pressed",String(choice===button));
    for (const cell of guide.querySelectorAll("[data-design]"))
      cell.hidden = cell.dataset.design!==choice.dataset.cloud;
    $("cloudName").textContent = choice.textContent;
  };
  if (warehouse) {
    $("stackSession").textContent = "Public site · DuckDB-Wasm queries 53 read-only tables in your browser.";
    $("stackScope").textContent = "Browse Silver and Gold tables by release or medallion layer. Bronze source files stay local. Filtering warehouse.inpatient_service by year = 2024 loads one year. Joins may load all years.";
    const notices = document.createElement("a");
    notices.textContent = "Software licenses";
    notices.href = "duckdb/licenses.txt";
    $("stackNotes").append(notices);
  } else if (local) {
    $("stackSession").textContent = "Local session · DuckDB queries a private, read-only copy of 53 tables on this computer.";
    $("stackScope").textContent = "Use the warehouse schema for the complete financial, claims, inpatient, and care setting releases. Stopping the local server removes the temporary database.";
  }
  for (const link of guide.querySelectorAll("a[href]")) {
    link.target = "_blank";
    link.rel = "noopener";
  }
  function inspect(action) {
    guide.close();
    onAction(action);
  }
  $("stackLineage").onclick = () => inspect("lineage");
  $("stackDbt").onclick = () => inspect("dbt");
  return {
    open() {
      if (!guide.open) guide.showModal();
      guide.scrollTop = 0;
    },
    // The comparison is readable while the catalog is still starting up.
    ready() { $("stackLineage").disabled = $("stackDbt").disabled = false; },
    remove() { guide.remove(); }
  };
}
