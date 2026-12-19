// Local integration checks only. The server is started separately.
import assert from "node:assert/strict";
import { chromium } from "../../apps/web/node_modules/playwright/index.mjs";
import { readFile } from "node:fs/promises";

const origin = "http://127.0.0.1:48132";
const get = async query => {
  const response = await fetch(origin + "/study?" + query);
  assert.equal(response.status, 200);
  return response.json();
};
const recorded = JSON.parse(await readFile(new URL("../../apps/web/public/validation.json", import.meta.url)));
const cases = [
  ["LinearDispatch", "competition", "LinearDispatch"],
  ["PowerX", "competition", "PowerX"],
  ["central_portfolio", "competition", "Central portfolio"],
  ["BusinessAsUsual", "competition", "Business as usual"],
  ["competition", "without_linear", "Without LinearDispatch"],
  ["competition", "without_both", "Without both"],
];
for (const [reference, mode, name] of cases) {
  const data = await get(new URLSearchParams({reference,mode}));
  const compared = recorded.comparisons[name];
  assert.equal(data.paired, compared.paired);
  for (const key of ["cost","peak","emissions"]) {
    assert.ok(Math.abs(data.means[key].delta - compared.delta[key]) <= .000051);
  }
  assert.deepEqual(data.wins, mode === "without_both" ? recorded.withoutBoth :
    mode === "without_linear" ? recorded.withoutPrimary : recorded.wins);
}
const outage = await get("site=industrial&condition=outage&reference=BusinessAsUsual");
assert.equal(outage.total, 4);
assert.equal(outage.paired, 0);
assert.equal(outage.means.cost, null);
assert.equal((await fetch(origin + "/study?site=unknown")).status, 400);
assert.equal((await fetch(origin + "/study", {method:"POST"})).status, 405);
console.log("Six aggregate comparisons, zero comparable pairs and GET-only validation passed.");

const browser = await chromium.launch({args:["--enable-unsafe-swiftshader"]});
try {
  for (const width of [320, 1366]) {
    const page = await browser.newPage({viewport:{width,height:900}});
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    page.setDefaultTimeout(8000);
    await page.goto(origin + "/");
    const fit = async () => assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.getByText("180 of 180 cases comparable.", {exact:false}).waitFor();
    await fit();
    await page.getByLabel("Building").selectOption("industrial");
    await page.getByLabel("Scenario").selectOption("outage");
    await page.getByLabel("Compare against").selectOption("BusinessAsUsual");
    await page.getByText("No comparable cases.", {exact:false}).waitFor();
    await fit();
    await page.getByLabel("Solver availability").selectOption("without_both");
    await page.getByLabel("Compare against").selectOption("competition");
    await page.getByText("4 of 4 cases comparable.", {exact:false}).waitFor();
    await page.locator("summary").click();
    assert.equal(await page.locator("tbody tr").count(),4);
    assert.doesNotMatch(await page.locator("#wins").innerText(), /PowerX|LinearDispatch/);
    await fit();
    await page.getByRole("button", {name:"Reset"}).click();
    await page.getByText("180 of 180 cases comparable.", {exact:false}).waitFor();
    assert.deepEqual(errors,[]);
    await page.close();
    console.log(width, "px controls, outage, table and reset passed.");
  }
  if (process.argv.includes("--simulator")) {
    for (const [width, mode, solvers] of [[360,"quick",2], [1440,"full",6]]) {
      const page = await browser.newPage({viewport:{width,height:860}, serviceWorkers:"block"});
      const errors = [];
      page.on("pageerror", e => errors.push(e.message));
      await page.route("**/*", route => {
        const url = new URL(route.request().url());
        if (/^https?:$/.test(url.protocol) &&
            (url.origin !== origin || /^\/(api|health)\//.test(url.pathname))) {
          errors.push("Unexpected request " + url.pathname);
          return route.abort();
        }
        return route.continue();
      });
      await page.goto(origin + "/");
      await page.getByRole("link", {name:"Open simulator"}).click();
      await page.waitForURL(origin + "/console/scenarios/index.html");
      await page.getByLabel("Scenario name").fill("Local " + mode);
      await page.getByLabel("Browser solver").selectOption(mode);
      await page.getByRole("button", {name:"Run simulation"}).click();
      await page.getByRole("status").filter({hasText:"Verified."}).first().waitFor({timeout:120000});
      const result = await page.evaluate(() => JSON.parse(sessionStorage.getItem("gridflex-browser-simulations")).result);
      assert.equal(result.provenance, "simulation");
      assert.equal(result.execution, "browser-wasm");
      assert.equal(result.miners.length, solvers);
      assert.ok(result.miners.some(m => m.name === result.winner && m.report.valid));
      assert.deepEqual(errors, []);
      await page.close();
      console.log(width, "px simulator", mode, solvers, "solvers verified.");
    }
  }
} finally {
  await browser.close();
}
