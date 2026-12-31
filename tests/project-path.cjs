// Use the extracted review edition as a fixture for a public GitHub Pages project path.
// No requests leave the browser. Set POA_RELEASE to the Pages output or extracted review folder.
const {chromium}=require("playwright");
const {resolve,sep}=require("node:path");
const fs=require("node:fs");
const assert=require("node:assert/strict");
const root=resolve(process.env.POA_RELEASE);
const base="https://apf.fyi/poa-se/";
const project="Present on Admission: Standard Error";
const byline="Austin P. Fenerty";
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.MOC_BROWSER||undefined});
 try{
  const p=await browser.newPage({viewport:{width:1366,height:850},serviceWorkers:"block"});
  p.setDefaultTimeout(20000);
  // The archive's HTML contains empty analysis panels until its deferred
  // scripts run. Wait for that lifecycle event after a page navigation.
  async function follow(selector) {
   await p.locator(selector).first().click();
   await p.waitForLoadState("domcontentloaded");
  }
  const errors=[];
  p.on("pageerror",e=>errors.push(e.message));
  p.on("console",m=>{if(m.type()==="error")errors.push(p.url()+" "+m.text())});
  await p.route("**/*",async r=>{
   const url=r.request().url();
   const name=decodeURIComponent(new URL(url).pathname.slice("/poa-se/".length))||"index.html";
   const target=resolve(root,name);
   if(!url.startsWith(base)||!target.startsWith(root+sep)||!fs.existsSync(target)){
    errors.push(url);return r.abort();
   }
   return r.fulfill({path:target});
  });
  // Check both live panes at the project root and the direct site URL.
  // A visible frame alone does not prove its nested relative paths work.
  async function pairedHome(){
   const pair=p.frameLocator("#story.start iframe#presentation");
   const story=pair.frameLocator("#storyFrame"),catalog=pair.frameLocator("#catalogFrame");
   await story.locator('#story.dashboard .kpis [data-metric="pooled_margin"]').filter({hasText:/\+1\.00%/}).waitFor();
   await catalog.locator('#maineJob[data-state="recorded"]').waitFor();
   await catalog.locator("#sqlTab").click();
   await catalog.locator("#results tbody tr").first().filter({hasText:/^1(?:\.0+)?$/}).waitFor();
   assert.match(await catalog.locator("#sql").inputValue(),/pooled_margin|margin_pct/);
   assert.equal(await p.locator("#steps").isVisible(),false);
  }
  // Pages can embed the introductory document with a base element or
  // redirect to it. In either case, navigation must stay under /poa-se/.
  await p.goto(base);
  await p.locator("#story.start h1").waitFor();
  assert.ok([base,base+"site/financial.html"].includes(p.url()),p.url());
  assert.equal(await p.evaluate(()=>document.baseURI),base+"site/financial.html");
  assert.match(await p.locator(".brand small").innerText(),/A second opinion on\s+U\.S\. healthcare data\./);
  assert.equal(await p.locator(".byline").innerText(),byline);
  await p.getByRole("region",{name:"Explore the healthcare data warehouse"}).waitFor();
  assert.equal(await p.locator("#overview h1").innerText(),"Can we trust the data?");
  assert.match(await p.locator("#stackSummary").innerText(),/(Run|Inspect) the Maine job/);
  await pairedHome();
  await p.goto(base+"site/financial.html?view=compact#start");
  // Bookmarks and the old Exit target must resolve to the modern home.
  await pairedHome();
  assert.equal(new URL(p.url()).searchParams.has("view"),false);
  assert.equal(await p.locator(".launchpad").count(),0);
  await p.goto(base+"site/financial.html#dashboard");
  await p.locator("#story.dashboard").waitFor();
  assert.equal(await p.locator("#steps .caption").innerText(),"01 / 06");
  assert.equal(await p.locator("#steps a:first-child").getAttribute("href"),"#start");
  assert.match(await p.locator("#story").innerText(),/\+1\.00%/);
  await p.goto(base+"site/explore.html");
  assert.match(await p.locator(".gMotto").innerText(),/A second opinion on\s+U\.S\. healthcare data\./);
  assert.match(await p.locator("#gTitle").innerText(),/Whose community/);
  assert.equal(await p.locator(".gAuthor a").innerText(),byline);
  assert.equal(await p.locator("script[src$='-data.js']").count(),0);
  await follow('#mainNav a[href="observatory.html"]');
  await p.click('#maineMatch > summary');
  await p.click('#matchRun');
  await p.locator("#matchOutput tbody tr").first().waitFor();
  assert.equal(await p.locator("#matchOutput tbody tr").count(),10);
  await p.click('[data-node="period"]');
  await p.click('#lineModes [data-mode="code"]');
  assert.match(await p.locator("#lineBody").innerText(),/wage_comparison.sql/);
  await follow('#mainNav a[href="dashboard.html"]');
  await p.locator("#dMetrics > *").first().waitFor();
  assert.match(await p.locator("#dMetrics").innerText(),/2,936/);
  // This path is served from the release, without a local SQL runtime.
  await p.goto(base+"site/financial.html#lineage");
  await p.click('[data-set="layer"][value="1"]');
  assert.match(await p.locator("#story").innerText(),/7,399,705/);
  await p.goto(base+"site/financial.html#research");
  await p.click('[data-set="edition"][value="0"]');
  assert.match(await p.locator("#story").innerText(),/10 of 10/);
  for(const width of [1366,390,320]){
   await p.setViewportSize({width,height:850});
   const checkWidth=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),p.url()+" "+width);
   await p.goto(base+"site/financial.html?view=compact#start");
   const pair=p.frameLocator("#presentation"),story=pair.frameLocator("#storyFrame");
   await story.locator('#story.dashboard').waitFor();
   const initial=width>=1100 ? "both" : "story";
   await p.locator('#homeModes [data-layout="'+initial+'"][aria-pressed=true]').waitFor();
   assert.equal(await p.locator('#homeModes [data-layout="both"]').isVisible(),width>=1100);
   assert.equal(await pair.locator("header").isVisible(),false);
   assert.equal(await pair.locator("#catalogFrame").isVisible(),width>=1100);
   await pair.locator('[data-topic="claims.coverage"]').click();
   await story.locator('#story.coverage').waitFor();
   assert.equal(await p.locator("#homeModes [aria-pressed=true]").getAttribute("data-layout"),initial);
   await checkWidth();
   // A direct Medicare bookmark retains the same return destination.
   await p.goto(base+"site/claims.html?from=start");
   await p.click("#steps a:first-child");
   await p.waitForURL(base+"site/financial.html#start");
   await story.locator('#story.dashboard').waitFor();
   assert.equal(await p.locator(".launchpad").count(),0);
   await p.goto(base+"site/financial.html#further");
   await p.click('#story a[href*="from=cases"]');
   await p.locator("#story.research").waitFor();
   await p.click("#steps a:first-child");
   await p.waitForURL(base+"site/financial.html#further");
   for (const step of ["bayonne","income","checks"]) {
    await p.click('#story a[href*="from='+step+'"]');
    await p.locator("#story."+step).waitFor();
    await checkWidth();
    await p.click("#steps a:first-child");
    await p.waitForURL(base+"site/financial.html#further");
   }
   await p.click('#steps .next[href="claims.html?from=further"]');
   await p.waitForURL(base+"site/claims.html?from=further");
   assert.equal(await p.locator("#steps a:first-child").getAttribute("href"),"financial.html#further");
   assert.match(await p.locator("#story").innerText(),/1,952,023/);
   await checkWidth();
   await p.click('#steps .next[href="#mix"]');
   await p.locator("#pair").waitFor();
   assert.equal(await p.locator("#story .major").innerText(),"$2,603");
   await p.click('#steps .next[data-choice="stage"][value="3"]');
   assert.equal(await p.locator("#story .major").innerText(),"$1,144");
   await checkWidth();
   await p.click('#steps .next[href="#hospital"]');
   await p.fill("#find","110209");
   assert.match(await p.locator("#facts").innerText(),/539[\s\S]*detail exceeds total/);
   await checkWidth();
   await p.click('#steps .next[href="#payment"]');
   await p.waitForURL(base+"site/claims.html?from=further#payment");
   await p.reload();
   for(const [mode,value] of [[1,"$11,523,943"],[0,"$11,519,986"]]){
    await p.click('[data-choice="rule"][value="'+mode+'"]');
    assert.equal(await p.locator("#story .major").innerText(),value);
    await checkWidth();
   }
   await p.click("#roster summary");
   await p.selectOption("#az","030002");
   assert.match(await p.locator("#roster .ledger:not(.paired-report)").innerText(),/5,334[\s\S]*549,104/);
   await checkWidth();
   await p.click('#steps .next[href="#lineage"]');
   await p.waitForURL(base+"site/claims.html?from=further#lineage");
   await p.locator('a[href="guide.html#claims"]').waitFor();
   await p.locator("#story details").evaluateAll(nodes=>nodes.forEach(n=>n.open=true));
   assert.match(await p.locator("#story").innerText(),/inpatient_finance[\s\S]*Unity Catalog/);
   for(const href of ["guide.html#claims","tracker.html#claims","../warehouse/inpatient_history.sql","../docs/inpatient-history.md"]){
    const url=await p.locator('#story a[href="'+href+'"]').evaluate(link=>link.href);
    assert.ok(url.startsWith(base)&&fs.existsSync(resolve(root,url.slice(base.length).split("#")[0])),url);
   }
   await checkWidth();
   await p.click('#steps .next[href="#research"]');
   await p.locator("#story.research").waitFor();
   await p.click('#story a[href="library.html"]');
   assert.equal(await p.locator(".libEntry").count(),41);
   assert.equal(await p.locator('.libEntry[href="paired.html"]').count(),1);
   await p.fill("#libQuery","claims");
   await p.click('.libEntry[href^="claims.html"]');
   await p.locator("#steps .next").waitFor();
   assert.equal(new URL(p.url()).pathname,"/poa-se/site/claims.html");
   assert.equal(await p.locator("#steps a:first-child").getAttribute("href"),"library.html");
   await checkWidth();
   await p.goto(base+"site/explore.html");
   await p.click('[data-rank="1"]');
   assert.match(await p.locator("#homeConclusion").innerText(),/999,803,288/);
   await p.click("#homeOrigins > summary");
   for(const [view,reading] of [["county","3.60"],["origins","0.01"],["hidden","0.62"]]){
    await p.click('[data-view="'+view+'"]');
    assert.ok((await p.locator("#gGap").innerText()).includes(reading));
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   }
   await p.click("#gContinue");
   assert.ok(p.url().endsWith("site/origins.html?view=hidden#missing"));
   assert.match(await p.locator("#gGap").innerText(),/0\.62/);
   assert.equal(await p.locator("#paMap path").count(),67);
   await p.click("#nationalCheck > summary");
   await p.click("#oCases summary");
   assert.equal(await p.locator("#oCase option").count(),71);
   if(width===1366){
    const audited=await p.evaluate(()=>{
     const found=new Set(),group=document.getElementById("oGroup"),sample=document.getElementById("oCase");
     for(const key of ["retained","uncertain"]){
      group.value=key;group.dispatchEvent(new Event("change"));
      for(const opt of sample.options){
       sample.value=opt.value;sample.dispatchEvent(new Event("change"));
       const a=document.querySelector('#oCaseResult a[href^="index.html"]'),u=new URL(a.href);
       const row=window.MOC_ORIGINS.comparisons.find(r=>r.ccn===opt.value);
       if(found.has(row.ccn)||u.searchParams.get("q")!==row.ccn||u.searchParams.get("state")!==row.state||
          u.searchParams.get("type")!==row.kind||u.searchParams.get("year")!==row.begin.slice(0,4)||
          u.hash!=="#hospitals"||!a.textContent.includes(row.report))throw Error("Case link "+row.ccn);
       found.add(row.ccn);
      }
     }
     return found.size;
    });
    assert.equal(audited,106);
    await p.selectOption("#oGroup","retained");
    await p.selectOption("#oCase","150158");
    await p.click('#oCaseResult a[href^="index.html"]');
    await p.click("#reports summary");
    assert.match(await p.locator("#reports").innerText(),/Report 811501/);
    await p.goto(base+"site/origins.html#robustness");
   }
   await p.click(".sectionPath a");
   await follow('.libEntry[href="trace.html"]');
   assert.equal(await p.locator("#rankBars details").count(),10);
   assert.match(await p.locator("#rankBars").innerText(),/2,049,507,129/);
   await p.click("#pair summary");
   const before=await p.locator("#pairNumbers").innerText();
   for(const amount of ["1,532,342,309","337,627,722","662,175,566","999,803,288"])assert.ok(before.includes(amount));
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   assert.match(await p.locator("#statePairLink").getAttribute("href"),/#page=39$/);
   assert.match(await p.locator("#statePeer").getAttribute("href"),/#page=47$/);
   if(process.env.POA_SHOTS&&width!==390)await p.screenshot({path:resolve(process.env.POA_SHOTS,"pair"+width+".png")});
   await p.click("#tScenario");assert.match(await p.locator("#rankBars").innerText(),/870,166,743/);
   assert.match(await p.locator("#rankConclusion").innerText(),/841,712,664/);
   assert.equal(await p.locator("#pairNumbers").innerText(),before);
   await p.click('#rankBars [data-ccn="200033"] summary');
   await p.click('#rankBars [data-ccn="200033"] a[href^="profile.html"]');
   await p.locator("#profileFacts table").waitFor();
   assert.ok(p.url().includes("report=800403"));
  }
  await p.setViewportSize({width:1366,height:850});
  await p.click("#mast .identity");
  await p.waitForURL(base+"site/financial.html");
  await p.locator("#story.start").waitFor();
  await p.goto(base+"site/explore.html");
  await p.click('.allCases');
  await follow('.libEntry[href="trace.html"]');
  assert.match(await p.locator("#rankMath").innerText(),/870,166,742/);
  await follow('#mainNav a[href="observatory.html"]');
  await p.click('#maineMatch > summary');
  await p.click('#matchRun');
  await p.locator("#matchOutput tbody tr").first().waitFor();
  assert.equal(await p.locator("#matchOutput tbody tr").count(),10);
  await p.click('[data-node="period"]');
  await p.click('#lineModes [data-mode="code"]');
  assert.match(await p.locator("#lineBody").innerText(),/wage_comparison.sql/);
  await follow('#mainNav a[href="dashboard.html"]');
  await follow(".hospitalRoutes a[href='index.html']");
  await p.locator(".account").first().waitFor();
  assert.match(await p.locator("#rate").innerText(),/52.7%/);
  await p.goto(base+"site/profile.html?ccn=200033&report=800403");
  await p.locator("#profileFacts table").waitFor();
  assert.ok((await p.title()).includes(project));
  for(const width of [1366,390,320]){
   await p.setViewportSize({width,height:850});
   await p.goto(base+"site/explore.html");
   if(process.env.POA_SHOTS&&width===1366)await p.screenshot({path:resolve(process.env.POA_SHOTS,"labor-home.png")});
   await p.click('.allCases');
   await p.fill("#libQuery","Goodyear");
   await follow('.libEntry[href="arizona.html"]');
   await p.evaluate(()=>window.scrollTo(0,0));
   if(process.env.POA_SHOTS&&width!==390)await p.screenshot({path:resolve(process.env.POA_SHOTS,"az"+width+".png")});
   for(const [mode,expected] of [["asFiled","−83.6%"],["once","+6.4%"],["returns","+6.7%"]]){
    await p.click('[data-view="'+mode+'"]');
    assert.ok((await p.locator("#trend").innerText()).includes(expected));
    assert.equal(await p.locator('[aria-pressed="true"][data-view]').count(),1);
   }
   assert.match(await p.locator("#components").innerText(),/804,838,684[\s\S]*804,838,683/);
   await p.locator("main details").evaluateAll(nodes=>nodes.forEach(n=>n.open=true));
   assert.equal(await p.locator("#annual tbody tr").count(),15);
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"Arizona "+width);
   await follow('a[href="retained.html"]');
   await p.evaluate(()=>window.scrollTo(0,0));
   if(process.env.POA_SHOTS&&width!==390)await p.screenshot({path:resolve(process.env.POA_SHOTS,"retained"+width+".png")});
   assert.match(await p.locator("#hendrick").innerText(),/−\$504,338,158/);
   for(const [mode,total] of [["tax","120,380,275"],["audit","131,736,906"]]){
    await p.click('[data-view="'+mode+'"]');
    assert.ok((await p.locator("#hendrick").innerText()).includes(total));
   }
   assert.equal(await p.locator("#recordChoice option").count(),16);
   for(const option of await p.locator("#recordChoice option").evaluateAll(nodes=>nodes.map(n=>n.value))){
    await p.selectOption("#recordChoice",option);
    assert.ok((await p.locator("#record").innerText()).includes("U"+option));
    assert.equal(await p.locator('#record a[href*="undefined"]').count(),0);
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"Income "+option+" "+width);
   }
   const overflow=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),p.url()+" "+width);
   await p.goto(base+"site/explore.html");
   await p.click('.allCases');
   assert.ok(await p.locator('.libEntry[href="retirement.html"]').isVisible());
   await p.goto(base+"site/federal.html");
   if(process.env.POA_SHOTS)await p.screenshot({path:resolve(process.env.POA_SHOTS,"fed"+width+".png")});
   assert.match(await p.locator("#azSplit").innerText(),/11,519,986/);
   assert.match(await p.locator("#azSplit").innerText(),/95\.3%/);
   await follow('#ctFloor a[href="dempsey.html"]');
   if(process.env.POA_SHOTS)await p.screenshot({path:resolve(process.env.POA_SHOTS,"jd"+width+".png")});
   assert.match(await p.locator("#pensionTest").innerText(),/16,231,553/);
   await p.locator("#filingStage button").last().click();
   assert.match(await p.locator("#pensionTest").innerText(),/8,468,518/);
   await p.locator("#floorStage button").first().click();
   assert.match(await p.locator("#floorCalc").innerText(),/1\.1697/);
   assert.match(await p.locator("#agency").innerText(),/27,748,140/);
   assert.equal(await p.locator("#pufCheck tbody tr").count(),7);
   assert.equal(await p.locator("#filingHistory tbody tr").count(),4);
   await p.evaluate(()=>document.querySelectorAll("main details").forEach(d=>d.open=true));
   await overflow();
   await p.goto(base+"site/federal.html");
   assert.equal(await p.locator("#singles tbody tr").count(),3);
   assert.equal(await p.locator("#mass tbody tr").count(),6);
   await overflow();
   await follow('a[href="connecticut.html"]');
   if(process.env.POA_SHOTS)await p.screenshot({path:resolve(process.env.POA_SHOTS,"ct"+width+".png")});
   assert.match(await p.locator("#ctLedger").innerText(),/129,215,573/);
   await p.locator("#ctFiling button").first().click();
   assert.match(await p.locator("#ctLedger").innerText(),/91,915,407/);
   assert.match(await p.locator("#ctLedger").innerText(),/98,153,779/);
   await p.locator("#ctRate button").first().click();
   assert.match(await p.locator("#ctPrice").innerText(),/1\.1755/);
   assert.equal(await p.locator("#ctHistory tbody tr").count(),6);
   await p.click("#ctResearch > summary");
   await p.locator("#ctStudy button").nth(1).click();
   assert.match(await p.locator("#ctEstimate").innerText(),/14,549/);
   await p.locator("#ctStudy button").last().click();
   assert.match(await p.locator("#ctEstimate").innerText(),/14,547/);
   assert.match(await p.locator('[data-ref="prCode"]').getAttribute("href"),/github\.com\/daniel-j-zou\/perfRDD\/blob\/.*adapter.py#L54-L69/);
   assert.match(await p.locator("#ctOhio").innerText(),/2\.69/);
   await p.evaluate(()=>document.querySelectorAll("main details").forEach(d=>d.open=true));
   await overflow();
   await p.goto(base+"site/retirement.html");
   if(process.env.POA_SHOTS)await p.screenshot({path:resolve(process.env.POA_SHOTS,"retire"+width+".png")});
   assert.match(await p.locator("#azImpact").innerText(),/10,977,869/);
   await p.locator("#azGroup button").first().click();
   assert.match(await p.locator("#azImpact").innerText(),/11,519,986/);
   assert.equal(await p.locator("#azRows tbody tr").count(),54);
   await p.click("#azMethod > summary");
   assert.match(await p.locator("#azExample").innerText(),/542,116/);
   await p.click("#screenCheck > summary");
   await p.locator("#screenChoice button").last().click();
   assert.match(await p.locator("#screenResult").innerText(),/21 of 3,560/);
   await p.click("#maineCheck > summary");
   await p.locator("#meChoice button").first().click();
   await p.click("#ctCheck > summary");
   assert.match(await p.locator("#payrollCheck").innerText(),/1,264,837,900/);
   assert.match(await p.locator("#meFiling").innerText(),/41,722,363/);
   assert.match(await p.locator("#ctExposure").innerText(),/16,210,578/);
   await p.locator("#priceChoice button").last().click();
   assert.match(await p.locator("#ctExposure").innerText(),/35,487,333/);
   await p.locator("#priceChoice button").first().click();
   assert.match(await p.locator("#ctExposure").innerText(),/\$0/);
   await p.click("#recordsCheck > summary");
   await p.check("#poolOnly");
   assert.equal(await p.locator("#hospitalChoice option").count(),12);
   await p.locator("#lookupChoice button").nth(1).click();
   assert.equal(await p.locator("#hospitalChoice option").count(),13);
   await p.locator("#lookupChoice button").last().click();
   assert.equal(await p.locator("#hospitalChoice option").count(),2);
   assert.match(await p.locator("#filing").innerText(),/8,468,518/);
   await p.selectOption("#hospitalChoice","1");
   assert.match(await p.locator("#filing").innerText(),/UPMC GREENE/);
   await p.evaluate(()=>document.querySelectorAll("main details").forEach(d=>d.open=true));
   await overflow();
   await p.goto(base+"site/wage.html");
   if(process.env.POA_SHOTS)await p.screenshot({path:resolve(process.env.POA_SHOTS,"wage"+width+".png")});
   assert.match(await p.locator("#hourly").innerText(),/44\.24/);
   await p.locator("#payroll button").first().click();
   assert.match(await p.locator("#hourly").innerText(),/1,027,471/);
   assert.equal(await p.locator("#ncModel tbody tr").count(),41);
   assert.equal(await p.locator("#changed tbody tr").count(),41);
   await p.locator("#states button").nth(1).click();
   assert.equal(await p.locator("#changed tbody tr").count(),10);
   await p.click("#ohioRates > summary");
   await p.locator("#toledo button").last().click();
   assert.match(await p.locator("#ohModel").innerText(),/6,043,754/);
   assert.equal(await p.locator("#ohRows tbody tr").count(),59);
   assert.equal(await p.locator("#largeChanges tbody tr").count(),64);
   assert.match(await p.locator("#formatsTable").innerText(),/Missing/);
   await p.click("#stateFloors > summary");
   await p.locator("#single button").last().click();
   assert.match(await p.locator("#floorGroup").innerText(),/10 of 13/);
   await p.evaluate(()=>document.querySelectorAll("main details").forEach(d=>d.open=true));
   await overflow();
   await p.goto(base+"site/payments.html");
   if(process.env.POA_SHOTS&&width!==390)await p.screenshot({path:resolve(process.env.POA_SHOTS,"payments"+width+".png")});
   assert.match(await p.locator("#pool").innerText(),/372,741.03/);
   await p.click('[data-test="digit"]');
   assert.match(await p.locator("#walk").innerText(),/6,047,517/);
   for(const [year,amount] of [[2025,"163,473.32"],[2026,"102,585.51"],[2027,"106,682.20"]]){
    await p.click('[data-year="'+year+'"]');
    assert.ok((await p.locator("#pool").innerText()).includes(amount));
   }
   for(const [ccn,rate] of [["050324","203.63"],["050775","394.74"],["050007","343.08"]]){
    await p.click('[data-rate="'+ccn+'"]');
    assert.ok((await p.locator("#pricing").innerText()).includes(rate));
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"Rates "+width);
   }
   await p.goto(base+"site/ancillary.html");
   const checkChargeWidth=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"National charges "+width);
   if(process.env.POA_SHOTS&&width!==390)await p.screenshot({path:resolve(process.env.POA_SHOTS,"ancillary"+width+".png")});
   for(const [key,expected] of [["reported","−$1,748,028,948"],["replace_patient_only","−$19,874,265"],["tax","$49,806,390"],["replace_both","$59,312,578"]]){
    await p.click('[data-scenario="'+key+'"]');
    assert.ok((await p.locator("#balance").innerText()).includes(expected));
    await checkChargeWidth();
   }
   await p.locator("main details").evaluateAll(nodes=>nodes.forEach(n=>n.open=true));
   assert.equal(await p.locator("#roster tbody tr").count(),17);
   assert.equal(await p.locator("#annual tbody tr").count(),14);
   await p.click('[data-facility="lake"]');
   assert.match(await p.locator("#comparison").innerText(),/Blank[\s\S]*24,925,604/);
   for(const [id,expected] of [["760320","132,547,998"],["832075","50,859,486"],["799640","10,540,481"]]){
    await p.click('[data-hospital="'+id+'"]');
    assert.ok((await p.locator("#digits").innerText()).includes(expected));
    await checkChargeWidth();
   }
   await p.click('[data-pay="joint"]');
   assert.match(await p.locator("#allocation").innerText(),/75,771.10[\s\S]*1,139,414.73/);
   await checkChargeWidth();
   await p.goto(base+"site/staffing.html");
   const peWidth=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"Staffing "+width);
   if(process.env.POA_SHOTS&&width!==390)await p.screenshot({path:resolve(process.env.POA_SHOTS,"pe"+width+".png")});
   await peWidth();
   assert.match(await p.locator("#hourBars").innerText(),/1,287,114[\s\S]*1,116,310/);
   await p.click("#sourceRows summary");
   assert.match(await p.locator("#hourDetails").innerText(),/447,082/);
   await p.click('[data-hospital="520107"]');
   assert.match(await p.locator("#hourDetails").innerText(),/671603/);
   await peWidth();
   for(const [m,pct] of [["majority","−12.9%"],["inside","−16.7%"],["extend","−11.8%"],["separate","−1.2%"],["core","−6.3%"],["follow","−11.7%"],["shared","−1.6%"],["follow_without_2006","−2.3%"],["broad","−5.4%"]]){
    await p.selectOption("#model",m);
    assert.ok((await p.locator("#modelChart").innerText()).includes(pct));
    await peWidth();
   }
   if(process.env.POA_SHOTS&&width===1366){
    await p.selectOption("#model","follow");
    await p.evaluate(()=>document.getElementById("sample").scrollIntoView());
    await p.screenshot({path:resolve(process.env.POA_SHOTS,"pe-cohort.png")});
   }
   assert.match(await p.locator('[data-ref="proxy13"]').getAttribute("href"),/sec\.gov.*def14a\.htm$/);
   if(process.env.POA_SHOTS&&width!==390){
    await p.evaluate(()=>document.getElementById("same52").scrollIntoView());
    await p.screenshot({path:resolve(process.env.POA_SHOTS,"fixed"+width+".png")});
   }
   for(const [key,val] of [["only","+7.2%"],["original_design","+7.7%"],["synchronized","+7.1%"],["core","+9.9%"]]){
    await p.selectOption("#fixedModel",key);
    assert.ok((await p.locator("#fixedChart").innerText()).includes(val));
    await peWidth();
   }
   await p.click("#cohorts summary");
   assert.equal(await p.locator("#omitYear tbody tr").count(),11);
   assert.match(await p.locator("#omitYear").innerText(),/2004[\s\S]*0\.909/);
   await peWidth();
   await p.click("#nurses .iPanel details summary");
   assert.equal(await p.locator("#peerList tbody tr").count(),12);
   for(const [i,val] of ["+11.5%","+37.4%","−4.4%","+11.2%","+13.1%","+11.6%"].entries()){
    await p.selectOption("#omit",String(i));
    assert.ok((await p.locator("#dealChart").innerText()).includes(val));
   }
   await p.locator("main details").evaluateAll(nodes=>nodes.forEach(n=>n.open=true));await peWidth();
   await p.goto(base+"site/explore.html");
   await p.click('.allCases');
   await follow('.libEntry[href="labor.html"]');
   const shot=async name=>{if(process.env.POA_SHOTS&&width!==390)await p.screenshot({path:resolve(process.env.POA_SHOTS,name+width+".png")})};
   assert.ok(p.url().endsWith("/site/labor.html"));
   await shot("labor");await overflow();
   assert.match(await p.locator("#change").innerText(),/24\.7%[\s\S]*−76\.0%/);
   await p.selectOption("#provider","393047");
   assert.match(await p.locator("#change").innerText(),/\+11\.4%/);
   await p.selectOption("#provider","390006");
   await p.click("#lHistory summary");
   assert.match(await p.locator("#years").innerText(),/147,892,134/);
   if(width===1366){
    await p.locator('a[href^="profile.html?ccn=390006&report=825435"]').first().click();
    await p.locator("#profileFacts table").waitFor();
    assert.match(await p.locator("#profileDetail").innerText(),/825435/);
    await p.goto(base+"site/labor.html");
   }
   await p.click("#geoDetails summary");
   assert.equal(await p.locator("#geoRows tbody tr").count(),17);
   await p.click('[data-cohort="fixed"]');
   assert.equal(await p.locator("#geoRows tbody tr").count(),12);
   assert.match(await p.locator("#bridge").innerText(),/39,184,866/);
   await p.click("#publicationCheck > summary");
   if(width===1366){
    await p.locator("#reuse").scrollIntoViewIfNeeded();
    await p.evaluate(()=>document.getElementById("reuse").scrollIntoView());
    await shot("labor-news");
   }
   await p.click("#rankDetail summary");
   assert.equal(await p.locator("#ranking tbody").first().locator("tr").count(),20);
   for(const [key,total] of [["current",8],["mirror",19]]){
    await p.click('[data-print="'+key+'"]');
    assert.equal(await p.locator(".matchDots .hit").count(),total);
   }
   await p.click("#profileCheck > summary");
   await p.click("#sample summary");
   for(const [key,total] of [["all",89],["both",60],["missing",22],["blank",7]]){
    await p.selectOption("#filter",key);
    assert.equal(await p.locator("#sampleRows tbody tr").count(),total);
   }
   await p.click("#briefs summary");
   assert.equal(await p.locator("#caseList button").count(),9);
   for(const key of ["uc","me","stl","uci"]){
    await p.click('[data-case="'+key+'"]');
    await p.click("#caseRecords summary");await overflow();
   }
   assert.match(await p.locator("#caseDetail").innerText(),/Unresolved/);
   await p.goto(base+"site/explore.html");
   await p.click('.allCases');
   await p.fill("#libQuery","Wisconsin");
   await follow(".libEntry[href='holy-family.html']");
   await p.click(".iLinks a[href='#policy']");
   assert.ok(p.url().endsWith("/site/holy-family.html#policy"));
   await p.evaluate(()=>document.getElementById("recovery").scrollIntoView());
   await shot("zero");
   assert.equal(await p.locator("#omitProvider").inputValue(),"520107");
   assert.match(await p.locator("#prismLink").getAttribute("href"),/froedtert-thedacare-health-inc/);
   const outcomes={"520107":"−$1,380,327,345","520177":"+$1,962,945,619","520103":"+$836,197,660",
    "520063":"+$1,167,116,768","520021":"+$868,798,741","520213":"+$860,001,937"};
   for(const [id,change] of Object.entries(outcomes)){
    await p.selectOption("#omitProvider",id);
    const movement=await p.locator("#recoveryResult").innerText();
    assert.ok(movement.includes(change)&&movement.includes("+$862,946,676"));
    if(id==="520107")assert.ok(movement.includes("320,363,060")&&movement.includes("−$1,059,964,285"));
    await overflow();
   }
   await p.click("#recoveryRecords summary");
   assert.equal(await p.locator("#recoveryTable a").count(),12);
   assert.match(await p.locator("#recoveryTable").innerText(),/825945[\s\S]*839482/);
   await p.click("#recoveryRecords summary");
   await p.click("#system summary");
   assert.equal(await p.locator("#iPositions tbody tr").count(),23);
   await p.click("#holyResearch > summary");
   for(const [key,margin,amount] of [["omitted","8.8647%","117,246,359,295"],["paired","8.8647%","117,246,359,295"],["original","9.0328%","119,470,529,885"]]){
    await p.click('[data-basis="'+key+'"]');
    const output=await p.locator("#nationalReplay").innerText();
    assert.ok(output.includes(margin)&&output.includes(amount));
   }
   assert.match(await p.locator("#efiRates").innerText(),/43%[\s\S]*42.4%[\s\S]*45%/);
   assert.match(await p.locator("#efiLink").getAttribute("href"),/pdf#page=2$/);
   for(const [mode,amount,rank] of [["zero","1,058,834,554","23."],["omit","1,035,525,144","23."],["filed","1,188,645,446","1."]]){
    await p.click('[data-mode="'+mode+'"]');
    assert.ok((await p.locator("#iResult").innerText()).includes(amount));
    assert.ok((await p.locator(".iSelected").innerText()).startsWith(rank));
   }
   await p.click("#system summary");
   await p.click("#holyProfiles > summary");
   assert.match(await p.locator("#decline").innerText(),/96.5%[\s\S]*2.5%/);
   await p.locator("main details").evaluateAll(nodes=>nodes.forEach(n=>n.open=true));await overflow();
   await p.click('.sectionPath a');
   await follow('.libEntry[href="profitability.html"]');
   await shot("study");
   for(const [index,matches] of [[0,10],[1,9],[2,7],[3,7]]){
    await p.click('[data-mode="'+index+'"]');
    assert.match(await p.locator("#iCount").innerText(),new RegExp("^"+matches+" of 10"));
    assert.equal(await p.locator("#iRanking .diff").count(),10-matches);
   }
   await p.locator("#iRanking button").nth(3).click();
   assert.match(await p.locator("#iName").innerText(),/Norton/);
   await p.click("#paperDetail summary");
   assert.match(await p.locator("#paperRows").innerText(),/550497/);await overflow();
   await p.click('.sectionPath a');
   await follow('.libEntry[href="california.html"]');
   await shot("state");
   for(const [mode,figure] of [["old","+0.77%"],["new","−0.66%"],["control","247 reports"]]){
    await p.click('[data-mode="'+mode+'"]');
    assert.ok((await p.locator("#iResult").innerText()).includes(figure));
   }
   await p.click("#nationalCheck summary");
   assert.equal(await p.locator("#iGroup option").count(),48);
   assert.equal(await p.evaluate(()=>{
    const select=document.getElementById("iGroup");
    let n=0;
    for(const option of select.options){
     select.value=option.value;select.dispatchEvent(new Event("change"));
     n+=document.querySelectorAll("#iRows table").length;
    }
    return n;
   }),62);await overflow();
  }
  await p.goto(base+"site/tracker.html#dempsey");
  await p.click("#dempsey summary");
  assert.equal(await p.locator("#jdFiles article").count(),33);
  await p.goto(base+"site/tracker.html#retirement");
  await p.click("#retirement summary");
  assert.equal(await p.locator("#retFiles article").count(),20);
  await p.goto(base+"site/tracker.html#connecticut");
  await p.click("#connecticut summary");
  assert.equal(await p.locator("#ctFiles article").count(),35);
  await p.goto(base+"site/tracker.html#wage");
  await p.click("#wage summary");
  assert.equal(await p.locator("#wageFiles article").count(),33);
  await p.goto(base+"site/tracker.html#payments");
  await p.click("#payments summary");
  assert.equal(await p.locator("#paymentFiles article").count(),22);
  await p.goto(base+"site/tracker.html#ancillary");
  await p.click("#ancillary summary");
  assert.equal(await p.locator("#ancillaryFiles article").count(),30);
  assert.match(await p.locator("#ancillaryFinding").innerText(),/72,558/);
  await p.goto(base+"site/tracker.html#retained");
  await p.click("#retained summary");
  assert.equal(await p.locator("#retainedFiles article").count(),32);
  assert.match(await p.locator("#retainedFiles").innerText(),/NP18-DSH \(I2\) N98/);
  assert.match(await p.locator("#retainedFinding").innerText(),/16 hospital periods across 15 providers/);
  await p.goto(base+"site/tracker.html#publication");
  await p.click("#publication summary");
  assert.equal(await p.locator("#publicationFiles article").count(),10);
  assert.match(await p.locator("#publicationFinding").innerText(),/62,610 of 64,375/);
  assert.match(await p.locator("#publicationFiles").innerText(),/202422269349302102/);
  await p.goto(base+"site/tracker.html#staffing");
  assert.equal(await p.locator("#staffingFiles article").count(),25);
  await p.click("#staffing details summary");
  await p.locator("#staffingFiles article").first().waitFor({state:"visible"});
  assert.match(await p.locator("#staffingFiles").innerText(),/FY_2019_CN_OccMix_PUF_09282018/);
  await p.goto(base+"site/tracker.html#labor");
  assert.equal(await p.locator("#laborFiles article").count(),57);
  assert.match(await p.locator("#laborFiles").textContent(),/HOSP10FY2024/);
  await p.goto(base+"site/tracker.html#investigations");
  await p.locator("#investigationFiles article").first().waitFor({state:"attached"});
  // In addition to this lock the replay reuses one NBER mirror, five CMS
  // worksheet editions, three CMS summaries and one research extract.
  const registered=JSON.parse(fs.readFileSync(resolve(root,"config/investigations.lock.json"),"utf8")).editions;
  assert.equal(await p.locator("#investigationFiles article").count(),registered.length+10);
  assert.match(await p.locator("#investigationFiles").textContent(),/FY2022 detailed worksheets/);
  assert.equal(await p.locator("#pairFiles article").count(),2);
  assert.match(await p.locator("#rankingFinding").textContent(),/999,803,288/);
  await p.setViewportSize({width:1366,height:850});
  for(const f of fs.readdirSync(resolve(root,"site")).filter(f=>f.endsWith(".html"))){
   await p.goto(base+"site/"+f);
   assert.equal(await p.locator("header .theme-toggle svg:visible").count(),1,f+" theme switch");
   assert.ok((await p.title()).includes(project),f);
   if(f==="paired.html"){
    // Both documents bring their own navigation and footer to this shell.
    for(const id of ["storyFrame","catalogFrame"])assert.equal(await p.locator("iframe#"+id).count(),1);
    // A direct link has its own controls. Each desktop single-pane choice
    // should become the corresponding tab when the window narrows.
    await p.locator('#chapters:enabled').waitFor();
    for(const mode of ["sql","story"]){
     await p.locator('header [data-mode="'+mode+'"]').click();
     await p.locator('header [data-mode="'+mode+'"][aria-pressed=true]').waitFor();
     await p.setViewportSize({width:1099,height:850});
     await p.locator('header [data-mode="both"]').waitFor({state:"hidden"});
     assert.deepEqual(await p.locator('header [data-mode]:visible').allInnerTexts(),["Analytics","Engineering"]);
     assert.equal(await p.locator("header [aria-pressed=true][data-mode]").getAttribute("data-mode"),mode);
     assert.equal(await p.locator("#catalogFrame").isVisible(),mode==="sql");
     assert.equal(await p.locator("#reading").isVisible(),mode==="story");
     await p.setViewportSize({width:1366,height:850});
     await p.locator('header [data-mode="both"]').waitFor();
    }
    continue;
   }
   const guided=["financial.html","claims.html","catalog.html"].includes(f);
   assert.ok((await p.locator(guided?"footer":"#foot").innerText()).includes(byline),f+" missing byline");
   if(f==="catalog.html"){
    await p.locator("#results tbody tr").first().waitFor();
    assert.match(await p.locator("#results").innerText(),/1,179,340,386/);
    const warehouse = !!await p.locator('meta[name="poa-warehouse"]').count();
    // The manifest is independently pinned and checked by the warehouse
    // tests. Verify that the release's entire catalog is reachable here.
    const tableCount=warehouse ?
      JSON.parse(fs.readFileSync(resolve(root,"site/warehouse/manifest.json"),"utf8")).tables.length : 11;
    assert.equal(await p.locator("#tree [data-table]").count(),tableCount);
   } else if(f==="claims.html"){
    assert.equal(await p.locator("#steps .next").getAttribute("href"),"#mix");
    assert.match(await p.locator("#story").innerText(),/1,952,023/);
   } else if(guided){
    await pairedHome();
    await p.goto(base+"site/financial.html#further");
    await p.locator('#story a[href="library.html"]').waitFor({state:"attached"});
    await p.goto(base+"site/financial.html#lineage");
    await p.locator('#story a[href="guide.html#milestones"]').waitFor({state:"attached"});
    await p.locator('#story a[href="tracker.html#milestones"]').waitFor({state:"attached"});
   } else {
    assert.equal(await p.locator("#mainNav>a:visible").count(),6,"Direct desktop navigation on "+f);
    assert.equal(await p.locator("#mainNav>a[aria-current]").count(),1,f);
   }
   if(!guided&&!["explore.html","guide.html","tracker.html","library.html"].includes(f)){
    assert.equal(await p.locator(".localAudit a[href*='#']").count(),2,"Missing contextual evidence on "+f);
    if(!["observatory.html","dashboard.html"].includes(f))assert.ok(await p.locator(".sectionPath a").isVisible(),f);
   }
   if(["explore.html","origins.html","trace.html","labor.html","arizona.html","retained.html","ancillary.html","payments.html","federal.html","retirement.html","dempsey.html","connecticut.html","wage.html","staffing.html","holy-family.html","profitability.html","california.html"].includes(f)){
    assert.equal(await p.locator(".gAuthor a,.tByline a").innerText(),byline);
    assert.ok((await p.locator('meta[name="description"]').getAttribute("content")).includes(byline));
   }
   const entries=await p.locator("a[href],link[href],img[src],script[src]").evaluateAll(els=>els.map(n=>n.href||n.src).filter(x=>typeof x==="string"));
   for(const entry of entries.filter(s=>s.startsWith(base))){
    const name=decodeURIComponent(new URL(entry).pathname.slice("/poa-se/".length))||"index.html";
    if(!fs.existsSync(resolve(root,name)))errors.push(f+" missing "+name);
   }
  }
  for(const width of [320,360,375,380,381,390,640,641,1000,1001,1100,1140,1141,1366]){
   await p.setViewportSize({width,height:940});await p.goto(base+"site/explore.html");
   assert.ok(await p.evaluate(()=>{
    const box=s=>document.querySelector(s).getBoundingClientRect();
    const b=box("#mast .identity"),m=box("#menuToggle"),f=box("#hospitalFinder"),n=box("#mainNav");
    return document.documentElement.scrollWidth<=innerWidth+1&&box("#mast").height<95&&b.width>0&&f.right<=innerWidth&&
      (m.width?b.right<=f.left&&f.right<=m.left:b.right<=n.left&&n.right<=f.left);
   }),"Masthead at "+width);
   if(width<=1000){await p.click("#menuToggle");assert.ok(await p.locator("#mainNav").isVisible());await p.keyboard.press("Escape")}
   await p.click("#hospitalFinder");await p.fill("#finderQ","200033");
   await p.locator("#finderHits a").first().waitFor();
   await p.keyboard.press("Escape");
  }
  assert.deepEqual(errors,[]);
  console.log("Offline project path, dashboard, atlas, ranking, map, deep links, menu, finder and 14 header widths passed.");
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
