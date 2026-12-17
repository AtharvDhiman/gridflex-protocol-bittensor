import { expect, test, type Page } from "@playwright/test";
import { createHash } from "node:crypto";
import demo from "../public/demo.json";

// Stub the provider and calculation only. Run the real Supabase SDK, UI,
// storage adapter and per-user query lifecycle without emailing anyone.
async function fixture(page: Page, github: "disabled" | "enabled" | "unavailable" = "disabled") {
  const url = "https://workspacefixture.supabase.co";
  const requests: string[] = [];
  const provider = {settings:0, authorize:null as URL | null, pkceMatches:false, exchanges:0};
  let emailChallenge: string | undefined;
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
    if (path === "/auth/v1/settings") {
      provider.settings++;
      expect(request.headers().authorization).toBeUndefined();
      expect(request.headers().apikey).toBe("sb_publishable_fixture");
      if (github === "unavailable") return route.abort();
      return route.fulfill({headers,json:{external:{github:github==="enabled"}}});
    }
    if (path === "/auth/v1/authorize") {
      provider.authorize = new URL(request.url());
      const callback = new URL(provider.authorize.searchParams.get("redirect_to")!);
      expect(callback.origin).toBe(new URL(request.frame().url()).origin);
      callback.searchParams.set("code", "single-use-fixture");
      return route.fulfill({status:302,headers:{location:callback.toString()}});
    }
    if (path === "/auth/v1/token") {
      if (new URL(request.url()).searchParams.get("grant_type") === "pkce") {
        provider.exchanges++;
        const data = request.postDataJSON();
        provider.pkceMatches = data.auth_code === "single-use-fixture" &&
          createHash("sha256").update(data.code_verifier).digest("base64url") ===
            (emailChallenge ?? provider.authorize?.searchParams.get("code_challenge"));
        return route.fulfill({headers, json:{
          access_token:"alpha-fixture",token_type:"bearer",expires_in:3600,refresh_token:"alpha-refresh",
          provider_token:"discarded-provider-value",provider_refresh_token:"discarded-provider-refresh",
          user:{id:"alpha",email:"alpha@example.org",role:"authenticated"},
        }});
      }
      const email = request.postDataJSON().email;
      const id = email === "alpha@example.org" ? "alpha" : "bravo";
      return route.fulfill({headers, json: {
        access_token: id + "-fixture", token_type: "bearer", expires_in: 3600,
        refresh_token: id + "-refresh", user: {id, email, role: "authenticated"},
      }});
    }
    if (path === "/auth/v1/logout") return route.fulfill({headers, status: 204});
    if (path === "/auth/v1/recover" || path === "/auth/v1/signup") {
      emailChallenge = request.postDataJSON().code_challenge;
      return route.fulfill({headers, json: path.endsWith("/signup") ? {id: "pending"} : {}});
    }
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
  return {requests, rows, provider};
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

test("GitHub signup uses one PKCE exchange and an exact callback without repository access", async ({page})=>{
  await page.setViewportSize({width:320,height:640});
  const {requests,provider} = await fixture(page,"enabled");
  await page.goto("/console/workspace?return_to=https%3A%2F%2Fexample.org");
  const origin = new URL(page.url()).origin;
  const github = page.getByRole("button",{name:"Continue with GitHub"});
  await expect(github).toBeVisible();
  await page.getByRole("button",{name:"Create account"}).click();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await github.click();
  await expect(page.getByRole("heading",{name:"Private scenario"})).toBeVisible({timeout:15000});
  expect(provider.authorize?.searchParams.get("provider")).toBe("github");
  expect(provider.authorize?.searchParams.get("scopes")).toBeNull();
  expect(provider.authorize?.searchParams.get("code_challenge_method")).toBe("s256");
  expect(provider.authorize?.searchParams.get("redirect_to")).toBe(origin+"/console/workspace/");
  expect(provider.pkceMatches).toBe(true);
  expect(new URL(page.url()).search).toBe("");
  expect(await page.evaluate(()=>[localStorage,sessionStorage].some(storage=>
    JSON.stringify(storage).includes("discarded-provider")))).toBe(false);
  await page.reload();
  await expect(page.getByRole("heading",{name:"Private scenario"})).toBeVisible();
  expect(provider.exchanges).toBe(1);
  await page.getByRole("button",{name:"Sign out"}).click();
  await expect(github).toBeEnabled();
  expect(requests).toEqual([]);
});

for (const action of ["signup", "recovery"]) {
  test(`email ${action} uses its own verifier after backing out of GitHub`, async ({page}) => {
    const {provider} = await fixture(page, "enabled");
    await page.route("https://workspacefixture.supabase.co/auth/v1/authorize?*", route =>
      route.fulfill({contentType: "text/html", body: "<p>Mock consent page</p>"}));
    await page.goto("/console/workspace");
    await page.getByRole("button", {name: "Continue with GitHub"}).click();
    await expect(page.getByText("Mock consent page")).toBeVisible();
    await page.goBack();
    await page.getByLabel("Email address").fill("alpha@example.org");
    if (action === "recovery") {
      await page.getByRole("button", {name: "Forgot password?"}).click();
      await page.getByRole("button", {name: "Send reset link"}).click();
      await expect(page.getByText(/open the reset link/)).toBeVisible();
    } else {
      await page.getByRole("button", {name: "Create account"}).click();
      await page.getByLabel("Password", {exact: true}).fill("fixture-only");
      await page.getByRole("form", {name: "Create account"}).locator("[type=submit]").click();
      await expect(page.getByText(/Check your inbox/)).toBeVisible();
    }
    expect(await page.evaluate(() => sessionStorage.getItem("gridflex-github-flow") === null)).toBe(true);
    await page.goto("/console/workspace/?code=single-use-fixture");
    const heading = action === "recovery" ? "Choose a new password" : "Private scenario";
    await expect(page.getByRole("heading", {name: heading})).toBeVisible();
    expect(provider.pkceMatches).toBe(true);
    expect(provider.exchanges).toBe(1);
  });
}

test("a denied callback clears provider details and supports guest or sign-in retry", async ({page})=>{
  const {provider}=await fixture(page,"enabled");
  await page.goto("/console/workspace?error=access_denied&error_description=provider-text#access_token=unused");
  await expect(page.getByText(/Sign-in cancelled/)).toBeVisible();
  await expect(page.getByRole("button",{name:"Continue with GitHub"})).toBeEnabled();
  await expect(page.getByRole("link",{name:"Continue as a guest"})).toBeVisible();
  await expect(page.getByText("provider-text")).toHaveCount(0);
  expect(page.url()).not.toMatch(/[?#]/);
  expect(provider.exchanges).toBe(0);
});

test("disabled and unreachable providers do not block workspace access",async({page})=>{
  for(const status of ["disabled","unavailable"] as const){
    const {provider}=await fixture(page,status);
    await page.goto("/console/workspace");
    await expect.poll(()=>provider.settings).toBeGreaterThan(0);
    await expect(page.getByRole("button",{name:"Continue with GitHub"})).toHaveCount(0);
    await expect(page.getByLabel("Email address")).toBeVisible();
    await expect(page.getByRole("link",{name:"Continue as a guest"})).toBeVisible();
    await page.unrouteAll({behavior:"wait"});
  }
});
