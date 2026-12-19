// Run from the repository root with node editions/agentic/spec-room.mjs.
// Every browser request is answered locally or aborted. No service or API key is needed.
import {strict as assert} from "node:assert";
import {readFileSync} from "node:fs";
import {chromium} from "../../apps/web/node_modules/playwright/index.mjs";

const site = "https://dispatch.gridflex.test";
const router = "https://openrouter.ai/api/v1/chat/completions";
const key = "fixture-only-never-a-real-key";
const question = "Find a low-cost commercial plan for a solar drop.";
const comment = "Fixture review <b>not HTML</b>";
const filters = {site:"commercial", scenario:"solar-drop", goal:"cost", offline:[]};
const mime = {html:"text/html",css:"text/css",js:"text/javascript",json:"application/json",
  svg:"image/svg+xml",woff2:"font/woff2"};
const cors = {"Access-Control-Allow-Origin":site,
  "Access-Control-Allow-Headers":"authorization,content-type","Access-Control-Allow-Methods":"POST"};
const browser = await chromium.launch();

async function exercise(viewport, mobile) {
  const context = await browser.newContext({viewport,isMobile:mobile,hasTouch:mobile,
    serviceWorkers:"block",reducedMotion:"reduce",acceptDownloads:true});
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  const errors = [], calls = [], unexpected = [];
  let providerFailure = false, modelContacts = 0;
  page.on("pageerror",error=>errors.push(error.message));
  await context.route("**/*",async route => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.href === router) {
      modelContacts++;
      if (request.method() === "OPTIONS") return route.fulfill({status:204,headers:cors});
      calls.push({method:request.method(), headers:request.headers(), body:request.postDataJSON()});
      if (providerFailure) return route.fulfill({status:429,headers:cors,body:"Simulated rate limit"});
      const message = calls.length === 1 ? {tool_calls:[{id:"fixture_call",type:"function",
        function:{name:"website_read_trials",arguments:JSON.stringify(filters)}}]} : {content:comment};
      return route.fulfill({headers:cors,json:{choices:[{message}]}});
    }
    const name = url.pathname.slice(1) || "index.html";
    if (url.origin === site && request.method() === "GET" &&
      /^(?:fonts\/)?[\w-]+\.(?:html|css|js|json|svg|woff2)$/.test(name)) {
      try {
        const body = readFileSync(new URL(name,import.meta.url));
        return route.fulfill({contentType:mime[name.split(".").at(-1)],body});
      } catch { /* Record missing assets with other disallowed requests below. */ }
    }
    unexpected.push(request.method() + " " + url.href);
    return route.abort();
  });
  const at = id => page.locator("#" + id);
  const text = id => at(id).textContent();
  const fit = async () => assert(await page.evaluate(() =>
    document.documentElement.scrollWidth <= innerWidth + 1), "Unexpected horizontal page overflow");
  const ask = async query => {
    await at("query").fill(query);
    await at("send").click();
    await page.waitForFunction(()=>document.querySelector(".controls").inert === false);
  };
  const download = async () => {
    const done = page.waitForEvent("download");
    await at("download").click();
    const file = await done;
    const chunks = [];
    for await (const chunk of await file.createReadStream()) chunks.push(chunk);
    const raw = Buffer.concat(chunks).toString("utf8");
    await file.delete();
    assert(!raw.includes(key) && !raw.includes(question) && !raw.includes(comment));
    const result = JSON.parse(raw);
    assert(!Object.hasOwn(result,"modelExplanation"));
    return result;
  };
  try {
    await page.goto(site + "/");
    await page.waitForFunction(()=>!document.getElementById("download").disabled);
    assert.equal(await text("winner"),"LinearDispatch");
    assert.equal(await at("rows").locator("tr").count(),7);
    assert.deepEqual(await at("trace").locator("strong").allTextContents(),
      ["Site planner","Peak analyst","Verifier"]);
    await fit();
    await ask("Which plan keeps campus demand lowest on peak days?");
    assert.equal(await text("winner"),"RollingReserve");
    assert.equal(await page.locator('[data-goal="peak"]').getAttribute("aria-pressed"),"true");
    await at("outage").click();
    assert.notEqual(await text("winner"),"RollingReserve");
    await at("restore").click();
    assert.equal(await text("winner"),"RollingReserve");
    await ask("Find the cheapest industrial outage plan without LinearDispatch.");
    assert.equal(await at("site").inputValue(),"industrial");
    assert.equal(await at("scenario").inputValue(),"outage");
    assert.match(await text("comparison"),/Differences withheld/);
    assert.match(await text("comparison"),/Unserved load/);
    await at("site").selectOption("all");
    await at("scenario").selectOption("all");
    assert.equal(await text("count"),"180 synthetic days");
    await at("restore").click();
    // Each selection reorders the table. Address checkboxes by solver name.
    const names = await at("rows").locator("input").evaluateAll(nodes=>nodes.map(n=>n.dataset.strategy));
    for (const name of names) await page.locator('[data-strategy="' + name + '"]').uncheck();
    assert.equal(await text("winner"),"No valid plan");
    assert.equal(await text("pickLabel"),"Decision withheld");
    assert(await at("outage").isDisabled());
    assert.equal((await download()).selected,null);
    await fit();
    await at("reset").click();
    assert.equal(await text("winner"),"LinearDispatch");
    assert.equal(await at("rows").locator("input:checked").count(),7);
    assert.equal(await at("site").inputValue(),"campus");
    assert.equal(await at("scenario").inputValue(),"peak");
    await ask(" ");
    assert.match(await text("status"),/Last verified result shown.*type a question/);
    await at("query").fill(question);
    await at("modelPanel").locator("summary").click();
    await at("apiKey").fill(key);
    await at("apiKey").press("Enter");
    assert(await at("query").evaluate(el=>document.activeElement === el));
    assert.equal(await at("apiKey").inputValue(),key);
    assert.equal(modelContacts,0,"Entering a key must never send the prefilled question");
    await ask(question);
    assert.equal(calls.length,2);
    for (const {method,headers,body} of calls) {
      assert.equal(method,"POST");
      assert.equal(headers.authorization,"Bearer " + key);
      assert(!JSON.stringify(body).includes(key));
      assert.equal(body.model,"openrouter/free");
    }
    assert.equal(await at("apiKey").inputValue(),"");
    assert.equal(await text("scope"),"Commercial · Solar drop");
    assert((await text("modelNote")).includes(comment));
    assert.equal(await at("modelNote").locator("b").count(),0);
    const decision = await download();
    assert.equal(decision.selected,await text("winner"));
    assert.equal(decision.model,"openrouter/free");
    await fit();
    providerFailure = true;
    await at("apiKey").fill(key);
    await ask("Try another plan.");
    assert.equal(calls.length,3);
    assert.match(await text("status"),/Last verified result shown.*HTTP 429/);
    assert.equal(await text("winner"),decision.selected);
    assert.equal(await at("apiKey").inputValue(),"");
    await ask("Minimize emissions for a commercial site during a solar drop.");
    assert.match(await text("agentMode"),/Local rules/);
    assert.equal(calls.length,3,"The next question must return to local mode");
    assert(!JSON.stringify(await page.evaluate(()=>[localStorage,sessionStorage])).includes(key));
    assert.deepEqual(errors,[]);
    assert.deepEqual(unexpected,[]);
    console.log("PASS",viewport.width + "x" + viewport.height,
      "questions, fallback, abstention, reset, consent, download, error recovery and viewport");
  } finally { await context.close(); }
}

try {
  await exercise({width:1440,height:900},false);
  await exercise({width:375,height:812},true);
} finally { await browser.close(); }
