import { expect, test, type Page } from "@playwright/test";

const headings = {
  Intro: "Next-generation energy networks",
  Coordination: "One platform. A more flexible grid.",
  Verification: "Every watt optimized. Every decision verified.",
  Preview: "Energy Command Center",
};

const chapters = (page: Page) => page.getByRole("navigation", { name: "Story chapters" });
const button = (page: Page, name: keyof typeof headings) =>
  chapters(page).getByRole("button", { name, exact: true });

test.describe("First paint",()=>{
  test.use({javaScriptEnabled:false});
  test("the film is accessible before the player is ready",async({page})=>{
    await page.goto("/");
    const link=page.getByRole("link",{name:"Watch demo"});
    await expect(link).toBeVisible();
    await expect(link).toHaveAttribute("href","/gridflex-testnet-721.mp4");
  });
});

async function expectChapter(page: Page, name: keyof typeof headings) {
  await expect(button(page, name)).toHaveAttribute("aria-current", "step");
  await expect(chapters(page).locator('[aria-current="step"]')).toHaveCount(1);
  await expect(page.getByRole("heading", { name: headings[name], exact: true })).toBeInViewport();
}

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
});

// Sample the canvas and links together, before the next frame can move them.
const orbitState = (page: Page) => page.locator(".orbit-canvas, .energy-node").evaluateAll(nodes => ({
  angle: Number(nodes[0].getAttribute("data-angle")),
  centers: nodes.map(node => {
    const rect = node.getBoundingClientRect();
    return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
  }),
}));

const severalFrames = (page: Page) => page.evaluate(async () => {
  for (let i = 0; i < 12; i++) await new Promise<void>(resolve => requestAnimationFrame(() => resolve()));
});

test("all three links orbit with the globe in both directions and stop for clicks", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.emulateMedia({ reducedMotion: "no-preference" });
  // Observe the projected shell's angle, ignoring the background and tiny glow sprites.
  await page.addInitScript(() => {
    const proto = CanvasRenderingContext2D.prototype;
    proto.drawImage = new Proxy(proto.drawImage, {
      apply(original, ctx, args) {
        const source = args[0];
        if (ctx.canvas.matches(".orbit-canvas") && source instanceof HTMLCanvasElement &&
            source.width === source.height && source.width > 128) {
          const { a, b } = ctx.getTransform();
          ctx.canvas.dataset.angle = String(Math.atan2(b, a));
        }
        return Reflect.apply(original, ctx, args);
      },
    });
  });
  await page.goto("/");
  const canvas = page.locator(".orbit-canvas");
  await expect(canvas).toHaveAttribute("data-angle", /\d/);
  await page.mouse.move(720, 450);
  await severalFrames(page);
  const initial = await orbitState(page);
  const [center, ...links] = initial.centers;
  expect(links).toHaveLength(3);
  const angleOf = (point: typeof center) => Math.atan2(point.y - center.y, point.x - center.x);
  for (const direction of [1, -1]) {
    await page.mouse.move(720 + direction * 540, 450);
    await expect.poll(async () => direction * ((await orbitState(page)).angle - initial.angle)).toBeGreaterThan(0.4);
    await severalFrames(page);
    const current = await orbitState(page);
    expect(current.centers[0]).toEqual(center);
    const turn = current.angle - initial.angle;
    for (const [i, link] of links.entries()) {
      const error = angleOf(current.centers[i + 1]) - angleOf(link) - turn;
      // Compare modulo a full turn when a link crosses the negative x-axis.
      expect(Math.abs(Math.atan2(Math.sin(error), Math.cos(error)))).toBeLessThan(0.03);
    }
  }
  // Use the same physical point throughout, so automatic locator retargeting
  // cannot hide a button moving out from under the pointer.
  const solar = page.getByRole("link", { name: "Solar energy forecasting" });
  const { x, y } = await solar.evaluate(node => {
    const rect = node.getBoundingClientRect();
    return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
  });
  await page.mouse.move(x, y);
  await severalFrames(page);
  const held = await orbitState(page);
  await severalFrames(page);
  expect(await orbitState(page)).toEqual(held);
  await page.mouse.click(x, y);
  await expect(page).toHaveURL(/\/console\/forecast\/?$/);
});

test("the globe follows display frames and stops painting on pause", async ({ page }) => {
  await page.goto("/");
  const play = page.getByRole("button", { name: "Play animation" });
  const pause = page.getByRole("button", { name: "Pause animation" });
  await play.click();
  await expect(pause).toBeVisible();
  // Count actual redraws over browser frames, without assuming the refresh
  // rate of the CI machine or using a wall-clock FPS threshold.
  const sample = () => page.locator(".orbit-canvas").evaluate(async (node) => {
    const context = (node as HTMLCanvasElement).getContext("2d")!;
    const next = () => new Promise<void>(resolve => requestAnimationFrame(() => resolve()));
    await next();
    await next();
    const original = context.clearRect;
    let paints = 0;
    context.clearRect = (...args) => {
      paints++;
      original.call(context, ...args);
    };
    try {
      for(let i=0;i<12;i++)await next();
      return paints;
    } finally {
      context.clearRect = original;
    }
  });
  expect(await sample()).toBeGreaterThanOrEqual(11);
  await pause.click();
  await expect(play).toBeVisible();
  await severalFrames(page);
  const still = await orbitState(page);
  await page.mouse.move(100, 200);
  expect(await sample()).toBe(0);
  expect(await orbitState(page)).toEqual(still);
});

test("keyboard navigation advances every story chapter and returns to the intro", async ({ page }) => {
  await page.goto("/");
  await expectChapter(page, "Intro");
  await button(page, "Intro").focus();
  for (const name of ["Coordination", "Verification", "Preview"] as const) {
    await page.keyboard.press("Tab");
    await expect(button(page, name)).toBeFocused();
    await page.keyboard.press("Enter");
    await expectChapter(page, name);
  }
  for (const name of ["Verification", "Coordination", "Intro"] as const) {
    await page.keyboard.press("Shift+Tab");
    await expect(button(page, name)).toBeFocused();
  }
  await page.keyboard.press("Space");
  await expectChapter(page, "Intro");
});

test.describe("small touch screen without WebGL", () => {
  test.use({ viewport: { width: 360, height: 740 }, isMobile: true, hasTouch: true });

  test("hero actions fit and the chapter controls remain usable", async ({ page }) => {
    await page.addInitScript(() => {
      const canvas = HTMLCanvasElement.prototype;
      Object.defineProperty(canvas, "transferControlToOffscreen", { value: undefined });
      canvas.getContext = new Proxy(canvas.getContext, {
        apply(original, target, args) {
          if (String(args[0]).includes("webgl")) return null;
          return Reflect.apply(original, target, args);
        },
      });
    });
    await page.goto("/");
    await expectChapter(page, "Intro");
    const launch = page.getByRole("link", { name: "Launch GridFlex" });
    const preview = page.getByRole("button", { name: "Watch demo" });
    const links = await page.locator(".energy-node").all();
    expect(links).toHaveLength(3);
    for (const action of [launch, preview, button(page, "Preview"), ...links]) {
      await expect(action).toBeInViewport({ ratio: 0.98 });
      await action.tap({ trial: true });
    }
    await button(page, "Preview").tap();
    await expectChapter(page, "Preview");
    await expect(page.locator(".fibre-canvas")).toBeVisible();
    await expect(page.locator(".fibre-canvas")).toHaveAttribute("width", "360");
    await button(page, "Intro").tap();
    await expectChapter(page, "Intro");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
  });
});

test("motion settings, energy links and compact navigation work by keyboard", async ({ page }) => {
  await page.setViewportSize({ width: 744, height: 670 });
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Play animation" })).toBeVisible();
  await expect(page.locator(".orbit-canvas")).toHaveAttribute("width", /\d/);
  const fixed = await orbitState(page);
  await page.mouse.move(50, 150);
  await severalFrames(page);
  expect(await orbitState(page)).toEqual(fixed);
  await page.getByRole("button", { name: "Play animation" }).click();
  await page.getByRole("button", { name: "Pause animation" }).click();
  await expect(page.getByRole("button", { name: "Play animation" })).toBeVisible();
  for (const [name, destination] of [
    ["Solar energy forecasting", "/console/forecast"],
    ["Battery intelligence", "/console/battery"],
    ["EV intelligence", "/console/ev"],
  ]) {
    const link = page.getByRole("link", { name, exact: true });
    await expect(link).toHaveAttribute("href", destination);
    await link.click({ trial: true });
  }
  const open = page.getByRole("button", { name: "Open menu" });
  await open.click();
  await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(open).toBeFocused();
  await open.click();
  await page.getByRole("button", { name: "Solution", exact: true }).click();
  await expectChapter(page, "Verification");
  await expect(open).toHaveAttribute("aria-expanded", "false");
  await page.setViewportSize({ width: 390, height: 844 });
  await expectChapter(page, "Verification");
  await page.setViewportSize({ width: 844, height: 390 });
  await expectChapter(page, "Verification");
});
