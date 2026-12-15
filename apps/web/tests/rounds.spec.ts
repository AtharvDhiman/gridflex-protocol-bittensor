import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const challengeId="round-ui-fixture";
const schedule=Array.from({length:4},()=>({grid_import:38,grid_export:0,charge:0,discharge:0,ev:2,shed:0,curtail:0,flex:0}));
const baseline={uid:1,hotkey:"fixture-miner",strategy:"ExampleStrategy",reward:0.8,verified:true,violations:[],
  latency_ms:21,error:null,contributions:{cost:.3},response_signature_verified:true,dispatch:{schedule},
  report:{valid:true,cost:123.45,peak:38,emissions:20,wear:0,soc:[30,30,30,30,30]}};
const rejected={...baseline,uid:2,hotkey:"fixture-rejected",strategy:null,verified:false,violations:["grid-limit"],
  response_signature_verified:false,dispatch:null,report:null,reward:0,contributions:null};
const legacy={...baseline,uid:3,hotkey:"fixture-legacy",response_signature_verified:undefined};
const round={challenge_id:challengeId,mode:"localnet",netuid:2,block:605,validator:"fixture-validator",
  observed_at:1797219516,provenance:"recorded",commitment:"fixture-commitment",ranking:[baseline,rejected,legacy],
  proposed_weights:{"1":1},submission:null};

test("testnet registration stays separate from the demo snapshot on mobile",async({page})=>{
  const proof=JSON.parse(readFileSync(resolve("../../benchmarks/testnet/registration-721.json"),"utf8"));
  await page.setViewportSize({width:360,height:800});
  await page.route("**/api/v1/network/status",route=>route.fulfill({json:{
    mode:"public-demo",network:null,status:"unconfigured",netuid:null,block:null,fresh:false,participants:[],
  }}));
  await page.route("**/api/v1/network/rounds?*",route=>route.fulfill({json:{
    mode:"localnet",status:"recorded",rounds:[round],next_offset:null,
  }}));
  await page.goto("/console");
  await page.getByRole("link",{name:`View Bittensor testnet registration for NetUID ${proof.netuid}`}).click();
  const registration=page.getByRole("region",{name:"Bittensor public testnet"});
  await expect(registration).toContainText(`NetUID ${proof.netuid}`);
  await expect(registration).toContainText(proof.extrinsic_id);
  await expect(registration.locator("time")).toHaveAttribute("datetime",proof.timestamp_utc);
  await expect(registration.getByLabel("Registration extrinsic hash")).toHaveValue(proof.extrinsic_hash);
  await expect(page.locator(".kpi").filter({hasText:"Chain snapshot"})).toContainText("Unavailable");
  await expect(page.getByRole("paragraph").filter({hasText:"Localnet · Recorded round"})).toBeVisible();
  const receipt=await page.request.get("/registration-721.json");
  expect(await receipt.json()).toEqual(proof);
  const deployment=JSON.parse(readFileSync(resolve("../../benchmarks/testnet/deployment-721.json"),"utf8"));
  await expect(registration).toContainText("Registered miner UIDs");
  expect(await (await page.request.get("/deployment-721.json")).json()).toEqual(deployment);
  const weights=JSON.parse(readFileSync(resolve("../../benchmarks/testnet/weights-721.json"),"utf8"));
  expect(await (await page.request.get("/weights-721.json")).json()).toEqual(weights);
  await expect(registration).toContainText(weights.extrinsic_id);
  await expect(registration).toContainText("Verified weight reveal");
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
});

test("testnet check pins one finalized head and distinguishes changed records",async({page})=>{
  const proof=JSON.parse(readFileSync(resolve("../../benchmarks/testnet/weights-721.json"),"utf8"));
  const head="0x"+"a".repeat(64);
  const anchors=Object.values(proof.readback.anchors) as {storage_path:string;value:string}[];
  let changed=false;
  let reads=0;
  await page.routeWebSocket(/test\.finney\.opentensor\.ai/,ws=>ws.onMessage(message=>{
    const {id,method,params}=JSON.parse(String(message));
    let result;
    if(method==="chain_getBlockHash"){
      result=params[0]===0?proof.readback.genesis_hash:
        params[0]===proof.receipt_block?proof.receipt_block_hash:proof.verification_block_hash;
    }else if(method==="chain_getFinalizedHead")result=head;
    else if(method==="chain_getHeader"){
      expect(params[0]).toBe(head);
      result={number:"0x"+proof.finalized_block.toString(16)};
    }else{
      expect(method).toBe("state_getStorageAt");
      expect(params[1]).toBe(head);
      reads++;
      result=changed&&params[0]===proof.readback.anchors.weights.storage_path?null:anchors.find(a=>a.storage_path===params[0])?.value;
    }
    ws.send(JSON.stringify({id,jsonrpc:"2.0",result}));
  }));
  await page.goto("/console/network");
  const check=page.getByRole("button",{name:"Check live testnet"});
  await check.click();
  await expect(page.locator(".live-readback")).toContainText("Weights match");
  changed=true;
  await check.click();
  await expect(page.locator(".live-readback")).toContainText("Weight record differs");
  expect(reads).toBe(10);
});

test("recorded round replay preserves provenance and exports the selected audit",async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.route("**/api/v1/network/status",route=>route.fulfill({json:{
    mode:"public-demo",network:null,status:"unconfigured",netuid:null,block:null,fresh:false,participants:[],
  }}));
  await page.route("**/api/v1/network/rounds?*",route=>route.fulfill({json:{
    mode:"localnet",status:"recorded",rounds:[round],next_offset:null,
  }}));
  await page.route(`**/api/v1/network/rounds/${challengeId}`,route=>route.fulfill({json:{
    ...round,settings:{name:"Campus fixture",kind:"campus"},challenge:{load_kw:[40,40,42,42],solar_kw:[2,2,4,4],
      tariff:[.12,.12,.21,.21],grid_kw:[55,55,55,55],interval_h:.5},
  }}));
  await page.goto("/console/validators");
  await expect(page.getByRole("paragraph").filter({hasText:"Localnet · Recorded round"})).toBeVisible();
  await expect(page.getByRole("link",{name:"Public demo"})).toBeVisible();
  await page.locator("summary").filter({hasText:"Block 605"}).click();
  await page.getByRole("button",{name:"Open round replay"}).click();
  await expect(page.getByRole("heading",{name:"Round replay"})).toBeVisible();
  const interval=page.getByRole("slider",{name:/Replay interval/});
  await interval.press("End");
  await expect(interval).toHaveAttribute("aria-valuetext","Interval 4, 01:30 elapsed");
  const signature=page.locator(".round-replay .data-list div").filter({hasText:"Response signature"}).locator("dd");
  await expect(signature).toHaveText("Verified");
  await page.getByLabel("Miner proposal").selectOption("2");
  await expect(page.getByRole("heading",{name:"Interval 4"})).toBeVisible();
  await expect(signature).toHaveText("Failed");
  await page.getByLabel("Miner proposal").selectOption("3");
  await expect(signature).toHaveText("Unavailable");
  const download=page.waitForEvent("download");
  await page.getByRole("button",{name:"Export round CSV"}).click();
  expect((await download).suggestedFilename()).toBe("gridflex-round-audit.csv");
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
