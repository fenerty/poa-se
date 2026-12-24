// Check the public receipts without requiring the local archives.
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
  ["inpatient", "POA_INPATIENT", 5, 6],
  ["settings", "POA_SETTINGS", 4, 1],
  ["evidence", "POA_CHECKS", 4, 0]
]) {
  // Chart assets carry a release ID and aggregate series. Their physical
  // file lists live in the separately checked public warehouse manifest.
  const charts = {settings:"outpatient-data", evidence:"checks-data"};
  load(charts[release] || release + "-release");
  const receipt = context.window[key];
  let names;
  if (release === "evidence") {
    names = ["medicare_enrollment", "medicare_geography", "quality_intervals", "quality_national"];
    assert.match(receipt.id, /^[a-f0-9]{16}$/);
    assert.equal(receipt.coverage.length, 21);
    assert.equal(receipt.spending.length, 11);
    assert.equal(receipt.audit.unchanged, 1706);
  } else if (release === "settings") {
    names = ["inpatient_geo", "outpatient_geo", "outpatient_provider", "claims_psps", "joint_activity"];
    assert.match(receipt.id, /^[a-f0-9]{16}$/);
    assert.equal(receipt.rows.length, 25);
    assert.equal(receipt.psps.length, 24);
  } else names = Object.keys(receipt.manifest.tables);
  const counts = {silver:0, gold:0};
  for (const name of names) {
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
assert.equal(layer("joint_activity"), "gold");
assert.equal(seen.size, 53);
assert.equal(layer("financial_unreviewed"), null);
assert.equal(description("unreviewed"), null);
console.log("All 53 warehouse tables accounted for. Bronze archives stay local.");
