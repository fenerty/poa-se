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
  let state = false, worker, timeout, submitted;
  const preset = () => `SELECT label, ${state ? "state" : "published"}_revenue
FROM ${warehouse?"warehouse":"gold"}.financial_ranking
WHERE state_revenue IS NOT NULL
ORDER BY ${state ? "state" : "published"}_revenue DESC;`;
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
    swap.textContent = state ? "Use published figures" : "Use state figures";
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
  box.oninput = () => { output.textContent = "Run to see your changes."; };
  if (warehouse) {
    submitted = box.value = preset();
    const rows = ranking.filter(r=>r.state_revenue!=null)
      .sort((a,b)=>b.published_revenue-a.published_revenue).map(r=>[r.label,r.published_revenue]);
    render({rows});
    get("quickHelp").textContent = "Preview from the published ranking. Run or edit this query against all 44 warehouse tables.";
  } else loadPreset();
  return dispose;
}
