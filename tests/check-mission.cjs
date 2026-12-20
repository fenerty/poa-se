// Offline checks of the active mission bundle, using independent readers and source keys.
"use strict";
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const read = file => readFileSync(resolve(__dirname, "..", file));
const json = file => JSON.parse(read(file));
const sha = data => createHash("sha256").update(data).digest("hex");
const same = assert.deepEqual;

function payload(file, variable) {
  const source = read(file).toString("utf8").trim();
  const prefix = "window." + variable + " = ";
  assert.ok(source.startsWith(prefix) && source.endsWith(";"), file + " assignment");
  return JSON.parse(source.slice(prefix.length, -1));
}

function verify(file, metadata) {
  const data = read(file);
  assert.equal(data.length, metadata.bytes, file + " bytes");
  assert.equal(sha(data), metadata.sha256, file + " SHA-256");
}

// CSV data-record numbers exclude the header and count quoted multi-line fields only once.
function* csv(file) {
  const text = read(file).toString("utf8").replace(/^\uFEFF/, "");
  const token = /(?:"((?:[^"]|"")*)"|([^",\r\n]*))(,|\r\n|\n|\r|$)/gy;
  let fields = [], header;
  while (token.lastIndex < text.length) {
    const hit = token.exec(text);
    assert.ok(hit, "Malformed CSV in " + file);
    fields.push(hit[1] === undefined ? hit[2] : hit[1].replace(/""/g, '"'));
    if (hit[3] === ",") continue;
    if (!header) header = fields;
    else {
      assert.equal(fields.length, header.length, file + " column count");
      yield Object.fromEntries(header.map((field, i) => [field, fields[i]]));
    }
    fields = [];
  }
}

function unique(rows, key, label) {
  const map = new Map();
  for (const row of rows) {
    const id = key(row);
    assert.ok(id != null && !map.has(id), label + " duplicate or missing " + id);
    map.set(id, row);
  }
  return map;
}

const m = payload("site/mission-data.js", "MOC_MISSION");
const r = payload("site/release.js", "MOC_RELEASE");
const { inputs, stats, sites, filings, providers, lancaster } = m;
same(Object.keys(m).sort(), [
  "built", "filings", "id", "inputs", "lancaster", "notes", "pay", "providers", "sites", "stats", "systems"
]);
same(Object.keys(inputs.model).sort(), [
  "config/link-reviews.json", "pipeline/enrich.py", "pipeline/historical.py", "pipeline/linkage.py",
  "pipeline/mission.py", "pipeline/narratives.py", "pipeline/nonprofit.py", "pipeline/npi.py",
  "pipeline/pay.py", "pipeline/provisional.py", "pipeline/qies.py",
  "pipeline/systems.py", "warehouse/mission.sql"
]);
assert.equal(m.id, sha(JSON.stringify(inputs)).slice(0, 16), "Mission version");
assert.equal(inputs.finance, r.id);
const dir = "data/mission/" + m.id + "/";
const manifest = json(dir + "manifest.json");
assert.equal(manifest.id, m.id);
same(manifest.inputs, inputs);
same(Object.keys(manifest.outputs).sort(), [
  "executive_pay.parquet", "facilities.parquet", "filing_systems.parquet", "filings.parquet", "mission-data.js", "mission.duckdb"
]);
for (const [file, meta] of Object.entries(manifest.outputs)) verify(dir + file, meta);
verify("site/mission-data.js", manifest.outputs["mission-data.js"]);
for (const [file, digest] of Object.entries(inputs.model)) {
  assert.equal(sha(read(file).toString().replace(/\r\n?/g, "\n")), digest, file + " model drift");
}
for (const key of ["nonprofit", "systems", "narratives", "historical", "npi", "provisional", "pay", "qies"]) same(inputs[key], json("config/" + key + ".lock.json"));
const sources = Object.fromEntries(inputs.nonprofit.editions.map(e => [e.id, e]));
same(Object.keys(sources).sort(), ["benefits", "facilities", "hospitals", "lancaster"]);
same(inputs.cost, json("config/cms.lock.json").editions.find(e => e.year === 2024));
same(inputs.cost, r.editions.find(e => e.year === 2024));
for (const e of [inputs.cost, ...Object.values(sources), inputs.systems, inputs.systems.output,
                 inputs.narratives, inputs.narratives.output]) verify(e.path, e);

const finance = "site/data/" + r.id + "/";
const fm = json(finance + "manifest.json");
assert.equal(fm.id, r.id);
verify("site/release.js", fm.site["release.js"]);
verify(finance + "2024.js", fm.site["2024.js"]);
verify("data/releases/" + r.id + "/reports.parquet", fm.warehouse["reports.parquet"]);
const reports = payload(finance + "2024.js", "MOC_ROWS['" + r.id + "-2024']");
assert.equal(reports.length, inputs.cost.rows);
const byRecord = unique(reports.map(row => Object.fromEntries(r.columns.map((k, i) => [k, row[i]]))),
                        x => x.csv_record, "CMS record");
unique(byRecord.values(), x => x.report_id, "CMS report");

// AHRQ evidence is from a specific third-party extract. Its row numbering includes the header.
assert.equal(inputs.systems.year, 2023);
const systems = {};
const rawSystems = [...csv(inputs.systems.path)];
const bridge = [...csv(inputs.systems.output.path)];
assert.equal(rawSystems.length, inputs.systems.counts.rows);
assert.equal(bridge.length, rawSystems.length);
unique(rawSystems, x => x.ccn, "2023 affiliation");
rawSystems.forEach(({ ccn, health_sys_id: id, health_sys_name: name }, index) => {
  const locator = "HospitalRanker CSV row " + (index + 2);
  same(bridge[index], { ccn, system_id: id, system_name: name, hospital_name: "", year: "2023",
                       source_record: locator }, "System evidence " + ccn);
  if (id) systems[ccn] = [[id, name, locator]];
  same(m.systems[ccn], systems[ccn], "Browser affiliation " + ccn);
});
assert.equal(Object.keys(systems).length, Object.keys(m.systems).length);

// Trace every preview to the reported Part VI record, independently of the AHRQ links.
const noteRows = unique(csv(inputs.narratives.output.path), x => Number(x.source_record), "Part VI row");
const expectedNotes = {};
let noteNumber = 0;
for (const source of csv(inputs.narratives.path)) {
  const row = noteRows.get(++noteNumber);
  if (!row) continue;
  same([row.oid, row.reference, row.description],
       [source.OBJECTID, source.SH_06_RETURN_REFERENCE, source.SH_06_EXPLANATION_TEXT],
       "Part VI source " + noteNumber);
  const preview = row.description.trim().split(/\s+/).slice(0, 20).join(" ");
  (expectedNotes[row.oid] ??= []).push([row.reference, preview, noteNumber]);
}
assert.equal(noteNumber, inputs.narratives.counts.rows);
assert.equal(noteRows.size, inputs.narratives.counts.included_rows);
for (const [oid, notes] of Object.entries(expectedNotes)) same(m.notes[oid], notes, "Part VI previews " + oid);
assert.equal(Object.keys(m.notes).length, Object.keys(expectedNotes).length);


// The browser shard is sorted by location. A CSV ordinal is a key, never an array offset there.
const directory = [...csv(sources.hospitals.path)];
const original = [...csv(inputs.cost.path)];
assert.equal(directory.length, sources.hospitals.rows);
assert.equal(original.length, inputs.cost.rows);
const amount = value => value === "" ? null : Number(value);
for (const [id, p] of Object.entries(providers)) {
  const label = p.basis + " record " + p.record;
  assert.equal(p.idx, Number(id), label);
  if (p.basis === "directory") {
    const row = directory[p.record - 1];
    assert.equal(p.idx, inputs.cost.rows + p.record - 1, label);
    same([p.ccn, p.name, p.address, p.city, p.state, p.zip, p.begin, p.end, p.report],
         [row["Facility ID"], row["Facility Name"], row.Address, row["City/Town"], row.State, row["ZIP Code"],
          "", "", ""], label);
    assert.ok(!("net" in p || "service" in p), label + " has financial facts");
    continue;
  }
  assert.equal(p.basis, "cost");
  assert.equal(p.idx, p.record - 1, label);
  const a = byRecord.get(p.record);
  assert.ok(a, label);
  same([p.ccn, p.report, p.name, p.city, p.state, p.kind, p.begin, p.end], [
    a.ccn, a.report_id, a.hospital, a.city, a.state, a.kind, a.starts, a.ends
  ], label + " reporter or fiscal period differs from Atlas");
  same([p.revenue, p.service, p.net, p.disposition], [
    a.revenue, a.service_income, a.net_income, a.disposition
  ], label + " income or eligibility differs from Atlas");
  const raw = original[p.record - 1];
  same([p.ccn, p.report, p.address, p.zip, p.service, p.net, p.revenue], [
    raw["Provider CCN"], raw.rpt_rec_num, raw["Street Address"], raw["Zip Code"],
    amount(raw["Net Income from Service to Patients"]), amount(raw["Net Income"]), amount(raw["Net Patient Revenue"])
  ], label + " source values");
}

const byId = unique(filings, f => f.oid, "Part I filing");
const listings = [...csv(sources.facilities.path)];
const returns = [...csv(sources.benefits.path)];
assert.equal(returns.length, filings.length);
assert.equal(listings.length, sites.length);
assert.equal(filings.length, sources.benefits.rows);
assert.equal(sites.length, sources.facilities.rows);
unique(sites, s => s.oid + "/" + s.listing, "Part V facility");
unique(sites, s => s.record, "Part V ordinal");
unique(filings, f => f.source_record, "Part I ordinal");
const byFiling = new Map(), matched = [], used = new Set();
const decisions = { matched: 0, review: 0, unmatched: 0 };
// Cross-check geography without reusing the Python address index.
const town = text => text.toUpperCase().replace(/[^A-Z0-9 ]/g, "").trim()
  .replace(/\bST\b/g, "SAINT").replace(/\bMT\b/g, "MOUNT");
const number = text => text.trim().toUpperCase().replace(/^#(?=\d)/,"").replace(/^ONE /, "1 ").match(/^\d+/)?.[0];
for (const s of sites) {
  const label = s.oid + "/" + s.listing;
  const row = listings[s.record - 1];
  same([s.oid, s.listing, s.ein, s.begin, s.end, s.name, s.address, s.state, s.zip], [
    row.OBJECTID, row.TABLE_ID, row.ORG_EIN, row.TAX_PERIOD_BEGIN_DATE, row.TAX_PERIOD_END_DATE,
    (row.SH_05_HOSPITAL_NAME_L1 + " " + row.SH_05_HOSPITAL_NAME_L2).trim(),
    row.SH_05_HOSPITAL_ADDR_L1, row.SH_05_HOSPITAL_ADDR_STATE, row.SH_05_HOSPITAL_ADDR_ZIP
  ], label + " Part V locator");
  if (!byFiling.has(s.oid)) byFiling.set(s.oid, []);
  byFiling.get(s.oid).push(s);
  const f = byId.get(s.oid);
  if (f) same([s.ein, s.begin, s.end], [f.ein, f.starts, f.ends], label + " filer or period");
  assert.ok(Object.hasOwn(decisions, s.status), label);
  decisions[s.status]++;
  assert.equal(s.options.length, new Set(s.options).size, label + " repeated candidate");
  for (const i of s.options) {
    assert.equal(providers[i]?.idx, i, label + " missing candidate");
    used.add(i);
  }
  if (s.status !== "matched") {
    assert.equal(s.ccn, null, label + " unresolved site got a CCN");
    assert.equal(s.options.length === 0 && !s.identity_ccn, s.status === "unmatched", label);
    continue;
  }
  assert.equal(s.options.length, 1, label + " ambiguous match");
  const p = providers[s.options[0]];
  same([p.basis, p.ccn, p.state, p.begin, p.end], ["cost", s.ccn, s.state, s.begin, s.end], label);
  assert.ok(s.begin && s.end && s.name && p.name && number(s.address), label + " missing identity detail");
  assert.equal(number(s.address), number(p.address), label + " street number");
  if (s.city && p.city) assert.equal(town(s.city), town(p.city), label + " city");
  else assert.ok(/^\d{5}/.test(s.zip) && s.zip.slice(0, 5) === p.zip.slice(0, 5), label + " ZIP");
  same(m.systems[s.ccn], systems[s.ccn], label + " unexpected 2023 system");
  matched.push(s);
}
assert.equal(used.size, Object.keys(providers).length);
same(decisions, stats.decisions);
const linked = matched.filter(s => byId.has(s.oid));
const mapped = linked.filter(s => systems[s.ccn]);
const distinct = (rows, key) => new Set(rows.map(key)).size;
same([stats.listings, stats.filings, stats.eins, stats.orphans, stats.notes], [
  sites.length, byId.size, distinct(filings, f => f.ein), sites.filter(s => !byId.has(s.oid)).length,
  filings.filter(f => m.notes[f.oid]).length
], "Filing coverage");
same([stats.ccns, stats.linked, stats.mapped, stats.systems], [
  distinct(matched, s => s.ccn), distinct(linked, s => s.oid),
  distinct(mapped, s => s.oid), distinct(mapped, s => systems[s.ccn][0][0])
], "System links must use distinct identifiers");

// Recalculate both denominators without joining any facility to a dollar measure.
const period = f => [f.ein, f.starts, f.ends].join("/");
const versions = new Map(), reasons = {}, comparable = [];
for (const f of filings) {
  if (!versions.has(period(f))) versions.set(period(f), []);
  versions.get(period(f)).push(f);
}
for (const f of filings) {
  const src = returns[f.source_record - 1], facilities = byFiling.get(f.oid) || [];
  same([f.oid, f.ein, f.starts, f.ends, f.xml, f.amended], [src.OBJECTID, src.ORG_EIN,
    src.TAX_PERIOD_BEGIN_DATE, src.TAX_PERIOD_END_DATE, src.URL, src.RETURN_AMENDED_X === "TRUE"], f.oid);
  same([f.gross, f.offsets, f.net, f.assistance, f.medicaid], [
    src.SH_01_TOT_EXP_TOT_COM_BEN, src.SH_01_TOT_REV_DIRECT_OFFSET, src.SH_01_TOT_EXP_NET_COM_BEN,
    src.SH_01_FA_EXP_NET_COM_BEN, src.SH_01_MEDICAID_EXP_NET_COM_BEN
  ].map(amount), f.oid + " Part I dollars");
  const group = versions.get(period(f)), amendments = group.filter(x => x.amended);
  same([f.versions, f.amendments, f.listings, f.linked_ccns], [group.length, amendments.length,
    facilities.length, distinct(facilities.filter(s => s.ccn), s => s.ccn)], f.oid + " multiplicity");
  const days = (Date.parse(f.ends) - Date.parse(f.starts)) / 86400000 + 1;
  const eligible = (group.length === 1 || (amendments.length === 1 && f.amended)) &&
    src.RETURN_GROUP_X === "FALSE" && src.RETURN_PARTIAL_X === "FALSE" &&
    [365, 366].includes(days) && days === Number(src.RETURN_TAXPER_DAYS) && facilities.length > 0 &&
    [f.gross, f.offsets, f.net, f.assistance, f.medicaid].every(Number.isSafeInteger) &&
    f.gross - f.offsets === f.net && f.net > 0 && f.assistance >= 0 && f.medicaid >= 0 &&
    f.assistance + f.medicaid <= f.net;
  assert.equal(f.comparison === "Comparable", eligible, f.oid + " eligibility");
  reasons[f.comparison] = (reasons[f.comparison] || 0) + 1;
  if (eligible) comparable.push(f);
}
same(reasons, stats.reasons);
unique(comparable, period, "Comparable EIN and period");
function totals(rows) {
  const result = { n: rows.length, net: 0, assistance: 0, medicaid: 0 };
  for (const row of rows) {
    for (const k of ["net", "assistance", "medicaid"]) result[k] += row[k];
  }
  return result;
}
same(stats.all, totals(comparable));
same(stats.single, totals(comparable.filter(f => byFiling.get(f.oid).length === 1)));
const comparableIds = new Set(comparable.map(f => f.oid));
const selected = linked.filter(s => comparableIds.has(s.oid));
const reportId = s => providers[s.options[0]].report;
const uses=new Map();
for(const s of selected)uses.set(s.ccn,1+(uses.get(s.ccn)||0));
same([...uses].filter(([,n])=>n>1),[["171345",2]],"Review shared providers across comparable returns");
const paired=selected.filter(s=>uses.get(s.ccn)===1 && byId.get(s.oid).listings===1 &&
  byId.get(s.oid).expense_fraction!=null && providers[s.options[0]].disposition==="Included");
unique(paired, reportId, "Repeated report in financial pairs");
same(paired.length,stats.paired);
same(m.pay,json(inputs.pay.output.path));
same([stats.enrichment.rules.direct,stats.enrichment.added,stats.enrichment.provisional],[895,497,278]);
same(sites.filter(s=>s.provisional).length,278);
same(sites.filter(s=>s.review).map(s=>[s.record,s.status,s.ccn]),[[1630,"review",null]]);
same(sites.filter(s=>s.rule==="nppes").length,10);
same(sites.find(s=>s.record===32).ccn,"310052");
same(sites.find(s=>s.name==="JOHNSON REHABILITATION INSTITUTE AT OCEAN").ccn,null);


// Pinned examples. Reassess these expectations when changing the study edition.
const pa = "OID-202601349349309360";
assert.equal(lancaster.object_id, pa);
for (const [field, value] of Object.entries(inputs.nonprofit.lancaster)) same(lancaster[field], value, field);
const local = byId.get(pa), campuses = byFiling.get(pa);
same([local.ein, local.net, local.assistance, local.medicaid], ["231365353", 116308508, 10950778, 79230486]);
assert.ok(comparableIds.has(pa));
same(campuses.map(s => [s.state, s.ccn]), [["PA", "390100"], ["PA", null]]);
same(m.systems["390100"][0].slice(0, 2), ["HSI00000820", "University of Pennsylvania Health System"]);
const anchor = providers[campuses[0].options[0]];
same([anchor.report, anchor.service, anchor.net], ["824149", -244068305, 26754365]);
assert.equal(lancaster.revenue - lancaster.total_expenses, lancaster.surplus);
const { org, related, other, total } = lancaster.role;
assert.equal(org + related + other, total);

const jefferson = "OID-202641349349301439";
const multi = byFiling.get(jefferson);
assert.equal(multi.length, 5);
same(multi.filter(s => s.ccn).map(s => s.ccn).sort(), ["390174", "390324"]);
same(comparable.filter(f => f.oid === jefferson).map(f => f.net), [370185642]);
assert.equal(m.systems["390174"][0][0], "HSI00000048");
assert.equal(m.systems["390324"], undefined);
const upmc = "OID-202641339349305214";
assert.equal(byId.get(upmc).comparison, "Group return");
assert.equal(comparableIds.has(upmc), false);

const frequencies = new Map();
for (const s of matched) frequencies.set(reportId(s), (frequencies.get(reportId(s)) || 0) + 1);
const reused = [...frequencies.values()].filter(n => n > 1).length;
console.log("Verified mission %s against Atlas %s. %d filings, %d listings, %d matched, %d mapped filings.",
            m.id, r.id, filings.length, sites.length, matched.length, stats.mapped);
console.log("%d CMS reports recur across raw listings. All %d financial pairs use distinct reports.",
            reused, paired.length);
