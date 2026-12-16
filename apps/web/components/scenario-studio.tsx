"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Play, Save, Upload } from "lucide-react";
import Link from "./site-link";
import { useRef, useState } from "react";
import { apiBase, browserEdition, lightPreview, money, number, post, request, types, type Job, type Run, type Settings } from "../lib/api";
import { Card } from "./visuals";

export function scenarioJob<T>(id:string,signal?:AbortSignal){
  return request<Job<T>>("/api/v1/simulations/"+id,{},signal);
}
export async function waitForJob<T>(id:string) {
  for(let step=0;step<90;step++){
    const response=await scenarioJob<T>(id);
    if(response.status==="complete"&&response.result!==null)return response.result;
    if(response.status==="failed")throw Error("The worker reported a failed job.");
    await new Promise(resolve=>setTimeout(resolve,600));
  }
  throw Error("The job is queued. Check worker availability or open the job from your workspace.");
}

const inputs=[
  ["seed","Scenario seed",0,4294967295,1],["battery_kwh","Battery capacity (kWh)",1,2000,1],
  ["ev_kwh","Required EV energy (kWh)",0,250,1],["solar_scale","Solar capacity multiplier",0,4,.05],
  ["peak_price","Peak tariff (USD/kWh)",0,4,.01],["uncertainty","Forecast uncertainty",0,.5,.01],
] as const;

const templates:readonly (Partial<Settings>&{name:string;kind:string})[]=[
  {name:"University campus",kind:"campus",building:"campus"},
  {name:"Commercial office",kind:"normal",building:"commercial",ev_kwh:55},
  {name:"EV charging station",kind:"ev-surge",building:"commercial",ev_kwh:135},
  {name:"Solar-powered building",kind:"normal",building:"commercial",solar_scale:1.8},
  {name:"Battery-backed microgrid",kind:"campus",building:"campus",battery_kwh:240},
  {name:"High-tariff evening peak",kind:"peak",peak_price:.52},
  {name:"Grid outage",kind:"outage",battery_kwh:200,outage_start:17,outage_hours:3},
  {name:"Renewable forecast uncertainty",kind:"uncertain",uncertainty:.25},
];

type PrivateStudio = {
  report?: Run;
  onEdit: () => void;
  onBusy: (busy:boolean) => void;
  save: (scenario:Settings, result?:Run) => Promise<void>;
};
export function ScenarioStudio({initialSettings,onRun,blackout=false,cloud}:{
  initialSettings:Settings;onRun:(data:Run)=>void;blackout?:boolean;cloud?:PrivateStudio;
}){
  const [form,setForm]=useState(initialSettings),[busy,setBusy]=useState(false),[status,setStatus]=useState("");
  const [result,setResult]=useState<Run|undefined>(cloud?.report);
  const [extended,setExtended]=useState((cloud?.report?.miners.length??0)>2);
  const onDevice=browserEdition||Boolean(cloud);
  const full=onDevice&&(extended||form.kind==="outage");
  const qc=useQueryClient();
  async function execute(save:boolean){
    if(!save){setResult(undefined);cloud?.onEdit();}
    setBusy(true);cloud?.onBusy(true);
    setStatus(save?"Saving scenario…":onDevice?
      "Loading the solver and verifying schedules on this device…":"Queuing dispatch verification…");
    try{
      if(cloud){
        if(form.name.trim().length<2)throw Error("Enter a name with at least two characters.");
        if(save){
          await cloud.save(form,result);
          setStatus(result?"Scenario and result saved to your cloud workspace.":"Scenario saved to your cloud workspace.");
        }else{
          const {privateSimulation}=await import("../lib/browser-engine");
          const value=await privateSimulation(form,full);
          onRun(value);setResult(value);
          setStatus(value.winner?`Selected ${value.winner}. Save the result to open it on another device.`:`Simulation status: ${value.status}.`);
        }
      }else if(save){
        const entry=await post<Settings&{id:string}>("/api/v1/scenarios",form);
        setStatus(`${entry.name} saved.`);void qc.invalidateQueries({queryKey:["scenarios"]});
      }else{
        const job=await request<Job<Run>>("/api/v1/simulations",{method:"POST",body:JSON.stringify(form),
          headers:{"Idempotency-Key":crypto.randomUUID(),...(full?{"X-GridFlex-Solver":"full"}:{})}});
        try{sessionStorage.setItem("gridflex-last-job",job.id);}catch{/* Private browsing may block storage. */}
        const value=job.result??await waitForJob<Run>(job.id);
        onRun(value);setResult(value);
        setStatus(value.winner?`Verified. Selected strategy: ${value.winner}.`:`Completed with status: ${value.status}.`);
      }
    }catch(error){setStatus((error as Error).message);}finally{setBusy(false);cloud?.onBusy(false);}
  }
  const input=(key:keyof Settings,label:string,min:number,max:number,step:number)=><label key={key}>{label}
    <input type="number" min={min} max={max} step={step} required value={form[key]} onChange={e=>setForm({...form,[key]:Number(e.target.value)})}/></label>;
  const requiresOptimizer=!onDevice&&lightPreview&&form.kind==="outage";
  const hoursLeft=24-form.outage_start;
  return <Card title={cloud?"Private scenario":blackout?"Outage configuration":"Scenario configuration"} detail={cloud?
    "Calculate on this device. Save a copy to your account when ready.":browserEdition?
    "Simulation on this device · No wallet needed":lightPreview?"Public simulation · lightweight strategies":"Synthetic load and pricing profiles"}>
    <form onSubmit={e=>{e.preventDefault();void execute((e.nativeEvent as SubmitEvent).submitter?.getAttribute("value")==="save");}}>
      <div className="form-grid" inert={busy} onChangeCapture={()=>{setResult(undefined);setStatus("");cloud?.onEdit();}}>
        {onDevice&&<label>Browser solver<select value={full?"full":"quick"} disabled={busy||form.kind==="outage"}
          onChange={e=>setExtended(e.target.value==="full")}>
          <option value="quick">Quick · 2 strategies</option><option value="full">Full · 6 strategies</option>
        </select></label>}
        {!blackout&&<label>Scenario template<select value="" disabled={busy} onChange={event=>{
          const template=templates.find(preset=>preset.name===event.target.value);
          if(template){setForm({...initialSettings,...template});setResult(undefined);setStatus(`Loaded ${template.name}.`);}
        }}><option value="">Choose a template</option>{templates.map(template=><option key={template.name}>{template.name}</option>)}</select></label>}
        <label>Scenario name<input maxLength={72} minLength={2} value={form.name} required onChange={e=>setForm({...form,name:e.target.value})}/></label>
        <label>Scenario type<select disabled={blackout} value={form.kind} onChange={e=>setForm({...form,kind:e.target.value})}>
          {types.map(x=><option value={x} key={x}>{x.replaceAll("-"," ")}</option>)}</select></label>
        <label>Building profile<select value={form.building} onChange={e=>setForm({...form,building:e.target.value})}>
          {["campus","commercial","residential","industrial"].map(x=><option key={x} value={x}>{x}</option>)}</select></label>
        {inputs.map(([key,label,min,max,step])=>input(key,label,min,max,step))}
        {form.kind==="outage"&&<>{input("outage_start","Outage start hour",0,23,1)}{input("outage_hours","Outage duration (h)",0,8,1)}</>}
      </div>
      {form.kind==="outage"&&hoursLeft>0&&hoursLeft<form.outage_hours&&
        <p className="muted" role="note">The simulation ends at midnight and covers only {hoursLeft} of the {form.outage_hours} requested outage hours.</p>}
      {onDevice&&<p className="muted">First run loads up to {full?"35":"16"} MB. {form.kind==="outage"?"Outage scenarios use full optimization. ":""}
        {cloud?"Only saved data syncs to the cloud.":"Your inputs stay in this tab."}</p>}
      <div className="form-actions"><button className="pill gold" disabled={busy||requiresOptimizer} type="submit"><Play size={15}/> Run simulation</button>
        {cloud?<button className="action" disabled={busy} type="submit" value="save"><Save size={15}/> {result?"Save with result":"Save to cloud"}</button>:
          !lightPreview&&<button className="action" disabled={busy} type="submit" value="save"><Save size={15}/> Save scenario</button>}
        {!cloud&&<Link href="/console/workspace" className="action">Cloud workspace <ArrowRight size={14}/></Link>}
        {lightPreview&&!onDevice&&<a className="action" target="_blank" rel="noopener noreferrer"
          href={`https://atharvdhiman-gridflex-protocol.static.hf.space/console/${requiresOptimizer?"blackout":"scenarios"}/index.html`}>
          {requiresOptimizer?"Open outage simulator":"Try all 6 strategies"} <ArrowRight size={14}/>
        </a>}
        {result&&!cloud&&<Link className="small-link" href="/console">View result <ArrowRight size={14}/></Link>}</div>
      {lightPreview&&!onDevice&&<p className="muted">The browser edition opens in a new tab with its own inputs. Full mode loads up to 35 MB.</p>}
      <p className="feedback" role="status">{requiresOptimizer?"Choose the browser edition for outage verification.":status}</p>
    </form>
  </Card>;
}

type Saved=Settings&{id:string};
export function Workspace({run,onRun,liveRun=false}:{run?:Run;onRun:(run:Run)=>void;liveRun?:boolean}){
  const qc=useQueryClient();
  const [selected,setSelected]=useState<Saved>();
  const [status,setStatus]=useState("");
  const file=useRef<HTMLInputElement>(null);
  const scenarios=useQuery({queryKey:["scenarios"],queryFn:({signal})=>request<{saved:Saved[]}>("/api/v1/scenarios",{},signal),enabled:!lightPreview});
  const winner=run?.miners.find(row=>row.name===run.winner);
  async function importCsv(csv:File){
    if(csv.size>16384){setStatus("CSV must be 16 KiB or smaller.");return;}
    try{
      const result=await request<string[]>("/api/v1/scenarios/import",{method:"POST",body:await csv.text(),headers:{"Content-Type":"text/csv"}});
      setStatus(`Imported ${result.length} scenarios.`);await qc.invalidateQueries({queryKey:["scenarios"]});
    }catch(error){setStatus((error as Error).message);}
  }
  return <><Card title={lightPreview?"Guest session":"Local scenarios"} detail={browserEdition?"Browser edition · Last result in this tab":lightPreview?"Public demo · One-hour simulation jobs":"CSV headers can include name, kind, seed, battery_kwh and ev_kwh."}
    extra={!lightPreview&&<><button className="action" onClick={()=>file.current?.click()}><Upload size={15}/> Import CSV</button><input hidden ref={file} type="file" accept=".csv,text/csv"
      onChange={e=>{const found=e.target.files?.[0];if(found)void importCsv(found);e.target.value="";}}/></>}>
    <div className="list-rows">{scenarios.data?.saved.map(row=><button className="list-row" key={row.id} onClick={()=>{setSelected(row);setStatus(`Loaded ${row.name}.`);}}>
      <strong>{row.name}</strong><span>{row.kind} · Seed {row.seed}</span><ArrowRight size={15}/></button>)}</div>
    {!scenarios.data?.saved.length&&<p className="muted">{lightPreview?"Sign in to save a scenario across devices.":
      scenarios.isPending?"Loading saved scenarios…":scenarios.isError?"Connect a local or authenticated workspace to view saved scenarios.":"No saved scenarios yet."}</p>}
    <div className="form-actions"><Link href="/console/scenarios" className="action">Create scenario</Link>
      <button className="action" onClick={async()=>{let id:string|null;
        try{id=sessionStorage.getItem("gridflex-last-job");}catch{setStatus("Storage is disabled in this browser.");return;}
        if(!id){setStatus("No recent session job.");return;}try{const data=await scenarioJob<Run>(id);
          if(data.result&&data.status==="complete"){onRun(data.result);setStatus("Recovered your last simulation.");}
          else setStatus(`Job ${id.slice(0,8)} is ${data.status}.`);
        }catch(error){setStatus((error as Error).message);}}}>Recover last job</button>
      {!browserEdition&&<a className="small-link" href={apiBase+"/docs"}>API documentation</a>}</div>
    <p className="feedback" role="status">{status}</p>
  </Card>
    {run&&<Card title="Current simulation report" detail={liveRun?"Simulation run":"Recorded simulation"} className="workspace-report"
      extra={<button className="action" onClick={()=>window.print()}>Print current report</button>}>
      <dl className="data-list">
        <div><dt>Scenario</dt><dd>{run.scenario.name}</dd></div>
        <div><dt>Challenge</dt><dd>{run.challenge.challenge_id}</dd></div>
        <div><dt>Verified strategy</dt><dd>{winner?.name??"Unavailable"}</dd></div>
        <div><dt>Baseline cost</dt><dd>{money(run.baseline.cost)}</dd></div>
        <div><dt>Evaluated cost</dt><dd>{winner?money(winner.report.cost):"—"}</dd></div>
        <div><dt>Final reward</dt><dd>{winner?number(winner.reward,3):"—"}</dd></div>
      </dl>
    </Card>}
    {selected&&<ScenarioStudio key={selected.id} initialSettings={Object.fromEntries(Object.entries(selected).filter(([key])=>key!=="id")) as unknown as Settings} onRun={onRun}/>}
  </>;
}
