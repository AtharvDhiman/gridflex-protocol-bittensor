// Release smoke test. No login, email, pasted credentials or cloud writes.
import assert from "node:assert/strict";
import { chromium } from "playwright";

const origin = new URL(process.argv.slice(2).find(arg=>!arg.startsWith("--")) ?? "https://gridflex-protocol.onrender.com").origin;
const requireGitHub = process.argv.includes("--require-github");
const browser = await chromium.launch({channel:process.env.GRIDFLEX_CHROME_CHANNEL || "chrome",
  args:["--enable-unsafe-swiftshader", "--mute-audio"]});
try {
  for (const width of [320, 1366]) {
    const page = await browser.newPage({viewport:{width, height:width===320 ? 568 : 820},
      hasTouch:width===320, isMobile:width===320, reducedMotion:"reduce"});
    const errors=[];
    page.on("pageerror", error=>errors.push(error.message));
    let requested=false;
    page.on("request", request=>{if(new URL(request.url()).pathname.endsWith(".mp4")) requested=true;});
    await page.goto(origin+"/", {waitUntil:"domcontentloaded",timeout:90000});
    const trigger = page.getByRole("button",{name:"Watch demo"});
    await trigger.waitFor();
    assert.equal(requested,false,"The home page must not preload the film");
    if(width===320)await trigger.tap();else await trigger.click();
    const video=page.getByRole("dialog").locator("video");
    await video.waitFor();
    await page.waitForFunction(()=>document.querySelector("dialog video")?.currentTime>0.2);
    const metadata=await video.evaluate(v=>[v.videoWidth,v.videoHeight,Math.round(v.duration)]);
    assert.deepEqual(metadata,[1920,1080,163]);
    await video.evaluate(v=>{v.currentTime=152;});
    await page.waitForFunction(()=>{const v=document.querySelector("dialog video");return v.currentTime>152.15&&!v.seeking;});
    if(width===320)await page.getByRole("button",{name:"Close video"}).tap();else await page.keyboard.press("Escape");
    await page.waitForFunction(()=>!document.querySelector("dialog[open]")&&document.querySelector("dialog video").paused);
    await page.goto(origin+"/console/workspace/"+(origin.endsWith(".hf.space")?"index.html":""),{waitUntil:"domcontentloaded"});
    await page.getByRole("region",{name:"Private cloud workspace"}).waitFor();
    await page.getByLabel("Email address").waitFor();
    await page.getByRole("link",{name:"Continue as a guest"}).waitFor();
    if(requireGitHub){
      const github = page.getByRole("button",{name:"Continue with GitHub"});
      await github.waitFor();
      assert.ok(await github.isEnabled(), "GitHub sign-in must be available");
      console.log(origin,width,"GitHub sign-in available");
    }
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert.deepEqual(errors,[]);
    console.log(origin,width,"passed: on-demand 1080p playback, seek, close, private sign-in form, guest link and layout");
    await page.close();
  }
} finally { await browser.close(); }
