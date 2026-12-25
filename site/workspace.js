/* Read the same source bytes that travel with the offline edition. The
 * viewer never imports, evaluates, or sends project code to the SQL engine.
 * A catalog link can select only an existing file and a valid line number.
 */
(() => {
  "use strict";
  const root = document.getElementById("workfiles");
  const files = new Map((window.POA_WORKSPACE || []).map(file => [file.path, file]));
  const byId = id => document.getElementById("ws-" + id);
  const node = (type, text, cls) => {
    const el = document.createElement(type);
    el.textContent = text;
    if (cls) el.className = cls;
    return el;
  };
  let current, activeLine;

  // Keep the source intact, including line endings. These small lexers
  // apply visual emphasis only. Leave an unrecognized token unaltered.
  const keywords = {
    sql: new Set(("all and as asc between bigint boolean by case cast create cross date decimal desc distinct double " +
      "else end except exclude false filter first from full group grouping having in inner integer intersect into " +
      "is join last left limit macro not null nulls on or order outer over partition qualify right select sets " +
      "table temp then true union using values varchar view when where with").split(" ")),
    python: new Set(("and as assert async await break class continue def del elif else except finally for from " +
      "global if import in is lambda nonlocal not or pass raise return try while with yield False None True").split(" ")),
    r: new Set(("if else repeat while function for in next break return TRUE FALSE NULL Inf NaN " +
      "NA NA_integer_ NA_real_ NA_complex_ NA_character_ <- <<- -> ->>").split(" "))
  };
  const sql = /--[^\n]*|\/\*[\s\S]*?\*\/|\{\{.*?\}\}|\{%.*?%\}|'(?:''|[^'])*'|"(?:""|[^"])*"|\b\d+(?:\.\d+)?\b|[a-z_]\w*/gi;
  const python = /#[^\n]*|"""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\b\d[\d_]*(?:\.\d+)?\b|[a-zA-Z_]\w*/g;
  // R identifiers can contain dots, and the L suffix belongs to an integer.
  // Strings are matched as a unit so a quoted # never starts a comment.
  const r = /#[^\n]*|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|<<-|<-|->>|->|(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?[Li]?|[a-zA-Z.][\w.]*/g;
  const lexers = {sql, python, r};
  const syntax = file => file.language === "Python" ? "python" : file.language === "R" ? "r" : "sql";
  function sourceLines(file) {
    const lang = syntax(file);
    const code = document.createDocumentFragment();
    let row, body, cursor = 0, count = 0;
    function append(text, cls) {
      // Break multiline comments and docstrings into individually addressable
      // lines without losing their syntax style or creating an extra last row.
      for (const part of text.match(/[^\n]*\n|[^\n]+$/g) || []) {
        if (!body) {
          row = node("span", "", "ws-line");
          row.dataset.line = ++count;
          body = node("span", "");
          row.append(body);
          code.append(row);
        }
        body.append(cls ? node("span", part, cls) : part);
        if (part.endsWith("\n")) body = null;
      }
    }
    for (const match of file.text.matchAll(lexers[lang])) {
      const token = match[0];
      const cls = /^(?:--|#|\/\*)/.test(token) ? "comment" :
        /^['"]/.test(token) ? "literal" :
        /^\.?\d/.test(token) ? "number" :
        token.startsWith("{") ? "ws-template" :
        keywords[lang].has(lang === "sql" ? token.toLowerCase() : token) ? "keyword" : "";
      append(file.text.slice(cursor, match.index));
      append(token, cls);
      cursor = match.index + token.length;
    }
    append(file.text.slice(cursor));
    return code;
  }

  // Derive navigation targets from this exact file. A line number in a
  // saved link can select a different row than the nearest declaration.
  const declarations = {
    python: /^\s*(?:def|class)\s+(\w+)/,
    r: /^\s*([a-zA-Z.][\w.]*)\s*(?:<-|=)\s*function\s*\(/,
    sql: /^(?:create (?:temp )?(?:table|view|macro) |with |\), )(\w+)/i
  };
  function outline(file) {
    const picker = byId("outline");
    picker.replaceChildren(new Option("Jump to definition", ""));
    const re = declarations[syntax(file)];
    file.text.split("\n").forEach((text, index) => {
      const name = re.exec(text)?.[1];
      if (name) picker.add(new Option(name + " · " + (index + 1), index + 1));
    });
    picker.hidden = picker.length === 1;
  }

  function selectLine(number, jump = true) {
    const line = byId("code").children[Number(number) - 1];
    if (!line) return;
    activeLine?.classList.remove("ws-target");
    activeLine = line;
    line.classList.add("ws-target");
    byId("line").value = line.dataset.line;
    if (jump) {
      // Scroll the code pane only. Keep the source path and controls in view.
      const pane = byId("pane");
      pane.scrollLeft = 0;
      pane.scrollTop = line.offsetTop - Math.min(pane.clientHeight / 4, 88);
    }
  }

  function renderFile(file, line) {
    current = file;
    activeLine = null;
    const name = byId("name");
    const parts = file.path.split("/");
    name.replaceChildren();
    for (const part of ["poa-se", ...parts.slice(0, -1)]) name.append(node("span", part));
    name.append(node("strong", parts.at(-1)));
    byId("purpose").textContent = file.purpose;
    const test = file.path === "dbt/tests/maine_worksheet.sql";
    byId("dbt").hidden = !test && file.path !== "dbt/models/maine_revenue.sql";
    byId("related").textContent = test ? "View model" : "View test";
    byId("related").onclick = () => {
      window.openProjectFiles(test ? "dbt/models/maine_revenue.sql" : "dbt/tests/maine_worksheet.sql",1);
      byId("name").focus({preventScroll:true});
    };
    byId("code").replaceChildren(sourceLines(file));
    const count = byId("code").childElementCount;
    byId("type").textContent = file.language + " · " + count + " lines · Read-only";
    byId("line").max = count;
    byId("line").value = "";
    byId("line").placeholder = "1–" + count;
    byId("pane").scrollTo(0, 0);
    byId("digest").textContent = file.sha256;
    byId("download").href = "../" + file.path;
    byId("download").download = parts.at(-1);
    byId("status").textContent = "";
    byId("provenance").open = false;
    root.dataset.path = file.path;
    outline(file);
    if (line) selectLine(line);
  }

  function toggleTree(open) {
    byId("browse").setAttribute("aria-expanded", String(open));
    byId("browse").textContent = open ? "Hide files" : "Browse files";
  }
  function tree() {
    const filter = byId("find").value.trim().toLowerCase();
    const list = byId("tree");
    const groups = new Map();
    let matches = 0;
    for (const file of files.values()) {
      const path = file.path;
      const folder = path.slice(0, path.lastIndexOf("/"));
      const start = filter && !path.toLowerCase().includes(filter) ? file.text.toLowerCase().indexOf(filter) : -1;
      if (filter && start < 0 && !path.toLowerCase().includes(filter)) continue;
      const line = start < 0 ? 0 : file.text.slice(0, start).split("\n").length;
      if (!groups.has(folder)) {
        const group = node("details", "");
        group.append(node("summary", folder));
        groups.set(folder, group);
      }
      const group = groups.get(folder);
      const button = node("button", path.slice(folder.length + 1));
      button.dataset.file = path;
      button.title = file.purpose;
      if (line) button.append(node("small", "L" + line));
      if (current.path === path) button.setAttribute("aria-current", "true");
      if (current.path === path || filter) group.open = true;
      button.onclick = () => {
        list.querySelector("[aria-current]")?.removeAttribute("aria-current");
        button.setAttribute("aria-current", "true");
        renderFile(file, line);
        toggleTree(false);
        if (!button.getClientRects().length) byId("name").focus({preventScroll:true});
      };
      group.append(button);
      matches++;
    }
    // Sort folders alphabetically so the long SQL folder opens below dbt,
    // the pipeline, and tests. Selecting a deep link reveals the file.
    for (const group of groups.values()) group.firstChild.append(node("span", group.childElementCount - 1));
    list.replaceChildren(...Array.from(groups.keys()).sort().map(folder=>groups.get(folder)));
    if (!matches) list.append(node("p", "No matches. Try a table name, a file, or a line of code."));
    byId("count").textContent = (filter ? matches + " of " : "") + files.size + " files";
    const active = list.querySelector("[aria-current]");
    list.scrollTop = !filter && active ? Math.max(active.offsetTop + active.offsetHeight - list.clientHeight, 0) : 0;
  }

  function init(replay) {
    // Only static application markup is parsed. Paths, search text, and all
    // source tokens enter the document as plain text or DOM properties.
    root.innerHTML = [
      '<button id="ws-browse" aria-expanded="false" aria-controls="ws-files">Browse files</button>',
      '<div id="ws-files" role="region" aria-label="Source file browser">',
      '<h2>Repository <span id="ws-count" aria-live="polite"></span></h2>',
      '<div class="search"><svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="8" cy="8" r="5.5"/><path d="M12 12l5 5"/></svg>',
      '<input type="search" id="ws-find" placeholder="Find files or code" aria-label="Find files or code"></div>',
      '<div id="ws-tree"></div></div>',
      '<div id="ws-reader"><div class="ws-heading"><h2 id="ws-name" tabindex="-1"></h2><span id="ws-status" role="status"></span>',
      '<button id="ws-copy">Copy file</button></div><p id="ws-purpose"></p>',
      '<div id="ws-dbt" hidden><button id="ws-related"></button>',
      '<button id="ws-replay" hidden>Replay test SQL</button><span id="ws-edition"></span></div>',
      '<div class="ws-controls"><select id="ws-outline" aria-label="Jump to definition"></select>',
      '<form id="ws-jump"><label for="ws-line">Line</label>',
      '<input type="number" min="1" id="ws-line" required><button>Go</button></form>',
      '<button id="ws-wrap" aria-pressed="false">Wrap lines</button></div>',
      '<pre id="ws-pane" tabindex="0" aria-labelledby="ws-name"><code id="ws-code"></code></pre>',
      '<div class="ws-info"><span id="ws-type"></span>',
      '<details id="ws-provenance"><summary>File details</summary>',
      '<div class="ws-receipt">SHA-256 of the packaged source file<code id="ws-digest"></code>',
      '<a id="ws-download">Download original file</a></div></details></div></div>'
    ].join("");
    byId("find").oninput = tree;
    if (replay) {
      byId("replay").hidden = false;
      byId("replay").disabled = document.getElementById("run").classList.contains("stop");
      byId("replay").onclick = replay;
      byId("edition").textContent = "dbt Core "+window.POA_DBT.dbt_version+" built the model locally. Replay runs the compiled SQL in DuckDB.";
    } else {
      byId("edition").textContent = "Source only in this edition. Run dbt build with the full financial release.";
    }
    byId("browse").onclick = () => toggleTree(byId("browse").getAttribute("aria-expanded") !== "true");
    byId("outline").onchange = event => {
      selectLine(event.target.value);
      event.target.value = "";
    };
    byId("jump").onsubmit = event => {
      event.preventDefault();
      selectLine(byId("line").value);
    };
    byId("code").onclick = event => {
      if (!getSelection()?.isCollapsed) return;
      selectLine(event.target.closest(".ws-line")?.dataset.line, false);
    };
    const wrap = byId("wrap");
    wrap.setAttribute("aria-pressed", String(matchMedia("(max-width:800px)").matches));
    wrap.onclick = () => {
      wrap.setAttribute("aria-pressed", String(wrap.getAttribute("aria-pressed") !== "true"));
      if (activeLine) selectLine(activeLine.dataset.line);
    };
    byId("copy").onclick = async () => {
      const file = current;
      try {
        await navigator.clipboard.writeText(file.text);
        if (file === current) byId("status").textContent = "Copied";
      } catch {
        if (file !== current) return;
        // Some browsers disallow clipboard writes from a file URL. Select
        // the source only. Line numbers are CSS and never enter the copy.
        getSelection().selectAllChildren(byId("code"));
        byId("status").textContent = "Source selected. Use Copy.";
      }
    };
  }

  window.openProjectFiles = (path, line, replay) => {
    if (!files.size) {
      root.textContent = "Project files are missing. Reload the site or open a complete offline edition.";
      return;
    }
    if (!current) init(replay);
    // Keep the active file, search, and reading position when returning
    // from SQL. Close the mobile drawer so both panels open on the content.
    toggleTree(false);
    const file = files.get(path);
    if (current && !file) return;
    byId("find").value = "";
    renderFile(file || files.values().next().value, line);
    tree();
  };
})();
