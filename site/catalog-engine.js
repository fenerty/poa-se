/* Execution runs in a disposable Web Worker. Keep this function self-contained.
   A Blob also works when the review ZIP is opened from disk, where fetching a
   worker or a separate .wasm file would fail. No visitor SQL enters its source. */
function runCatalogEngine() {
  "use strict";
  let db;
  const maxRows = 200;

  async function load(tables) {
    const SQL = await initSqlJs();
    db = new SQL.Database();
    // The three attached in-memory databases are the SQL namespaces. The
    // poa_se name in the navigator identifies the whole published catalog.
    db.run("PRAGMA temp_store=MEMORY; PRAGMA hard_heap_limit=67108864");
    for (const schema of ["bronze", "silver", "gold"]) {
      db.run("ATTACH DATABASE ':memory:' AS " + schema);
    }
    db.run("BEGIN");
    for (const {schema, name, columns, rows} of tables) {
      const key = schema + "." + name;
      const fields = columns.map(([col, type]) => '"' + col + '" ' + type);
      db.run("CREATE TABLE " + key + " (" + fields.join(",") + ")");
      const insert = db.prepare("INSERT INTO " + key + " VALUES (" + columns.map(() => "?").join(",") + ")");
      try {
        for (const row of rows) insert.run(row);
      } finally {
        insert.free();
      }
      if (db.exec("SELECT count(*) FROM " + key)[0].values[0][0] !== rows.length) {
        throw new Error("Could not reconcile " + key);
      }
    }
    db.run("COMMIT; PRAGMA query_only=ON");
    if (db.exec("PRAGMA query_only")[0].values[0][0] !== 1) throw new Error("Read-only mode unavailable.");
  }

  // Use the SQLite parser's statement boundary, so a semicolon in a comment
  // or a quoted literal never splits a query. Never prepare a second statement.
  function skipComments(sql) {
    return sql.replace(/^(?:\s+|--[^\n]*(?:\n|$)|\/\*[\s\S]*?\*\/)*/u, "");
  }
  function select(sql) {
    if (sql.length > 16000 || sql.includes("\0")) throw new Error("Use at most 16,000 characters of SQL text.");
    if (!/^(?:SELECT|WITH)\b/i.test(skipComments(sql))) {
      throw new Error("This workspace is read-only. Run one SELECT or WITH query.");
    }
    const statements = db.iterateStatements(sql);
    for (const statement of statements) {
      if (skipComments(statements.getRemainingSQL()).length) throw new Error("Run one query at a time.");
      const fields = statement.getColumnNames();
      if (fields.length > 50) throw new Error("Select up to 50 columns.");
      const rows = [];
      let bytes = 0;
      while (statement.step()) {
        if (rows.length === maxRows) return {fields, rows, more: true};
        const row = statement.get(null, {useBigInt: true}).map(value => {
          // Keep 64-bit totals exact. Leave NULL distinct from 0, '', and 'NULL'.
          if (typeof value === "bigint") {
            return Number.isSafeInteger(Number(value)) ? Number(value) : value.toString();
          }
          if (value instanceof Uint8Array) throw new Error("Use hex() to display binary results.");
          if (typeof value === "string") bytes += value.length * 2;
          if (bytes > 2000000) throw new Error("Reduce the size of the selected text.");
          return value;
        });
        rows.push(row);
      }
      return {fields, rows, more: false};
    }
    throw new Error("Enter a SELECT query.");
  }

  self.onmessage = async ({data}) => {
    try {
      if (data.tables) {
        await load(data.tables);
        self.postMessage({ready: true});
      } else {
        const start = performance.now();
        const result = select(data.sql);
        self.postMessage({...result, ms: Math.round(performance.now() - start)});
      }
    } catch (error) {
      self.postMessage({error: String(error.message || error), startup: !!data.tables});
    }
  };
}

function catalogWorker() {
  // Serialize only the two pinned functions. The sql.js distribution declares
  // one promise outside its initializer, so each worker gets its own singleton.
  const code = "var initSqlJsPromise, initSqlJs = " + initSqlJs.toString() +
    ";\n(" + runCatalogEngine.toString() + ")();";
  const url = URL.createObjectURL(new Blob([code], {type: "text/javascript"}));
  try {
    return new Worker(url);
  } finally {
    URL.revokeObjectURL(url);
  }
}
