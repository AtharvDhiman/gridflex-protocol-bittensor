import { expect, test, type Page } from "@playwright/test";
import { miners } from "../public/deployment-721.json";
import { owner_hotkey } from "../public/registration-721.json";

// Reuse public development addresses for the simulated session keys only.
const session = [
  "5G3b47fgbNG5E9w5Q6BAbBHrqQ9R6i7HQQ2RTVbL8s2SbTZ5",
  "5FgVbLmNLtQyYRqQvtHDWvTSurk19ssB5UMuTXWrpvmP6i6w",
  "5DXptSs6dHFMfEh8RcDbe12wGK1RyF2u9FnYi9DjL1gy6wU2",
];

function snapshot(block = 9000001, age = 5, linearReward = 0.81, historySize = 2) {
  const now = Math.floor(Date.now() / 1000);
  const rows = miners.map(({ uid, hotkey }) => ({
    uid, hotkey, session: session[uid], valid: true,
    strategy: uid === 1 ? "LinearDispatch" : "PowerX",
    reward: uid === 1 ? linearReward : 0.9225, latency_ms: uid === 1 ? 34 : 57,
    weight: uid === 1 ? 0.48 : 0.52,
  }));
  const last = { block, evaluated_at: now - age, verified_replies: 2, miners: rows };
  const offsets = Array.from({ length: historySize }, (_, i) => historySize - i - 1);
  const history = offsets.map(offset => ({
    block: block - 15 * offset, evaluated_at: last.evaluated_at - 180 * offset,
    verified_replies: 2,
    miners: [...rows].reverse().map(({ uid, reward, latency_ms, valid }) => ({ uid, reward, latency_ms, valid })),
  }));
  return {
    schema: 1, netuid: 721, mode: "offchain-delegated", chain_writes: false,
    operator_count: 1, interval_s: 180, server_time: now, status: "online",
    validator: { uid: 0, hotkey: owner_hotkey, session: session[0], permit: true, expires_at: now + 86400 },
    last_round: last, history,
  };
}

function diagnosticSnapshot() {
  const data = snapshot();
  const scored = data.last_round.miners.map(miner => miner.uid === 1 ? {
    ...miner, valid: false, reward: 0, weight: 0,
    violations: ["terminal-soc", "ev-departure"],
    contributions: { cost: 0, peak: 0, robustness: 0, carbon: 0, battery: 0, latency: 0 },
  } : {
    ...miner, weight: 1, violations: [],
    contributions: { cost: 0.3125, peak: 0.19, robustness: 0.14, carbon: 0.14, battery: 0.095, latency: 0.045 },
  });
  return {
    ...data,
    last_round: { ...data.last_round, challenge_digest: "0123456789abcdef".repeat(4), miners: scored },
    history: data.history.map(round => ({
      ...round,
      miners: (round.block === data.last_round.block ? scored : data.last_round.miners)
        .map(({ uid, reward, latency_ms, valid, weight }) => ({ uid, reward, latency_ms, valid, weight })),
    })),
  };
}

async function feed(page: Page, read: () => ReturnType<typeof snapshot> | null,
  monitor: () => {status:number; json:object} = () => ({status:404, json:{}})) {
  await page.route(url => url.pathname === "/health/monitor", route => route.fulfill({
    ...monitor(), headers: { "Access-Control-Allow-Origin": "*" },
  }));
  await page.route(url => url.pathname === "/v1/live", route => {
    const data = read();
    return route.fulfill({
      status: data ? 200 : 503, json: data ?? { error: "unavailable" },
      headers: { "Access-Control-Allow-Origin": "*" },
    });
  });
}

const status = (page: Page, value: string) =>
  page.getByRole("main").getByRole("status").filter({ hasText: value });

test("a verified advisory during a pause never replaces the last complete leaderboard",async({page})=>{
  const data=snapshot();
  data.status="paused";
  await feed(page,()=>data);
  await page.route("**/v1/continuity",route=>route.fulfill({
    headers:{"Access-Control-Allow-Origin":"*"},
    json:{mode:data.mode, operator_count:1, chain_writes:false, status:"advisory-only", scored:false,
      uid:2,strategy:"PowerX",block:data.last_round.block+15,
      evaluated_at:data.server_time-1, expires_at:data.server_time+150},
  }));
  await page.goto("/console/live/");
  const notice=page.getByText(/Backup plan from PowerX/);
  await expect(notice).toBeVisible();
  await expect(page.locator(".live-rankings li[data-uid]")).toHaveCount(2);
  data.status="online";
  await page.getByRole("button",{name:"Refresh live data"}).click();
  await expect(notice).toHaveCount(0);
});
const rankings = (page: Page) =>
  page.getByRole("list", { name: "Miner rankings" }).getByRole("listitem");
const refresh = (page: Page) => page.getByRole("button", { name: "Refresh live data" });

test("live view ranks both solvers and refreshes off-chain validator evidence", async ({ page }) => {
  let current = snapshot();
  await feed(page, () => current);
  await page.goto("/console");
  await page.getByRole("navigation", { name: "Console navigation" })
    .getByRole("link", { name: "Live leaderboard" }).click();
  await expect(page.getByRole("heading", {name:"Live leaderboard", exact:true}))
    .toBeVisible({timeout:20_000});
  await expect(status(page, "Online")).toBeVisible();
  const main = page.getByRole("main");
  await expect(main.getByRole("heading", { name: "Validator monitor" })).toBeVisible();
  await expect(main.locator(".live-worker-check")).toContainText("Unavailable");
  await expect(main.getByRole("heading", { name: "Round history" })).toBeVisible();
  await expect(main.getByText("2 / 2", { exact: true })).toBeVisible();
  const chart = main.getByRole("group", { name: "Chart metric" });
  await chart.getByRole("button", { name: "Latency" }).click();
  await expect(chart.getByRole("button", { name: "Latency" })).toHaveAttribute("aria-pressed", "true");
  await expect(main).toContainText("9,000,001");
  await expect(main).toContainText(/off-chain/i);
  await expect(main).toContainText(/single operator/i);
  await expect(main).toContainText(/no chain writes/i);
  const rows = rankings(page);
  await expect(rows).toHaveCount(2);
  await expect(rows.first()).toContainText("PowerX");
  await expect(rows.first()).toContainText("92.25%");
  await expect(rows.last()).toContainText("LinearDispatch");
  for (const miner of current.last_round.miners) {
    await expect(main.getByRole("link", { name: miner.strategy + " health" }))
      .toHaveAttribute("href", new RegExp("/miners/" + miner.uid + "/health/ready$"));
  }
  current = snapshot(9000016, 5, 0.97, 60);
  await refresh(page).click();
  await expect(main).toContainText("9,000,016");
  await expect(rows.first()).toContainText("LinearDispatch");
});

test("worker self-check reports its latest sample independently of the live rankings", async ({page}) => {
  await page.setViewportSize({width:320, height:680});
  const current = snapshot();
  const base = {source:"worker-local", revision:null, interval_s:60};
  const sample = {checked_at:current.server_time - 3, block:current.last_round.block,
    status:"pass", validator_ready:true, ready_miners:[1,2]};
  const failed = {...sample, status:"fail", ready_miners:[1]};
  let response = {status:503, json:{...base, status:"starting", samples:[] as typeof sample[]}};
  await feed(page, () => current, () => response);
  const initial = page.waitForResponse("**/health/monitor");
  await page.goto("/console/live");
  await initial;
  const row = page.locator(".live-worker-check");
  await expect(row).toContainText("Worker self-check");
  await expect(row).toContainText("Every minute");
  await expect(row).toContainText("Pending");
  await expect(row.locator("time")).toHaveCount(0);

  response = {status:200, json:{...base, status:"pass", samples:[{...failed, checked_at:sample.checked_at - 60}, sample]}};
  await refresh(page).click();
  await expect(row).toContainText("Passed");
  await expect(row.locator("time")).toHaveAttribute("datetime", new Date(sample.checked_at * 1000).toISOString());
  response = {status:503, json:{...base, status:"stale", samples:[{...sample, checked_at:current.server_time - 120}]}};
  await refresh(page).click();
  await expect(row).toContainText("Stale");
  response = {status:503, json:{...base, status:"fail", samples:[failed]}};
  await refresh(page).click();
  await expect(row).toContainText("Failed");
  await expect(status(page, "Online")).toBeVisible();

  // A malformed success cannot keep the previous reading or pass with just one miner.
  response = {status:200, json:{...base, status:"pass", samples:[{...sample, ready_miners:[1]}]}};
  await refresh(page).click();
  await expect(row).toContainText("Unavailable");
  await expect(row.locator("time")).toHaveCount(0);
  await expect(status(page, "Online")).toBeVisible();
  await expect(rankings(page)).toHaveCount(2);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});

test("historical rank counts infeasible schedules and can differ from the latest round", async ({page}) => {
  const current = snapshot();
  const prior = current.history[0].miners.find(m => m.uid === 2)!;
  prior.valid = false;
  prior.reward = 0;
  await feed(page, () => current);
  await page.goto("/console/live");
  await expect(rankings(page).first()).toContainText("PowerX");
  const rows = page.getByRole("list", {name:"Historical rankings"}).getByRole("listitem");
  await expect(rows.first()).toContainText("LinearDispatch");
  await expect(rows.first()).toContainText("81.00%");
  await expect(rows.last()).toContainText("50.00%");
  await expect(page.getByText("2 completed pairs")).toBeVisible();
});

test("proposed weight history and round diagnostics explain a rejected response", async ({ page }) => {
  const detailed = diagnosticSnapshot();
  let current: ReturnType<typeof snapshot> = detailed;
  await feed(page, () => current);
  await page.goto("/console/live");
  await expect(status(page, "Online")).toBeVisible();
  const chart = page.getByRole("group", { name: "Chart metric" });
  const weight = chart.getByRole("button", { name: "Proposed weight" });
  await weight.click();
  await expect(weight).toHaveAttribute("aria-pressed", "true");
  const history = page.getByRole("group", { name: "Proposed weight history" });
  await expect(history).toBeVisible();
  await expect(page.getByText("Proposed weights are off-chain estimates.")).toBeVisible();
  // Hover the earlier round to distinguish historical weights from rewards and latest weights.
  const position = await history.evaluate(el => ({ x: el.clientWidth * 0.4, y: el.clientHeight * 0.5 }));
  await history.hover({ position });
  await expect(history.getByText("48.00%", { exact: true })).toBeVisible();
  await expect(history.getByText("52.00%", { exact: true })).toBeVisible();

  await page.setViewportSize({ width: 320, height: 680 });
  const summary = page.locator("summary").filter({ hasText: "Round diagnostics" });
  const digest = page.getByText(detailed.last_round.challenge_digest, { exact: true });
  await expect(digest).toBeHidden();
  await summary.click();
  await expect(digest).toBeVisible();
  const winner = page.getByRole("region", { name: "PowerX diagnostics" });
  for (const label of ["Operating cost", "Peak demand", "Robustness", "Carbon emissions", "Battery health", "Latency"]) {
    await expect(winner).toContainText(label);
  }
  await expect(winner).toContainText("31.25%");
  await expect(rankings(page).last()).toContainText("Infeasible");
  const rejected = page.getByRole("region", { name: "LinearDispatch diagnostics" });
  await expect(rejected).toContainText("terminal-soc");
  await expect(rejected).toContainText("ev-departure");
  await expect(winner).not.toContainText("terminal-soc");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);

  // Older snapshots omit diagnostics and weights. Never reuse the previous round's details.
  current = snapshot(9000016);
  await refresh(page).click();
  await expect(page.getByRole("main")).toContainText("9,000,016");
  await expect(status(page, "Online")).toBeVisible();
  await expect(summary).toHaveCount(0);
  await expect(weight).toHaveCount(0);
  await expect(history).toHaveCount(0);
});

test("mobile live view has no simulated fallback and reports stale data on recovery", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 680 });
  let available = false;
  await feed(page, () => available ? snapshot(9000021, 700) : null);
  await page.goto("/console/live");
  await expect(status(page, "Offline")).toBeVisible();
  await expect(rankings(page)).toHaveCount(0);
  available = true;
  await refresh(page).click();
  await expect(status(page, "Stale")).toBeVisible();
  await expect(rankings(page)).toHaveCount(2);
  await page.locator("summary").filter({ hasText: "Public keys" }).click();
  await expect(page.getByText(owner_hotkey, { exact: true })).toBeVisible();
  await expect(page.getByText(session[0], { exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});

test("the monitor picks up a new block without a manual refresh", async ({ page }) => {
  await page.clock.install();
  let current = snapshot();
  await feed(page, () => current);
  await page.goto("/console/live");
  await expect(status(page, "Online")).toBeVisible();
  current = snapshot(9000031);
  await page.clock.fastForward(31000);
  await expect(page.getByRole("main")).toContainText("9,000,031");
});

test("another subnet cannot supply the live leaderboard", async ({ page }) => {
  await feed(page, () => ({ ...snapshot(), netuid: 722 }));
  await page.goto("/console/live");
  await expect(status(page, "Offline")).toBeVisible();
  await expect(rankings(page)).toHaveCount(0);
  await expect(page.getByRole("main")).not.toContainText("9,000,001");
});

test("malformed history cannot supply rankings or validator evidence", async ({ page }) => {
  const duplicate = snapshot();
  duplicate.history[0].block = duplicate.last_round.block;
  const regressed = snapshot();
  regressed.history[0].evaluated_at = regressed.last_round.evaluated_at + 1;
  const mismatchedBlock = snapshot();
  mismatchedBlock.last_round.block++;
  const mismatchedScore = snapshot();
  mismatchedScore.history[1].miners[0].reward = 0.01;
  const mismatchedWeight = diagnosticSnapshot();
  mismatchedWeight.history[1].miners[0].weight = 0.2;
  const mismatchedReward = diagnosticSnapshot();
  mismatchedReward.last_round.miners[1].contributions.cost = 0.01;
  const duplicateViolation = diagnosticSnapshot();
  duplicateViolation.last_round.miners[0].violations.push("terminal-soc");
  const invalidDigest = diagnosticSnapshot();
  invalidDigest.last_round.challenge_digest = "invalid";
  const rejectedReward = snapshot();
  rejectedReward.history[0].miners[0].valid = false;
  const rejectedWeight = diagnosticSnapshot();
  Object.assign(rejectedWeight.history[0].miners[0], {valid: false, reward: 0});
  const badTotal = snapshot();
  badTotal.last_round.miners[0].weight = 0.7;
  const partialPair = snapshot();
  Object.assign(partialPair.history[0].miners[0], {weight: 0.48});
  const cases = {
    oversized: snapshot(9000001, 5, 0.81, 61),
    future: snapshot(9000001, -1),
    missing: snapshot(9000001, 5, 0.81, 0),
    duplicate, regressed, mismatchedBlock, mismatchedScore,
    mismatchedWeight, mismatchedReward, duplicateViolation, invalidDigest,
    rejectedReward, rejectedWeight, badTotal, partialPair,
  };
  let current = duplicate;
  await feed(page, () => current);
  for (const [name, data] of Object.entries(cases)) {
    await test.step(name, async () => {
      current = data;
      await page.goto("/console/live");
      await expect(status(page, "Offline")).toBeVisible();
      await expect(rankings(page)).toHaveCount(0);
      await expect(page.getByRole("main")).not.toContainText("9,000,001");
    });
  }
});

test("a missing permit or expired authorization overrides an online flag", async ({ page }) => {
  const data = snapshot();
  data.validator.permit = false;
  await feed(page, () => data);
  await page.goto("/console/live");
  await expect(status(page, "Paused")).toBeVisible();
  data.validator.permit = true;
  data.validator.expires_at = data.server_time - 1;
  await refresh(page).click();
  await expect(status(page, "Expired")).toBeVisible();
});
