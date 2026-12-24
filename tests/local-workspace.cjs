// A real full-release session, owned by this process. The random address
// travels over a private pipe. Do not emit it into build output or screenshots.
const {chromium} = require("playwright");
const {spawn} = require("node:child_process");
const {createInterface} = require("node:readline");
const {once} = require("node:events");
const assert = require("node:assert/strict");
const {resolve} = require("node:path");

const python = process.env.POA_PYTHON || "python";
const app = spawn(python,["-B","-c",`
from pipeline.local_workspace import materialize, server
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
with TemporaryDirectory() as folder:
    path = Path(folder) / 'workspace.duckdb'
    with server(path, materialize(path)) as http:
        thread = threading.Thread(target=http.serve_forever)
        thread.start()
        try:
            print('http://' + http.host + http.prefix + 'site/catalog.html', flush=True)
            input()
        finally:
            http.shutdown()
            thread.join()
`],{cwd:resolve(__dirname,".."),stdio:["pipe","pipe","inherit"],windowsHide:true});

(async()=>{
  let browser;
  const reader = createInterface({input:app.stdout});
  const exit = once(app,"exit");
  try {
    // Slow local builds can write progress lines before the session starts.
    // Navigate only to this fixture's loopback catalog, never to a log line.
    const address = new Promise((ready,reject)=>{
      reader.on("line",line=>{
        if (/^http:\/\/127\.0\.0\.1:\d+\/[\w-]+\/site\/catalog\.html$/.test(line)) ready(line);
      });
      reader.once("close",()=>reject(new Error("Local session failed to start")));
    });
    const url = await address;
    browser=await chromium.launch({headless:true,executablePath:process.env.MOC_BROWSER || undefined});
    const page=await browser.newPage({viewport:{width:1350,height:840}});
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    await page.route("**/*",r=>new URL(r.request().url()).origin===new URL(url).origin?r.continue():r.abort());
    await page.goto(url);
    const done=async()=>{
      await page.waitForFunction(()=>!document.querySelector("#run")?.disabled && document.querySelector("#run").textContent==="Run");
      return page.locator("#results").innerText();
    };
    assert.match(await done(),/6,904,504/);
    assert.equal(await page.locator("#tree [data-table]").count(),53);
    assert.match(await page.locator("#connection").innerText(),/DuckDB/);
    assert.equal(await page.locator("script[src*=catalog-data]").count(),0);
    await page.selectOption("#examples","periods");
    assert.match(await done(),/1,207/);
    await page.selectOption("#examples","hospitals");
    assert.match(await done(),/2022\s+17\s+16/);
    await page.fill("#find","inpatient_service");
    await page.click("[data-table='warehouse.inpatient_service']");
    assert.match(await page.locator("#inspect").innerText(),/2,131,132/);
    await page.click("#queryTable");
    assert.match(await done(),/ccn/);
    const query=async sql=>{
      await page.fill("#sql",sql);
      await page.press("#sql","Control+Enter");
      return done();
    };
    assert.match(await query("SELECT count(*) FROM warehouse.inpatient_service"),/2,131,132/);
    assert.match(await query("SELECT count(*) FROM warehouse.financial_cells"),/2,941,625/);
    assert.match(await query("SELECT SUM(units) FROM warehouse.joint_activity WHERE year=2024 AND geo_level='National' AND setting='OP'"),/317,419/);
    assert.match(await query("SELECT SUM(submitted) FROM warehouse.claims_psps WHERE year=2024 AND setting='ASC'"),/70,455/);
    assert.match(await query("SELECT beneficiaries FROM warehouse.medicare_geography WHERE year=2024 AND geo_level='National'"),/27,732,177/);
    assert.match(await query("SELECT count(score) FROM warehouse.quality_intervals WHERE revision='2026-09-30' AND measure='COMP_HIP_KNEE'"),/1,706/);
    assert.match(await query("DELETE FROM warehouse.inpatient_service"),/read-only/);
    await page.click("[data-panel=files]");
    await page.locator("#ws-code").waitFor();
    for (const width of [1350,840,390,320]) {
      await page.setViewportSize({width,height:840});
      await page.click("[data-panel=editor]");
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    }
    assert.deepEqual(errors,[]);
    console.log("Local DuckDB editor, lookup, source, read-only mode, and all three starters passed.");
  } finally {
    app.stdin.end("\n");
    if(browser) await browser.close();
    await exit;
    reader.close();
  }
})().catch(e=>{console.error(e.message.replaceAll(/http:\/\/127\.0\.0\.1[^\s]+/g,"[private address]"));process.exitCode=1;});
