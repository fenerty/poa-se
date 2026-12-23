// Run against a staged Pages tree (POA_RELEASE), live Pages (POA_LIVE=1),
// or an extracted ZIP (MOC_SITE). No warehouse server is required.
const {chromium} = require("playwright");
const {resolve,sep} = require("node:path");
const {pathToFileURL} = require("node:url");
const assert = require("node:assert/strict");
const root = process.env.POA_RELEASE && resolve(process.env.POA_RELEASE);
const live = process.env.POA_LIVE==="1";
const url = root || live ? "https://apf.fyi/poa-se/" :
  pathToFileURL(resolve(process.env.MOC_SITE || "site","financial.html")).href;

(async()=>{
  const browser = await chromium.launch({headless:true,executablePath:process.env.MOC_BROWSER});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:900},colorScheme:"light"});
    const errors=[],requests=[];
    page.setDefaultTimeout(live?60000:15000);
    page.on("pageerror",e=>errors.push(e.message));
    page.on("request",req=>requests.push(req.url()));
    if (!live) await page.route(/^https?:/,r=>{
      const href=r.request().url();
      if (root && href.startsWith(url)) {
        const path=resolve(root,new URL(href).pathname.slice("/poa-se/".length)||"index.html");
        if (path.startsWith(root+sep)) return r.fulfill({path});
      }
      errors.push(href);
      return r.abort();
    });
    const shot = async name=>{
      if (process.env.MOC_SCREENSHOTS) await page.screenshot({path:resolve(process.env.MOC_SCREENSHOTS,name+".png")});
    };
    const el = selector=>page.locator(selector);
    const story = selector=>page.frameLocator("#storyFrame").locator(selector);
    const work = selector=>page.frameLocator("#catalogFrame").locator(selector);
    const chapter = step=>story("#story."+step).waitFor();
    const next = async step=>{ await page.click("#next"); if (step) await chapter(step); };
    const result = async text=>{
      await work("#results tbody tr").first().filter({hasText:text}).waitFor();
      await work("#run:not(.stop):enabled").waitFor();
    };
    const fits = async()=>{
      for (const frame of page.frames()) {
        const delta = await frame.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
        assert.ok(delta<=1,frame.url()+" overflows by "+delta+"px");
      }
    };
    await page.goto(url);
    await page.click(".pairedRoute");
    await chapter("dashboard");
    await shot("pair-initial");
    await result(/^1(?:\.0+)?$/);
    await story('.metric[aria-current][data-metric="pooled_margin"]').waitFor();
    assert.ok(await work("dialog a[href]").evaluateAll(links=>
      links.length>0 && links.every(link=>link.target==="_blank" && link.relList.contains("noopener"))));
    await fits();
    await shot("pair-desktop");
    const original = await work("#sql").inputValue();
    assert.match(original,/pooled_margin|margin_pct/);
    await story('.kpis [data-metric="revenue"]').click();
    await result(/6,783,996,949/);
    await story('.metric[aria-current][data-metric="revenue"]').waitFor();
    const draft="SELECT 99 AS untouched";
    await work("#sql").fill(draft);
    await work("#expandCatalog").click();
    await el("#reading").waitFor({state:"hidden"});
    await work("#expandCatalog").click();
    await chapter("dashboard");
    await page.click("#expandStory");
    await el("#catalogFrame").waitFor({state:"hidden"});
    await page.click("#expandStory");
    assert.equal(await work("#sql").inputValue(),draft);
    await page.click(".theme-toggle");
    await work('html[data-theme="dark"]').waitFor();
    await story('html[data-theme="dark"]').waitFor();
    await next("ranking");
    await result(/Eastern Maine/);
    await shot("pair-ranking");
    await next();
    await result(/Maine Medical Center/);
    await page.click("#back");
    await chapter("dashboard");
    await result(/^1(?:\.0+)?$/);
    await story('.kpis [data-metric="revenue"]').click();
    await work("#context").filter({hasText:/Draft restored/}).waitFor();
    assert.equal(await work("#sql").inputValue(),draft);
    assert.equal(await work("#results td").count(),0);
    await next("ranking");
    await result(/Maine Medical Center/);
    await next("filing");
    await result(/1,179,340,387/);
    await story("summary").filter({hasText:"Run the same check in dbt"}).click();
    await story("a[data-panel=dbt]").click();
    await work('#workfiles[data-path="dbt/tests/maine_worksheet.sql"]').waitFor();
    await next("decision");
    await result(/19\.83/);
    await next("lineage");
    await result(/2,049,507,129/);
    await next("further");
    for (const [step,file] of [["research","financial_research"],["california","financial_gold"]]) {
      await story('a[href="#'+step+'"]').click();
      await chapter(step);
      await work('#workfiles[data-path="warehouse/'+file+'.sql"]').waitFor();
      await page.click("#back");
      await chapter("further");
    }
    await next("coverage");
    await work("#results th").filter({hasText:"discharges"}).first().waitFor();
    await next("mix");
    await work('#workfiles[data-path="warehouse/inpatient_history.sql"]').waitFor();
    await next();
    await el("#next").filter({hasText:"Explore hospital records"}).waitFor();
    await next("hospital");
    await result(/200033/);
    await story("#find").fill("200009");
    await result(/200009/);
    await story("#find").fill("no such hospital here");
    await work('#workfiles[data-path="warehouse/inpatient_history.sql"]').waitFor();
    await next("payment");
    await work('#workfiles[data-path="warehouse/claims_payment.sql"]').waitFor();
    await next("lineage");
    const provider = await story("[data-hospital][data-year]").getAttribute("data-hospital");
    await result(new RegExp(provider));
    await next("research");
    await result(/70,5/);
    console.log("Desktop pairing, drafts, expansion, source changes, dbt, and Medicare transition passed.");

    // New mobile visits should reach the story without an engine download.
    await page.setViewportSize({width:390,height:844});
    const boundary=requests.length;
    await page.goto(new URL("paired.html",root||live ? url+"site/" : url).href);
    await chapter("dashboard");
    await el("#next").filter({hasText:"View SQL"}).waitFor();
    assert.equal(await el("#catalogFrame").isVisible(),false);
    assert.equal(requests.slice(boundary).filter(s=>s.includes(".parquet")).length,0);
    await shot("pair-phone");
    await next();
    await result(/^1(?:\.0+)?$/);
    await shot("pair-phone-sql");
    await next("ranking");
    await page.click("#back");
    await el("#catalogFrame").waitFor();
    await page.click("#back");
    await chapter("dashboard");
    for (const width of [320,390,768,1099,1100,1280]) {
      await page.setViewportSize({width,height:760});
      await page.click('[data-mode="story"]');
      await fits();
      await page.click('[data-mode="sql"]');
      await fits();
      await page.click('[data-mode="both"]');
      await fits();
    }
    assert.deepEqual(errors,[]);
    console.log("Alternate order, backtracking, and layout controls passed on six widths.");
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
