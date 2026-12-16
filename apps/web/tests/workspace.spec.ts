import { expect, test, type Page } from "@playwright/test";
import demo from "../public/demo.json";

// Stub the provider and calculation only. Run the real Supabase SDK, UI,
// storage adapter and per-user query lifecycle without emailing anyone.
async function fixture(page: Page) {
  const url = "https://workspacefixture.supabase.co";
  const requests: string[] = [];
  const rows = new Map<string, {id: string; scenario: typeof demo.scenario; result: typeof demo | null}>();
  await page.route("**/cloud.json", route => route.fulfill({json: {url, publishableKey: "sb_publishable_fixture"}}));
  await page.route("**/compute/dispatch-worker.mjs", route => route.fulfill({
    contentType: "text/javascript",
    body: `self.onmessage = ({data}) => self.postMessage({value:{...${JSON.stringify(demo)},scenario:data.data,execution:"browser-wasm"}});`,
  }));
  await page.route(url + "/**", route => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    const headers = {"access-control-allow-origin": "*"};
    if (path === "/auth/v1/token") {
      const email = request.postDataJSON().email;
      const id = email === "alpha@example.org" ? "alpha" : "bravo";
      return route.fulfill({headers, json: {
        access_token: id + "-fixture", token_type: "bearer", expires_in: 3600,
        refresh_token: id + "-refresh", user: {id, email, role: "authenticated"},
      }});
    }
    if (path === "/auth/v1/logout") return route.fulfill({headers, status: 204});
    if (path === "/auth/v1/recover") return route.fulfill({headers, json: {}});
    if (path === "/auth/v1/signup") return route.fulfill({headers, json: {id: "pending"}});
    const account = request.headers().authorization?.split(" ")[1];
    if (!["alpha-fixture", "bravo-fixture"].includes(account)) return route.fulfill({headers, status: 401});
    const row = rows.get(account);
    const args = request.postDataJSON();
    if (path === "/rest/v1/rpc/gf_workspace_list") return route.fulfill({headers,
      json: row ? [{id: row.id, scenario: row.scenario, has_result: !!row.result,
        provenance: "user-simulation", created_at: new Date().toISOString()}] : []});
    if (path === "/rest/v1/rpc/gf_workspace_save") {
      rows.set(account, {id: "one", scenario: args.p_scenario, result: args.p_result});
      return route.fulfill({headers, json: "one"});
    }
    if (path === "/rest/v1/rpc/gf_workspace_get" && args.p_id === row?.id) return route.fulfill({headers, json: row});
    if (path === "/rest/v1/rpc/gf_workspace_delete") {
      return route.fulfill({headers, json: args.p_id === row?.id && rows.delete(account)});
    }
    return route.fulfill({headers, status: 404});
  });
  page.on("request", request => {
    // A signed-out local user can fetch existing local records. Private saves,
    // requests with credentials and private computations must not use that API.
    if (!request.url().startsWith(url) && (request.headers().authorization ||
      request.url().includes("/api/v1/simulations") ||
      (request.url().includes("/api/v1/scenarios") && request.method() !== "GET"))) {
      requests.push(new URL(request.url()).pathname);
    }
  });
  return {requests, rows};
}

async function signIn(page: Page, name: string) {
  await page.getByLabel("Email address").fill(name + "@example.org");
  await page.getByLabel("Password", {exact: true}).fill("fixture-only");
  await page.getByRole("form", {name: "Sign in"}).locator("[type=submit]").click();
  await expect(page.getByRole("heading", {name: "Private scenario"})).toBeVisible();
}

test("cloud saves survive reload, stay separate between accounts and never enter the guest API", async ({page}) => {
  const {requests, rows} = await fixture(page);
  await page.goto("/console/workspace");
  await signIn(page, "alpha");
  await page.getByLabel("Scenario name").fill("Harbour EV fleet");
  await page.getByRole("button", {name: "Save to cloud"}).click();
  await expect(page.getByText(/Inputs only/)).toBeVisible();
  await page.getByRole("button", {name: "Run simulation"}).click();
  await expect(page.getByRole("heading", {name: "Harbour EV fleet"})).toBeVisible();
  await page.getByRole("button", {name: "Save with result"}).click();
  await expect(page.getByText(/With result ·/)).toBeVisible();
  expect(rows.get("alpha-fixture")?.result?.provenance).toBe("simulation");
  await page.reload();
  await page.getByRole("button", {name: /Harbour EV fleet With result/}).click();
  await expect(page.getByRole("heading", {name: "Harbour EV fleet"})).toBeVisible();
  await expect(page.getByLabel("Scenario name")).toHaveValue("Harbour EV fleet");
  await page.getByLabel("Scenario name").fill("Modified");
  await expect(page.getByRole("heading", {name: "Harbour EV fleet"})).toHaveCount(0);
  expect(await page.evaluate(() => ["gridflex-token", "gridflex-last-job", "gridflex-browser-simulations"]
    .map(key => sessionStorage.getItem(key)))).toEqual([null, null, null]);
  await page.getByRole("button", {name: "Sign out"}).click();
  await signIn(page, "bravo");
  await expect(page.getByText("0 of 50 saved")).toBeVisible();
  await expect(page.getByText("Harbour EV fleet")).toHaveCount(0);
  await page.getByRole("button", {name: "Sign out"}).click();
  await signIn(page, "alpha");
  await page.getByRole("button", {name: "Delete Harbour EV fleet"}).click();
  await page.getByRole("button", {name: "Cancel"}).click();
  await page.getByRole("button", {name: "Delete Harbour EV fleet"}).click();
  await page.getByRole("button", {name: "Delete permanently"}).click();
  await expect(page.getByText("0 of 50 saved")).toBeVisible();
  expect(requests).toEqual([]);
});

test("mobile signup, recovery and long names fit at 320 px", async ({page}) => {
  await page.setViewportSize({width: 320, height: 640});
  await fixture(page);
  await page.goto("/console/workspace");
  await page.getByRole("button", {name: "Create account"}).click();
  await page.getByLabel("Email address").fill("alpha@example.org");
  await page.getByLabel("Password", {exact: true}).fill("fixture-only");
  await page.getByRole("form", {name: "Create account"}).locator("[type=submit]").click();
  await expect(page.getByText(/Check your inbox/)).toBeVisible();
  await page.getByRole("button", {name: "Forgot password?"}).click();
  await page.getByRole("button", {name: "Send reset link"}).click();
  await expect(page.getByText(/open the reset link/)).toBeVisible();
  await page.getByRole("button", {name: "Back to sign in"}).click();
  await signIn(page, "alpha");
  await page.getByLabel("Scenario name").fill("X".repeat(72));
  await page.getByRole("button", {name: "Save to cloud"}).click();
  await expect(page.getByText(/Inputs only/)).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});

test("cloud configuration failure leaves guest use available", async ({page}) => {
  await page.route("**/cloud.json", route => route.fulfill({status: 503}));
  await page.goto("/console/workspace");
  await expect(page.getByRole("heading", {name: "Cloud unavailable"})).toBeVisible();
  await page.getByRole("link", {name: "Create scenario"}).click();
  await expect(page.getByRole("button", {name: "Run simulation"})).toBeEnabled();
});
