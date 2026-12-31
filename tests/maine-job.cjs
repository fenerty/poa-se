// Run against staged Pages (POA_RELEASE), an extracted ZIP (MOC_SITE), or
// both. Without either setting, exercise the working tree's offline view.
const assert = require("node:assert/strict");
const {resolve, sep} = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");

const base = "https://apf.fyi/poa-se/";
const root = process.env.POA_RELEASE && resolve(process.env.POA_RELEASE);
const offlineSite = process.env.MOC_SITE || (!root && "site");
const passed = Array(6).fill("passed");
const failed = [...passed.slice(0,5),"failed"];
const repaired = ["reused","reused","reused",...passed.slice(3)];

async function exercise(browser, offline, phone) {
  const edition = (offline ? "ZIP" : "Pages") + (phone ? " phone" : " desktop");
  const url = offline ? pathToFileURL(resolve(offlineSite,"financial.html")).href : base;
  const device = phone ? {viewport:{width:390,height:844},isMobile:true,hasTouch:true} :
    {viewport:{width:1440,height:900}};
  const context = await browser.newContext({...device,serviceWorkers:"block"});
  const errors = [], inputs = [];
  let corrupt = false;
  try {
    await context.routeWebSocket(/.*/, socket=>{
      errors.push("Unexpected WebSocket");
      return socket.close();
    });
    await context.route(/^https?:/, route=>{
      const request = route.request(), href = request.url();
      if (!offline && href.startsWith(base) && request.method()==="GET") {
        const name = decodeURIComponent(new URL(href).pathname.slice("/poa-se/".length)) || "index.html";
        const path = resolve(root,name);
        if (path.startsWith(root+sep)) {
          if (name.endsWith(".parquet")) {
            inputs.push(name);
            if (corrupt && name.includes("financial_cells-")) return route.fulfill({body:"incomplete"});
          }
          return route.fulfill({path});
        }
      }
      errors.push("Unexpected request "+href);
      return route.abort();
    });
    const page = await context.newPage();
    page.setDefaultTimeout(15000);
    page.on("pageerror",e=>errors.push(e.message));
    const player = page.frameLocator("#presentation");
    const work = player.frameLocator("#catalogFrame");
    const story = player.frameLocator("#storyFrame");
    const job = work.locator("#maineJob");
    const sql = work.locator("#sql");
    const tab = mode=>page.locator('#homeModes [data-layout="'+mode+'"]');
    const waitState = state=>work.locator('#maineJob[data-state="'+state+'"]').waitFor({timeout:60000});
    const activate = async selector=>{
      const control = work.locator(selector);
      if (phone) await control.tap();
      else await control.click();
    };
    async function fits() {
      for (const frame of [page,player,work]) {
        const overflow = await frame.locator("html").evaluate(el=>el.scrollWidth-innerWidth);
        assert.ok(overflow<=1,edition+" overflow at "+page.viewportSize().width+"px");
      }
    }
    async function tasks(statuses) {
      for (const [i,status] of statuses.entries()) {
        await work.locator('#jobTask'+i+'[data-status="'+status+'"]').waitFor();
      }
      assert.match(await job.innerText(),/6,783,996,949/,edition+" revenue");
    }
    await page.goto(url);
    await story.locator("#story.dashboard").waitFor();
    if (phone) {
      assert.equal(await tab("story").getAttribute("aria-pressed"),"true");
      assert.equal(await player.locator("#catalogFrame").isVisible(),false);
      await tab("sql").tap();
    }
    await waitState("recorded");
    assert.equal(await sql.isVisible(),false);
    assert.deepEqual(inputs,[],edition+" should defer the warehouse until a live run");
    await fits();
    if (offline) {
      for (const button of ["#jobRun","#jobDuplicate","#jobRepair"]) {
        assert.equal(await work.locator(button+":visible:enabled").count(),0);
      }
      for (const [record,statuses] of [["failed",failed],["partial",repaired],["passed",passed]]) {
        await activate('[data-record="'+record+'"]');
        await tasks(statuses);
      }
    } else {
      // A broken file must never masquerade as the deliberate worksheet failure.
      if (!phone) {
        corrupt = true;
        await activate("#jobRun");
        await waitState("error");
        corrupt = false;
      }
      await activate("#jobRun");
      await waitState("passed");
      await tasks(passed);
      const tables = inputs.map(name=>name.split("/").pop().split("-")[0]);
      assert.deepEqual([...new Set(tables)].sort(),["financial_cells","financial_pairs","financial_reports"]);
      assert.ok(inputs.filter(name=>name.includes("financial_cells-")).every(name=>
        name.includes("financial_cells-2022-")), "The verified Maine job needs only the 2022 worksheet partition");
      await activate("#jobDuplicate");
      await waitState("failed");
      await tasks(failed);
      await activate('[data-record="passed"]');
      await waitState("recorded");
      assert.equal(await work.locator("#jobRepair").isVisible(),false);
      await activate("#jobLatest");
      await waitState("failed");
      assert.equal(await work.locator("#jobRepair").isVisible(),true);
      await activate("#jobTask5");
      assert.match(await job.innerText(),/800403/);
      if (phone) {
        await page.setViewportSize({width:320,height:740});
        await fits();
        await tab("story").tap();
        await story.locator("#story.dashboard").waitFor();
        await tab("sql").tap();
        await waitState("failed");
      } else {
        // A replay is a separate query. A metric edit must survive inspecting
        // the duplicate, viewing the failing rows, and returning to the job.
        const revenue = story.locator('.kpis [data-metric="revenue"]');
        await revenue.click();
        await work.locator('#metricCheck[data-state="match"]').filter({hasText:"$6.784B"}).waitFor();
        const draft = "SELECT 99 AS preserved_draft";
        await sql.fill(draft);
        await activate("#jobTab");
        await waitState("failed");
        await activate("#jobTask4");
        await activate("#jobViewSQL");
        await sql.waitFor();
        const replay = await sql.inputValue();
        assert.match(replay,/union\s+all/i);
        assert.match(replay,/800403/);
        await activate("#run");
        await work.locator("#results").filter({hasText:/800[,]?403/}).waitFor({timeout:60000});
        await revenue.click();
        await work.locator("#context").filter({hasText:/Draft restored/}).waitFor();
        assert.equal(await sql.inputValue(),draft);
        await story.locator('a[data-panel="job"]').click();
        await waitState("failed");
        await job.waitFor();
      }
      await activate("#jobRepair");
      await waitState("partial");
      await tasks(repaired);
      await activate("#jobRun");
      await waitState("passed");
      await tasks(passed);
    }
    await fits();
    await activate("#jobTest");
    await work.locator('#workfiles[data-path="dbt/tests/maine_worksheet.sql"]').waitFor();
    assert.equal(await work.locator("#ws-replay").isVisible(),!offline);
    await activate("#jobTab");
    await job.waitFor();
    await activate("#sqlTab");
    await sql.waitFor();
    assert.deepEqual(errors,[]);
    console.log(edition+" Maine job passed");
  } finally {
    await context.close();
  }
}

(async()=>{
  const browser = await chromium.launch({headless:true,executablePath:process.env.MOC_BROWSER || process.env.DV_BROWSER});
  try {
    for (const phone of [false,true]) {
      if (root) await exercise(browser,false,phone);
      if (offlineSite) await exercise(browser,true,phone);
    }
  } finally {
    await browser.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
