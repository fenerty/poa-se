/* Public SQL runs in a disposable Web Worker. The page owns the Stop button
   and time limit. Only this worker fetches data, by reviewed manifest key.
   SQL is never part of a request. No database server or visitor credentials. */
"use strict";
const files = new Map(), tables = new Map(), resident = new Set();
const request = self.fetch.bind(self);
const literal = text => "'" + String(text).replaceAll("'", "''") + "'";
const ident = name => '"' + name.replaceAll('"', '""') + '"';
const note = progress => postMessage({progress});
let db, connection, parse, lastRun;

// Use same-origin, immutable files only. A failed or truncated transfer must
// stop the query. Silently skipping one year would change the denominator.
async function load(path, sha, decodedHash) {
  const response = await request(path, {mode:"same-origin", credentials:"omit", redirect:"error"});
  if (!response.ok) throw Error("Download failed (" + response.status + "). Retry Run.");
  const bytes = new Uint8Array(await response.arrayBuffer());
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  const hex = Array.from(digest,b=>b.toString(16).padStart(2,"0")).join("");
  if (hex!==sha && hex!==decodedHash)
    throw Error("File verification failed. Refresh the page and try again.");
  return bytes;
}

async function boot(catalog, marginMacro) {
  note("Starting DuckDB in your browser…");
  for (const t of catalog) {
    tables.set(t.name,t);
    for (const file of t.files) {
      if (!/^[a-z_]+(?:-\d{4})?-[0-9a-f]{16}\.parquet$/.test(file.name)) throw Error("Invalid data file.");
      files.set(file.name,file);
    }
  }
  // DuckDB's single-threaded EH build needs neither SharedArrayBuffer nor
  // special server headers. Explicit gzip keeps the first visit lightweight.
  importScripts("duckdb/bindings.js?v=1320");
  const [core,json,parquet] = await Promise.all([
    load("duckdb/duckdb-eh.wasm.gz","6e5d91c7c54373ea6a1c2f94b0e43bd77df1aff63b375e9f75df53fa0ae6d2b6",
      "4c221bfa59c11f24dbd750e70c90b9252eca6eec5633936e6a2ec766e55fd879"),
    load("duckdb/json.wasm","b997276c8e15cc3ebdeda340d73d15dc1c4f4755ad281280451cb0a2f79302e9"),
    load("duckdb/parquet.wasm","22765c8f7dc741cda2b571a66ac7bb355295d7d69a6c37e5315b265672984f55")
  ]);
  const wasmURL = data => URL.createObjectURL(new Blob([data],{type:"application/wasm"}));
  // Some HTTP hosts set Content-Encoding and browsers decode gzip for us.
  const mainModule = wasmURL(core[0]===0 ? core : await new Response(
    new Blob([core]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
  const extensions = new Map([["json",wasmURL(json)],["parquet",wasmURL(parquet)]]);
  try {
    db = await duckdb.createDuckDB({mvp:{mainModule},eh:{mainModule}},new duckdb.VoidLogger(),duckdb.BROWSER_RUNTIME);
    await db.instantiate(()=>{});
    db.open({maximumThreads:1});
    connection = db.connect();
    // DuckDB 1.4.3 loads signed extensions through synchronous XHR. Resolve
    // these two fixed names to local, checked blobs, then close this channel.
    const open = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function(method, url, ...rest) {
      const match = /\/(parquet|json)\.duckdb_extension\.wasm$/.exec(url);
      if (method !== "GET" || !match) throw Error("External requests are disabled.");
      return open.call(this,method,extensions.get(match[1]),...rest);
    };
    connection.query("LOAD parquet; LOAD json;");
  } finally {
    for (const url of [mainModule,...extensions.values()]) URL.revokeObjectURL(url);
    self.fetch = XMLHttpRequest.prototype.open = () => {throw Error("External requests are disabled.");};
  }
  // Registered buffers are the only filesystem paths DuckDB may read.
  // All user SQL passes through the parser after the settings are locked.
  connection.query([
    "CREATE SCHEMA warehouse", "SET schema='warehouse'", "SET threads=1",
    "SET memory_limit='256MB'", "SET max_temp_directory_size='0B'",
    "SET max_expression_depth=200", "SET autoinstall_known_extensions=false",
    "SET autoload_known_extensions=false", "SET allow_community_extensions=false",
    "SET allowed_paths=[" + [...files.keys()].map(literal).join(",") + "]",
    "SET enable_external_access=false", "SET lock_configuration=true"
  ].join("; "));
  // Only the workspace supplies the reviewed macro from financial_gold.sql.
  // Editor input never enters this initialization step.
  if (marginMacro) {
    if (!/^CREATE TEMP MACRO gold_margin\(income_sum, revenue_sum\) AS\s+\(income_sum \/ nullif\(revenue_sum, 0\)\);$/.test(marginMacro))
      throw Error("Review the changed financial margin definition before running queries.");
    connection.query(marginMacro);
  }
  parse = connection.prepare("SELECT json_serialize_sql(?::VARCHAR, skip_empty:=true, skip_null:=true)::VARCHAR");
  // Typed placeholders make the complete information schema discoverable
  // before any data downloads. Only real Parquet views are used for reads.
  for (const t of tables.values()) placeholder(t);
  postMessage({ready:true});
}

function placeholder(t) {
  const fields = t.columns.map(([col,type])=>"CAST(NULL AS "+type+") AS "+ident(col));
  connection.query("CREATE OR REPLACE VIEW warehouse."+ident(t.name)+" AS SELECT "+
    fields.join(",")+" FROM range(1) WHERE error('Table has not loaded')");
}

// Parse identifiers with DuckDB itself, including quoted names, joins, and
// subqueries. Block dynamic SQL/table functions that bypass the catalog.
function plan(sql) {
  const message = "Run one read-only SELECT or WITH query.";
  if (typeof sql !== "string" || sql.length > 16000 || sql.includes("\0")) throw Error(message);
  // Native tokens exclude comments. Their offsets count UTF-8 bytes, so
  // a quoted label containing an accent or a semicolon stays unchanged.
  const {offsets} = db.tokenize(sql);
  const bytes = new TextEncoder().encode(sql), decode = new TextDecoder();
  if (!offsets.length || !/^(select|with)\b/i.test(decode.decode(bytes.subarray(offsets[0])))) throw Error(message);
  const last = offsets.at(-1);
  if (bytes[last]===59) sql = decode.decode(bytes.subarray(0,last));
  const parsed = JSON.parse(parse.query(sql).getChildAt(0).get(0));
  if (parsed.error) throw Error(message+" "+(parsed.error_message || ""));
  if (parsed.statements?.length !== 1) throw Error(message);
  const root = parsed.statements[0].node, refs = [];
  if (!["SELECT_NODE","SET_OPERATION_NODE","RECURSIVE_CTE_NODE","CTE_NODE"].includes(root.type)) throw Error(message);
  function visit(item) {
    if (item == null || typeof item !== "object") return;
    if (item.type === "BASE_TABLE") {
      const t = tables.get(item.table_name.toLowerCase());
      if (t && (!item.schema_name || item.schema_name.toLowerCase()==="warehouse")) refs.push(t);
    }
    if (item.type === "TABLE_FUNCTION" && !["range","generate_series","unnest"].includes(item.function?.function_name?.toLowerCase()))
      throw Error("Use a warehouse table or information_schema. File readers and dynamic SQL are disabled.");
    for (const value of Object.values(item)) visit(value);
  }
  visit(root);
  return {sql, reads:new Map([...new Set(refs)].map(t=>[t,partsFor(t,root,refs.length)]))};
}

// Prune only a proven equality on a single table's actual partition key.
// More complex predicates load every part for DuckDB to filter itself.
function partsFor(t,root,count) {
  if (!t.partition || count!==1 || root.type!=="SELECT_NODE") return t.files;
  if (root.cte_map) {
    // In the annual study the first CTE is the only warehouse read. Later
    // CTEs can reuse those filtered rows. The count above covers the entire
    // tree, so a second read anywhere disables pruning, even after an edit.
    // Only trust the predicate directly on the schema-qualified source.
    const first=root.cte_map.map?.[0]?.value?.query?.node;
    if (!["claims_legacy_service","inpatient_service"].includes(t.name) ||
        first?.type!=="SELECT_NODE" || first.from_table?.schema_name?.toLowerCase()!=="warehouse")
      return t.files;
    root=first;
  }
  if (root.from_table?.type!=="BASE_TABLE" ||
      root.from_table.table_name.toLowerCase()!==t.name || root.cte_map || root.from_table.column_name_alias?.length ||
      root.sample || root.from_table.sample)
    return t.files;
  const where = root.where_clause;
  const clauses = where?.type==="CONJUNCTION_AND" ? where.children : [where];
  for (const clause of clauses) {
    if (clause?.type !== "COMPARE_EQUAL") continue;
    const {left,right} = clause;
    if (left.type!=="COLUMN_REF" || left.column_names.length!==1 ||
        left.column_names[0].toLowerCase()!==t.partition || right.type!=="VALUE_CONSTANT") continue;
    if (right.value?.type?.id !== (typeof t.files[0].value==="number" ? "INTEGER" : "VARCHAR")) continue;
    const part = t.files.find(f=>f.value===right.value.value);
    if (part) return [part];
  }
  return t.files;
}

async function mount(plan) {
  const wanted = new Set([...plan.values()].flat().map(f=>f.name));
  // Retain only the preceding working set. Subsequent queries can reuse
  // matching buffers while a large analysis cannot fill memory indefinitely.
  for (const name of resident) {
    if (!wanted.has(name)) {
      db.dropFile(name);
      resident.delete(name);
    }
  }
  const pending = [...wanted].filter(name=>!resident.has(name));
  let loaded = 0;
  async function next() {
    while (pending.length) {
      const name = pending.shift(), file = files.get(name);
      note("Loading "+name.split("-")[0]+(file.year ? " · "+file.year : "")+"…");
      const bytes = await load("warehouse/"+name,file.sha256);
      db.registerFileBuffer(name,bytes);
      resident.add(name);
      loaded += file.bytes;
    }
  }
  // A failure discards this worker. No other query can race a pending fetch.
  await Promise.all([next(),next(),next()]);
  for (const [table,parts] of plan) {
    const paths = parts.map(file=>literal(file.name)).join(",");
    connection.query("CREATE OR REPLACE VIEW warehouse."+ident(table.name)+
      " AS SELECT * FROM read_parquet(["+paths+"], hive_partitioning=false)");
  }
  return loaded;
}

// Arrow reports DATE in milliseconds and DECIMAL as an unscaled integer.
// Keep long money values precise and identifiers, including CCNs, as text.
function scalar(value,type) {
  if (value == null) return null;
  const kind = type.toString();
  if (kind.startsWith("Date")) return new Date(value).toISOString().slice(0,10);
  if (kind.startsWith("Timestamp")) return new Date(value).toISOString();
  if (kind.startsWith("Decimal")) {
    const raw = String(value), scale = type.scale;
    const digits = raw.replace(/^-/,"").padStart(scale+1,"0");
    const text = scale ? (raw.startsWith("-") ? "-" : "")+digits.slice(0,-scale)+"."+digits.slice(-scale) : raw;
    return digits.length<=15 ? Number(text) : text;
  }
  if (typeof value === "bigint") return Number.isSafeInteger(Number(value)) ? Number(value) : String(value);
  if (typeof value === "number" && Number.isFinite(value)) return value;
  return String(value);
}

// DuckDB profiles an explicit rerun of the same bounded SELECT. Only this
// worker adds EXPLAIN. Keep visitor statements behind the normal parser.
function profile(preview) {
  const result = connection.query("EXPLAIN (ANALYZE, FORMAT JSON) "+preview);
  const json = result.getChildAt(1)?.get(0);
  if (typeof json!=="string" || json.length>2_000_000)
    throw Error("The query plan is unavailable or too large. Try a simpler query.");
  // The top-level receipt includes the input SQL, and EXPLAIN_ANALYZE is
  // the profiler itself. Return just the measured physical operator tree.
  const explain = JSON.parse(json).children?.[0];
  const root = explain?.children?.[0];
  if (explain?.operator_name!=="EXPLAIN_ANALYZE" || !root?.operator_name)
    throw Error("DuckDB did not return an operator profile for this query.");
  return root;
}

async function execute(input, maineEdition, analyze) {
  const start = performance.now();
  // Reset eligibility on any new Run, even if its validation fails. The
  // editor may request a profile only for the result this worker produced.
  if (analyze && (!lastRun || lastRun.input!==input || lastRun.maineEdition!==maineEdition))
    throw Error("Run this query first, then analyze its plan.");
  if (!analyze) lastRun = null;
  const {sql,reads} = plan(input);
  // The unchanged Maine model binds both cell references to the same
  // edition. Never infer this from a visitor's free-form SQL.
  if (maineEdition) {
    const cells = tables.get("financial_cells");
    const parts = cells.files.filter(f=>f.value==="hcris-2022");
    if (parts.length!==1 || !reads.has(cells)) throw Error("Missing 2022 worksheet edition.");
    reads.set(cells,parts);
  }
  let loaded;
  try { loaded = await mount(reads); }
  catch (e) {postMessage({startup:true,error:e.message}); return;}
  note(analyze ? "Profiling in DuckDB…" : "Running in DuckDB…");
  try {
    // Include reused buffers even when loaded is zero. These are the exact
    // mounted files after pruning. DuckDB may skip groups or whole inputs.
    const inputs = [...reads].map(([table,parts])=>({
      table:table.name, files:parts.map(file=>file.name)
    }));
    // Both paths request one extra row to detect a truncated 200-row grid.
    const preview = "SELECT * FROM (\n"+sql+"\n) LIMIT 201";
    if (analyze) {
      const plan = profile(preview);
      postMessage({plan,ms:Math.round(performance.now()-start),loaded,inputs});
      return;
    }
    const result = connection.query(preview);
    const fields = result.schema.fields.map(f=>f.name);
    if (fields.length>150) throw Error("Choose up to 150 result columns.");
    const cols = fields.map((_,i)=>result.getChildAt(i));
    let length = 0;
    const rows = Array.from({length:Math.min(200,result.numRows)},(_,i)=>cols.map(c=>{
      const v = scalar(c.get(i),c.type);
      if (typeof v==="string" && (length+=v.length)>2_000_000) throw Error("Select fewer or shorter values.");
      return v;
    }));
    lastRun = {input,maineEdition};
    postMessage({fields,rows,more:result.numRows>200,ms:Math.round(performance.now()-start),loaded,inputs});
  } finally {
    for (const t of reads.keys()) placeholder(t);
  }
}

self.onmessage = async ({data}) => {
  try {
    if (data.tables) await boot(data.tables,data.marginMacro);
    else await execute(data.sql,data.maineEdition===true,data.analyze===true);
  } catch (err) {
    postMessage({startup:!!data.tables,error:String(err.message || err).slice(0,1200)});
  }
};
