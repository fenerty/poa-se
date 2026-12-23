// Rebuild the single-threaded worker dependencies. Run from this directory
// after pnpm install --frozen-lockfile --ignore-scripts. No CDN at runtime.
const fs = require("node:fs");
const path = require("node:path");
const zlib = require("node:zlib");
const esbuild = require("esbuild");
const out = path.resolve("../../data/duckdb-wasm");
fs.mkdirSync(out, {recursive:true});
const store = "node_modules/@duckdb/duckdb-wasm/dist/";
const build = esbuild.buildSync({
  entryPoints:[store+"duckdb-browser-blocking.mjs"],
  bundle:true, format:"iife", globalName:"duckdb", minify:true,
  outfile:path.join(out,"bindings.js"), metafile:true,
});
// Compress explicitly since a static host need not negotiate gzip for Wasm.
fs.writeFileSync(path.join(out,"duckdb-eh.wasm.gz"),
  zlib.gzipSync(fs.readFileSync(store+"duckdb-eh.wasm"),{level:9}));

// Preserve notices for code actually shipped, including Arrow's dependencies.
const notices = ["DuckDB, DuckDB-Wasm, and the Parquet and JSON extensions",
  fs.readFileSync("duckdb-license.txt","utf8"),
  "js-sha256 · Copyright 2014-2025 Chen, Yi-Cyuan · MIT (terms above)"];
const packages = new Set();
for (const name of Object.keys(build.metafile.inputs)) {
  const dir = name.match(/^.*node_modules\/(?:@[^/]+\/)?[^/]+/);
  if (dir && !dir[0].endsWith("/duckdb-wasm")) packages.add(dir[0]);
}
for (const dir of [...packages].sort()) {
  const pkg = JSON.parse(fs.readFileSync(dir+"/package.json"));
  const files = fs.readdirSync(dir).filter(f=>/^(license|notice)(\.txt)?$/i.test(f));
  if (!files.length) throw Error("Review license for "+pkg.name);
  notices.push(pkg.name+" "+pkg.version, ...files.sort().map(file=>fs.readFileSync(dir+"/"+file,"utf8")));
}
fs.writeFileSync(path.join(out,"licenses.txt"),notices.join("\n\n").replace(/\r\n/g,"\n"));
