// Exercise the standalone site with API access blocked, including the worker.
import assert from "node:assert/strict";
import { chromium } from "playwright";

const origin = new URL(process.argv[2]??"http://127.0.0.1:4173").origin;
const browser=await chromium.launch({args:["--enable-unsafe-swiftshader"]});
try{
  for(const width of [360,1440]){
    const context=await browser.newContext({viewport:{width,height:860},serviceWorkers:"block"});
    // The local server stands in for already downloaded assets. Simulate an
    // offline device and still reject every API or third-party request below.
    await context.addInitScript(()=>Object.defineProperty(navigator,"onLine",{value:false}));
    const errors=[];
    await context.route("**/*",route=>{
      const url=new URL(route.request().url());
      if(/^https?:$/.test(url.protocol)&&(url.origin!==origin||/^\/(api|health)\//.test(url.pathname))){
        errors.push("Unexpected server request "+url.pathname);
        return route.abort();
      }
      return route.continue();
    });
    const page=await context.newPage();
    page.setDefaultTimeout(25000);
    page.on("pageerror",e=>errors.push(e.message));
    page.on("response",r=>{
      if(r.status()>=400)errors.push(r.status()+" "+new URL(r.url()).pathname);
    });
    const navigate=async section=>{
      await page.goto(origin+"/console/"+section+"/index.html",{waitUntil:"domcontentloaded"});
      await page.locator("a.mode").filter({hasText:"Browser simulation"}).first().waitFor();
    };
    const fit=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth)<=width,page.url());
    const status=async text=>page.getByRole("status").filter({hasText:text}).first().waitFor({timeout:120000});
    await page.goto(origin+"/",{waitUntil:"domcontentloaded"});
    await page.getByRole("link",{name:"Launch GridFlex"}).first().click();
    await page.waitForURL(origin+"/console/index.html");
    await page.locator("a.mode").filter({hasText:"Browser simulation"}).first().waitFor();
    const nav = width === 360 ? ".mobile-dock" : ".side nav";
    await page.locator(nav + " a[href='/console/scenarios/index.html']").click();
    await page.getByLabel("Scenario name").waitFor();
    await page.reload({waitUntil:"domcontentloaded"});
    await page.locator("a.mode").filter({hasText:"Browser simulation"}).first().waitFor();
    await page.getByLabel("Scenario name").fill("Browser lab "+width);
    await page.getByLabel("Browser solver").selectOption(width===360?"quick":"full");
    await page.getByRole("button",{name:"Run simulation"}).click();
    await status("Verified.");
    const job=await page.evaluate(()=>JSON.parse(sessionStorage.getItem("gridflex-browser-simulations")));
    const run=job.result;
    assert.equal(run.provenance,"simulation");
    assert.equal(run.execution,"browser-wasm");
    assert.equal(run.scenario.name,"Browser lab "+width);
    assert.equal(run.miners.length,width===360?2:6);
    assert(run.miners.some(m=>m.name===run.winner&&m.report.valid));
    await fit();
    await page.getByRole("link",{name:"View result"}).click();
    await page.locator(".context").filter({hasText:run.scenario.name}).first().waitFor();
    await navigate("network");
    const round=page.locator('details[data-mode="public-testnet"][data-netuid="721"]');
    await round.locator("summary").click();
    await round.getByRole("button",{name:"Open round replay"}).click();
    await round.getByRole("slider",{name:"Replay interval"}).press("End");
    await round.getByRole("heading",{name:"Interval 24"}).waitFor();
    await page.locator('details[data-mode="localnet"] summary').waitFor();
    await fit();
    if(width===1440){
      await navigate("attack");
      await page.getByRole("button",{name:"Run checks"}).click();
      await status("24 of 24");
      await navigate("economics");
      await page.getByRole("button",{name:"Simulate costs"}).click();
      await status("Scenario calculated.");
      await page.locator("a.side-project").click();
      await page.waitForURL(origin+"/console/workspace/index.html");
      await page.getByRole("button",{name:"Recover last job"}).click();
      await status("Recovered your last simulation.");
      await navigate("settings");
      assert.equal(await page.locator('input[type="password"]').count(),0);
      await page.getByLabel("Appearance").selectOption("light");
      await page.getByRole("button",{name:"Save preferences"}).click();
      await status("Preferences saved.");
      await page.reload({waitUntil:"domcontentloaded"});
      await page.locator('html[data-theme="light"]').waitFor();
    }
    assert.deepEqual(errors,[]);
    console.log(width,run.miners.length+" strategies",run.winner,"verified without API calls");
    await context.close();
  }
}finally{await browser.close();}
