export const apiBase=process.env.NEXT_PUBLIC_GRIDFLEX_API??"http://127.0.0.1:8000";
export const browserEdition=process.env.NEXT_PUBLIC_GRIDFLEX_BROWSER==="1";
export const lightPreview=browserEdition||process.env.NEXT_PUBLIC_GRIDFLEX_LIGHT_PREVIEW==="1";

export interface Settings {name:string;kind:string;seed:number;battery_kwh:number;ev_kwh:number;solar_scale:number;
  peak_price:number;uncertainty:number;outage_start:number;outage_hours:number;building:string;}
export interface Metrics {valid:boolean;violations:string[];cost:number;peak:number;emissions:number;wear:number;
  solar_use:number;ev_kwh:number;soc:number[];critical_fraction:number;shed_kwh:number;imports_kwh:number;exports_kwh:number;}
export interface Interval {grid_import:number;grid_export:number;charge:number;discharge:number;ev:number;flex:number;curtail:number;shed:number;}
export interface Challenge {load_kw:number[];solar_kw:number[];wind_kw?:number[]|null;tariff:number[];carbon:number[];grid_kw:number[];
  critical_kw:number[];flex_kw:number[];buildings:Record<string,number[]>;interval_h:number;challenge_id:string;
  battery:{capacity_kwh:number;terminal_kwh:number};ev:{arrival:number;departure:number;energy_kwh:number;rate_kw:number};}
export interface Entry {name:string;method:string;report:Metrics;reward:number;scores:Record<string,number>;
  contributions:Record<string,number>;verified_latency_ms:number;explanation:string[];dispatch:{schedule:Interval[]};stress:number[];}
export interface Run {provenance:string;status:string;scenario:Settings;challenge:Challenge;baseline:Metrics;
  baseline_dispatch?:{schedule:Interval[]};winner:string|null;miners:Entry[];commitment?:string;revealed_seed?:string;}
export interface Bench {provenance:string;scenario_count:number;runtime_s:number;peak_rss_mib:number;
  summary:{name:string;runs:number;valid:number;mean_reward:number;mean_cost?:number;latency_ms:number;p95_latency_ms?:number;mean_peak?:number;mean_emissions?:number}[];
  aggregate:{paired_runs:number;baseline_cost:number|null;winner_cost:number|null;centralized_cost:number|null};adversarial:Probe[];}
export interface Probe {case:string;passed:boolean;evidence:string;category?:string;expected?:string;
  input?:Record<string,string|number>;reward_before?:number;reward_after?:number|null;executed_at?:string;duration_ms?:number;challenge_id?:string;}
export interface Model {id:string;version:string;dataset:string;format:string;provider:string;sha256:string;size_bytes:number;
  metrics:{mae:number;rmse:number;wape:number};persistence:{mae:number};seasonal:{mae:number};batch_ms:number;coverage:number;
  interval_kwh:number;example:{features:number[][];actual:number[];predicted:number[]};quantization:{accepted:boolean;reason?:string};}
export interface State {mode:string;network:string|null;status:string;netuid:number|null;block:number|null;fresh:boolean;
  snapshot_at?:number;name?:string;spec_version?:number;commit_reveal?:boolean;
  participants:{uid:number;hotkey:string;permit:boolean;active?:boolean;ip?:string;port?:number}[];
  weights?:{uid:number;weights:number[][]}[];}
export interface SubnetRound {
  challenge_id:string;mode:"localnet"|"public-testnet";netuid:number;block:number;validator:string;
  observed_at:number;commitment:string;proposed_weights:Record<string,number>;
  provenance?:"observed"|"recorded";archive_context?:string;
  submission:{status:string;extrinsic_id?:string;block_hash?:string;verification?:string;verification_block?:number}|null;
  ranking:{uid:number;hotkey:string;strategy:string|null;reward:number;verified:boolean;violations:string[];
    latency_ms:number|null;error:string|null;contributions:Record<string,number>|null;
    response_signature_verified?:boolean;report?:Metrics|null;dispatch?:{schedule:Interval[]}|null;
    scores?:Record<string,number>|null}[];
}
export interface RoundReplay extends SubnetRound {challenge:Challenge;settings?:{name:string;kind:string};reward_weights?:Record<string,number>}
export interface RoundPage {status:string;mode:string;rounds:SubnetRound[];next_offset:number|null}
export interface Job<T> {id:string;status:string;result:T|null;attempts:number;}
export const initial:Settings={name:"North Campus",kind:"campus",seed:21,battery_kwh:120,ev_kwh:82,solar_scale:1,
  peak_price:.39,uncertainty:.12,outage_start:17,outage_hours:2,building:"campus"};
export const types=["normal","peak","heatwave","solar-drop","cloudy","industrial","ev-surge","aging","constrained","outage",
  "carbon-spike","uncertain","negative-prices","campus","displaced-ev"];
export const labels:Record<string,string>={cost:"Operating cost",peak:"Peak demand",carbon:"Carbon emissions",
  battery:"Battery health",robustness:"Robustness",latency:"Latency"};

export async function request<T>(route:string, init?:RequestInit, signal?:AbortSignal):Promise<T>{
  if(browserEdition){
    signal?.throwIfAborted();
    const {browserRequest}=await import("./browser-engine");
    const result=await browserRequest(route,init);
    signal?.throwIfAborted();
    return result as T;
  }
  let token:string|null=null;
  // Browsers can block storage even when public requests are allowed.
  if(!lightPreview&&typeof window!=="undefined"){
    try{token=sessionStorage.getItem("gridflex-token");}catch{/* Continue as a guest. */}
  }
  const response=await fetch(apiBase+route,{...init,signal,headers:{...(typeof init?.body==="string"?{"Content-Type":"application/json"}:{}),
    ...(token?{Authorization:`Bearer ${token}`}:{}),...init?.headers}});
  if(!response.ok){
    const data=await response.json().catch(()=>null);
    throw new Error(typeof data?.detail==="string"?data.detail:`GridFlex API returned ${response.status}`);
  }
  return response.json();
}
export async function asset<T>(url:string,signal?:AbortSignal):Promise<T>{
  const response=await fetch(url,{signal});
  if(!response.ok)throw new Error("Recorded data unavailable");
  return response.json();
}
export const post=<T,>(route:string,data:unknown)=>request<T>(route,{method:"POST",body:JSON.stringify(data)});
export function exportFile(filename:string,value:string,format:string){
  const url=URL.createObjectURL(new Blob([value],{type:format}));
  const link=document.createElement("a");link.href=url;link.download=filename;link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}
export const number=(value:number,digits=1)=>new Intl.NumberFormat("en-US",{maximumFractionDigits:digits,minimumFractionDigits:digits}).format(value);
export const money=(value:number)=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(value);
export const hour=(h:number)=>String(h).padStart(2,"0")+":00";
export function intervalClock(index:number,hours=1){
  const minutes=Math.round(index*hours*60);
  const days=Math.floor(minutes/1440);
  const clock=`${String(Math.floor(minutes%1440/60)).padStart(2,"0")}:${String(minutes%60).padStart(2,"0")}`;
  return days?`${clock} +${days}d`:clock;
}
export function exportCsvCell(value:string|number|boolean|null|undefined){
  if(typeof value!=="string")return String(value??"");
  // Protect values such as a remote strategy name when opened in a spreadsheet.
  const cell=/^\s*[=+\-@]|^[\t\r\n]/.test(value)?"'"+value:value;
  return '"'+cell.replaceAll('"','""')+'"';
}
export function networkLabel(chain?:State,unavailable=false){
  if(unavailable||chain?.status==="disconnected")return "Offline";
  if(browserEdition)return "Browser simulation";
  if(!chain)return "Data unavailable";
  if(chain.mode==="public-testnet")return chain.fresh?"Live testnet":"Historical testnet";
  if(chain.mode==="localnet")return chain.fresh?"Localnet":"Historical localnet";
  return chain.mode==="simulation"?"Simulation":"Public demo";
}
export function timeline(run:Run,winner?:Entry){
  return run.challenge.load_kw.map((load,h)=>{
    const x=winner?.dispatch.schedule[h], base=run.baseline_dispatch?.schedule[h], c=run.challenge;
    return {hour:intervalClock(h,c.interval_h),load,solar:c.solar_kw[h],tariff:c.tariff[h],grid:x?.grid_import,baseline:base?.grid_import,
      export:x?.grid_export,charge:x?.charge,discharge:x?.discharge,ev:x?.ev,
      soc:winner?.report.soc[h+1],carbon:x?(x.grid_import*c.carbon[h]*c.interval_h):undefined,shed:x?.shed};
  });
}
