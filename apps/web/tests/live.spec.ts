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

async function feed(page: Page, read: () => ReturnType<typeof snapshot> | null) {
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
const rankings = (page: Page) =>
  page.getByRole("list", { name: "Miner rankings" }).getByRole("listitem");
const refresh = (page: Page) => page.getByRole("button", { name: "Refresh live data" });

test("live view ranks both solvers and refreshes off-chain validator evidence", async ({ page }) => {
  let current = snapshot();
  await feed(page, () => current);
  await page.goto("/console");
  await page.getByRole("navigation", { name: "Console navigation" })
    .getByRole("link", { name: "Live leaderboard" }).click();
  await expect(status(page, "Online")).toBeVisible();
  const main = page.getByRole("main");
  await expect(main.getByRole("heading", { name: "Validator monitor" })).toBeVisible();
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
  const cases = {
    oversized: snapshot(9000001, 5, 0.81, 61),
    future: snapshot(9000001, -1),
    missing: snapshot(9000001, 5, 0.81, 0),
    duplicate, regressed, mismatchedBlock, mismatchedScore,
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
