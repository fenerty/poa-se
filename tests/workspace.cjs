// Run from the repository or point MOC_SITE at an extracted site folder.
// POA_CATALOG_URL optionally selects the corresponding HTTPS /site/ path.
// Compare the reader with local, reviewed files even during a hosted check.
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {resolve,sep} = require("node:path");
const {pathToFileURL} = require("node:url");
const {createHash} = require("node:crypto");
const {chromium} = require("playwright");

const site = resolve(process.env.MOC_SITE || resolve(__dirname, "../site"));
const staged = process.env.POA_RELEASE && resolve(process.env.POA_RELEASE);
const base = new URL(staged ? "https://apf.fyi/poa-se/site/" :
  process.env.POA_CATALOG_URL || pathToFileURL(site).href + "/");
const hosted = base.protocol==="https:";
const url = path => new URL(path, base).href;
const widths = [1366, 768, 390, 320];
const viewport = width => ({width, height:width === 320 ? 568 : 850});

(async () => {
  const browser = await chromium.launch({headless:true, executablePath:process.env.MOC_BROWSER || undefined});
  try {
    const page = await browser.newPage({viewport:viewport(1366), serviceWorkers:"block"});
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
    // A local review must also work with no internet connection.
    await page.route(/^https?:/, route => {
      const href = route.request().url();
      if (hosted && href.startsWith(base.href)) {
        if (!staged) return route.continue();
        const target = resolve(staged,"site",decodeURIComponent(new URL(href).pathname.slice(base.pathname.length)));
        if (target.startsWith(staged+sep)) return route.fulfill({path:target});
      }
      errors.push(route.request().url());
      return route.abort();
    });
    const el = selector => page.locator(selector);
    const fits = async () => {
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      assert.ok(overflow <= 1, page.url() + " overflows by " + overflow + "px at " + page.viewportSize().width);
    };
    const returned = async step => {
      await page.click("#return");
      await el("#story." + step).waitFor();
      assert.equal(new URL(page.url()).hash, "#" + step);
      if (step==="start") await page.frameLocator("#presentation").frameLocator("#storyFrame").locator("#story.dashboard").waitFor();
      await fits();
    };

    // Exercise the read-only renderer with an inert snippet before opening
    // the site. R's '<-' and HTML-like text must survive as plain text.
    const snippet = 'label <- "<b># sample</b>" # <em>comment</em>\n';
    await page.setContent('<main id="workfiles"></main>');
    await page.evaluate(text => {
      window.POA_WORKSPACE = [{path:"fixture.R", purpose:"Example", language:"R", text}];
    }, snippet);
    await page.addScriptTag({path:resolve(site, "workspace.js")});
    await page.evaluate(() => window.openProjectFiles("fixture.R"));
    assert.equal(await el("#ws-code").textContent(), snippet);
    assert.equal(await el("#ws-code b, #ws-code em").count(), 0);
    assert.equal(await el("#ws-code .literal").textContent(), '"<b># sample</b>"');
    assert.equal(await el("#ws-code .comment").textContent(), "# <em>comment</em>");

    // The landing page now embeds the real editor. Editing SQL, checking
    // access limits, and changing modes must reuse that same workspace.
    await page.setViewportSize(viewport(1024));
    await page.goto(url("financial.html#start"));
    const pair=page.frameLocator("#presentation");
    const work=selector=>pair.frameLocator("#catalogFrame").locator(selector);
    await pair.frameLocator("#storyFrame").locator("#story.dashboard").waitFor();
    await page.click('#homeModes [data-layout="sql"]');
    await work('#maineJob[data-state="recorded"]').waitFor();
    await work("#sqlTab").click();
    await work("#results tbody td").first().waitFor();
    const ranking=hosted ? "warehouse.financial_ranking" : "gold.financial_ranking";
    await work("#sql").fill("DELETE FROM "+ranking+";");
    await work("#run").click();
    await work("#results").filter({hasText:/read-only/i}).waitFor();
    await work("#sql").fill("SELECT SUM(published_revenue) AS top_ten FROM "+ranking+";");
    await work("#run").click();
    await work("#results tbody td").filter({hasText:/6,?025,?809,?731/}).waitFor();
    const edited="SELECT COUNT(*) AS matching_rows FROM "+ranking+" WHERE state_revenue IS NOT NULL;";
    await work("#sql").fill(edited);
    await page.click('#homeModes [data-layout="story"]');
    await pair.locator("#catalogFrame").waitFor({state:"hidden"});
    await page.click('#homeModes [data-layout="sql"]');
    await work("#sql").waitFor();
    assert.equal(await work("#sql").inputValue(),edited);
    await work("#sql").press("Control+Enter");
    await work("#results tbody td").filter({hasText:/^2$/}).waitFor();
    assert.equal(await el("script[src*='catalog-data.js']").count(), 0);

    // Existing bookmark links still open one of the two reviewed queries.
    // Returning from either must never resurrect a second preview editor.
    const presetURL=source=>url("catalog.html?from=financial&step=start&mode=warehouse&preview="+source);
    for (const [source,first,second] of [
      ["published","Eastern Maine","Maine Medical Center"],
      ["state","Maine Medical Center","Eastern Maine"]
    ]) {
      await page.goto(presetURL(source));
      await el("#results tbody tr").first().waitFor();
      assert.ok((await el("#sql").inputValue()).includes("ORDER BY "+source+"_revenue DESC"));
      assert.deepEqual(await el("#results tbody td:first-child").allTextContents(),[first,second]);
      await returned("start");
      assert.equal(await el(".launchpad").count(),0);
    }

    // Simulate following a link created in the previous version. The token
    // is consumed once, the SQL stays out of the URL, and only Run executes it.
    const draft = "SELECT COUNT(*) AS rows_from_home FROM "+ranking+";";
    const transfers = [];
    const capture = request => { if (request.isNavigationRequest()) transfers.push(request.url()); };
    page.on("request",capture);
    await page.evaluate(sql=>sessionStorage.setItem("poa-se.ranking-draft",
      JSON.stringify({token:"oldbookmark",sql})),draft);
    const oldLink=presetURL("published")+"&draft=oldbookmark";
    await page.goto(oldLink);
    await el("#run:enabled").waitFor();
    assert.equal(new URL(page.url()).searchParams.has("draft"),false);
    assert.equal(await el("#sql").inputValue(),draft);
    assert.equal(await el("#results tbody").count(),0);
    assert.match(await el("#context").innerText(),/Run/i);
    await page.click("#run");
    await el("#results tbody td").filter({hasText:/^10$/}).waitFor();
    await page.goto(oldLink);
    await el("#context").filter({hasText:/draft unavailable/i}).waitFor();
    assert.equal(await el("#sql").inputValue(),"");
    assert.equal(await el("#results tbody").count(),0);
    page.off("request",capture);
    assert.doesNotMatch(transfers.map(decodeURIComponent).join("\n"),/rows_from_home|SELECT/i);
    console.log("Embedded SQL, ranking bookmarks, and explicit Run for one-use drafts passed.");
    for (const width of widths) await navigation(width);
    console.log("Guided controls remained fixed on all four viewport sizes.");
    await page.setViewportSize(viewport(1366));
    await page.goto(url("financial.html#dashboard"));

    // One click should open the actual selected amount, not an unrelated
    // example. Inspect the first numeric result instead of matching a number
    // in the instructions or an inactive row of the source table.
    async function metric(selector, name, expected) {
      const step = await el("#story").getAttribute("class");
      const from = new URL(page.url()).pathname.split("/").at(-1).replace(".html", "");
      await page.click(selector);
      await page.waitForURL(u => u.pathname.endsWith("/catalog.html"));
      const params = new URL(page.url()).searchParams;
      assert.equal(params.get("from"), from);
      assert.equal(params.get("step"), step);
      assert.equal(params.get("metric"), name);
      await page.waitForFunction(() => document.querySelector("#run")?.textContent === "Run" &&
        !document.querySelector("#run").disabled);
      const result = await el("#results").innerText();
      if (hosted) {
        assert.match(await el("#connection").innerText(),/DuckDB/);
        assert.equal(await el("#tree [data-table]").count(),53);
        assert.equal(await el("script[src*='offline-metrics'],script[src*='catalog-data']").count(),0);
        assert.doesNotMatch(await el("#sourceRoute").innerText(),/SQLite/);
      }
      assert.ok(await el("#results tbody tr").count() > 0, result);
      assert.equal(await el("#results th:first-child").textContent(), name === "pooled_margin" ? "margin_pct" : name);
      const cell = await el("#results tbody tr:first-child td:first-child").textContent();
      assert.equal(Number(cell.replaceAll(",", "").replace("−", "-")), expected, name + " " + result);
      await fits();
    }

    async function verifySource(path) {
      // All paths passed here are fixed test fixtures, independent of any
      // data returned from a remote site. Include whitespace in the check.
      const original = readFileSync(resolve(site, "..", path));
      assert.equal(await el("#workfiles").getAttribute("data-path"), path);
      assert.equal(await el("#ws-code").textContent(), original.toString("utf8"));
      assert.equal(await el("#ws-digest").textContent(), createHash("sha256").update(original).digest("hex"));
      await fits();
    }
    async function openSource(path, checkFiles = false) {
      const draft = await el("#sql").inputValue();
      const result = await el("#results").textContent();
      await page.click("#sourceSQL");
      await el("#workfiles").waitFor();
      await verifySource(path);
      assert.equal(await el("#ws-code .ws-target").count(), 1, "Missing source line for " + path);
      const key = new URL(page.url()).searchParams.get("metric");
      assert.ok((await el("#ws-code .ws-target").textContent()).includes("AS " + key),
        "Highlighted line must calculate " + key);
      const highlighted = await el(".ws-target").getAttribute("data-line");
      assert.equal(await el("#ws-line").inputValue(), highlighted);
      if (checkFiles) {
        // The visitor can inspect the complete release files, change the
        // source language, jump to a definition, and then return to SQL.
        const reviewed = readFileSync(resolve(site, "workspace-files.js"), "utf8");
        const expected = JSON.parse(reviewed.slice("window.POA_WORKSPACE = ".length, -2));
        const actual = await page.evaluate(() => window.POA_WORKSPACE);
        assert.equal(actual.length, 48);
        assert.equal(actual.length, expected.length);
        for (const [i, file] of expected.entries()) assert.deepEqual(actual[i], file, file.path);
        for (const file of ["dbt/models/maine_revenue.sql", "dbt/tests/maine_worksheet.sql",
          "pipeline/enrollment.py", "pipeline/geography.py", "pipeline/benchmark.py",
          "warehouse/medicare_checks.sql", "warehouse/interval_replay.sql",
          "pipeline/interval_replay.py", "pipeline/interval_order.py", "warehouse/withdrawal_replay.sql",
          "pipeline/withdrawal.py", "pipeline/withdrawal_order.py", "pipeline/interval_join.R", "pipeline/roster.R", "pipeline/interval_width.R",
          "pipeline/public_warehouse.py"]) {
          if (!await el("#ws-find").isVisible()) await page.click("#ws-browse");
          await page.fill("#ws-find", file);
          await page.click('#ws-tree button[data-file="' + file + '"]');
          await verifySource(file);
          if (file === "pipeline/interval_join.R") {
            assert.match(await el("#ws-type").textContent(), /^R · \d+ lines · Read-only$/);
            const declaration = el("#ws-outline option").filter({hasText:/^simulate_bounds\b/});
            await page.selectOption("#ws-outline", await declaration.getAttribute("value"));
            assert.match(await el(".ws-target").textContent(), /^simulate_bounds\s*<-\s*function\(/);
            assert.ok((await el(".ws-target .keyword").allTextContents()).includes("function"));
            assert.ok((await el("#ws-code .number").allTextContents()).includes("4500L"));
            assert.equal(await el("#ws-download").getAttribute("href"), "../pipeline/interval_join.R");
          }
        }
        const project = await el("#ws-outline option").filter({hasText:/^projection\b/}).getAttribute("value");
        await page.selectOption("#ws-outline", project);
        assert.match(await el(".ws-target").textContent(), /def projection\(/);
        await page.fill("#ws-line", "1");
        await page.click("#ws-jump button");
        assert.equal(await el(".ws-target").getAttribute("data-line"), "1");
        const wrap = await el("#ws-wrap").getAttribute("aria-pressed");
        await page.click("#ws-wrap");
        assert.notEqual(await el("#ws-wrap").getAttribute("aria-pressed"), wrap);
        await page.click("#ws-provenance summary");
        assert.match(await el("#ws-download").getAttribute("href"), /pipeline\/public_warehouse\.py$/);
        await fits();
      }
      await page.click("[data-panel=editor]");
      await el("#sql").waitFor();
      assert.equal(await el("#sql").inputValue(), draft);
      assert.equal(await el("#results").textContent(), result);
    }

    // Check all four cards, including a nondefault hospital, a different
    // year, state, and hospital type, the national roll-up, and no match.
    const kpi = key => '.kpis a[data-metric="' + key + '"]';
    assert.equal(await el(".kpis a[data-metric]").count(), 4);
    await page.selectOption("#report", "791705");
    await metric(kpi("revenue"), "revenue", 6783996949);
    assert.match(await el("#sql").inputValue(), hosted ? /GROUP BY GROUPING SETS/i : /silver\.financial_reports/i);
    // Keep the two primary destinations in place, retain the result, and
    // make the metric's own model the first file a visitor encounters.
    const nav = ()=>page.locator("nav [data-panel]").evaluateAll(links=>links.map(link=>{
      const {x,y,width,height}=link.getBoundingClientRect();
      return [link.dataset.panel,x,y,width,height];
    }));
    const anchors = await nav();
    await page.click("[data-panel=files]");
    await verifySource("warehouse/financial_gold.sql");
    assert.deepEqual(await nav(),anchors);
    if (process.env.MOC_SCREENSHOTS) await page.screenshot({path:resolve(process.env.MOC_SCREENSHOTS,"model-files.png")});
    await page.click("[data-panel=editor]");
    assert.deepEqual(await nav(),anchors);
    if (process.env.MOC_SCREENSHOTS) await page.screenshot({path:resolve(process.env.MOC_SCREENSHOTS,"model-editor.png")});
    if (hosted) {
      assert.equal(await el("#paint.showCalculation").count(),1);
      const incoming = await el("#sql").inputValue();
      const edited = incoming.replace("region = 'ME'","region = 'US'");
      assert.notEqual(edited,incoming);
      await page.fill("#sql",edited);
      assert.equal(await el("#paint.showCalculation").count(),0);
      await page.click("[data-panel=files]");
      await page.click("[data-panel=editor]");
      assert.equal(await el("#sql").inputValue(),edited);
      await page.click("#run");
      await el("#results td").first().waitFor();
      assert.notEqual((await el("#results td").first().innerText()).replaceAll(",",""),"6783996949");
      await page.click("#reset");
      await el("#results td").first().waitFor();
    }
    await openSource("warehouse/financial_gold.sql", true);
    await returned("dashboard");
    assert.equal(await el("#report").inputValue(), "791705");
    await metric('.ledger [data-metric="service_income"]', "service_income", -402039960);
    await returned("dashboard");
    await metric('[data-scope="others"]', "service_income", 67672867 + 402039960);
    await returned("dashboard");
    for (const [key, value] of [["region", "PA"], ["year", "2019"], ["kind", "CAH"]]) {
      await page.selectOption("#" + key, value);
    }
    await page.setViewportSize(viewport(320));
    for (const [key, amount] of [["expense", 558535718], ["pooled_margin", -3.42]]) {
      await metric(kpi(key), key, amount);
      if (key === "pooled_margin") await openSource("warehouse/financial_gold.sql", true);
      await returned("dashboard");
      for (const [id, value] of [["year","2019"], ["region","PA"], ["kind","CAH"]]) {
        assert.equal(await el("#" + id).inputValue(), value);
      }
    }
    await page.selectOption("#year", "2023");
    await page.selectOption("#region", "DC");
    assert.equal(await el(".kpis a").count(), 0);
    assert.match(await el("#story").innerText(), /No reports qualify/);
    await page.selectOption("#region", "US");
    await page.selectOption("#year", "2024");
    await page.selectOption("#kind", "STH");
    await metric(kpi("service_income"), "service_income", -35534521364);
    await returned("dashboard");
    assert.equal(await el("#region").inputValue(), "US");
    await page.goto(url("financial.html#decision"));
    await metric(kpi("pooled_margin"), "pooled_margin", -19.83);
    assert.match(await el("#sql").inputValue(), hosted ? /warehouse\.financial_cells/ : /bronze\.worksheet_cells/);
    await returned("decision");
    await page.click('[data-set=scenario][value="2"]');
    await metric(kpi("service_income"), "service_income", -918372330);
    await openSource("warehouse/financial_gold.sql");
    await returned("decision");
    await el('[data-set=scenario][value="2"][aria-pressed=true]').waitFor();

    // Preserve both the active Medicare filters and the visitor's entry route.
    await page.setViewportSize(viewport(390));
    await page.goto(url("claims.html?from=start#coverage"));
    await page.selectOption("#year", "2019");
    await el(".major a").filter({hasText:"2,191,086"}).waitFor();
    await metric(".major a", "net_gap", 2191086);
    await openSource("warehouse/inpatient_history.sql");
    await returned("coverage");
    assert.equal(await el("#year").inputValue(), "2019");
    assert.equal(new URL(page.url()).searchParams.get("from"), "start");
    // An annual table row can represent a different year than the main
    // selection. Inspect that row, then restore the original context.
    await page.getByText("Compare all 12 calendar years", {exact:true}).click();
    await metric('table [data-metric="discharges"][data-year="2024"]', "discharges", 6904504);
    await returned("coverage");
    assert.equal(await el("#year").inputValue(), "2019");
    await page.goto(url("claims.html?from=cases#research"));
    await page.click('[data-choice=weighting][value="1"]');
    await page.click("#study-options summary");
    await page.selectOption("#cutoff", "1");
    await page.selectOption("#subset", "1");
    await metric(".major a", "round_first", 4764703);
    await openSource("warehouse/inpatient_research.sql");
    await returned("research");
    assert.equal(new URL(page.url()).searchParams.get("from"), "cases");
    await el('[data-choice=weighting][value="1"][aria-pressed=true]').waitFor();
    for (const key of ["cutoff", "subset"]) assert.equal(await el("#" + key).inputValue(), "1");
    if (!await el("#period").isVisible()) await page.click("#study-options summary");
    await page.selectOption("#period", "1");
    if (hosted) {
      await metric(".major a","round_first",22861942);
      assert.match(await el("#sql").inputValue(), /period = 'CY'/);
      await returned("research");
    } else assert.equal(await el(".major a").count(), 0, "A CY figure must not open a fiscal query");

    // Cross-checks use their own calendar and assumptions. Returning from
    // the SQL editor or offline source must preserve every investigation.
    for (const step of ["bayonne","income"]) {
      await page.click("#steps .next");
      await el("#story."+step).waitFor();
    }
    await page.click("#steps .next");
    await page.click('[data-choice="checkMode"][value="1"]');
    await page.selectOption("#checkYear","2023");
    await page.click('[data-choice="rateBase"][value="2"]');
    if (hosted) {
      await metric('[data-metric="fewer"]',"fewer",33637);
      await openSource("warehouse/medicare_checks.sql");
    } else {
      await page.click("#story.checks [data-catalog]");
      await el('#workfiles[data-path="warehouse/medicare_checks.sql"]').waitFor();
    }
    await returned("checks");
    assert.equal(await el("#checkYear").inputValue(),"2023");
    await el('[data-choice="rateBase"][value="2"][aria-pressed=true]').waitFor();
    for (const step of ["income","bayonne"]) {
      await page.click("#steps a:first-child");
      await el("#story."+step).waitFor();
    }
    await page.click("#steps a:first-child");
    await el("#story.research #period").waitFor({state:"attached"});
    assert.equal(await el("#period").inputValue(),"1");

    // Test the hit targets themselves at both ends of the scroll range.
    // Replacing a button in place (ranking and mix) must keep the next
    // click under the visitor's pointer, even after a long label change.
    async function navigation(width) {
      await page.setViewportSize(viewport(width));
      await page.goto(url("financial.html?view=compact#start"));
      await pair.frameLocator("#storyFrame").locator("#story.dashboard").waitFor();
      assert.equal(await el("#steps").isVisible(),false);
      assert.equal(await el(".launchpad").count(),0);
      assert.equal(await pair.locator("#catalogFrame").isVisible(),width>=1100);
      assert.equal(new URL(page.url()).searchParams.has("view"),false);
      await fits();
      // Keep testing standalone slide URLs as well as the embedded tour.
      await page.goto(url("financial.html#dashboard"));
      await el("#story.dashboard").waitFor();
      assert.equal(await el("#steps .caption").innerText(),"01 / 06");
      assert.equal(await el("#steps a:first-child").getAttribute("href"),"#start");
      const anchors = new Map();
      async function check(step) {
        await el("#story." + step).waitFor();
        await fits();
        for (const bottom of [false, true]) {
          await page.evaluate(end => scrollTo({top:end ? document.body.scrollHeight : 0, behavior:"instant"}), bottom);
          for (const selector of ["#steps .next", "#steps a:first-child"]) {
            const point = await el(selector).evaluate(button => {
              const r = button.getBoundingClientRect();
              const x = r.left + r.width / 2, y = r.top + r.height / 2;
              return {x, y, hit:button.contains(document.elementFromPoint(x, y)),
                inside:r.left >= -1 && r.top >= -1 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1};
            });
            const label = width + " " + step + " " + selector + " " + (bottom ? "bottom" : "top");
            assert.ok(point.hit && point.inside, "Hidden target at " + label);
            if (!anchors.has(selector)) anchors.set(selector, point);
            const first = anchors.get(selector);
            assert.ok(Math.abs(point.x-first.x) <= 1 && Math.abs(point.y-first.y) <= 1,
              label + " moved from " + JSON.stringify(first) + " to " + JSON.stringify(point));
          }
        }
      }
      for (const step of ["dashboard","ranking","filing","decision","lineage","further",
                          "coverage","mix","hospital","payment","lineage","research","bayonne","income","checks"]) {
        await check(step);
        if (step === "ranking" || step === "mix") {
          await page.click("#steps .next");
          await el("#steps a.next").waitFor();
          await check(step);
        }
        if (step !== "checks") await page.click("#steps .next");
      }
      for (const step of ["income","bayonne","research","lineage"]) {
        await page.click("#steps a:first-child");
        await check(step);
      }
    }
    // Direct shortcuts must land on the requested panel, without a
    // detour through the default ranking query or the older archive.
    await page.setViewportSize(viewport(1024));
    await page.goto(url("catalog.html?from=financial&step=start&panel=files"));
    await el("#workfiles #ws-code").waitFor();
    await fits();
    await returned("start");
    await page.goto(url("catalog.html?from=financial&step=start&mode=warehouse&panel=columns"));
    await el("#inspect table").waitFor();
    await fits();
    await returned("start");
    await page.setViewportSize(viewport(1366));
    await page.goto(url("financial.html#filing"));
    await page.getByText("Run the same check in dbt", {exact:true}).click();
    await page.click('[data-panel="dbt"]');
    await el("#workfiles #ws-code").waitFor();
    await verifySource("dbt/tests/maine_worksheet.sql");
    await returned("filing");
    // The national dashboard has a separate exclusion policy. A filtered
    // replay must reflect the chosen tier and point to its Python build.
    for (const [screen,count] of [["4",17],["5",16],["6",16]]) {
      await page.goto(url("dashboard.html?state=ME&type=STH&year=2022&screen="+screen));
      await page.click("#dMetrics a:first-of-type >> nth=0");
      await page.locator("#results tbody td").first().waitFor();
      assert.equal(await el("#results tbody td").first().innerText(),String(count));
      await page.click("#sourceSQL");
      await verifySource("pipeline/national.py");
      await page.click("#return");
      await el("#dMetrics a").first().waitFor();
      assert.equal(await el("#dScreen").inputValue(),screen);
      assert.equal(await el("#dState").inputValue(),"ME");
    }
    assert.deepEqual(errors, []);
    console.log("Intro SQL, dashboard links, Medicare selections, project files, and fixed navigation passed.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
