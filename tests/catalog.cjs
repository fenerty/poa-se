// Run against a local source or extracted site with external traffic blocked.
// Only the offline edition ships SQLite. Use warehouse-browser.cjs for Pages.
const {chromium} = require("playwright");
const {pathToFileURL} = require("node:url");
const {resolve} = require("node:path");
const assert = require("node:assert/strict");
const base = pathToFileURL(resolve(process.env.MOC_SITE || resolve(__dirname,"../site"))).href + "/";
(async () => {
  const browser = await chromium.launch({headless:true,executablePath:process.env.MOC_BROWSER || undefined});
  try {
    const p = await browser.newPage({viewport:{width:1366,height:850}, serviceWorkers:"block"});
    p.setDefaultTimeout(12000);
    const errors = [];
    p.on("pageerror", e => errors.push(e.message));
    p.on("console", m => { if (m.type()==="error") errors.push(m.text()); });
    await p.route(/^https?:/, r => {
      errors.push(r.request().url());
      return r.abort();
    });
    const text = sel => p.locator(sel).innerText();
    const done = async () => {
      await p.waitForFunction(() => document.querySelector("#run")?.textContent === "Run" &&
        !document.querySelector("#run").disabled);
      return text("#results");
    };
    const run = async sql => {
      await p.fill("#sql",sql);
      await p.press("#sql","Control+Enter");
      return done();
    };
    const shot = async name => {
      if (process.env.MOC_SCREENSHOTS) {
        await p.screenshot({path:resolve(process.env.MOC_SCREENSHOTS,"catalog-"+name+".png"),fullPage:true});
      }
    };
    const fits = async () => assert.ok(await p.evaluate(() =>
      document.documentElement.scrollWidth <= innerWidth + 1), "Page overflow at " + p.viewportSize().width);
    await p.goto(base+"financial.html#ranking");
    await p.click('[data-set="source"][value="1"]');
    assert.equal(await p.locator("script[src*='catalog-data.js']").count(),0);
    await p.click("header a.catalog");
    assert.match(await done(),/Maine Medical Center[\s\S]*179,537,098[\s\S]*Eastern Maine[\s\S]*1,179,340,386/);
    await shot("desktop");
    await p.click("#return");
    await p.locator('#story.ranking [data-set="source"][value="1"][aria-pressed="true"]').waitFor();
    await p.goto(base+"claims.html?from=start#hospital");
    await p.selectOption("#year","2019");
    await p.waitForFunction(() => document.querySelector("a.catalog").href.includes("year=2019"));
    await p.click("a.catalog");
    assert.match(await done(),/2019[\s\S]*3,198[\s\S]*1,193/);
    await p.click("#return");
    await p.waitForFunction(() => document.querySelector("#story.hospital #year")?.value === "2019");
    assert.equal(new URL(p.url()).searchParams.get("from"),"start");
    await p.goto(base+"claims.html?from=cases#research");
    await p.click('[data-choice=weighting][value="1"]');
    await p.click("main .query-link");
    // The replay follows the selected assumptions. The starter still
    // compares both weights and supports charting them together.
    assert.match(await done(),/57,180,405[\s\S]*13,025.96[\s\S]*60,895/);
    assert.equal(await p.locator("#results tbody tr").count(),1);
    await p.selectOption("#examples","study");
    assert.match(await done(),/70,516,410[\s\S]*57,180,405/);
    await p.click("#chart");
    assert.equal(await p.locator(".measure select option:checked").innerText(),"hypothetical_usd");
    assert.equal(await p.locator(".bars .bar").count(),2);
    await p.click("#return");
    await p.locator('#story.research [data-choice=weighting][value="1"][aria-pressed=true]').waitFor();
    await p.click("#study-options summary");
    await p.selectOption("#period","1");
    await p.click("header a.catalog");
    await p.locator('#workfiles[data-path="warehouse/inpatient_research.sql"]').waitFor();
    assert.equal(await p.locator("#results tbody tr").count(),0);
    await p.goto(base+"catalog.html?example=maine");
    await done();
    assert.equal(await p.locator("#tree [data-table]").count(),11);
    for (const [name,expected] of Object.entries({
      cells:/7,399,690[\s\S]*7,399,694/, margin:/67,672,867[\s\S]*-1,111,667,520/,
      volume:/6,904,504[\s\S]*9,880,991/, bridge:/3,044[\s\S]*1,207/,
      study:/70,516,410[\s\S]*57,180,405/, rebuild:/397,364[\s\S]*60,895/,
      provider:/Northern Light Eastern Maine Medical Center/, review:/340168[\s\S]*110209/,
      maine:/1,179,340,386/
    })) {
      await p.selectOption("#examples",name);
      assert.match(await done(),expected,name);
    }
    // Test a new query, actual row counts, statement isolation, the result
    // budget, NULLs, leading zeros, 64-bit integers, and DOM text handling.
    assert.match(await run("SELECT count(*),sum(discharges),count(a.report_id) FROM silver.inpatient_provider LEFT JOIN silver.aligned_reports a USING(year,ccn,report_id)"),/38,594[\s\S]*102,841,783[\s\S]*14,825/);
    assert.match(await run("-- punctuation ;\nWITH x AS (SELECT 'a;b' s) SELECT s, NULL, 0, '010001', 9007199254740993 FROM x; -- end"),/a;b[\s\S]*NULL[\s\S]*0[\s\S]*010001[\s\S]*9007199254740993/);
    assert.match(await run("SELECT '<b>html</b>' AS x"),/<b>html<\/b>/);
    assert.equal(await p.locator("#results b").count(),0);
    assert.match(await run("SELECT * FROM gold.inpatient_year WHERE 0"),/No rows matched/);
    assert.match(await run("DELETE FROM gold.inpatient_year"),/read-only/);
    assert.match(await run("WITH x AS (SELECT 1) DELETE FROM gold.inpatient_year"),/readonly|read-only/i);
    assert.match(await run("SELECT 1; PRAGMA query_only=OFF"),/one query/);
    assert.match(await run("SELECT * FROM silver.no_such_table"),/no such table/);
    assert.match(await run("SELECT COUNT(*) FROM gold.inpatient_year"),/12/);
    await run("SELECT * FROM silver.inpatient_provider");
    assert.match(await text("#metrics"), /First 200/);
    assert.equal(await p.locator("#results tbody tr").count(),200);
    const downloaded = p.waitForEvent("download");
    await p.click("#download");
    assert.match((await downloaded).suggestedFilename(), /first200.csv$/);
    await p.fill("#sql","WITH RECURSIVE m(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM m) SELECT max(i) FROM m");
    await p.click("#run");
    await p.click("#run");
    assert.match(await text("#metrics"),/Stopped/);
    await p.click("#reset");
    assert.match(await done(),/1,179,340,386/);
    await p.click("[data-panel=lineage]");
    await shot("lineage");
    await p.click("#inspect button.node");
    assert.match(await text("#path"),/maine_reports/);
    await p.fill("#find","avg_medicare");
    await p.click("#tree [data-table]");
    assert.match(await text("#inspect"),/avg_medicare/);
    await p.click("[data-panel=sample]");
    assert.equal(await p.locator("#inspect tbody tr").count(),10);
    await p.click("#queryTable");
    assert.match(await done(),/010001/);
    assert.equal(await p.locator("#results tbody tr").count(),25);
    await p.selectOption("#examples","maine");
    await done();
    for (const width of [1366,1024,801,800,650,520,390,320]) {
      await p.setViewportSize({width,height:880});
      await fits();
      if (width === 390) await shot("phone");
      await p.click("#chart");
      await fits();
      await p.click("#chart");
      await p.click("[data-panel=lineage]");
      await fits();
      await p.click("[data-panel=editor]");
    }
    await p.click("#browse");
    await p.click('[data-table="gold.inpatient_sensitivity"]');
    await fits();
    await p.click("#about");
    await p.keyboard.press("Escape");
    assert.deepEqual(errors,[]);
    console.log("Catalog queries, reconciliations, limits, return routes, export, and eight widths passed.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
