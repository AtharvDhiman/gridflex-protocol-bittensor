// Build a self-contained CDN deployment. Copy only the wallet-free simulation
// modules explicitly listed here. The browser never imports the subnet SDK.
import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile, copyFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { setTimeout as wait } from "node:timers/promises";

const site = new URL("../out/", import.meta.url);
const root = new URL("../../../", import.meta.url);
const runtime = new URL("compute/v0.29.3/", site);
await mkdir(runtime, { recursive: true });
const origin = "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/";
const distribution = {
  "pyodide.mjs": "23213d27e9dacbda6f25f955fb38dabfc40ada082c04ee253047ea5dddcaa3b5",
  "pyodide-lock.json": "3256ffc76388de0e37f4b34d42ab484268d1afc675179ff97b2a5bb14f84ccac",
  "pyodide.asm.js": "1263f02b5b26099b96112378156f242dd98b39a8201ba7765e5fe3d455c5ce91",
  "pyodide.asm.wasm": "e2f4ee75b325e35eb31bfb8c613d4dd5098f5502c156a97847686875b5025480",
  "python_stdlib.zip": "4298b6ee445cb724c3973437da47789752b9e6ff4e26619026b283ec801fc46b",
};
const digest = bytes => createHash("sha256").update(bytes).digest("hex");
async function supply(name, hash) {
  if(!/^[a-zA-Z0-9_.+-]+$/.test(name) || !/^[a-f0-9]{64}$/.test(hash)) throw Error("Invalid package metadata");
  const file = new URL(name, runtime);
  const existing = await readFile(file).catch(()=>null);
  if(existing && digest(existing)===hash) return;
  for(let attempt=1;attempt<=3;attempt++){
    try{
      const response=await fetch(origin+name,{signal:AbortSignal.timeout(90000)});
      if(!response.ok) throw Error(name+" returned "+response.status);
      const bytes=Buffer.from(await response.arrayBuffer());
      if(digest(bytes)!==hash) throw Error(name+" checksum mismatch");
      await writeFile(file,bytes);
      return;
    }catch(error){
      if(attempt===3)throw error;
      await wait(1000*attempt);
    }
  }
}
await Promise.all(Object.entries(distribution).map(([name,hash])=>supply(name,hash)));
const lock=JSON.parse(await readFile(new URL("pyodide-lock.json",runtime),"utf8"));
const modules = new Set(["pydantic","scipy"]);
for(const name of modules){
  const entry=lock.packages[name];
  for(const dependency of entry.depends)modules.add(dependency.replaceAll("_","-"));
}
await Promise.all([...modules].map(name=>{
  const entry=lock.packages[name];
  return supply(entry.file_name,entry.sha256);
}));
const names=["protocol","energy","incentives","scenarios","optimization","simulation","carbon",
  "adversarial","economics","forecasting"];
const sources={};
for(const name of names){
  sources[name]=await readFile(new URL("gridflex/"+name+".py",root),"utf8");
}
await writeFile(new URL("compute/sources.json",site),JSON.stringify(sources));
await copyFile(new URL("dispatch-worker.mjs",import.meta.url),new URL("compute/dispatch-worker.mjs",site));
console.log("Prepared browser computation in", fileURLToPath(runtime));
