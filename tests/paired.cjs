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
    let player=page.frameLocator("#presentation");
    const el = selector=>player.locator(selector);
    const story = selector=>player.frameLocator("#storyFrame").locator(selector);
    const work = selector=>player.frameLocator("#catalogFrame").locator(selector);
    const chapter = step=>story("#story."+step).waitFor();
    const next = async step=>{ await el("#next").click(); if (step) await chapter(step); };
    // Both source documents use #research. A picker changes immediately,
    // so wait for the chapter's own label after its frame has rendered.
    const investigation = async (value,number,title)=>{
      await el("#next").filter({hasText:title}).waitFor();
      await el('#chapters option:checked[value="'+value+'"]').waitFor({state:"attached"});
      assert.ok((await el("#status").innerText()).endsWith("0"+number+" / 06"));
      assert.equal(await el("#next").innerText(),title+" →");
      assert.equal(await el('.topics [aria-current]').getAttribute("data-topic"),"claims.research");
      await fits();
    };
    const result = async text=>{
      await work("#results tbody tr").first().filter({hasText:text}).waitFor();
      await work("#run:not(.stop):enabled").waitFor();
    };
    const openDashboardSQL = async snapshot=>{
      await work('#maineJob[data-state="recorded"]').waitFor();
      if (snapshot) await shot(snapshot);
      await work("#sqlTab").click();
      await result(/^1(?:\.0+)?$/);
    };
    const fits = async()=>{
      for (const frame of page.frames()) {
        const delta = await frame.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
        assert.ok(delta<=1,frame.url()+" overflows by "+delta+"px");
      }
    };
    const checkSwitcher = async selector=>{
      const buttons=page.locator(selector+" button:visible");
      assert.deepEqual((await buttons.allTextContents()).map(text=>text.trim()),
        page.viewportSize().width<1100 ? ["Analytics","Engineering"] : ["Analytics","Side by side","Engineering"]);
      // Page width alone misses truncated text and a center button that wraps.
      assert.ok(await buttons.evaluateAll(nodes=>nodes.every(button=>{
        const text=document.createRange();
        text.selectNodeContents(button.lastChild); // Ignore the decorative split-view icon.
        const lines=new Set(Array.from(text.getClientRects(),r=>Math.round(r.top)));
        return lines.size===1 && button.scrollWidth<=button.clientWidth+1;
      })), "View names should fit in one row at "+page.viewportSize().width+"px");
    };
    // The homepage and standalone presentation expose the same controls
    // in different documents. Check both the button state and the actual panes.
    const viewButton = view=>player===page ? '.modes [data-mode="'+view+'"]' : '#homeModes [data-layout="'+view+'"]';
    const checkPane = async view=>{
      await page.locator(viewButton(view)+'[aria-pressed="true"]').waitFor();
      const buttons=page.locator((player===page ? ".modes" : "#homeModes")+" button:visible");
      assert.ok(await buttons.evaluateAll((nodes,selected)=>nodes.every(button=>
        button.getAttribute("aria-pressed")===String((button.dataset.mode || button.dataset.layout)===selected)),view));
      await el("#reading").waitFor({state:view==="sql" ? "hidden" : "visible"});
      await el("#catalogFrame").waitFor({state:view==="story" ? "hidden" : "visible"});
      if (page.viewportSize().width<1100) {
        assert.doesNotMatch(await el("#next").innerText(),/View (SQL|source)/i);
        assert.doesNotMatch(await el("#back").innerText(),/Analytics/i);
      }
    };
    const selectPane = async view=>{
      await page.locator(viewButton(view)).click();
      await checkPane(view);
    };
    const yearLabelsFit = async()=>{
      const labels=await story(".yearPlot button span").evaluateAll(nodes=>nodes.map(node=>{
        const box=node.getBoundingClientRect();
        const text=document.createRange();
        text.selectNodeContents(node);
        const lines=new Set(Array.from(text.getClientRects(),r=>Math.round(r.top)));
        return {left:box.left,right:box.right,lines:lines.size};
      }));
      assert.equal(labels.length,12);
      assert.ok(labels.every((label,i)=>label.lines===1 && (!i || label.left>=labels[i-1].right)),
        "Calendar labels should fit side by side on one line");
    };
    await page.goto(url);
    await page.locator("#overview").waitFor();
    assert.equal(await page.title(),"Present on Admission: Standard Error");
    // Reusing paired.html?embed=1 from a previous edition put the old
    // datavibes pane under a newly loaded analysis heading. Each HTML
    // request in the player needs the same cache key as its controller.
    const revision=await page.locator('script[src^="financial.js"]').evaluate(script=>
      new URL(script.src).searchParams.get("v"));
    assert.ok(revision);
    const checkRevision=href=>assert.equal(new URL(href).searchParams.get("v"),revision,href);
    checkRevision(await page.locator("#presentation").getAttribute("src"));
    assert.equal(await page.locator("header .byline").getAttribute("href"),"https://apf.fyi/");
    assert.equal(await page.locator("#overview h1").innerText(),"Can we trust the data?");
    assert.equal(await page.locator(".analysisIntro .intro").innerText(),
      "The math in the CMS file checks out.\nSo why do the records disagree?");
    assert.match(await page.locator("#stackSummary").innerText(),root || live ? /Run the Maine job/ : /Inspect the Maine job/);
    assert.equal(await page.locator("#overview a").count(),0);
    await chapter("dashboard");
    await openDashboardSQL("pair-initial");
    await story('.metric[aria-current][data-metric="pooled_margin"]').waitFor();
    assert.ok(await page.locator("#stackGuide a[href]").evaluateAll(links=>
      links.length>0 && links.every(link=>link.target==="_blank" && link.relList.contains("noopener"))));
    await fits();
    await work('#metricCheck[data-state="match"]').filter({hasText:"+1.00%"}).waitFor();
    await page.evaluate(()=>document.fonts.ready.then(()=>true));
    for (const [width,height] of [[1100,675],[1280,720],[1907,1000],[1920,1050],[2560,1440],[1440,900]]) {
      await page.setViewportSize({width,height});
      const catalog = await el("#catalogFrame").boundingBox(), analysis = await el("#reading").boundingBox();
      const question=await page.locator("#overview h1").boundingBox();
      const logo=await page.locator(".stackIntro h2").boundingBox();
      assert.ok(analysis.x+analysis.width<=catalog.x && catalog.width>analysis.width);
      for (const [caption,frame] of [[question,analysis],[logo,catalog]]) {
        const offset=caption.x+caption.width/2-frame.x-frame.width/2;
        assert.ok(Math.abs(offset)<1,"Introduction should center on its pane");
      }
      const trace=await page.locator(".introTrace").boundingBox();
      assert.ok(trace.x>=question.x+question.width && trace.x+trace.width<=logo.x);
      const leftCopy=await page.locator(".analysisIntro .intro").boundingBox();
      const rightCopy=await page.locator("#stackSummary").boundingBox();
      const lines=await page.locator(".analysisIntro .intro,#stackSummary").evaluateAll(nodes=>
        nodes.map(n=>Math.round(n.getBoundingClientRect().height/parseFloat(getComputedStyle(n).lineHeight))));
      assert.deepEqual(lines,[2,2],"Both introductions should wrap to two lines at "+width+"px");
      assert.ok(Math.abs(leftCopy.y-rightCopy.y)<1,"Align the first lines across both panes");
      assert.ok(trace.x>=leftCopy.x+leftCopy.width+10 && trace.x+trace.width+10<=rightCopy.x);
      assert.ok(trace.y<=leftCopy.y && trace.y+trace.height>=leftCopy.y+leftCopy.height);
      assert.equal(await page.locator(".introTrace .plate").count(),3);
      const lane=await page.locator(".introFlow").boundingBox();
      const leftLink=await page.locator("#readMargin").boundingBox();
      const rightLink=await page.locator("#compareStack").boundingBox();
      assert.ok(lane.x>leftLink.x+leftLink.width && lane.x+lane.width<rightLink.x);
      assert.deepEqual(await page.locator(".introTrace .scan,.introFlow .packet").evaluateAll(nodes=>
        nodes.map(n=>getComputedStyle(n).animationIterationCount)),["infinite","infinite"]);
      assert.ok(await page.locator("#overview").evaluate(n=>n.scrollHeight<=n.clientHeight+1));
    }
    assert.deepEqual(await page.locator("#homeModes button").evaluateAll(buttons=>buttons.map(b=>b.dataset.layout)),
      ["story","both","sql"]);
    await checkSwitcher("#homeModes");
    assert.doesNotMatch(await el(".titlebar").innerText(),/Dashboard/);
    assert.equal(await el(".titlebar [data-topic]").count(),3);
    const initialNav = await el("#next").boundingBox();
    await shot("pair-desktop");
    if (root || live) {
      await work("#queryDetails").click();
      const inputText=await work("#inputFiles").textContent();
      assert.match(inputText,/financial_reports/);
      assert.match(inputText,/financial_pairs/);
      assert.match(inputText,/86,212/);
      assert.doesNotMatch(inputText,/financial_dashboard/);
      await work("#inputFiles summary").first().click();
      await shot("pair-query");
      await work('#queryGuide button').click();
      // The profiler runs only on request. Reuse the two loaded inputs and
      // leave the original result and dashboard comparison untouched.
      const before=requests.filter(s=>s.includes(".parquet")).length;
      const statement=await work("#sql").inputValue();
      await work("#queryPlan").click();
      await work("#planGuide[open] #planTree [data-operator='HASH_JOIN']").click();
      assert.match(await work("#planDetail").innerText(),/Operator time/);
      const scans=work("#planTree [data-operator='READ_PARQUET']");
      assert.equal(await scans.count(),2);
      await scans.first().click();
      assert.match(await work("#planDetail").innerText(),/Rows scanned/);
      await work("#planSummary button").click();
      await shot("pair-plan");
      await work("#closePlan").click();
      assert.equal(await work("#sql").inputValue(),statement);
      assert.equal(requests.filter(s=>s.includes(".parquet")).length,before);
      await work('#metricCheck[data-state="match"]').waitFor();
    } else {
      assert.equal(await work("#queryDetails").isVisible(),false);
      assert.equal(await work("#queryPlan").isVisible(),false);
    }
    // The two introductions share the full viewport. An iframe dialog
    // could look centered within its pane and still fail these checks.
    for (const [trigger,id] of [["#readMargin","#marginGuide"],["#compareStack","#stackGuide"]]) {
      await page.click(trigger);
      const modal=page.locator(id+"[open]");
      const box=await modal.boundingBox();
      const {width,height}=page.viewportSize();
      assert.ok(Math.abs(box.x+box.width/2-width/2)<2 && Math.abs(box.y+box.height/2-height/2)<2);
      assert.ok(await modal.evaluate(node=>node.matches(":modal") && node.scrollWidth<=node.clientWidth));
      await page.keyboard.press("Escape");
      await page.locator(trigger+":focus").waitFor();
      await chapter("dashboard");
    }
    await work("#about").click();
    await page.locator("#stackGuide[open]").waitFor();
    assert.match(await page.locator("#stackGuide").innerText(),/Unity Catalog/);
    assert.match(await page.locator("#stackSession").innerText(),root || live ? /DuckDB-Wasm/ : /SQLite/);
    const originalSQL=await work("#sql").inputValue();
    for (const [cloud,detail] of [["snowflake",/Snowsight/],["google",/BigQuery/],["databricks",/Unity Catalog/]]) {
      await page.locator('[data-cloud="'+cloud+'"]').click();
      assert.equal(await page.locator('.stackMap td:visible').count(),8);
      assert.match(await page.locator(".stackMap").innerText(),detail);
      assert.equal(await page.locator('[data-cloud="'+cloud+'"]').getAttribute("aria-pressed"),"true");
      assert.equal(await work("#sql").inputValue(),originalSQL);
    }
    await page.locator('#stackGuide form button').click();
    await page.click("#toggleIntro");
    await page.locator("#overview").waitFor({state:"hidden"});
    assert.ok(Math.abs((await el("#next").boundingBox()).y-initialNav.y)<1);
    await page.click("#toggleIntro");
    const original = await work("#sql").inputValue();
    assert.match(original,/pooled_margin|margin_pct/);
    await story('.kpis [data-metric="revenue"]').click();
    await result(/6,783,996,949/);
    await story('.metric[aria-current][data-metric="revenue"]').waitFor();
    const draft="SELECT 99 AS untouched";
    await work('#metricCheck[data-state="match"]').filter({hasText:"$6.784B"}).waitFor();
    await work("#sql").fill(draft);
    if (root||live) assert.ok(await work("#queryPlan").isDisabled());
    assert.equal(await work("#metricCheck").getAttribute("data-state"),null);
    assert.equal(await work("#queryDetails").isVisible(),false);
    await work("#expandCatalog").click();
    await el("#reading").waitFor({state:"hidden"});
    await page.locator('#homeModes [data-layout="sql"][aria-pressed="true"]').waitFor();
    await page.locator('#overview').waitFor({state:"hidden"});
    await work("#expandCatalog").click();
    await chapter("dashboard");
    assert.equal(await el("#expandStory").getAttribute("aria-label"),"Expand analytics");
    await el("#expandStory").click();
    await el("#catalogFrame").waitFor({state:"hidden"});
    assert.equal(await el("#expandStory").getAttribute("aria-label"),"Restore both views");
    await el("#expandStory").click();
    assert.equal(await work("#sql").inputValue(),draft);
    await page.click(".theme-toggle");
    await work('html[data-theme="dark"]').waitFor();
    await story('html[data-theme="dark"]').waitFor();
    await next("ranking");
    await result(/Eastern Maine/);
    await shot("pair-ranking");
    await next();
    await result(/Maine Medical Center/);
    await el("#back").click();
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
    const treatment=i=>story('[data-set="scenario"][value="'+i+'"]');
    const positions=()=>treatment(0).boundingBox();
    const firstPosition=await positions();
    await shot("pair-simulator");
    for (const [i,city,margin,amount,total] of [
      [0,"Bangor","+1.00%","2,049,507,129","16 of 17"],
      [2,"Portland","−19.40%","NULL","16 of 16"],
      [1,"Portland","−19.83%","870,166,742","17 of 17"]
    ]) {
      await treatment(i).click();
      assert.ok(Math.abs((await positions()).y-firstPosition.y)<1);
      assert.ok((await story(".race li").first().innerText()).includes(city));
      assert.equal(await story(".impactValue .metric").innerText(),margin);
      assert.equal(await story('[data-metric="service_losses"]').innerText(),total);
      await work('#metricCheck[data-state="match"]').filter({hasText:margin}).waitFor();
      if (root||live) {
        const cells=await work("#results tbody td").allTextContents();
        assert.equal(cells[3],amount);
        assert.deepEqual(cells.slice(4),i===2 ? ["9","16"] : ["10","17"]);
      }
    }
    await story('.race [data-rank-id="800403"] .metric').click();
    await result(/870,166,742/);
    assert.deepEqual(await work("#results tbody td").allTextContents(),["870,166,742","Eastern Maine","2","1"]);
    // Churn during a run must ultimately show the last visible scenario.
    for (const choice of [0,2,0,1]) await treatment(choice).click();
    await work('#metricCheck[data-state="match"]').filter({hasText:"−19.83%"}).waitFor();
    await fits();
    await next("lineage");
    await result(/2,049,507,129/);
    await story(".ft-play").click();
    await story(".filing-trace[data-layer='1']").waitFor();
    await story(".ft-play").click();
    assert.equal(await story(".ft-play").innerText(),"Resume");
    assert.match(await story("#ft-1").innerText(),/7,399,694/);
    await shot("pair-trace");
    await story(".ft-play").click();
    await story(".filing-trace[data-layer='2']").waitFor();
    assert.match(await story("#ft-2").innerText(),/6,783,996,949/);
    await story("#report").selectOption("791705");
    await story('[data-set=layer][value="1"]').click();
    assert.match(await story("#ft-1").innerText(),/withhold the worksheet link/);
    assert.equal(await story(".ft-check").count(),0);
    await fits();
    await next("further");
    assert.equal(await el("#chapters option:checked").textContent(),"Medicare preview");
    for (const [step,file] of [["research","financial_research"],["california","financial_gold"]]) {
      await story('a[href="#'+step+'"]').click();
      await chapter(step);
      await work('#workfiles[data-path="warehouse/'+file+'.sql"]').waitFor();
      await el("#back").click();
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
    await investigation("claims.research",1,"Bayonne billing");
    // Verify the actual SQL in each edition, in addition to the instant
    // chart. The signed estimate can reverse in the smaller matched set.
    const matchesStudy = async (total,label)=>{
      await result(total);
      await work('#metricCheck[data-state="match"]').filter({hasText:label}).waitFor();
    };
    await matchesStudy(/70,516,410/,"$70.5 million");
    const initialExamples = await work("#examples option").count();
    await story('[data-metric="low_mean"]').click();
    await matchesStudy(/13,289/,"$13,289.37");
    await story("#paperReset").click();
    await matchesStudy(/70,516,410/,"$70.5 million");
    await story('[data-choice="weighting"][value="1"]').click();
    await matchesStudy(/57,180,405/,"$57.2 million");
    await story("#study-options summary").click();
    await story("#studyMatched").click();
    await matchesStudy(/4,597,658/,"$4.6 million");
    assert.equal(await story("#volumeLimit").inputValue(),"100");
    assert.match(await story("#studySelection").innerText(),/\+\$610\.14/);
    await story("#studyStress").click();
    await matchesStudy(/3,234,892/,"−$3.2 million");
    assert.equal(await story("#volumeLimit").inputValue(),"225");
    assert.match(await story("#studyInterpretation").innerText(),/428 of 2,702/);
    assert.match(await story("#studySelection").innerText(),/after seeing the reversal/);
    assert.match(await story(".moved").innerText(),/101–225[\s\S]*18,580[\s\S]*11,922\.93/);
    await story('[data-metric="common_gap"]').click();
    await matchesStudy(/86\.67/,"−$86.67");
    await story('[data-metric="same_mix"]').click();
    await matchesStudy(/108\.07/,"+$108.07");
    assert.equal(await work("#results tbody tr td").first().innerText(),"108.07");
    await fits();
    await story('[data-metric="low_mean"]').click();
    await matchesStudy(/12,179/,"$12,179.08");
    await story("#volumeLimit").fill("164");
    await matchesStudy(/17,421/,"$17,421");
    await story("#volumeLimit").press("End");
    await matchesStudy(/6,486,200/,"−$6.5 million");
    assert.equal(await work("#examples option").count(),initialExamples);
    // An edited query must outlive subsequent slider changes.
    const replayDraft = (await work("#sql").inputValue())+"\n-- my study";
    await work("#sql").fill(replayDraft);
    await story("#volumeLimit").fill("225");
    await matchesStudy(/3,234,892/,"−$3.2 million");
    await story("#volumeLimit").press("End");
    await work("#context").filter({hasText:/Draft restored/}).waitFor();
    assert.equal(await work("#sql").inputValue(),replayDraft);
    await story("#paperReset").click();
    await matchesStudy(/70,516,410/,"$70.5 million");
    if (!await story("#rounding").isVisible()) await story("#study-options summary").click();
    await story("#rounding").selectOption("1");
    await matchesStudy(/70,516,037/,"$70.5 million");
    assert.match(await story(".studyBenchmark").innerText(),/−\$373/);
    await story("#period").selectOption("1");
    if (root || live) {
      await work("#context").filter({hasText:/CY2014/}).waitFor();
      await work('#metricCheck[data-state="match"]').waitFor();
      assert.match(await work("#sql").inputValue(),/period = 'CY'/);
    } else await work('#workfiles[data-path="warehouse/inpatient_research.sql"]').waitFor();
    console.log("Medicare paper, weighting, sign change, slider, SQL drafts, rounding, and calendar comparison passed.");
    // The annual series always starts at the complete FY2014 population,
    // independently of the editable study's calendar, cutoff, and rounding.
    await story('[data-choice="studyMode"][value="1"]').click();
    assert.equal(await story(".yearPlot button").count(),7);
    assert.match(await story(".yearCaption").innerText(),/2,702 hospitals/);
    if (root || live) {
      await matchesStudy(/1,002\.47/,"+$1,002.47");
      await story('[data-metric="stay_common"]').click();
      await matchesStudy(/940\.11/,"+$940.11");
    } else await work('#workfiles[data-path="pipeline/study_years.py"]').waitFor();
    await story('[data-choice="seriesClock"][value="1"]').click();
    await yearLabelsFit();
    assert.match(await story(".yearFigures").innerText(),/−\$900\.12[\s\S]*\+\$166\.89/);
    if (root || live) await matchesStudy(/166\.89/,"+$166.89");
    await story('[data-edition="CY2023"]').click();
    if (root || live) await matchesStudy(/-4\.39/,"−$4.39");
    await story('[data-choice="seriesUnit"][value="0"]').click();
    if (root || live) await matchesStudy(/234\.5/,"+$234.50");
    await next("bayonne");
    await investigation("claims.bayonne",2,"Hospital income");
    await next("income");
    await investigation("claims.income",3,"Medicare cross-checks");
    await next("checks");
    await investigation("claims.checks",4,"Replicate profit figures");
    // Each tab should pair its first visible figure with the current
    // calculation, including the change in exposure and calendar window.
    for (const [mode,scope] of ["quality","enrollment","spending"].entries()) {
      if (mode) await story('[data-choice="checkMode"][value="'+mode+'"]').click();
      if (root || live) {
        const metric = story('#story [data-metric]').first();
        const params = new URL(await metric.evaluate(link=>link.href)).searchParams;
        assert.equal(params.get("scope"),scope);
        assert.equal(params.get("metric"),await metric.getAttribute("data-metric"));
        await work("#results th").filter({hasText:params.get("metric")}).first().waitFor();
        await work('#metricCheck[data-state="match"]').waitFor();
        if (!mode) {
          await matchesStudy(/31/,"31");
          await story("#intervalRounding").selectOption("0");
          await matchesStudy(/32/,"32");
          await story("#intervalTrial").selectOption("1");
          await matchesStudy(/36/,"36");
          await story("#intervalRounding").selectOption("1");
          await matchesStudy(/31/,"31");
          await story("#intervalTrial").selectOption("2");
          await matchesStudy(/8/,"8");
          await story('[data-metric="ci_retained"]').click();
          await matchesStudy(/37/,"37");
          await story("#intervalTrial").selectOption("0");
          await matchesStudy(/31/,"31");
          await story("details summary").filter({hasText:"one line of R"}).click();
          await story("[data-simulation]").click();
          await work('#workfiles[data-path="pipeline/interval_order.py"]').waitFor();
          await story("details summary").filter({hasText:"between the original"}).click();
          await story('[data-metric="august_width_500"]').click();
          await matchesStudy(/133\.3/,"133.3%");
          await story("#intervalScope").selectOption("1");
          await matchesStudy(/1,699/,"1,699");
          await story("details summary").filter({hasText:"coding problem"}).click();
          for (const [index,count] of [12,6,3,4].entries()) {
            await story("#orderAdjustment").selectOption(String(index));
            assert.equal(await story(".wdTest [data-control]:visible b").innerText(),count+" of 14 rates favor rank");
            assert.equal(await story(".wdTest [data-control]:visible .byRank").count(),count);
            const panel=story(".wdTest [data-control]:visible");
            const removed=[[],["87.8%","11.6%","72.3%"],["73.1%","0.5%","59.1%"],[]];
            assert.deepEqual(await panel.locator(".wdRemoved dd").allTextContents(),removed[index]);
            if (index>=2) {
              const closer=panel.locator("tbody tr:has(td.closer:last-child) th");
              const names=["Hip and knee readmission","Hip and knee complications","Bypass readmission"];
              if (index===3) names.push("Bypass mortality");
              assert.deepEqual(await closer.allTextContents(),names);
            }
          }
          await work('#metricCheck[data-state="match"]').filter({hasText:"1,699"}).waitFor();
          await story("details summary").filter({hasText:"published intervals in R"}).click();
          await story(".joinResult").filter({hasText:"28,514"}).waitFor();
          assert.match(await story(".joinResult").innerText(),/851.*2\.98%.*0\.309/);
          await story("#joinTarget").selectOption("2026-05-13");
          assert.match(await story(".joinResult").innerText(),/1,393.*5\.03%.*0\.204/);
          await story("#joinMeasure").selectOption("COMP_HIP_KNEE");
          await story(".joinResult").filter({hasText:"1,655"}).waitFor();
          await story("#joinTarget").selectOption("2026-08-13");
          await story(".joinResult").filter({hasText:"1,706"}).waitFor();
          await work('#metricCheck[data-state="match"]').filter({hasText:"1,699"}).waitFor();
          await story('[data-withdrawal="joins"]').click();
          await work('#workfiles[data-path="pipeline/interval_join.R"]').waitFor();
          await story("details summary").filter({hasText:"low-volume hospitals help"}).click();
          await story(".rosterResult").filter({hasText:"12,636 positions added"}).waitFor();
          assert.match(await story(".rosterResult").innerText(),/729.*0\.260/);
          await story("#rosterMeasure").selectOption("COMP_HIP_KNEE");
          assert.match(await story(".rosterResult").innerText(),/117.*0\.151/);
          await story("#rosterCount").press("ArrowRight");
          assert.match(await story(".rosterResult").innerText(),/113.*0\.164/);
          await story("#rosterCount").press("End");
          assert.equal(await story("#rosterCount").getAttribute("aria-valuetext"),"24 cases each");
          await story("#rosterCount").press("Home");
          await story("#rosterMeasure").selectOption("READM_30_HIP_KNEE");
          assert.match(await story(".rosterResult").innerText(),/18.*0\.274/);
          await story('[data-withdrawal="roster"]').click();
          await work('#workfiles[data-path="pipeline/roster.R"]').waitFor();
          await story("details summary").filter({hasText:"opposite directions"}).click();
          await story("#widthCondition").selectOption("HIP_KNEE");
          await story(".widthPair").filter({hasText:"Complications"}).waitFor();
          await story('[data-withdrawal="widths"]').click();
          await work('#workfiles[data-path="pipeline/interval_width.R"]').waitFor();
          await story("#includeDays").selectOption("1");
          await matchesStudy(/4,842/,"4,842");
          await story('[data-withdrawal="ids"]').click();
          await work('#workfiles[data-path="pipeline/withdrawal.py"]').waitFor();
          await story("#intervalTrial").selectOption("1");
          await matchesStudy(/3,247/,"3,247");
          await story("#intervalTrial").selectOption("2");
          await matchesStudy(/1,628/,"1,628");
          await story("#intervalTrial").selectOption("0");
          await story("#intervalScope").selectOption("0");
          await story("details summary").filter({hasText:"beyond joint"}).click();
          await story('[data-metric="other_measures"]').click();
          await work("#results th").filter({hasText:"september_intervals"}).waitFor();
          await work("#results tbody tr").nth(18).waitFor();
          assert.match(await work("#results tbody tr").first().innerText(),/COMP_HIP_KNEE.*-0\.898.*0\.042/);
        }
      } else {
        const path=mode ? "medicare_checks" : "interval_replay";
        await work('#workfiles[data-path="warehouse/'+path+'.sql"]').waitFor();
      }
      await fits();
    }
    await story("#spendYear").selectOption("2014");
    await next();
    await investigation("financial.research",5,"California surplus");
    await work('#workfiles[data-path="warehouse/financial_research.sql"]').waitFor();
    await next("california");
    await investigation("financial.california",6,"Return to start");
    await work('#workfiles[data-path="warehouse/financial_gold.sql"]').waitFor();
    await el("#back").click();
    await investigation("financial.research",5,"California surplus");
    await el("#back").click();
    await investigation("claims.checks",4,"Replicate profit figures");
    assert.equal(await story("#spendYear").inputValue(),"2014");
    await el("#back").click();
    await investigation("claims.income",3,"Medicare cross-checks");
    await el("#back").click();
    await investigation("claims.bayonne",2,"Hospital income");
    await el("#back").click();
    await investigation("claims.research",1,"Bayonne billing");
    await story('[data-edition="CY2023"][aria-pressed="true"]').waitFor();
    assert.equal(await story('[data-choice="seriesUnit"][aria-pressed="true"]').getAttribute("value"),"0");
    // Professional submissions are separate from the hospital bills.
    const care = (key,i)=>story('[data-choice="'+key+'"][value="'+i+'"]').click();
    const checkCare = async text=>{
      assert.ok((await story(".careLead").innerText()).includes(text));
      if (root || live) await matchesStudy(text.slice(0,-1),text);
    };
    await story('.studyViews [value="2"]').click();
    await checkCare("70.5%");
    if (root || live) {
      await story('#outpatientStudy details summary').first().click();
      await story('[data-metric="adjusted_gap"]').click();
      await matchesStudy(/2,782\.69/,"$2,782.69");
      await story('[data-metric="blended"]').click();
      await matchesStudy(/11,381\.09/,"$11,381.09");
    } else await work('#workfiles[data-path="warehouse/joint_activity.sql"]').waitFor();
    await care("careExtra",1);
    await checkCare("77.8%");
    await care("careSource",1);
    await checkCare("88.6%");
    if (!(root || live)) await work('#workfiles[data-path="pipeline/psps.py"]').waitFor();
    await care("careExtra",1);
    await checkCare("107.5%");
    await fits();
    await story('[data-choice="studyMode"][value="0"]').click();
    assert.equal(await story("#period").inputValue(),"1");
    assert.equal(await story("#rounding").inputValue(),"1");
    await el("#chapters").selectOption("financial.dashboard");
    await chapter("dashboard");
    await result(/^1(?:\.0+)?$/);
    await page.click('[data-layout="story"]');
    await el("#catalogFrame").waitFor({state:"hidden"});
    await page.click('[data-layout="both"]');
    await el("#catalogFrame").waitFor();
    await page.click("#toggleIntro");
    const savedSQL=await work("#sql").inputValue();
    await page.click("#readMargin");
    await page.locator("#marginGuide[open]").waitFor();
    assert.match(await page.locator("#marginMath").innerText(),/67\.7M.*6\.784B/);
    assert.equal(await page.locator("#hospitalMarks .negative").count(),16);
    assert.equal(await page.locator("#hospitalMarks .positive").count(),1);
    await page.keyboard.press("Escape");
    await page.locator("#readMargin:focus").waitFor();
    await chapter("dashboard");
    assert.equal(await work("#sql").inputValue(),savedSQL);
    await story('a[href="#decision"]').first().click();
    await chapter("decision");
    await result(/19\.83/);
    await page.locator("#overview").waitFor({state:"hidden"});
    await el("#chapters").selectOption("financial.dashboard");
    await chapter("dashboard");
    await story('.kpis [data-metric="revenue"]').click();
    await work("#context").filter({hasText:/Draft restored/}).waitFor();
    assert.equal(await work("#sql").inputValue(),draft);
    console.log("Desktop pairing, drafts, expansion, source changes, dbt, and Medicare transition passed.");

    // New mobile visits should reach the story without an engine download.
    await page.setViewportSize({width:390,height:844});
    const boundary=requests.length;
    await page.goto(url);
    await chapter("dashboard");
    checkRevision(await page.locator("#presentation").getAttribute("src"));
    assert.equal(await el("header").isVisible(),false);
    assert.equal(await page.locator(".launchpad").count(),0);
    await checkSwitcher("#homeModes");
    await el("#next").filter({hasText:"Check the ranking"}).waitFor();
    await checkPane("story");
    await shot("pair-phone");
    await next("ranking");
    await checkPane("story");
    await el("#back").click();
    await chapter("dashboard");
    await checkPane("story");
    assert.equal(requests.slice(boundary).filter(s=>/\.parquet|\.wasm\.gz/.test(s)).length,0);

    // The same chapter controls work from Engineering. The hidden story
    // drives the query, so wait for its result before checking the picker.
    await selectPane("sql");
    await openDashboardSQL("pair-phone-job");
    await shot("pair-phone-sql");
    await next();
    await result(/Eastern Maine/);
    await checkPane("sql");
    assert.equal(await el("#chapters").inputValue(),"financial.ranking");
    await el("#back").click();
    await result(/^1(?:\.0+)?$/);
    await checkPane("sql");
    assert.equal(await el("#chapters").inputValue(),"financial.dashboard");

    // A metric opens its own SQL. Returning via the tabs leaves both
    // documents in place, including the filter, scroll positions, and draft.
    await selectPane("story");
    await chapter("dashboard");
    await story("#report").selectOption("791705");
    await story('.kpis [data-metric="revenue"]').click();
    await checkPane("sql");
    await result(/6,783,996,949/);
    const phoneDraft="-- Keep this draft\n".repeat(30)+"SELECT 99 AS untouched";
    await work("#sql").fill(phoneDraft);
    const editorScroll=await work("#sql").evaluate(n=>{n.blur();n.scrollTop=120;return n.scrollTop;});
    assert.ok(editorScroll>0);
    await selectPane("story");
    assert.equal(await story("#report").inputValue(),"791705");
    const storyScroll=await story("html").evaluate(()=>{window.scrollTo(0,120);return window.scrollY;});
    assert.ok(storyScroll>0);
    await selectPane("sql");
    assert.equal(await work("#sql").inputValue(),phoneDraft);
    assert.equal(await work("#sql").evaluate(n=>n.scrollTop),editorScroll);
    await selectPane("story");
    assert.equal(await story("html").evaluate(()=>window.scrollY),storyScroll);
    assert.equal(await el("#chapters").inputValue(),"financial.dashboard");

    for (const width of [320,390,768,1099,1100,1280,1099]) {
      await page.setViewportSize({width,height:760});
      await checkSwitcher("#homeModes");
      if (width===1100) await checkPane("both");
      if (width===1099) await checkPane("sql");
      await selectPane("story");
      await fits();
      await selectPane("sql");
      assert.equal(await work("#sql").inputValue(),phoneDraft);
      await fits();
      if (width>=1100) {
        await selectPane("both");
        await fits();
      }
    }
    // The reading key stays on slide one. The dashboard simulator and
    // the Maine bookmark still work without loading the query engine.
    await page.setViewportSize({width:320,height:740});
    await page.emulateMedia({reducedMotion:"reduce"});
    const mobileStart=requests.length;
    await page.goto(url);
    await chapter("dashboard");
    await page.click("#readMargin");
    assert.ok(await page.locator("#marginGuide").evaluate(n=>n.scrollWidth<=n.clientWidth));
    await page.locator(".finishGuide").click();
    await chapter("dashboard");
    await el("#chapters").selectOption("financial.decision");
    await chapter("decision");
    const direct = new URL(await page.locator("#presentation").getAttribute("src"));
    direct.searchParams.delete("embed");
    await treatment(0).click();
    assert.equal(await story(".race").evaluate(el=>el.getAnimations({subtree:true}).length),0);
    await story("details summary").first().click();
    await fits();
    await el('[data-topic="claims.research"]').click();
    await chapter("research");
    await story("#volumeLimit").fill("99");
    assert.match(await story("#studyInterpretation").innerText(),/11 hospitals/);
    await fits();
    await story('[data-choice="studyMode"][value="1"]').click();
    await story('[data-choice="seriesClock"][value="1"]').click();
    await story("#annualStudy details summary").last().click();
    await yearLabelsFit();
    await story('.studyViews [value="2"]').click();
    await story('#outpatientStudy details summary').first().click();
    await fits();
    await care("careSource",1);
    await care("careExtra",1);
    await fits();
    await story('.studyViews [value="1"]').click();
    await fits();
    await checkPane("story");
    await investigation("claims.research",1,"Bayonne billing");
    const phoneNext = await el("#next").boundingBox();
    const phonePicker = await el("#chapters").boundingBox();
    assert.ok(phonePicker.width>44 && phonePicker.height>=40);
    // The compact picker used to disappear entirely on phones. Verify
    // direct jumps to both financial studies and a return to the same year.
    await el("#chapters").selectOption("financial.california");
    await investigation("financial.california",6,"Return to start");
    await el("#chapters").selectOption("financial.research");
    await investigation("financial.research",5,"California surplus");
    await el("#back").click();
    await investigation("claims.checks",4,"Replicate profit figures");
    await el("#back").click();
    await investigation("claims.income",3,"Medicare cross-checks");
    await el("#back").click();
    await investigation("claims.bayonne",2,"Hospital income");
    await el("#back").click();
    await investigation("claims.research",1,"Bayonne billing");
    await story('[data-edition="CY2024"][aria-pressed="true"]').waitFor();
    await next();
    await investigation("claims.bayonne",2,"Hospital income");
    assert.deepEqual(await el("#next").boundingBox(),phoneNext);
    await next();
    await investigation("claims.income",3,"Medicare cross-checks");
    assert.deepEqual(await el("#next").boundingBox(),phoneNext);
    await next();
    await investigation("claims.checks",4,"Replicate profit figures");
    assert.deepEqual(await el("#next").boundingBox(),phoneNext);
    await next();
    await investigation("financial.research",5,"California surplus");
    assert.deepEqual(await el("#next").boundingBox(),phoneNext);
    await next("california");
    await investigation("financial.california",6,"Return to start");
    assert.deepEqual(await el("#next").boundingBox(),phoneNext);
    await next();
    await page.locator("#overview:visible").waitFor();
    await chapter("dashboard");
    assert.equal(await page.locator(".launchpad").count(),0);
    player=page;
    direct.searchParams.set("demo","maine");
    await page.goto(direct.href);
    await chapter("decision");
    await checkSwitcher(".modes");
    await checkPane("story");
    // Mobile deep links should reach an analysis before loading DuckDB.
    for (const [mode,demo] of ["quality","enrollment","spending"].entries()) {
      direct.searchParams.set("demo",demo);
      await page.goto(direct.href);
      await chapter("checks");
      await story('[data-choice="checkMode"][value="'+mode+'"][aria-pressed="true"]').waitFor();
      if (!mode) assert.ok(await story(".ciHeadline strong").evaluate(n=>
        n.offsetHeight < 1.5 * parseFloat(getComputedStyle(n).lineHeight)), "Keep both digits on one line");
      await el("#next").filter({hasText:"Replicate profit figures"}).waitFor();
      await checkPane("story");
      await fits();
    }
    direct.searchParams.set("demo","withdrawals");
    await page.goto(direct.href);
    await chapter("checks");
    await story(".wdReport").waitFor();
    await story("#includeDays").selectOption("1");
    await story(".wdReport").filter({hasText:"4,842"}).waitFor();
    await fits();
    direct.searchParams.set("demo","joins");
    await page.goto(direct.href);
    await chapter("checks");
    await story(".joinResult").filter({hasText:"28,514"}).waitFor();
    await story("#joinMeasure").selectOption("READM_30_HIP_KNEE");
    await story(".joinResult").filter({hasText:"1,695"}).waitFor();
    await fits();
    direct.searchParams.set("demo","roster");
    await page.goto(direct.href);
    await chapter("checks");
    await story(".rosterResult").filter({hasText:"28,514"}).waitFor();
    await story("#rosterCount").press("End");
    assert.match(await story(".rosterResult").innerText(),/682.*0\.268/);
    await fits();
    direct.searchParams.set("demo","widths");
    await page.goto(direct.href);
    await chapter("checks");
    await story(".widthResult").filter({hasText:"Widened too far"}).waitFor();
    assert.equal(await story(".widthLine").count(),6);
    assert.deepEqual(await story(".widthLine b").allTextContents(),["8.69","7.62","8.92","6.68","6.54","7.05"]);
    await story("#widthCondition").selectOption("CABG");
    assert.equal(await story(".widthPair").filter({hasText:"error fell"}).count(),2);
    await fits();
    direct.searchParams.set("demo","order");
    await page.goto(direct.href);
    await chapter("checks");
    await story(".wdRemoved:visible").filter({hasText:"73.1%"}).waitFor();
    assert.equal(await story("#orderAdjustment").inputValue(),"2");
    await fits();
    const afterPhone=requests.length;
    // An evidence-only chapter opens its source in the standalone player.
    await checkSwitcher(".modes");
    await checkPane("story");
    await selectPane("sql");
    await work('#workfiles[data-path="pipeline/withdrawal_order.py"]').waitFor();
    await selectPane("story");
    assert.equal(await story("#orderAdjustment").inputValue(),"2");
    await selectPane("sql");
    assert.equal(await el("#chapters").inputValue(),"claims.checks");
    await page.setViewportSize({width:1280,height:800});
    await checkSwitcher(".modes");
    await checkPane("both");
    await work('#workfiles[data-path="pipeline/withdrawal_order.py"]').waitFor();
    await page.getByRole("link",{name:"Home",exact:true}).click();
    await page.locator("#overview:visible").waitFor();
    assert.equal(await page.locator(".launchpad").count(),0);
    assert.equal(new URL(page.url()).searchParams.has("view"),false);
    assert.deepEqual(await page.locator(".introTrace .signal,.introTrace .scan,.introFlow .packet")
      .evaluateAll(nodes=>nodes.map(n=>getComputedStyle(n).animationName)),["none","none","none"]);
    assert.equal(requests.slice(mobileStart,afterPhone).filter(s=>/\.parquet|\.wasm\.gz/.test(s)).length,0);
    player=page.frameLocator("#presentation");
    await openDashboardSQL();
    assert.equal(await work("#sql").evaluate(()=>window.datavibes.revision),require("../config/datavibes.lock.json").commit);
    const startSQL=await work("#sql").inputValue();
    await page.locator("#compareStack").click();
    await page.locator("#stackDbt").click();
    const file=path=>work('#workfiles[data-path="dbt/'+path+'.sql"]');
    await file("tests/maine_worksheet").waitFor();
    await work("#ws-related").click();
    await file("models/maine_revenue").waitFor();
    await work("#ws-related").click();
    await file("tests/maine_worksheet").waitFor();
    assert.equal(await work("#sql").inputValue(),startSQL);
    await shot("dbt-source");
    if (root || live) {
      await work("#ws-replay").click();
      const passed=work('#metricCheck[data-state="match"]').filter({hasText:"Passed · 0 failing rows"});
      await passed.waitFor({timeout:60000});
      const sql=await work("#sql").inputValue();
      assert.match(sql,/warehouse\.financial_cells/);
      assert.doesNotMatch(sql,/read_parquet|\{\{/);
      await shot("dbt-passed");
      await work("#sql").fill(sql.replace("6783996949","6783996950"));
      await work("#run").click();
      await result(/Population or revenue changed/);
      assert.equal(await passed.count(),0);
      await work("#sourceSQL").click();
      await work("#ws-replay").click();
      await passed.waitFor();
      await work("#examples").selectOption("dbt-draft-1");
      assert.match(await work("#sql").inputValue(),/6783996950/);
      assert.equal(await work("#results tbody tr").count(),0);
      await work("#examples").selectOption("maine-dbt");
      await passed.waitFor();
      await work("#reset").click();
      await passed.waitFor();
      await work("#sourceSQL").click();
      await file("tests/maine_worksheet").waitFor();
    } else {
      assert.equal(await work("#ws-replay").isVisible(),false);
      assert.match(await work("#ws-edition").innerText(),/Source only/);
    }
    await fits();
    // Include chapter links, picker jumps, and both mobile tabs.
    for (const href of requests) {
      const {pathname,searchParams}=new URL(href);
      if (pathname.endsWith("/paired.html") || searchParams.get("paired")==="1") checkRevision(href);
    }
    assert.deepEqual(errors,[]);
    console.log("Mobile tabs, chapter navigation, draft retention, and desktop layouts passed on six widths.");
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
