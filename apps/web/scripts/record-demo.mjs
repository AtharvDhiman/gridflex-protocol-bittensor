import { chromium } from "playwright";
import { mkdir } from "node:fs/promises";
import path from "node:path";

const output=path.resolve("../../artifacts");
await mkdir(output,{recursive:true});
const browser=await chromium.launch({headless:true,args:["--enable-unsafe-swiftshader"]});
const context=await browser.newContext({baseURL:process.env.GRIDFLEX_TEST_URL??"http://127.0.0.1:3000",
  viewport:{width:1280,height:800},recordVideo:{dir:path.join(output,".capture"),size:{width:1280,height:800}}});
const page=await context.newPage(),video=page.video();
async function caption(text,delay=4200){
  await page.evaluate(text=>{
    let caption=document.getElementById("demo-recording-caption");
    if(!caption){
      caption=document.createElement("div");caption.id="demo-recording-caption";
      caption.style.cssText="position:fixed;z-index:999;bottom:16px;left:50%;translate:-50%;max-width:1060px;width:max-content;background:#21160ef5;border:1px solid #9e7446;border-radius:9px;padding:11px 20px;color:#ffe9be;font:500 17px Arial,sans-serif;pointer-events:none";
      document.body.append(caption);
    }
    caption.textContent=text;
  },text);
  await page.waitForTimeout(delay);
}
try{
  await page.goto("/");await page.getByRole("heading",{name:"Next-generation energy networks"}).waitFor();
  await caption("GridFlex Protocol · Competing dispatch strategies for building energy.",5200);
  await page.getByRole("button",{name:"Preview",exact:true}).click();
  await page.getByRole("heading",{name:"Energy Command Center"}).waitFor();
  await caption("The dashboard preview uses a recorded synthetic run.",3600);
  await page.locator(".preview-head").getByRole("link",{name:"Open console"}).click();
  await page.getByRole("link",{name:"Scenario studio",exact:true}).click();
  await page.getByLabel("Scenario name").fill("Demo Commercial Campus");
  await page.getByLabel("Required EV energy (kWh)").fill("95");
  await caption("Define an energy scenario with site demand, storage and an EV departure requirement.");
  await page.getByRole("button",{name:"Run simulation"}).click();
  await page.getByRole("status").filter({hasText:"Verified."}).waitFor();
  await page.getByRole("link",{name:"View result"}).click();
  await page.getByRole("heading",{name:"Energy dispatch"}).waitFor();
  await caption("The independent verifier selects a feasible schedule and recomputes its metrics.");
  await page.getByRole("link",{name:"AI miner arena"}).click();
  await page.getByRole("button",{name:"PowerX",exact:true}).click();
  await caption("Inspect competing algorithms and the six weighted reward components.");
  await page.getByRole("link",{name:"Attack lab"}).click();
  await page.getByRole("button",{name:"Run checks"}).click();
  await page.getByText("24 of 24 checks passed.").waitFor();
  await caption("The attack lab verifies rejection of imbalance and manipulated submissions.");
  await page.getByRole("navigation",{name:"Console navigation"}).getByRole("link",{name:"Digital twin"}).click();
  await page.getByRole("button",{name:"Show 2D"}).click();
  await page.getByRole("button",{name:"Play",exact:true}).click();
  await caption("Replay optimizer dispatch. Each asset readout comes from the simulation.",5400);
  await page.getByRole("link",{name:"Energy forecasting"}).click();
  await page.getByRole("button",{name:"Run browser inference"}).click();
  await page.getByText(/WebAssembly batch/).waitFor();
  await caption("The browser runs a checksum-verified ONNX model with WebAssembly.");
  await page.getByRole("link",{name:"Benchmark lab"}).click();
  await page.getByRole("heading",{name:"Paired comparison"}).waitFor();
  await caption("Compare all 105 seeded scenarios against the centralized HiGHS baseline.");
  await page.getByRole("link",{name:"Blockchain explorer"}).click();
  await page.getByRole("heading",{name:"Registered participants"}).waitFor();
  await caption("Chain evidence is labeled by operating mode. Official public testnet registration is pending.");
  await context.close();
  await video.saveAs(path.join(output,"gridflex-walkthrough.webm"));
}finally{await browser.close();}
