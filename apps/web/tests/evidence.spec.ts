import {expect, test} from "@playwright/test";

for (const width of [320,1366]) {
  test("recorded recovery, comparisons and tariff sensitivity at "+width+"px", async({page})=>{
    await page.setViewportSize({width,height:800});
    await page.goto("/console/evidence/");
    const main=page.getByRole("main");
    const drill=main.getByRole("group",{name:"Recovery stage"});
    await expect(main.locator(".ev-result")).toContainText("PowerX");
    await drill.getByRole("button",{name:/Both offline/}).click();
    await expect(main.locator(".ev-result")).toContainText("No valid plan");
    await drill.getByRole("button",{name:/Restored/}).click();
    await expect(main.locator(".ev-result")).toContainText("2/2 verified");
    const comparison=main.getByRole("combobox",{name:"Comparison"});
    await comparison.selectOption("Business as usual");
    await expect(main.getByText(/164\/180 comparable/)).toBeVisible();
    await comparison.selectOption("Without both");
    await expect(main.getByText(/Reduced pool minus/)).toBeVisible();
    await expect(main.locator(".ev-wins")).not.toContainText(/LinearDispatch|PowerX/);
    await main.getByRole("combobox",{name:"Variation"}).selectOption("0.02");
    await expect(main.locator(".ev-bars>div").last()).toContainText("66.62%");
    await expect(main.locator(".ev-pricing output")).toHaveText("−€7.69");
    await page.getByRole("slider").press("Home");
    await expect(main.locator(".ev-pricing output")).toHaveText("+€7.31");
    await expect(page.getByRole("link",{name:"Volunteer a site"})).toHaveAttribute("href",/issues\/2$/);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  });
}
