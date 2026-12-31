// Validate a staged candidate without reading the source checkout's editor pin.
// POA_RELEASE is the Pages root. MOC_SITE optionally points to an extracted site/.
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {resolve, sep} = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");

assert.ok(process.env.POA_RELEASE, "Set POA_RELEASE to the staged Pages root");
const root = resolve(process.env.POA_RELEASE);
const base = "https://apf.fyi/poa-se/";
const lock = JSON.parse(readFileSync(resolve(root,"config/datavibes.lock.json"),"utf8"));
assert.equal(lock.repository,"fenerty/datavibes");
assert.match(lock.commit,/^[0-9a-f]{40}$/);

async function check(browser, offlineSite, coldPhone=false) {
  const edition = offlineSite ? "ZIP" : "Pages";
  const url = offlineSite ? pathToFileURL(resolve(offlineSite,"financial.html")).href : base;
  const device = coldPhone ? {viewport:{width:390,height:844},isMobile:true,hasTouch:true} :
    {viewport:{width:1440,height:900}};
  const context = await browser.newContext({...device,serviceWorkers:"block"});
  const playerRequest = request=>new URL(request.url()).pathname==="/poa-se/site/paired.js";
  let release;
  const gate = coldPhone && new Promise(resolve=>{ release=resolve; });
  const errors = [];
  try {
    // Only the staged tree can satisfy web requests, including worker fetches.
    await context.routeWebSocket(/.*/,socket=>{
      errors.push("Blocked WebSocket "+socket.url());
      return socket.close();
    });
    await context.route(/^https?:/, async route=>{
      const href = route.request().url();
      if (!offlineSite && href.startsWith(base)) {
        const file = resolve(root,new URL(href).pathname.slice("/poa-se/".length) || "index.html");
        if (coldPhone && playerRequest(route.request())) await gate;
        if (file.startsWith(root+sep)) return route.fulfill({path:file});
      }
      errors.push("Blocked request "+href);
      await route.abort();
    });
    const page = await context.newPage();
    page.setDefaultTimeout(15000);
    page.on("pageerror",error=>errors.push(error.message));
    const player = page.frameLocator("#presentation");
    const story = player.frameLocator("#storyFrame");
    const work = player.frameLocator("#catalogFrame");
    const sql = work.locator("#sql");
    const margin = work.locator('#metricCheck[data-state="match"]').filter({hasText:"+1.00%"});
    if (coldPhone) {
      // Hold the player before it can listen to the masthead's first message.
      // The initial touch must be acknowledged now and applied on readiness.
      await Promise.all([page.waitForRequest(playerRequest),page.goto(url,{waitUntil:"domcontentloaded"})]);
      const engineering = page.locator('#homeModes [data-layout="sql"]');
      const analytics = page.locator('#homeModes [data-layout="story"]');
      await engineering.tap();
      assert.equal(await engineering.getAttribute("aria-pressed"),"true","First tap while paired.js is pending");
      release();
      await player.locator("#catalogFrame").waitFor();
      await work.locator('#maineJob[data-state="recorded"]').waitFor();
      await work.locator("#sqlTab").tap();
      await sql.waitFor();
      await margin.waitFor({timeout:30000});
      assert.equal(await player.locator("#reading").isVisible(),false);
      assert.equal(await engineering.getAttribute("aria-pressed"),"true");
      await analytics.tap();
      await story.locator("#story.dashboard").waitFor();
      assert.equal(await analytics.getAttribute("aria-pressed"),"true");
      assert.equal(await player.locator("#catalogFrame").isVisible(),false);
      await engineering.tap();
      await margin.waitFor();
      assert.equal(await engineering.getAttribute("aria-pressed"),"true");
      assert.equal(await player.locator("#reading").isVisible(),false);
      assert.deepEqual(errors,[]);
      console.log("Pages cold phone touch and repeat tab changes passed");
      return;
    }
    await page.goto(url);
    await story.locator("#story.dashboard").waitFor();
    await work.locator('#maineJob[data-state="recorded"]').waitFor();
    await work.locator("#sqlTab").click();
    await sql.waitFor();
    assert.equal(await sql.evaluate(()=>window.datavibes.revision),lock.commit,edition+" editor pin");
    assert.ok(await sql.isEditable());
    await margin.waitFor();
    assert.match(await work.locator("#results tbody tr").first().innerText(),/^1(?:\.0+)?$/);

    await page.evaluate(()=>document.fonts.ready.then(()=>true));
    const lines = await page.locator(".analysisIntro .intro,#stackSummary").evaluateAll(nodes=>
      nodes.map(n=>Math.round(n.getBoundingClientRect().height/parseFloat(getComputedStyle(n).lineHeight))));
    assert.deepEqual(lines,[2,2],edition+" desktop intro");
    await page.locator("#compareStack").click();
    await page.locator("#stackDbt").click();
    await work.locator('#workfiles[data-path="dbt/tests/maine_worksheet.sql"]').waitFor();
    const replay = work.locator("#ws-replay");
    if (offlineSite) {
      assert.equal(await replay.isVisible(),false);
      assert.match(await work.locator("#ws-edition").innerText(),/Source only/);
    } else {
      await replay.click();
      const passed = work.locator('#metricCheck[data-state="match"]').filter({hasText:"Passed · 0 failing rows"});
      await passed.waitFor({timeout:30000});
      const statement = await sql.inputValue();
      assert.match(statement,/warehouse\.financial_cells/);
      assert.match(statement,/6783996949/);
      await sql.fill(statement.replace("6783996949","6783996950"));
      await work.locator("#run").click();
      const rows = work.locator("#results tbody tr");
      await rows.filter({hasText:"Population or revenue changed"}).waitFor();
      assert.equal(await rows.count(),1);
      assert.equal(await passed.count(),0);
    }

    // The desktop split collapses to Analytics on the first phone visit.
    // Paging stays in the selected tab, even when the story iframe is hidden.
    const mobile = async (mode,chapter)=>{
      await player.locator('#chapters option:checked[value="financial.'+chapter+'"]').waitFor({state:"attached"});
      await page.locator('#homeModes [data-layout="'+mode+'"][aria-pressed=true]').waitFor();
      assert.deepEqual(await page.locator("#homeModes button:visible").allInnerTexts(),["Analytics","Engineering"]);
      assert.equal(await page.locator("#homeModes [aria-pressed=true]").count(),1);
      assert.equal(await player.locator("#reading").isVisible(),mode==="story");
      assert.equal(await player.locator("#catalogFrame").isVisible(),mode==="sql");
      assert.doesNotMatch(await player.locator("#next").innerText(),/View (SQL|source)/i);
    };
    await page.setViewportSize({width:390,height:844});
    await mobile("story","dashboard");
    await player.locator("#next").click();
    await mobile("story","ranking");
    await player.locator("#back").click();
    await mobile("story","dashboard");
    await story.locator('.kpis [data-metric="pooled_margin"]').click();
    await mobile("sql","dashboard");
    await margin.waitFor();
    await sql.waitFor();
    await player.locator("#next").click();
    await mobile("sql","ranking");
    await work.locator("#results tbody tr").first().filter({hasText:"Eastern Maine"}).waitFor();
    await player.locator("#back").click();
    await mobile("sql","dashboard");
    await margin.waitFor();
    // Returning to a split desktop must remember the last phone tab.
    await page.setViewportSize({width:1100,height:844});
    await page.locator('#homeModes [data-layout="both"][aria-pressed=true]').waitFor();
    await page.setViewportSize({width:390,height:844});
    await mobile("sql","dashboard");
    for (const target of [page,player,work]) {
      const overflow = await target.locator("html").evaluate(el=>el.scrollWidth-innerWidth);
      assert.ok(overflow<=1,edition+" narrow SQL view overflows by "+overflow+"px");
    }
    assert.deepEqual(errors,[]);
    console.log(edition+" datavibes smoke passed",lock.commit);
  } finally {
    release?.();
    await context.close();
  }
}

(async()=>{
  const browser = await chromium.launch({headless:true,executablePath:process.env.MOC_BROWSER || process.env.DV_BROWSER});
  try {
    await check(browser);
    await check(browser,undefined,true);
    if (process.env.MOC_SITE) await check(browser,process.env.MOC_SITE);
  } finally {
    await browser.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
