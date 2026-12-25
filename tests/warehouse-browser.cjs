// POA_RELEASE points to a verified Pages tree. POA_LIVE=1 runs a low-
// bandwidth smoke test against the deployed site. Use headless Chromium.
const {chromium} = require("playwright");
const {resolve, sep} = require("node:path");
const fs = require("node:fs");
const assert = require("node:assert/strict");
const base = "https://apf.fyi/poa-se/";
const live = process.env.POA_LIVE === "1";
const root = resolve(process.env.POA_RELEASE || ".");
const address = base+"site/catalog.html?mode=warehouse";
(async()=>{
  const browser = await chromium.launch({headless:true,executablePath:process.env.MOC_BROWSER || undefined});
  try {
    const page = await browser.newPage({viewport:{width:1366,height:850},serviceWorkers:"block",colorScheme:"light"});
    const requests=[], failures=[], sizes=[];
    if (live) page.on("requestfinished",req=>{
      sizes.push(req.sizes().then(s=>[req.url().split("/").at(-1),s.responseBodySize]).catch(()=>[req.url(),null]));
    });
    const text = sel=>page.locator(sel).innerText();
    const parts = ()=>requests.filter(u=>u.includes(".parquet"));
    let damage=false;
    page.setDefaultTimeout(70000);
    page.on("pageerror",e=>failures.push(e.message));
    page.on("request",req=>requests.push(req.url()));
    await page.route("**/*",route=>{
      const {url,method} = {url:route.request().url(),method:route.request().method()};
      if (!url.startsWith(base) || method!=="GET") {
        failures.push(url);
        return route.abort();
      }
      if (live) return route.continue();
      const name = decodeURIComponent(new URL(url).pathname.slice("/poa-se/".length)) || "index.html";
      const target = resolve(root,name);
      if (damage && name.endsWith(".parquet")) return route.fulfill({body:"incomplete"});
      if (!target.startsWith(root+sep) || !fs.existsSync(target)) {
        failures.push(url);
        return route.abort();
      }
      return route.fulfill({path:target});
    });
    const ready = async ()=>{
      await page.waitForFunction(()=>document.querySelector("#run")?.textContent==="Run" && !document.querySelector("#run").disabled);
      const result = await text("#results");
      if (!result) throw Error(await text("#metrics"));
      return result.replaceAll(",","");
    };
    const example = async key=>{
      await page.selectOption("#examples",key);
      return ready();
    };
    const sql = async value=>{
      await page.fill("#sql",value);
      await page.press("#sql","Control+Enter");
      return ready();
    };
    const fits = async ()=>{
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"Page overflow at "+page.viewportSize().width);
    };
    const shot = async file=>{
      if (process.env.MOC_SCREENSHOTS) await page.screenshot({path:resolve(process.env.MOC_SCREENSHOTS,file+".png"),fullPage:true});
    };
    // Analytics on a small screen should not download Parquet before a
    // query is requested. Then exercise an existing ranking bookmark in
    // isolation, so it cannot pass by reusing the dashboard’s downloads.
    await page.setViewportSize({width:1024,height:850});
    await page.goto(base);
    const pair=page.frameLocator("#presentation");
    await pair.frameLocator("#storyFrame").locator("#story.dashboard").waitFor();
    await pair.frameLocator("#catalogFrame").locator("#inspect table").waitFor({state:"attached"});
    assert.equal(await pair.locator("#catalogFrame").isVisible(),false);
    assert.equal(await page.locator(".launchpad").count(),0);
    await page.locator('#homeModes [data-layout="story"][aria-pressed=true]').waitFor();
    await pair.locator("#next").click();
    await pair.frameLocator("#storyFrame").locator("#story.ranking").waitFor();
    await pair.locator("#back:enabled").click();
    await pair.frameLocator("#storyFrame").locator("#story.dashboard").waitFor();
    assert.equal(await pair.locator("#catalogFrame").isVisible(),false);
    assert.equal(requests.filter(u=>u.includes("/duckdb/")).length,0);
    assert.equal(parts().length,0);
    await page.goto(address+"&from=financial&step=start&preview=published");
    const published = await ready();
    await page.setViewportSize({width:1366,height:850});
    assert.match(await page.inputValue("#sql"),/ORDER BY published_revenue DESC/i);
    assert.match(published,/Eastern Maine\s+2049507129[\s\S]*Maine Medical Center\s+1711879407/);
    assert.equal(await page.locator("#tree [data-table]").count(),53);
    assert.deepEqual(await page.locator("#tree summary span").allTextContents(),["20","11","5","4","13"]);
    const evidence=page.locator("#tree details").filter({hasText:"Medicare evidence"});
    assert.deepEqual((await evidence.locator("[data-table]").allTextContents()).sort(),
      ["medicare_enrollment","medicare_geography","quality_intervals","quality_national"]);
    const settings=page.locator("#tree details").filter({hasText:"Care settings"});
    assert.deepEqual((await settings.locator("[data-table]").allTextContents()).sort(),
      ["claims_psps","inpatient_geo","joint_activity","outpatient_geo","outpatient_provider"]);
    if (live) console.log("Homepage and first warehouse query · encoded bytes",await Promise.all(sizes));
    assert.equal(requests.filter(u=>u.includes("catalog-data.js")).length,0);
    assert.equal(parts().length,1);
    assert.match(parts()[0],/financial_ranking-/);
    await shot("warehouse-1366");
    await fits();
    // Browsing the medallion architecture changes labels, never physical
    // SQL names, draft text, or the result set. Bronze is a local archive.
    assert.equal(await text("header .brand"),"datavibes");
    assert.ok(await page.evaluate(async()=>{
      await document.fonts.ready;
      const face = selector=>getComputedStyle(document.querySelector(selector)).fontFamily.split(",")[0];
      return document.fonts.check('560 24px "DM Sans"') && document.fonts.check('400 14px "DM Mono"') &&
        getComputedStyle(document.querySelector("header .brand")).fontWeight==="560" &&
        face("header .brand")==='"DM Sans"' && face("#sql")==='"DM Mono"' && face("#paint")===face("#sql");
    }));
    const originalSQL = await page.inputValue("#sql");
    await page.click(".theme-toggle");
    assert.equal(await page.getAttribute("html","data-theme"),"dark");
    await page.click("#byLayer");
    assert.deepEqual(await page.locator("#tree summary span").allTextContents(),["Local archive","34","19"]);
    assert.equal(await page.locator("#tree .bronze [data-table]").count(),0);
    assert.equal(await page.locator("#tree [data-table]").count(),53);
    assert.equal(await text("#layerBadge"),"Gold");
    await shot("datavibes-dark");
    await page.click("#layerBadge");
    assert.match(await text("#inspect"),/Medallion architecture/);
    assert.equal(await text(".stages [aria-current] strong"),"Gold");
    await shot("datavibes-lineage");
    await page.press("body","Control+k");
    await page.fill("#lookup","financial_gold.sql");
    await page.press("#lookup","Enter");
    await page.locator("#workfiles[data-path='warehouse/financial_gold.sql']").waitFor();
    await shot("datavibes-files");
    await page.click("#searchAll");
    await page.fill("#lookup","financial_reports");
    await page.press("#lookup","Enter");
    assert.equal(await text("#layerBadge"),"Silver");
    assert.match(await text("#path"),/financial_reports/);
    await page.click("#byRelease");
    await page.click("[data-panel=editor]");
    assert.equal(await page.inputValue("#sql"),originalSQL);
    assert.equal(await ready(),published);
    assert.equal(parts().length,1);
    await page.click("#newQuery");
    assert.equal(await page.inputValue("#sql"),"");
    assert.match(await sql("SELECT 17 AS vibing"),/17/);
    assert.equal(parts().length,1);
    await page.click("#about");
    assert.match(await text("dialog[open]"),/editor from datavibes/);
    assert.equal(await page.locator("dialog[open] .credit a").getAttribute("href"),"https://apf.fyi/datavibes/");
    await page.keyboard.press("Escape");
    assert.match(await example("cells"),/1179340387[\s\S]*1179340387/);
    assert.match(parts().at(-1),/financial_cells-2022/);
    assert.equal(parts().length,2);
    assert.match(await example("totals"),/2024[\s\S]*4952481/);
    assert.match(await example("diagnoses"),/diagnosis[\s\S]*paid_per_stay_usd/);
    assert.match(parts().at(-1),/inpatient_service-2024/);
    assert.equal(parts().length,4);
    const n=parts().length;
    assert.match(await sql("SELECT SUM(discharges) FROM warehouse.inpatient_service WHERE year=2024;"),/4952481/);
    assert.equal(parts().length,n);
    assert.match(await sql("SELECT count(*) FROM information_schema.tables WHERE table_schema='warehouse'"),/\b53\b/);
    assert.match(await sql("SELECT count(*) FROM information_schema.columns WHERE table_schema='warehouse'"),/\b810\b/);
    // Facility services and professional submissions answer different questions.
    assert.match(await sql("SELECT SUM(units) FROM warehouse.joint_activity WHERE year=2024 AND geo_level='National' AND setting='OP'"),/317419/);
    assert.match(await sql("SELECT SUM(submitted) FROM warehouse.claims_psps WHERE year=2024 AND setting='ASC'"),/70455/);
    // Distinct national denominators and dates must survive in-browser queries.
    assert.match(await sql("SELECT sum(original_a) FROM warehouse.medicare_enrollment WHERE year=2024 AND geo_level='National'"),/403262596/);
    assert.match(await sql("SELECT beneficiaries FROM warehouse.medicare_geography WHERE year=2024 AND geo_level='National'"),/27732177/);
    assert.match(await sql("SELECT count(score), count(low_estimate) FROM warehouse.quality_intervals WHERE revision='2026-09-30' AND measure='COMP_HIP_KNEE'"),/1706\s+0\b/);
    assert.match(await sql("SELECT count(*) FROM warehouse.quality_national"),/\b76\b/);
    assert.match(await sql("SELECT count(*) FROM warehouse.quality_intervals"),/\b420974\b/);
    assert.match(await sql("SELECT 3; SELECT 4"),/one read-only/);
    assert.match(await sql("DELETE FROM warehouse.inpatient_service"),/read-only/);
    assert.match(await sql("SELECT * FROM read_csv('https://example.org/test')"),/disabled/);
    assert.match(await sql("-- café\nSELECT 'a;b' AS note, '010001' AS ccn; -- end"),/a;b[\s\S]*010001/);
    if (!live) {
      // Each direct year filter should mount a single additional partition.
      const before=parts().length;
      assert.match(await sql("SELECT discharges FROM warehouse.inpatient_geo WHERE year=2024 AND geo_level='National' AND drg='470'"),/64419/);
      assert.match(parts().at(-1),/inpatient_geo-2024/);
      assert.match(await sql("SELECT SUM(services) FROM warehouse.outpatient_geo WHERE year=2024 AND geo_level='National' AND service_level='APC-HCPCS' AND apc='5115' AND hcpcs IN ('27130','27447')"),/317419/);
      assert.match(parts().at(-1),/outpatient_geo-2024/);
      assert.match(await sql("SELECT SUM(services) FROM warehouse.outpatient_provider WHERE year=2024 AND apc='5115'"),/362845/);
      assert.match(parts().at(-1),/outpatient_provider-2024/);
      assert.equal(parts().length,before+3);
      assert.match(await sql("SELECT count(*) FROM warehouse.outpatient_geo WHERE year=2019 AND geo_level='National' AND hcpcs='27130' AND apc='5881' AND services IS NULL"),/\b1\b/);
      assert.match(await example("periods"),/2024\s+3044\s+1207/);
      assert.match(await example("hospitals"),/2022\s+17/);
      assert.match(await example("join"),/2024\s+1207/);
      assert.match(await sql("SELECT count(*) FROM warehouse.claims_origins_zip WHERE suppressed AND cases IS NULL"),/1009706/);
      assert.match(await sql("SELECT count(*) FROM warehouse.inpatient_provider WHERE medicare IS NULL"),/\b20\b/);
      assert.match(await sql("WITH totals AS (SELECT SUM(discharges) s FROM warehouse.inpatient_service) SELECT * FROM totals"),/76776238/);
      assert.match(await sql("SELECT count(*) FROM warehouse.inpatient_service WHERE year=2013 OR year=2024"),/353775/);
      assert.match(await sql("SELECT count(*) FROM warehouse.inpatient_service TABLESAMPLE 100% WHERE year=2024"),/145879/);
      assert.match(await sql("SELECT count(*) FROM warehouse.inpatient_service WHERE year=2024.0"),/145879/);
      // Both forms above need conservative full-table planning. A new
      // read of an older year must still find that partition in memory.
      const fullReads=parts().length;
      assert.match(await sql("SELECT count(*) FROM warehouse.inpatient_service WHERE year=2013"),/207896/);
      assert.equal(parts().length,fullReads);
      assert.match(await sql("SELECT COUNT(*) FROM warehouse.claims_legacy_service WHERE fiscal_year=2011"),/163065/);
      assert.match(parts().at(-1),/claims_legacy_service-2011/);
      // Every production table must bind with the pinned engine, including
      // dates, wide decimals, and sparse tables outside the starter queries.
      const manifest = JSON.parse(fs.readFileSync(resolve(root,"site/warehouse/manifest.json")));
      assert.equal(manifest.tables.reduce((n,t)=>n+t.count,0),12441675);
      for (const t of manifest.tables) {
        const count = await sql("SELECT count(*) AS records FROM warehouse."+t.name);
        assert.equal(Number(count.split(/\s/).at(-1)),t.count,t.name+" returned "+count);
        const row = await sql("SELECT * FROM warehouse."+t.name+" LIMIT 1");
        assert.ok(row.includes(t.columns[0][0]),t.name+" "+row.slice(0,150));
      }
      assert.equal(new Set(parts()).size,112);
      console.log("All 53 tables read. Counts, partitions, joins, and NULL controls agree.");
      damage=true;
      assert.match(await example("maine"),/verification failed/i);
      damage=false;
      assert.match(await example("maine"),/1179340386/);
      await page.fill("#sql","SELECT sum(sin(i)) FROM range(10000000000) x(i)");
      await page.click("#run");
      await page.locator("#run.stop").click({timeout:5000});
      assert.match(await text("#metrics"),/Stopped/);
      assert.match(await sql("SELECT 123 AS restarted"),/123/);
    }
    const before = requests.length;
    await page.goto(address+"&panel=columns");
    await page.locator("#inspect table").waitFor();
    assert.equal(await page.getAttribute(".theme-toggle","aria-pressed"),"true");
    assert.equal(requests.slice(before).filter(u=>/\.parquet|duckdb\//.test(u)).length,0);
    for (const width of [1024,820,768,390,320]) {
      await page.setViewportSize({width,height:850});
      await fits();
    }
    await page.setViewportSize({width:390,height:844});
    await page.click("#browse");
    await page.fill("#find","fiscal_status");
    await page.click('[data-table="warehouse.inpatient_finance"]');
    await page.click('[data-panel="lineage"]');
    await page.getByRole("button",{name:"warehouse.inpatient_service",exact:true}).click();
    assert.match(await text("#inspect h2"),/inpatient_service/);
    await fits();
    await page.click('[data-panel="sample"]');
    assert.match(await text("#inspect"),/010001/);
    await page.click("#queryTable");
    assert.match(await ready(),/2024/);
    assert.match(await page.inputValue("#sql"),/WHERE year = 2024/);
    await fits();
    await shot("warehouse-390");
    await page.click(".theme-toggle");
    assert.equal(await page.getAttribute("html","data-theme"),"light");
    // A direct catalog visit still compares the two sources in state order.
    await page.goto(base+"site/catalog.html");
    assert.match(await ready(),/Maine Medical Center[\s\S]*179537098[\s\S]*1179340386/);
    assert.equal(await page.locator("#tree [data-table]").count(),53);
    assert.equal(requests.filter(u=>/catalog-data\.js|catalog-engine\.js|sql-wasm-inline|offline-metrics/.test(u)).length,0);
    if (live) console.log("Parquet requests · encoded bytes",(await Promise.all(sizes)).filter(([n])=>n.endsWith(".parquet")));
    assert.deepEqual(failures,[]);
    console.log(live?"Live":"Staged","warehouse starter queries, bounded access, browsing, and mobile checks passed.");
  } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
