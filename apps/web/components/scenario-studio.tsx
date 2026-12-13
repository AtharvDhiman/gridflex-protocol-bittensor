"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Play, Save, Upload } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { apiBase, lightPreview, post, request, types, type Job, type Run, type Settings } from "../lib/api";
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

export function ScenarioStudio({initialSettings,onRun,blackout=false}:{initialSettings:Settings;onRun:(data:Run)=>void;blackout?:boolean}){
  const [form,setForm]=useState(initialSettings),[busy,setBusy]=useState(false),[status,setStatus]=useState("");
  const [result,setResult]=useState<Run>();
  const qc=useQueryClient();
  async function execute(save:boolean){
    setBusy(true);setStatus(save?"Saving scenario…":"Queuing dispatch verification…");
    try{
      if(save){
        const entry=await post<Settings&{id:string}>("/api/v1/scenarios",form);
        setStatus(`${entry.name} saved.`);void qc.invalidateQueries({queryKey:["scenarios"]});
      }else{
        const job=await request<Job<Run>>("/api/v1/simulations",{method:"POST",body:JSON.stringify(form),
          headers:{"Idempotency-Key":crypto.randomUUID()}});
        sessionStorage.setItem("gridflex-last-job",job.id);
        const value=await waitForJob<Run>(job.id);
        onRun(value);setResult(value);
        setStatus(value.winner?`Verified. Selected strategy: ${value.winner}.`:`Completed with status: ${value.status}.`);
      }
    }catch(error){setStatus((error as Error).message);}finally{setBusy(false);}
  }
  const input=(key:keyof Settings,label:string,min:number,max:number,step:number)=><label key={key}>{label}
    <input type="number" min={min} max={max} step={step} required value={form[key]} onChange={e=>setForm({...form,[key]:Number(e.target.value)})}/></label>;
  const requiresOptimizer=lightPreview&&form.kind==="outage";
  return <Card title={blackout?"Outage configuration":"Scenario configuration"} detail={lightPreview?"Public simulation · lightweight strategies":"Synthetic load and pricing profiles"}>
    <form onSubmit={e=>{e.preventDefault();void execute((e.nativeEvent as SubmitEvent).submitter?.getAttribute("value")==="save");}}>
      <div className="form-grid">
        <label>Scenario name<input maxLength={72} minLength={2} value={form.name} required onChange={e=>setForm({...form,name:e.target.value})}/></label>
        <label>Scenario type<select disabled={blackout} value={form.kind} onChange={e=>setForm({...form,kind:e.target.value})}>
          {types.map(x=><option value={x} key={x}>{x.replaceAll("-"," ")}</option>)}</select></label>
        <label>Building profile<select value={form.building} onChange={e=>setForm({...form,building:e.target.value})}>
          {["campus","commercial","residential","industrial"].map(x=><option key={x} value={x}>{x}</option>)}</select></label>
        {inputs.map(([key,label,min,max,step])=>input(key,label,min,max,step))}
        {form.kind==="outage"&&<>{input("outage_start","Outage start hour",0,23,1)}{input("outage_hours","Outage duration (h)",0,8,1)}</>}
      </div>
      <div className="form-actions"><button className="pill gold" disabled={busy||requiresOptimizer} type="submit"><Play size={15}/> Run simulation</button>
        {!lightPreview&&<button className="action" disabled={busy} type="submit" value="save"><Save size={15}/> Save scenario</button>}
        {result&&<Link className="small-link" href="/console">View result <ArrowRight size={14}/></Link>}</div>
      <p className="feedback" role="status">{requiresOptimizer?"Outage verification requires the local optimizer.":status}</p>
    </form>
  </Card>;
}

type Saved=Settings&{id:string};
export function Workspace({run,onRun}:{run?:Run;onRun:(run:Run)=>void}){
  const qc=useQueryClient();
  const [selected,setSelected]=useState<Saved>();
  const [status,setStatus]=useState("");
  const file=useRef<HTMLInputElement>(null);
  const scenarios=useQuery({queryKey:["scenarios"],queryFn:()=>request<{saved:Saved[]}>("/api/v1/scenarios")});
  async function importCsv(csv:File){
    if(csv.size>16384){setStatus("CSV must be 16 KiB or smaller.");return;}
    try{
      const result=await request<string[]>("/api/v1/scenarios/import",{method:"POST",body:await csv.text(),headers:{"Content-Type":"text/csv"}});
      setStatus(`Imported ${result.length} scenarios.`);await qc.invalidateQueries({queryKey:["scenarios"]});
    }catch(error){setStatus((error as Error).message);}
  }
  return <><Card title="Saved scenarios" detail="CSV headers can include name, kind, seed, battery_kwh and ev_kwh."
    extra={<><button className="action" onClick={()=>file.current?.click()}><Upload size={15}/> Import CSV</button><input hidden ref={file} type="file" accept=".csv,text/csv"
      onChange={e=>{const found=e.target.files?.[0];if(found)void importCsv(found);e.target.value="";}}/></>}>
    <div className="list-rows">{scenarios.data?.saved.map(row=><button className="list-row" key={row.id} onClick={()=>{setSelected(row);setStatus(`Loaded ${row.name}.`);}}>
      <strong>{row.name}</strong><span>{row.kind} · Seed {row.seed}</span><ArrowRight size={15}/></button>)}</div>
    {!scenarios.data?.saved.length&&<p className="muted">{scenarios.isError?"Connect a local or authenticated workspace to view saved scenarios.":"No saved scenarios yet."}</p>}
    <div className="form-actions"><Link href="/console/scenarios" className="action">Create scenario</Link>
      {run&&<button className="action" onClick={()=>window.print()}>Print current report</button>}
      <button className="action" onClick={async()=>{const id=sessionStorage.getItem("gridflex-last-job");
        if(!id){setStatus("No recent session job.");return;}try{const data=await scenarioJob<Run>(id);
          if(data.result&&data.status==="complete"){onRun(data.result);setStatus("Recovered your last simulation.");}
          else setStatus(`Job ${id.slice(0,8)} is ${data.status}.`);
        }catch(error){setStatus((error as Error).message);}}}>Recover last job</button>
      <a className="small-link" href={apiBase+"/docs"}>API documentation</a></div>
    <p className="feedback" role="status">{status}</p>
  </Card>{selected&&<ScenarioStudio key={selected.id} initialSettings={Object.fromEntries(Object.entries(selected).filter(([key])=>key!=="id")) as unknown as Settings} onRun={onRun}/>}</>;
}
