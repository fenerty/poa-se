// Check the actual three release receipts without requiring the local archives.
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {resolve} = require("node:path");
const {createContext, runInContext} = require("node:vm");

const context = createContext({window:{}});
function load(name) {
  const file = resolve(__dirname, "../site", name + ".js");
  runInContext(readFileSync(file, "utf8"), context, {filename:file});
}
load("medallion");
const {layer, description} = runInContext("medallion", context);
const seen = new Set();
for (const [release, key, silver, gold] of [
  ["financial", "POA_FINANCE", 8, 5],
  ["claims", "POA_CLAIMS", 13, 7],
  ["inpatient", "POA_INPATIENT", 5, 6]
]) {
  load(release + "-release");
  const counts = {silver:0, gold:0};
  for (const name of Object.keys(context.window[key].manifest.tables)) {
    assert.ok(!seen.has(name), "Duplicate release table " + name);
    seen.add(name);
    const role = layer(name);
    assert.ok(Object.hasOwn(counts, role), "Review the layer for " + name);
    counts[role]++;
  }
  assert.deepEqual(counts, {silver, gold}, release);
}
assert.match(description("bronze"), /local archive/);
assert.equal(layer("financial_cells"), "silver");
assert.equal(layer("financial_dashboard"), "gold");
assert.equal(layer("claims_legacy_national"), "silver");
assert.equal(layer("inpatient_sensitivity"), "gold");
assert.equal(layer("financial_unreviewed"), null);
assert.equal(description("unreviewed"), null);
console.log("All 44 warehouse tables accounted for. Bronze archives stay local.");
