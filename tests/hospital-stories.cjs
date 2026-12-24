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
    page.setDefaultTimeout(live?60000:30000);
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
    const site = live || root ? url+"site/" : new URL(".",url).href;
    const story = q=>page.frameLocator("#storyFrame").locator(q);
    const work = q=>page.frameLocator("#catalogFrame").locator(q);
    const view = async name=>{
      await page.goto(site+"paired.html?demo="+name+"&v=rosters2");
      await story(".hs").waitFor();
    };
    const press = async (key,value)=>{
      const button=story('[data-choice="'+key+'"][value="'+value+'"][aria-pressed]');
      await button.click();
      assert.equal(await button.getAttribute("aria-pressed"),"true");
    };
    const fits = async()=>{
      const overflow=await story(".hs").evaluate(el=>Math.max(el.scrollWidth-el.clientWidth,
        document.documentElement.scrollWidth-window.innerWidth));
      assert.ok(overflow<=1,"Investigation overflows by "+overflow+"px");
    };
    // An edition can show the same rounded dollar figure in more than one
    // field. Check both the originating model and the comparison badge.
    const matches = async (file,selector="[data-study-primary]")=>{
      await fits();
      if (!root && !live) return work('#workfiles[data-path="warehouse/'+file+'.sql"]').waitFor();
      const figure=story(".hs "+selector).first();
      const label=await figure.innerText();
      try {
        await work('#metricCheck[data-state="match"]').filter({hasText:label}).waitFor();
        await work("#run:not(.stop):enabled").waitFor();
        const column=await figure.getAttribute("data-metric");
        assert.ok((await work("#results thead").innerText()).includes(column),column);
      } catch(e) {
        throw Error([file,selector,label,await work("#metricCheck").textContent(),await work("#results").innerText(),...errors,e.message].join(" / "));
      }
    };
    const drill=async (file,metric)=>{
      if (!root && !live) return;
      const q='[data-metric="'+metric+'"]';
      await story(q).first().click();
      await matches(file,q);
    };
    await view("bayonne");
    assert.equal(await story("#bayDrg option").count(),60);
    for (const [index,rank] of ["1st","497th","820th"].entries()) {
      if (index) await press("bayMeasure",index);
      assert.equal(await story(".hsRank strong").innerText(),rank);
      await matches("bayonne");
      if (index) {
        assert.match(await story(".hsRank").innerText(),/top half in all 23/);
        await drill("bayonne",index===1?"high_total":"high_medicare");
      }
    }
    await story("#bayDrg").selectOption("69");
    await matches("bayonne");
    await story(".hs details summary").click();
    await drill("bayonne","times_medicare");
    await drill("bayonne","patient_service_income");
    await drill("bayonne","mean_ratio");
    await page.locator("#chapters").selectOption("financial.dashboard");
    await story("#story.dashboard").waitFor();
    await page.locator("#chapters").selectOption("claims.coverage");
    await story("#story.coverage").waitFor();
    await page.locator("#chapters").selectOption("claims.bayonne");
    assert.equal(await story("#bayDrg").inputValue(),"69");
    await story(".hsMore").click();
    assert.equal(await story(".hsYears button").count(),12);
    await matches("bayonne");
    await press("bayYear",2014);
    await matches("bayonne");
    await story(".hsMore").click();
    // Start on the paper's named roster. Texas General remains visible
    // in the list but has no rows in this specific public claims file.
    const compare = async (gap,coverage)=>{
      assert.ok((await story(".hsNational").innerText()).includes(gap),gap);
      assert.ok((await story(".hsCoverage").innerText()).includes(coverage),coverage);
      await matches("markup_study");
    };
    const published="49 hospitals · 125,558 stays", independent="50 hospitals · 127,080 stays";
    await compare("+72.16%",published);
    await story(".hs summary").filter({hasText:"Which hospitals changed?"}).click();
    assert.equal(await story(".hsRoster").first().locator("tbody tr").count(),4);
    await story(".hs summary").filter({hasText:"publication order"}).click();
    const rows=story(".hsRoster").last().locator("tbody tr");
    assert.equal(await rows.count(),50);
    assert.match(await rows.nth(10).innerText(),/670083.*Unknown/s);
    assert.match(await rows.last().innerText(),/450596.*51.*608/s);
    await press("markupMeasure",1);
    await compare("−3.03%",published);
    await press("markupMode",1);
    await compare("−16.05%",published);
    await press("markupMeasure",2);
    await compare("−14.97%",published);
    await press("markupMode",0);
    await compare("−2.92%",published);
    await press("markupRoster",1);
    await compare("−2.76%",independent);
    await press("markupMeasure",0);
    await compare("+72.21%",independent);
    await press("markupMeasure",1);
    await compare("−2.91%",independent);
    await press("markupMode",1);
    await compare("−15.82%",independent);
    await press("markupMeasure",2);
    await compare("−14.75%",independent);
    await page.locator("#next").click();
    await story(".hsCurve").waitFor();
    await matches("hospital_income");
    await press("incomeExact",1);
    assert.match(await story(".hsCurve").innerText(),/896/);
    await matches("hospital_income");
    await press("incomeExact",0);
    await story(".hsMore").click();
    assert.match(await story(".hsHighlight").innerText(),/375 of 860/);
    await matches("hospital_income");
    for (const year of [2017,2018,2019,2020]) {
      await press("incomeYear",year);
      await matches("hospital_income");
    }
    await story(".hsMore").click();
    assert.equal(await story("#incomeProvider option").count(),375);
    await matches("hospital_income");
    await drill("hospital_income","prior_stays");
    await drill("hospital_income","funding_at_least_increase");
    for (const [id,reason] of [["30014","differs"],["30092","no recorded amount"],["330094","nonpositive"]]) {
      await story("#incomeProvider").selectOption(id);
      assert.ok((await story(".hs").innerText()).includes(reason));
      await matches("hospital_income");
    }
    await press("incomeExact",1);
    assert.equal(await story("#incomeProvider option").count(),301);
    await page.locator("#back").click();
    await story(".hsNational").waitFor();
    assert.match(await story(".hsNational").innerText(),/−14\.75%/);
    await view("markup");
    await story(".hsNational").waitFor();
    await matches("markup_study");
    // Standalone links used by the ZIP and "open in new tab" must name
    // the actual released file, even without a paired postMessage.
    const href=await story('details a[data-model="roster"]').getAttribute("href");
    await page.goto(new URL(href,site).href);
    await page.locator('#workfiles[data-path="pipeline/markup_study.py"]').waitFor();
    await view("income");
    await story(".hsCurve").waitFor();
    await page.emulateMedia({colorScheme:"dark",reducedMotion:"reduce"});
    for (const width of [390,320]) {
      await page.setViewportSize({width,height:780});
      for (const chapter of ["income","bayonne"]) {
        await page.locator("#chapters").selectOption("claims."+chapter);
        await story("#story."+chapter).waitFor();
        for (let i=0;i<3;i++) {
          await press(chapter==="bayonne"?"bayView":"incomeView",i);
          await fits();
          await shot(chapter+"-"+width+"-"+i);
          if (chapter==="bayonne" && i===2) {
            await story(".hs summary").filter({hasText:"Which hospitals changed?"}).click();
            await story(".hs summary").filter({hasText:"publication order"}).click();
            await fits();
          }
        }
      }
    }
    assert.deepEqual(errors,[]);
    if (!root && !live) assert.ok(!requests.some(u=>/^https?:/.test(u)));
    console.log("Verified both hospital studies, national weights, source links, SQL or offline evidence, resume, and phone layouts.");
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
