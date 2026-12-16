import { expect,test } from "@playwright/test";

test("scroll story and console navigation",async({page})=>{
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.goto("/");
  await expect(page.getByRole("heading",{name:"Next-generation energy networks"})).toBeVisible();
  await expect(page.locator(".story-nav .brand img")).toHaveAttribute("src","/gridflex-mark.svg");
  await expect(page.locator('link[rel="icon"]')).toHaveAttribute("href","/gridflex-mark.svg");
  await page.getByRole("button",{name:"Platform",exact:true}).click();
  await expect(page.getByRole("heading",{name:"One platform. A more flexible grid."})).toBeVisible();
  await page.getByRole("button",{name:"Solution",exact:false}).click();
  await expect(page.getByRole("heading",{name:"Every watt optimized. Every decision verified."})).toBeVisible();
  await page.evaluate(()=>window.scrollTo(0,document.body.scrollHeight));
  await expect(page.getByRole("heading",{name:"Energy Command Center"})).toBeVisible();
  await page.locator(".preview-head").getByRole("link",{name:"Open console"}).click();
  await expect(page.getByRole("heading",{name:"Command center"})).toBeVisible();
  await expect(page.getByRole("heading",{name:"Energy dispatch"})).toBeVisible();
  const video=page.getByRole("link",{name:"Watch narrated demo · 2:43"});
  await expect(video).toHaveAttribute("href","/gridflex-testnet-721.mp4");
  const media=await page.request.head("/gridflex-testnet-721.mp4");
  expect(media.ok()).toBeTruthy();
  expect(media.headers()["content-type"]).toContain("video/mp4");
});

test("save and verify custom scenario, compare and export",async({page})=>{
  await page.goto("/console/scenarios");
  await page.getByLabel("Scenario name").fill("QA Corporate Campus");
  await page.getByRole("button",{name:"Save scenario"}).click();
  await expect(page.getByRole("status")).toContainText("saved");
  await page.getByRole("button",{name:"Run simulation"}).click();
  await expect(page.getByRole("status")).toContainText("Verified.",{timeout:25000});
  await page.getByRole("link",{name:"View result"}).click();
  await expect(page.locator(".context")).toContainText("QA Corporate Campus");
  await page.getByRole("link",{name:"AI miner arena"}).click();
  await expect(page.getByRole("button",{name:"PowerX",exact:true})).toBeVisible();
  await page.getByRole("button",{name:"PowerX",exact:true}).click();
  await expect(page.getByText(/PowerX · Verified reward/)).toBeVisible();
  const download=page.waitForEvent("download");
  await page.getByRole("button",{name:"CSV",exact:true}).click();
  expect((await download).suggestedFilename()).toEqual("gridflex-dispatch.csv");
});

test("a storage-disabled tab can run an EV surge and editing clears the previous result",async({page})=>{
  await page.addInitScript(()=>{
    Object.defineProperty(window,"sessionStorage",{get(){throw new DOMException("Storage disabled","SecurityError");}});
  });
  await page.goto("/console/scenarios");
  await page.getByLabel("Scenario type").selectOption("ev-surge");
  const energy=page.getByLabel("Required EV energy (kWh)");
  await energy.fill("127");
  await page.getByRole("button",{name:"Run simulation"}).click();
  await expect(page.getByRole("status")).toContainText("Verified.",{timeout:25000});
  await expect(page.getByRole("link",{name:"View result"})).toBeVisible();
  await energy.fill("130");
  await expect(page.getByRole("status",{includeHidden:true})).toBeEmpty();
  await expect(page.getByRole("link",{name:"View result"})).toHaveCount(0);
});

test("attack suite, benchmark and blockchain provenance",async({page})=>{
  await page.goto("/console/attack");
  await page.getByRole("button",{name:"Run checks"}).click();
  await expect(page.getByRole("status")).toContainText("24 of 24",{timeout:20000});
  await page.getByLabel("Validation case").selectOption("Energy imbalance");
  await page.getByRole("button",{name:"Run checks"}).click();
  await expect(page.getByRole("status")).toContainText("1 of 1");
  await page.getByText("Energy imbalance",{exact:true}).last().click();
  await expect(page.getByText("Reward before → after")).toBeVisible();
  await page.goto("/console/benchmarks");
  await expect(page.getByRole("heading",{name:"Paired comparison"})).toBeVisible();
  await page.getByLabel("Algorithm").selectOption("PowerX");
  await expect(page.getByRole("cell",{name:"PowerX"})).toBeVisible();
  await page.goto("/console/network");
  await expect(page.getByText("NetUID",{exact:true})).toBeVisible();
  await expect(page.getByRole("heading",{name:"Registered participants"})).toBeVisible();
});

test("edge WASM inference and twin controls",async({page})=>{
  await page.goto("/console/forecast");
  await expect(page.getByRole("button",{name:"Run browser inference"})).toBeVisible();
  await page.getByRole("button",{name:"Run browser inference"}).click();
  await expect(page.getByRole("status")).toContainText("WebAssembly batch",{timeout:30000});
  await page.goto("/console/twin");
  await page.getByRole("button",{name:"Show 2D"}).click();
  await page.locator(".twin-flat").getByRole("button",{name:/Solar farm/}).click();
  await expect(page.getByRole("heading",{name:"Solar farm"})).toBeVisible();
  await page.getByLabel("Playback time").press("End");
  for(let i=0;i<4;i++)await page.getByLabel("Playback time").press("ArrowLeft");
  await expect(page.locator("output")).toHaveText("19:00");
  await page.getByLabel("Compare baseline dispatch").check();
});

for(const profile of ["Residential","Industrial"]){
  test(`digital twin assigns single-building demand to ${profile}`,async({page})=>{
    await page.goto("/console/scenarios");
    await page.getByLabel("Building profile").selectOption(profile.toLowerCase());
    await page.getByRole("button",{name:"Run simulation"}).click();
    await expect(page.getByRole("status")).toContainText("Verified.",{timeout:25000});
    await page.getByRole("navigation",{name:"Console navigation"}).getByRole("link",{name:"Digital twin"}).click();
    const rows=page.locator(".twin-grid .data-list > div");
    for(const building of ["Commercial","Residential","Industrial"]){
      await expect(rows.filter({hasText:building}).locator("dd")).toHaveText(
        building===profile?/^[1-9]\d*\.\d kW demand$/:"0.0 kW demand");
    }
  });
}

test("economics validates counts, durations and prices before calculation",async({page})=>{
  await page.goto("/console/economics");
  for(const [label,invalid,valid] of [
    ["Miners","0","8"],["Validators","1001","3"],["Monthly optimizations","1.5","5000"],
    ["Hardware lifetime (months)","0","36"],["Electricity (USD/kWh)","5.01","0.18"],
  ]){
    const field=page.getByLabel(label,{exact:true});
    await field.fill(invalid);
    expect(await field.evaluate(node=>(node as HTMLInputElement).validity.valid)).toBe(false);
    await field.fill(valid);
  }
  await page.getByRole("button",{name:"Simulate costs"}).click();
  await expect(page.getByRole("status")).toHaveText("Scenario calculated.");
  await expect(page.getByText("Distributed cost",{exact:true})).toBeVisible();
  await page.getByLabel("Miners",{exact:true}).fill("9");
  await expect(page.getByText("Distributed cost",{exact:true})).toBeHidden();
});

test("outage form explains the midnight cutoff only when needed",async({page})=>{
  await page.goto("/console/blackout");
  await page.getByLabel("Outage start hour").fill("23");
  await page.getByLabel("Outage duration (h)").fill("3");
  await expect(page.getByRole("note")).toContainText("only 1 of the 3 requested outage hours");
  await page.getByLabel("Outage start hour").fill("21");
  await expect(page.getByRole("note")).toHaveCount(0);
});

test("mobile navigation and ROI respond",async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.goto("/console");
  await page.getByRole("button",{name:"Open navigation"}).click();
  await page.getByRole("link",{name:"ROI calculator"}).click();
  await expect(page.getByRole("heading",{name:"ROI calculator"})).toBeVisible();
  await page.getByLabel("Monthly consumption (kWh)").fill("1000");
  await expect(page.getByText("$18.00",{exact:true})).toBeVisible();
});

test("workspace search filters and navigates by keyboard",async({page})=>{
  await page.goto("/console/");
  await expect(page.getByRole("link",{name:"Command center"})).toHaveAttribute("aria-current","page");
  // The navigation is server-rendered. Wait for the interactive dashboard
  // before sending the keyboard shortcut registered on mount.
  await expect(page.locator(".context")).toContainText("Recorded simulation");
  await page.keyboard.press("Control+k");
  const search=page.getByRole("dialog",{name:"Search workspace"});
  const field=search.getByRole("textbox",{name:"Find a page"});
  await expect(field).toBeFocused();
  await field.fill("missing destination");
  await expect(search.getByRole("status")).toHaveText("No pages match your search.");
  await field.fill("model registry");
  await field.press("ArrowDown");
  await expect(search.getByRole("link",{name:/Model registry/})).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading",{name:"Model registry",exact:true})).toBeVisible();
  await expect(search).toBeHidden();
});

for(const viewport of [{width:320,height:568},{width:390,height:844},{width:844,height:390}]){
  test.describe(`touch layout ${viewport.width}×${viewport.height}`,()=>{
    test.use({viewport,isMobile:true,hasTouch:true});
    test("landing preview and core console controls fit",async({page})=>{
      await page.emulateMedia({reducedMotion:"reduce"});
      await page.goto("/");
      await expect(page.getByRole("heading",{name:"Next-generation energy networks"})).toBeInViewport();
      await page.getByRole("button",{name:"Watch demo"}).tap();
      const viewer=page.getByRole("dialog",{name:/GridFlex Protocol/});
      await expect(viewer).toBeInViewport();
      await expect(viewer.locator("video")).toHaveAttribute("src","/gridflex-testnet-721.mp4");
      await viewer.getByRole("button",{name:"Close video"}).tap();
      await expect(viewer).toBeHidden();
      await page.getByRole("button",{name:"Preview",exact:true}).tap();
      await expect(page.getByRole("heading",{name:"Energy Command Center"})).toBeInViewport();
      await page.locator(".preview-head").getByRole("link",{name:"Open console"}).tap();
      await expect(page.getByRole("heading",{name:"Command center"})).toBeVisible();
      const dock=page.getByRole("navigation",{name:"Quick navigation"});
      await expect(dock.getByRole("link",{name:"Dashboard"})).toHaveAttribute("aria-current","page");
      await expect(page.getByRole("navigation",{name:"Console navigation"})).toBeHidden();
      await dock.getByRole("link",{name:"Scenarios"}).tap();
      await expect(page.getByRole("heading",{name:"Scenario studio"})).toBeVisible();
      await expect(page.getByLabel("Scenario name")).toHaveCSS("font-size","16px");
      await dock.getByRole("link",{name:"Digital twin"}).tap();
      await page.getByRole("button",{name:"Show 2D"}).tap();
      await page.locator(".twin-flat").getByRole("button",{name:/Solar farm/}).tap();
      await expect(page.getByRole("heading",{name:"Solar farm"})).toBeVisible();
      await dock.getByRole("button",{name:"More"}).tap();
      await expect(page.getByRole("dialog",{name:"Workspace menu"})).toBeVisible();
      await expect(page.getByRole("button",{name:"Close navigation",exact:true})).toBeFocused();
      await page.keyboard.press("Escape");
      await expect(page.getByRole("dialog",{name:"Workspace menu"})).toBeHidden();
      await expect(dock.getByRole("button",{name:"More"})).toBeFocused();
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(viewport.width);
    });
  });
}

test("dispatch chart keeps at least one selected series visible", async ({ page }) => {
  await page.goto("/console");
  await expect(page.locator(".dispatch-surface")).toBeVisible();
  await expect(page.locator(".metric-trace")).toHaveCount(4);
  const series = page.locator(".dispatch-card .chart-key button");
  await expect(series.first()).toBeVisible();
  const count = await series.count();
  expect(count).toBeGreaterThan(1);
  for(let i=1;i<count;i++){
    await series.nth(i).click();
    await expect(series.nth(i)).toHaveAttribute("aria-pressed","false");
  }
  await expect(series.first()).toBeDisabled();
  await series.last().click();
  await expect(series.first()).toBeEnabled();
  await expect(series.last()).toHaveAttribute("aria-pressed","true");
});
