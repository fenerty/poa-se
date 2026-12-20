// Use the extracted review edition as a fixture for a public GitHub Pages project path.
// No requests leave the browser. Set POA_RELEASE to the folder containing START.html.
const {chromium}=require("playwright");
const {resolve,sep}=require("node:path");
const fs=require("node:fs");
const assert=require("node:assert/strict");
const root=resolve(process.env.POA_RELEASE);
const base="https://apf.fyi/poa-se/";
const project="Present on Admission: Standard Error";
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.MOC_BROWSER||undefined});
 try{
  const p=await browser.newPage({viewport:{width:1366,height:850},serviceWorkers:"block"});
  p.setDefaultTimeout(5000);
  const errors=[];
  p.on("pageerror",e=>errors.push(e.message));
  await p.route("**/*",async r=>{
   const url=r.request().url();
   const name=decodeURIComponent(new URL(url).pathname.slice("/poa-se/".length))||"index.html";
   const target=resolve(root,name);
   if(!url.startsWith(base)||!target.startsWith(root+sep)||!fs.existsSync(target)){
    errors.push(url);return r.abort();
   }
   return r.fulfill({path:target});
  });
  await p.goto(base);
  assert.ok([base,base+"site/explore.html"].includes(p.url()));
  assert.match(await p.locator(".deskHead h1").innerText(),/A second opinion on\s+U\.S\. healthcare data\./);
  assert.match(await p.locator("#dMetrics").innerText(),/2,936/);
  await p.click(".deskHead a[href^='trace.html']");
  assert.match(await p.locator("#rankBars").innerText(),/2,049,507,129/);
  await p.click("#tScenario");assert.match(await p.locator("#rankBars").innerText(),/870,166,743/);
  await p.click("#mast .identity");
  await p.click(".deskHead a[href='origins.html']");
  assert.equal(await p.locator("#paMap path").count(),67);
  await p.click("nav a[href='index.html']");
  await p.locator(".account").first().waitFor();
  assert.match(await p.locator("#rate").innerText(),/52.7%/);
  await p.goto(base+"site/profile.html?ccn=200033&report=800403");
  await p.locator("#profileFacts table").waitFor();
  assert.ok((await p.title()).includes(project));
  for(const f of fs.readdirSync(resolve(root,"site")).filter(f=>f.endsWith(".html"))){
   await p.goto(base+"site/"+f);
   assert.ok((await p.title()).includes(project),f);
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
