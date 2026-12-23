// Run from the full project after building the reviewed public Parquet files.
// POA_PYTHON selects the Python installation with DuckDB. No network access.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {resolve} = require("node:path");
const {spawnSync} = require("node:child_process");
const vm = require("node:vm");
const root = resolve(__dirname,"..");
const read = file=>fs.readFileSync(resolve(root,file),"utf8");

(async()=>{
  // Use the same source bundle and data bytes as a real visitor.
  const national = read("site/national-data.js");
  const context = vm.createContext({window:{},crypto:require("node:crypto").webcrypto,TextDecoder});
  for (const file of ["financial-release.js","workspace-files.js","national-metrics.js"])
    vm.runInContext(read("site/"+file),context);
  const query = fields=>context.nationalMetric(new URLSearchParams({
    from:"national",step:"dashboard",metric:"reports",year:2022,kind:"STH",region:"ME",...fields
  }));
  for (const bad of [{from:"claims"},{metric:"absent"},{kind:"XXX"},{screen:"7"},
    {year:"2022; SELECT 0"},{region:"ME' OR TRUE --"},{year:2010}]) assert.equal(await query(bad),undefined);
  assert.match((await query({screen:4})).sql,/warehouse\.financial_reports/);
  context.fetch = async ()=>new Response("wrong edition");
  await assert.rejects(query({screen:5}),/verification/);
  context.fetch = async ()=>new Response(national);
  assert.match((await query({screen:5})).sql,/'800403'/);

  // Reuse the successfully verified release for this test sweep instead of
  // fetching, hashing, and parsing it for each of 16,464 national links.
  const release = await context.nationalScreens(context.window.POA_FINANCE.manifest.parents,
    context.window.POA_WORKSPACE.find(f=>f.path==="pipeline/national.py"));
  context.nationalScreens = async ()=>release;
  const cases = [];
  const original = read("pipeline/national.py").split(/\r?\n/).slice(106,108).join("\n").split('"""')[1];
  for (const row of release.map) {
    const [year,kind,region] = row;
    for (const screen of [4,5,6]) {
      const [reports,losses,,,income,revenue] = row[screen];
      const expected = {reports,revenue,loss_rate:Number((100*(losses/reports)).toFixed(1)),
        pooled_margin:Number((100*income/revenue).toFixed(2))};
      for (const [metric,value] of Object.entries(expected)) {
        const item = await query({year,kind,region,screen,metric});
        assert.equal(item.table,"warehouse.financial_reports");
        assert.equal(item.source[0],"pipeline/national.py");
        assert.ok(item.sql.includes(original) && item.sql.length<=16000);
        cases.push([item.sql,value]);
      }
    }
  }
  assert.equal(cases.length,16464);
  const result = spawnSync(process.env.POA_PYTHON || "python",["-B","-c",`
import json, sys
import duckdb
from pipeline import public_warehouse as export
manifest = json.loads(export.assets()["manifest.json"])
table = next(row for row in manifest["tables"] if row["name"] == "financial_reports")
with duckdb.connect() as db:
    db.execute("SET threads=1; CREATE SCHEMA warehouse")
    db.execute("CREATE TABLE warehouse.financial_reports AS SELECT * FROM read_parquet(?)",
               [[str(export.HOME / f["name"]) for f in table["files"]]])
    for sql, expected in json.load(sys.stdin):
        actual = db.sql(sql).fetchall()
        if actual != [(expected,)]:
            raise AssertionError((sql, expected, actual))
`],{cwd:root,input:JSON.stringify(cases),encoding:"utf8",windowsHide:true});
  if (result.error) throw result.error;
  assert.equal(result.status,0,result.stderr);
  console.log("National dashboard matched all 16,464 DuckDB queries across 1,372 groups and three screens.");
})().catch(error=>{console.error(error); process.exitCode=1;});
