/* The preview and the full editor share just two reviewed SQL statements.
   Links carry the selected source. Never interpolate URL text into SQL. */
const rankingPreview = (() => {
  const table = (document.querySelector('meta[name="poa-warehouse"]') ? "warehouse" : "gold") + ".financial_ranking";
  function preset(state) {
    const field = state ? "state_revenue" : "published_revenue";
    return `SELECT label, ${field}
FROM ${table}
WHERE state_revenue IS NOT NULL
ORDER BY ${field} DESC;`;
  }

  // An explicit same-tab click can move one draft. The destination consumes
  // it once, as editable text only. Keep no history, result rows, or URL SQL.
  const key = "poa-se.ranking-draft";
  function connect(link, state, readSQL, onBlocked) {
    const target = new URL(link.href);
    target.searchParams.set("preview",state ? "state" : "published");
    // Copies and new tabs always get the unedited, shareable preset.
    link.href = target.href;
    link.onclick = event=>{
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button!==0) return;
      const sql = readSQL();
      if (sql === preset(state)) return;
      event.preventDefault();
      const dest = new URL(link.href);
      try {
        const token = crypto.randomUUID();
        sessionStorage.setItem(key,JSON.stringify({token,sql}));
        dest.searchParams.set("draft",token);
      } catch {
        // Let a visitor copy a custom draft before leaving a restricted ZIP.
        if (onBlocked) {
          onBlocked();
          onBlocked = null;
          return;
        }
        dest.searchParams.set("draft","paste");
      }
      location.assign(dest);
    };
  }
  function receive(params) {
    const source = params.get("preview");
    if (!["published","state"].includes(source)) return null;
    const state = source==="state";
    const draft = params.has("draft");
    if (!draft) return {state,sql:preset(state),draft};
    // Keep a spent token out of later visits, including chapter navigation.
    const clean = new URL(location.href);
    clean.searchParams.delete("draft");
    try { history.replaceState(history.state,"",clean.href); } catch {}
    try {
      const item = JSON.parse(sessionStorage.getItem(key));
      if (item && item.token===params.get("draft")) {
        sessionStorage.removeItem(key);
        if (typeof item.sql==="string" && item.sql.length <= 16000)
          return {state,sql:item.sql,draft};
      }
    } catch {}
    return {state,sql:"",draft,missing:true};
  }
  return {table,preset,connect,receive};
})();

/* Render the initial two-row preview from the same Gold output as the
   briefing. Start the real warehouse worker only on a visitor's first run.
   No query text enters a URL. The ZIP keeps its ten-row offline exercise. */
function mountRanking(ranking) {
  const warehouse = !!document.querySelector('meta[name="poa-warehouse"]');
  const get = id => document.getElementById(id);
  const box = get("quickSql"), output = get("quickOutput"), run = get("quickRun"), swap = get("quickSwitch");
  const cols = ["rank","ccn","label","published_revenue","state_revenue","report_id","starts","ends","state_a_page","state_b_page"];
  const table = warehouse ? null : {
    schema:"gold", name:"financial_ranking",
    columns:cols.map(name => [name, /revenue|page|rank/.test(name) ? "INTEGER" : "TEXT"]),
    rows:ranking.map(row => cols.map(k => k === "report_id" ? row.atlas_id : row[k]))
  };
  const incoming = location.hash==="#start" && rankingPreview.receive(new URLSearchParams(location.search));
  let state = !!incoming?.state, worker, timeout, submitted;
  const preset = () => rankingPreview.preset(state);
  const link = document.querySelector(".openRoute");
  function syncPreview() {
    const custom = box.value!==preset();
    get("previewTitle").textContent = custom ? "Query result" : "Who ranks first in Maine?";
    get("quickHelp").textContent = warehouse ? "DuckDB runs your SQL in this browser." : "Edit the SQL here or take it into datavibes.";
    swap.textContent = state ? "Use published figures" : "Use state figures";
    rankingPreview.connect(link,state,()=>box.value,()=>{
      box.focus();
      box.select();
      get("quickHelp").textContent = "Copy the SQL, then click Open workspace again.";
    });
  }
  const make = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    el.textContent = text;
    return el;
  };
  function render({fields, rows, more, error}) {
    output.replaceChildren();
    if (error) {
      output.append(make("p",error,"negative"));
    } else if (submitted === preset() && rows.length === 2) {
      // Use a shared dollar scale across both sources, even after reordering.
      for (const [label,value] of rows) {
        const item = make("div",label,"spread");
        item.append(make("b","$" + value.toLocaleString("en-US")));
        const track = make("div","","track");
        const bar = make("i");
        bar.style.width = (value / 2100000000 * 100) + "%";
        bar.className = label === "Eastern Maine" ? "blue" : "positive";
        track.append(bar);
        output.append(item,track);
      }
      output.append(make("p",(state ? "Maine accounts · FY2022" : "Published ranking · June 2024") + " · Net patient revenue"));
    } else {
      const grid = make("table");
      const head = grid.createTHead().insertRow();
      for (const name of fields) head.append(make("th",name));
      const body = grid.createTBody();
      for (const row of rows) {
        const tr = body.insertRow();
        for (const value of row) tr.insertCell().textContent = value === null ? "NULL" : String(value);
      }
      output.append(grid,make("p",more ? "First 200 rows" : rows.length + (rows.length === 1 ? " row" : " rows")));
    }
  }
  function clear() {
    clearTimeout(timeout);
    run.disabled = swap.disabled = false;
  }
  function dispose() {
    clear();
    worker?.terminate();
    worker = null;
  }
  function submit() {
    submitted = box.value;
    run.disabled = swap.disabled = true;
    output.textContent = "Running SQL…";
    const failed = () => {
      dispose();
      render({error:"The query stopped. Try a shorter query or reopen the full workspace."});
    };
    const send = () => {
      clearTimeout(timeout);
      timeout = setTimeout(failed,warehouse?60000:5000);
      worker.postMessage({sql:submitted});
    };
    if (worker) return send();
    timeout = setTimeout(failed,warehouse?60000:16000);
    async function start() {
      if (!box.isConnected) return;
      try {
        const tables = warehouse ? (await warehouseClient.catalog()).tables : [table];
        if (!box.isConnected || !run.disabled) return;
        worker = warehouse ? warehouseClient.worker() : catalogWorker();
        worker.onmessage = ({data}) => {
          if (data.ready) return send();
          if (data.progress) {
            output.textContent = data.progress;
            return;
          }
          if (data.startup) dispose();
          clear();
          if (submitted === box.value) render(data);
          else output.textContent = "Run to see your changes.";
        };
        worker.onerror = failed;
        worker.postMessage({tables});
      } catch { failed(); }
    }
    if (warehouse || typeof initSqlJs === "function") return start();
    const script = document.createElement("script");
    script.src = "vendor/sql-wasm-inline.js";
    script.onload = start;
    script.onerror = failed;
    document.head.append(script);
  }
  function loadPreset() {
    box.value = preset();
    syncPreview();
    submit();
  }
  run.onclick = submit;
  swap.onclick = () => { state = !state; loadPreset(); };
  box.onkeydown = e => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      if (!run.disabled) submit();
    }
  };
  box.oninput = () => { syncPreview(); output.textContent = "Run to see your changes."; };
  box.value = incoming ? incoming.sql : preset();
  syncPreview();
  if (incoming?.draft) {
    output.textContent = incoming.missing ? "Draft unavailable. Paste your SQL or switch sources." : "Run to see your changes.";
  } else if (warehouse) {
    submitted = box.value;
    const field = state ? "state_revenue" : "published_revenue";
    const rows = ranking.filter(r=>r.state_revenue!=null)
      .sort((a,b)=>b[field]-a[field]).map(r=>[r.label,r[field]]);
    render({rows});
  } else submit();
  return dispose;
}
