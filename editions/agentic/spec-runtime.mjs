// Run from the repository with node editions/agentic/spec-runtime.mjs.
// Chromium receives all files and model fixtures from Playwright. Nothing leaves the test browser.
import {strict as assert} from "node:assert";
import {readFileSync} from "node:fs";
import {chromium} from "../../apps/web/node_modules/playwright/index.mjs";
import "./agent-cases.mjs";

const source = name => readFileSync(new URL(name, import.meta.url), "utf8");
const network = JSON.parse(source("agent-network.json"));
const origin = "https://local.gridflex.test";
const peer = "https://energy.gridflex.test";
const reqs = [], thirdParties = [], modelCalls = [];
const visitor = "temporary-fixture-only";
const modelOptions = {site:"industrial", scenario:"aging", goal:"carbon", offline:["PowerX"]};
let altered = null, modelReturn = "stream", tamper = false;
const browser = await chromium.launch();
try {
  const page = await browser.newPage({serviceWorkers:"block"});
  const pageErrors = [];
  page.on("pageerror", error => pageErrors.push(error.message));
  await page.route("**/*", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const name = url.pathname.split("/").pop();
    const headers = {"Access-Control-Allow-Origin":"*"};
    reqs.push(url.href);
    if (url.origin === "https://openrouter.ai") {
      if (request.method() === "OPTIONS") return route.fulfill({headers:{...headers,
        "Access-Control-Allow-Headers":"content-type,authorization","Access-Control-Allow-Methods":"POST"}});
      assert.equal(url.pathname, "/api/v1/chat/completions");
      assert.equal(request.headers()["authorization"], "Bearer " + visitor);
      assert(!request.postData().includes(visitor));
      const body = request.postDataJSON();
      modelCalls.push(body);
      if (body.tool_choice === "none") {
        assert.equal(body.messages.length,4);
        assert.equal(body.messages[2].tool_calls[0].function.name,"peak_analyst");
        assert.equal(body.messages[3].tool_call_id,"call_test");
        const result = JSON.parse(body.messages[3].content);
        assert.equal(result.days,4);
        assert.equal(result.synthetic,true);
        assert(!("cases" in result));
        assert(!("trace" in result));
        const content = modelReturn === "unsafe" ? visitor : "Compare the alternatives.";
        if (modelReturn === "stream") return route.fulfill({headers,contentType:"text/event-stream",
          body:"data: " + JSON.stringify({choices:[{delta:{content}}]}) + "\n\ndata: [DONE]\n\n"});
        if (modelReturn === "late error") return route.fulfill({headers,status:503,body:"Unavailable"});
        return route.fulfill({headers,json:{choices:[{message:{content}}]}});
      }
      assert.equal(body.tool_choice,"required");
      const params = JSON.stringify(modelReturn === "invalid" ? {...modelOptions, site:"unknown"} : modelOptions);
      const call = {name:"peak_analyst", arguments:params};
      if (modelReturn === "stream") {
        const events = [{name:call.name,arguments:params.slice(0,9)}, {arguments:params.slice(9)}]
          .map((fragment,i) => "data: " + JSON.stringify({choices:[{delta:{
            tool_calls:[{index:0, id:i?"":"call_test", function:fragment}]}}]}) + "\n\n");
        return route.fulfill({headers,contentType:"text/event-stream",body:events.join("") + "data: [DONE]\n\n"});
      }
      if (modelReturn === "unavailable") return route.fulfill({headers,status:429,body:visitor});
      return route.fulfill({headers,json:{choices:[{message:{tool_calls:[{id:"call_test",function:call}]}}]}});
    }
    if (url.origin === peer) {
      thirdParties.push(url.href);
      assert(!request.headers().authorization && !request.headers().cookie && !request.postData());
    }
    if (url.origin !== origin && url.origin !== peer) return route.abort();
    if (!name) return route.fulfill({contentType:"text/html",body:'<!doctype html><script src="./runtime.js"></script>'});
    if (["runtime.js","agent-actions.js"].includes(name))
      return route.fulfill({contentType:"application/javascript",body:source(name)});
    if (name === "agent-network.json" && altered) return route.fulfill({headers,json:altered});
    if (name === "agent-cases.json" && tamper) {
      const data = JSON.parse(source(name));
      data.cases[0].scores.PowerX[1] = 0;
      return route.fulfill({headers,json:data});
    }
    if (["agent-manifest.json","agent-network.json","agent-cases.json","links.json"].includes(name))
      return route.fulfill({headers,contentType:"application/json",body:source(name)});
    return route.abort();
  });
  await page.goto(origin + "/nested/");
  await page.evaluate(() => {
    window.steps = [];
    window.events = [];
    window.addEventListener("gridflex:step", e => steps.push(e.detail.agent));
    window.addEventListener("gridflex:result", e => events.push(e.detail));
    return GridFlexAgents.ready();
  });
  const run = opts => page.evaluate(o => GridFlexAgents.run(o),opts);
  const ask = text => page.evaluate(q => GridFlexAgents.ask(q),text);
  const initial = await run({});
  assert.equal(initial.cases,4);
  assert.equal(initial.selected,"LinearDispatch");
  assert.equal(initial.savings.toFixed(2),"59.65");
  assert.equal(initial.peakReduction.toFixed(2),"10.00");
  assert.deepEqual(await page.evaluate(() => steps),["Site planner","Peak analyst","Verifier"]);
  assert.deepEqual(await page.evaluate(() => events[0]),initial);
  const cachedRequests = reqs.length;
  await page.context().setOffline(true);
  assert.equal((await ask("Which plan keeps campus demand lowest on peak days?")).selected,"RollingReserve");
  assert.equal((await ask("Minimise demand during a commercial campus load event")).scenario,"campus");
  assert.equal((await page.evaluate(()=>GridFlexAgents.ask("Reduce peak demand", {scenario:"outage"}))).scenario,"outage");
  assert.equal((await ask("Lower grid demand during a heatwave")).goal,"peak");
  assert.equal((await run({goal:"carbon"})).selected,"EcoMind");
  const outage = await ask("Find the cheapest industrial outage plan without LinearDispatch.");
  assert(outage.selected && outage.selected !== "LinearDispatch");
  assert.equal(outage.savings,null);
  assert.equal(outage.baseline.count,0);
  assert(outage.shed > 0);
  const combined = await run({site:"all",scenario:"all"});
  assert.equal(combined.cases,180);
  assert.equal(combined.baseline.count,164);
  const noPlan = await run({offline:initial.strategies.map(s=>s.name)});
  assert.equal(noPlan.selected,null);
  assert.equal(noPlan.cost,null);
  assert.equal(noPlan.savings,null);
  await assert.rejects(run({goal:"finance"}),/Invalid goal/);
  await assert.rejects(run({site:"other"}),/Invalid site/);
  await assert.rejects(run({offline:["PowerX","PowerX"]}),/Invalid offline/);
  await assert.rejects(ask(""),/Invalid request/);
  assert.equal(reqs.length,cachedRequests);
  await page.context().setOffline(false);
  console.log("PASS local agents, arguments, alternatives, offline replay, matched pairs and abstention");
  const response = await page.evaluate(args => GridFlexAgents.mcp({jsonrpc:"2.0",id:1,method:"tools/call",
    params:{name:"website_audit_selection",arguments:args}}),modelOptions);
  assert.equal(response.result.structuredContent.selected,(await run(modelOptions)).selected);
  const moduleName = JSON.parse(source("agent-manifest.json")).actions.module;
  const actions = await page.evaluate(async ({moduleName,args}) => {
    const {registerActions} = await import(moduleName);
    const registry = [];
    registerActions({register:action=>registry.push(action)});
    const [rank, audit] = await Promise.all(registry.map(action=>action.execute(args)));
    return {names:registry.map(action=>action.name), read:registry.every(action=>action.effect==="read"),
      first:rank.strategies[0].name, selected:audit.selected};
  }, {moduleName,args:modelOptions});
  assert.deepEqual(actions.names,["read_trials","audit_selection"]);
  assert(actions.read && actions.first === actions.selected && actions.selected === response.result.structuredContent.selected);
  const denied = await page.evaluate(() => GridFlexAgents.mcp({jsonrpc:"2.0",id:1,method:"tools/call",
    params:{name:"write",arguments:{}}}));
  assert.equal(denied.error.code,-32602);
  const peerQuery = (name, approve = true) => page.evaluate(({url,approve}) =>
    GridFlexAgents.askPeer(url, "Campus peak", {}, () => approve),{url:peer+"/lab/"+name,approve});
  await assert.rejects(peerQuery("gridflex",false),/Contact denied/);
  assert.equal(thirdParties.length,0);
  await assert.rejects(peerQuery("another"),/exact peer match/);
  assert.equal(thirdParties.length,1);
  assert.equal((await peerQuery("gridflex")).selected,"RollingReserve");
  assert.equal(thirdParties.length,3);
  for (const [mutate, reason] of [
    [g=>g.tools[1].name="verifier",/duplicate agent/],
    [g=>g.tools[1].tools=["site_planner"],/cycle/],
    [g=>g.tools[0].tools=["missing"],/Missing agent/],
    [g=>g.tools[0].script="unsupported",/unsupported/],
    [g=>g.tools[3].toolbox="external",/Unsupported or duplicate site action/],
    [g=>g.max_steps=1,/budget exceeded/],
    [g=>g.tools[0].allow.to_downstream.sly_data=["anything"],/unsupported/],
  ]) {
    altered=structuredClone(network);
    mutate(altered);
    await assert.rejects(peerQuery("gridflex"), reason);
  }
  altered=null;
  console.log("PASS read-only MCP adapter, exact peer discovery, consent, private context, graph and budget checks");
  const remote = (approve = true, override = {}) => page.evaluate(({visitor,approve,override}) =>
    GridFlexAgents.ask("Select a low carbon industrial plan.", {}, {key:visitor, confirm:()=>approve, ...override}),
    {visitor,approve,override});
  await assert.rejects(remote(false),/Contact denied/);
  await assert.rejects(remote(true,{model:"paid"}),/Only the free/);
  await assert.rejects(remote(true,{router:"https://other.example"}),/Only the free/);
  assert.equal(modelCalls.length,0);
  const remoteAnswer = await remote();
  assert.equal(remoteAnswer.selected,(await run(modelOptions)).selected);
  assert.equal(remoteAnswer.scenario,"aging");
  assert.equal(modelCalls.length,2);
  assert.equal(remoteAnswer.modelExplanation,"Compare the alternatives.");
  assert.deepEqual(modelCalls[0].tools,modelCalls[1].tools);
  assert.equal(modelCalls[0].model,"openrouter/free");
  assert.equal(modelCalls[0].messages[0].content,network.tools[0].instructions);
  modelReturn = "json";
  assert.equal((await remote()).goal,"carbon");
  modelReturn = "invalid";
  await assert.rejects(remote(),/Invalid site/);
  modelReturn = "unavailable";
  await assert.rejects(remote(),/HTTP 429/);
  assert.equal(modelCalls.length,6);
  modelReturn = "late error";
  const degraded = await remote();
  assert.equal(degraded.selected,remoteAnswer.selected);
  assert.equal(degraded.modelExplanation,"");
  modelReturn = "unsafe";
  assert.equal((await remote()).modelExplanation,"");
  assert.equal(modelCalls.length,10);
  assert(!JSON.stringify(await page.evaluate(()=>[events,localStorage,sessionStorage])).includes(visitor));
  tamper = true;
  await page.reload();
  await assert.rejects(run({}),/recorded digest/);
  assert.deepEqual(pageErrors,[]);
  console.log("PASS offline OpenRouter fixtures, streamed/JSON tools, no persisted credentials, untrusted arguments and errors");
} finally { await browser.close(); }
