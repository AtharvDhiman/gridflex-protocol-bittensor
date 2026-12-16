import type { Job, Probe, RoundPage, RoundReplay, Run, Settings } from "./api";

interface Archive { index: RoundPage; details: Record<string,RoundReplay>; cases: string[] }
let recording:Promise<Archive>|undefined;
function archive(){
  return recording??=fetch("/browser-archive.json").then(async response=>{
    if(!response.ok)throw Error("Archived evidence unavailable");
    return await response.json() as Archive;
  }).catch(error=>{recording=undefined;throw error;});
}

let worker:Worker|undefined;
let running=false;
let releaseTimer:number|undefined;
function calculate(action:string,data:unknown,full:boolean){
  if(running)throw Error("Another calculation is running in this tab. Wait for it to finish.");
  window.clearTimeout(releaseTimer);
  const engine=worker??=new Worker("/compute/dispatch-worker.mjs",{type:"module"});
  running=true;
  return new Promise<unknown>((resolve,reject)=>{
    const timeout=setTimeout(()=>fail("The browser solver timed out. Retry with the quick option."),120000);
    function clear(){
      clearTimeout(timeout);
      running=false;
      engine.onerror=engine.onmessage=engine.onmessageerror=null;
    }
    function fail(message:string){
      clear();
      engine.terminate();
      worker=undefined;
      reject(new Error(message));
    }
    engine.onerror=engine.onmessageerror=()=>fail("Browser solver unavailable. Check your connection and retry.");
    engine.onmessage=event=>{
      if(event.data.error)return fail(event.data.error);
      clear();
      releaseTimer=window.setTimeout(()=>{
        if(!running&&worker===engine){
          engine.terminate();
          worker=undefined;
        }
      },60000);
      resolve(event.data.value);
    };
    engine.postMessage({action,data,full});
  });
}

// A private result belongs to the signed-in panel. Keep it out of guest
// recovery, the preview API and browser storage even when the solver is shared.
export function privateSimulation(settings: Settings, full: boolean) {
  return calculate("simulation", settings, full) as Promise<Run>;
}

// History never leaves this tab. Keep simulation recovery independent of later
// Attack Lab checks and bound the memory used by repeated calculations.
const jobs=new Map<string,Job<unknown>>();
function save(kind:string,result:unknown){
  const job={id:crypto.randomUUID(),status:"complete",attempts:1,result};
  const key=kind+"/"+job.id;
  const prior=[...jobs.keys()].filter(k=>k.startsWith(kind+"/"));
  while(prior.length>=5)jobs.delete(prior.shift()!);
  jobs.set(key,job);
  try{sessionStorage.setItem("gridflex-browser-"+kind,JSON.stringify(job));}
  catch{/* Recovery after reloading requires available browser storage. */}
  return job;
}
function restore(kind:string):Job<unknown>|undefined{
  try{return JSON.parse(sessionStorage.getItem("gridflex-browser-"+kind)??"null")??undefined;}
  catch{return undefined;}
}

export async function browserRequest(route:string,init?:RequestInit):Promise<unknown>{
  const {pathname,searchParams}=new URL(route,location.origin);
  const path=pathname.replace(/^\/api\/v1\//,"");
  if(init?.method==="POST"){
    const data=JSON.parse(String(init.body));
    if(path==="simulations"){
      const full=new Headers(init.headers).get("X-GridFlex-Solver")==="full";
      return save(path,await calculate("simulation",data,full));
    }
    if(path==="adversarial-tests")return save(path,await calculate("attack",data,false));
    if(path==="economics/simulate")return calculate("economics",data,false);
    throw Error("This operation needs the hosted API.");
  }
  if(path==="network/status")return {
    mode:"public-demo",network:null,netuid:null,block:null,fresh:false,status:"unconfigured",participants:[],
  };
  if(path==="network/rounds"){
    const {index}=await archive();
    const offset=Math.max(0,Number(searchParams.get("offset"))||0);
    const end=offset+Math.min(20,Math.max(1,Number(searchParams.get("limit"))||10));
    return {...index,rounds:index.rounds.slice(offset,end),next_offset:end<index.rounds.length?end:null};
  }
  if(path.startsWith("network/rounds/")){
    const {details}=await archive();
    const id=decodeURIComponent(path.slice("network/rounds/".length));
    if(!Object.hasOwn(details,id))throw Error("Unknown archived challenge");
    return details[id];
  }
  if(path==="adversarial-tests")return {cases:(await archive()).cases};
  if(path==="adversarial-tests/history"){
    const last=restore("adversarial-tests") as Job<Probe[]>|undefined;
    return {jobs:last?[last]:[]};
  }
  if(/^(simulations|adversarial-tests)\/[a-f0-9-]+$/.test(path)){
    const [kind,id]=path.split("/");
    const job=jobs.get(path)??restore(kind);
    if(job?.id===id)return job;
    throw Error("No result for this tab.");
  }
  if(path==="/health/ready")return {profile:"static-browser",calculation:"WebAssembly worker",chain_writes:false};
  if(path==="/health/resources")return {
    runtime:worker?(running?"computing":"loaded"):"loads on demand",
    session:"tab-local",external_api_required:false,
  };
  throw Error("Unavailable in the browser edition.");
}
