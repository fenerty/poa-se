// Run with `node tests/warehouse-profile.cjs` after preparing the reviewed
// public warehouse and DuckDB-Wasm assets. Serve the real worker from disk
// under a reserved test origin. No public site, application server, or UI.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const {resolve} = require("node:path");
const origin = "https://poa-se.test";
const scripts = ["financial-release.js","workspace-files.js","warehouse-client.js","warehouse-metrics.js"];
const nodes = op => [op,...op.children.flatMap(nodes)];

(async()=>{
  const browser = await chromium.launch({headless:true,executablePath:process.env.MOC_BROWSER || undefined});
  try {
    const page = await browser.newPage({serviceWorkers:"block"});
    const requests = [];
    await page.route("**/*",route=>{
      const {origin:host,pathname} = new URL(route.request().url());
      const name = pathname.slice(1);
      requests.push(name);
      if (host!==origin || route.request().method()!=="GET") return route.abort();
      if (!name) return route.fulfill({contentType:"text/html",
        body:scripts.map(file=>'<script src="'+file+'"></script>').join("")});
      let path;
      if (scripts.includes(name) || name==="duckdb.js") path = "site/"+name;
      if (/^duckdb\/[\w-]+\.(js|wasm|wasm\.gz)$/.test(name)) path = "data/duckdb-wasm/"+name.slice(7);
      if (/^warehouse\/(manifest\.json|[\w-]+\.parquet)$/.test(name)) path = "data/public-warehouse/"+name.slice(10);
      return path ? route.fulfill({path:resolve(__dirname,"..",path)}) : route.abort();
    });
    await page.goto(origin);
    await page.evaluate(async()=>{
      const catalog = await warehouseClient.catalog();
      const worker = warehouseClient.worker();
      // Requests are serial, just like Run and Analyze in the editor.
      window.run = message=>new Promise((resolve,reject)=>{
        const timer = setTimeout(()=>reject(Error("Worker timed out")),60000);
        worker.onerror = event=>{clearTimeout(timer);reject(Error(event.message));};
        worker.onmessage = ({data})=>{
          if (data.progress) return;
          clearTimeout(timer);
          resolve(data);
        };
        worker.postMessage(message);
      });
      const start = await run({tables:catalog.tables,marginMacro:warehouseMetric.marginMacro()});
      if (!start.ready) throw Error(start.error);
    });
    const run = message=>page.evaluate(message=>window.run(message),message);
    const profile = async message=>{
      const result = await run(message);
      assert.ok(result.rows,result.error);
      const before = requests.length;
      const receipt = await run({...message,analyze:true});
      assert.ok(receipt.plan,receipt.error);
      assert.equal(receipt.loaded,0);
      assert.equal(requests.length,before,"Profiling should reuse the previous query's files");
      assert.deepEqual(receipt.inputs,result.inputs);
      assert.equal(receipt.plan.operator_cardinality,result.more ? 201 : result.rows.length);
      const operators = nodes(receipt.plan);
      for (const op of operators) {
        assert.ok(op.operator_name && op.operator_name!=="EXPLAIN_ANALYZE");
        assert.ok(Number.isInteger(op.operator_cardinality));
        // A short operation can finish inside one tick of the browser clock.
        assert.ok(Number.isFinite(op.operator_timing) && op.operator_timing>=0);
      }
      return {operators,...result};
    };

    const year = "SELECT SUM(discharges) FROM warehouse.inpatient_service WHERE year = 2024;";
    assert.match((await run({sql:year,analyze:true})).error,/Run this query first/);
    const stays = await profile({sql:year});
    assert.equal(stays.rows[0][0],4952481);
    const scan = stays.operators.find(op=>op.extra_info.Function==="READ_PARQUET");
    assert.equal(scan.operator_cardinality,145879);
    assert.equal(scan.operator_rows_scanned,145879);
    assert.equal(stays.inputs[0].files.length,1);
    assert.match(stays.inputs[0].files[0],/^inpatient_service-2024-/);

    // Reuse the real scenario model. Its trusted worksheet restriction and
    // the editor's overflow row must also apply to EXPLAIN ANALYZE.
    const sql = await page.evaluate(()=>warehouseMetric(new URLSearchParams(
      "from=financial&step=decision&scenario=count_once&metric=pooled_margin")).sql);
    const maine = await profile({sql,maineEdition:true});
    const cells = maine.inputs.find(input=>input.table==="financial_cells");
    assert.equal(cells.files.length,1);
    assert.match(cells.files[0],/^financial_cells-2022-/);
    assert.match((await run({sql,analyze:true})).error,/Run this query first/);
    assert.match((await run({sql:year,analyze:true})).error,/Run this query first/);
    assert.equal((await profile({sql:"SELECT * FROM range(5000)"})).more,true);
    assert.equal((await profile({sql:"SELECT 1 WHERE FALSE"})).rows.length,0);
    for (const sql of ["EXPLAIN ANALYZE SELECT 1","SELECT 1; SELECT 2","SELECT * FROM read_csv('file')"]) {
      assert.match((await run({sql})).error,/one read-only|disabled/);
      assert.match((await run({sql,analyze:true})).error,/Run this query first/);
    }
    console.log("DuckDB-Wasm operator profiles, bounds, reuse, pruning, and query validation passed.");
  } finally {
    await browser.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
