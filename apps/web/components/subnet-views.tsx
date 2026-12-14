"use client";

import { Check, FlaskConical, RefreshCw, X } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { exportFile, labels, money, number, post, request, type Bench, type Entry, type Job, type Probe, type Run, type State } from "../lib/api";
import { waitForJob } from "./scenario-studio";
import { Card, KPI } from "./visuals";

export function Arena({run,entry,select}:{run:Run;entry?:Entry;select:(name:string)=>void}){
  const [sort,setSort]=useState("reward");
  const list=[...run.miners].sort((a,b)=>sort==="cost"?a.report.cost-b.report.cost:
    sort==="carbon"?a.report.emissions-b.report.emissions:sort==="latency"?a.verified_latency_ms-b.verified_latency_ms:b.reward-a.reward);
  return <><Card title="Strategy ranking" detail="Independent physical verification" extra={<select aria-label="Sort strategies" value={sort} onChange={e=>setSort(e.target.value)}>
    <option value="reward">Reward</option><option value="cost">Cost</option><option value="carbon">Emissions</option><option value="latency">Latency</option></select>}>
    <div className="table-wrap" role="region" aria-label="Miner strategy results" tabIndex={0}><table><thead><tr><th>Strategy</th><th>Status</th><th>Reward</th><th>Cost</th><th>Carbon</th><th>Latency</th></tr></thead>
      <tbody>{list.map(row=><tr key={row.name} className={entry?.name===row.name?"selected":""}>
        <td><button className="text-button" onClick={()=>select(row.name)}>{row.name}</button><small>{row.method}</small></td>
        <td><span className={row.report.valid?"pass":"fail"}>{row.report.valid?"Verified":"Rejected"}</span></td>
        <td>{number(row.reward,3)}</td><td>{money(row.report.cost)}</td><td>{number(row.report.emissions)} kg</td>
        <td>{number(row.verified_latency_ms,2)} ms</td></tr>)}</tbody></table></div>
    {!list.length&&<p className="muted">No scoreable candidates for this scenario.</p>}
  </Card>{entry&&<Incentives entry={entry}/>}</>;
}

export function Validator({run,entry,network}:{run:Run;entry?:Entry;network?:State}){
  const invalid=run.miners.filter(x=>!x.report.valid);
  return <><div className="detail-grid"><Card title="Verification checks" detail="Selected strategy">
    <dl className="data-list">{["Dispatch schema and horizon","Interval energy balance","Battery power and terminal SOC",
      "EV service and flexible load","Grid limits and critical service"].map(x=><div key={x}><dt>{x}</dt><dd className={entry?.report.valid?"pass":""}>{entry?.report.valid?"Passed":"Unavailable"}</dd></div>)}</dl>
  </Card><Card title="Audit trail" detail="Post-round evaluation data">
    <dl className="data-list"><div><dt>Challenge</dt><dd>{run.challenge.challenge_id}</dd></div><div><dt>Revealed seed</dt><dd>{run.revealed_seed??"—"}</dd></div>
      <div><dt>Validator environment</dt><dd>{run.provenance}</dd></div><div><dt>Chain validators</dt><dd>{network?.participants.filter(x=>x.permit).length??"—"}</dd></div></dl>
    {run.commitment&&<code className="hash">{run.commitment}</code>}</Card></div>
    <Card title="Rejected submissions" detail={invalid.length?"Independent rejection reasons":"No rejected dispatches in this run"}>
      {invalid.map(x=><div className="probe" key={x.name}><X size={16}/><strong>{x.name}</strong><span>{x.report.violations.join(", ")}</span></div>)}
    </Card></>;
}

export function Incentives({entry}:{entry?:Entry}){
  const [carbon,setCarbon]=useState(15);
  const scores=entry?.scores??{};
  const base:Record<string,number>={cost:35,peak:20,robustness:15,carbon,battery:10,latency:5};
  const total=Object.values(base).reduce((a,b)=>a+b,0);
  const otherTotal=total-base.carbon;
  const result=(carbon*(scores.carbon??0)+Object.keys(base).filter(key=>key!=="carbon").reduce(
    (sum,key)=>sum+(scores[key]??0)*base[key]*(100-carbon)/otherTotal,0))/100*(entry?.report.valid?1:0);
  const verified=entry?.contributions??{};
  return <Card title="Reward composition" detail={entry?`${entry.name} · Verified reward ${number(entry.reward,3)}`:"No active score"}>
    <div className="contributions">{Object.entries(base).map(([key,weight])=><div key={key}>
      <span>{labels[key]??key}</span><progress value={verified[key]??0} max={weight/100}/><b>{number(verified[key]??0,3)}</b></div>)}</div>
    <div className="form-actions"><label className="inline-label">Carbon weight <input type="range" min={0} max={45} step={1} value={carbon} onChange={e=>setCarbon(Number(e.target.value))}/><b>{carbon}</b></label>
      <span className="mode">Sensitivity {number(result,3)}</span></div>
    <p className="muted">The feasibility gate sets the entire reward to zero on a material violation.</p>
  </Card>;
}

export function Network({chain,reload}:{chain?:State;reload:()=>void}){
  return <><div className="kpis kpis-three"><KPI label="Chain" value={chain?.network??"Unconfigured"} detail={chain?.snapshot_at?
    `${chain.fresh?"Synced":"Last observed"} ${new Date(chain.snapshot_at*1000).toLocaleString()}`:"No chain snapshot"}/>
    <KPI label="NetUID" value={chain?.netuid?.toString()??"—"}/><KPI label="Block" value={chain?.block?.toLocaleString()??"—"}/></div>
    <Card title="Registered participants" detail={chain?.status??"Network API unavailable"}
      extra={<button className="action" onClick={reload}><RefreshCw size={14}/> Refresh</button>}>
      {chain?.participants.length?<div className="table-wrap" role="region" aria-label="Network participants" tabIndex={0}><table><thead><tr><th>UID</th><th>Hotkey</th><th>Permit</th><th>Endpoint</th></tr></thead><tbody>
        {chain.participants.map(p=><tr key={p.uid}><td>{p.uid}</td><td><code>{p.hotkey}</code></td><td>{p.permit?"Yes":"No"}</td><td>{p.port?`${p.ip}:${p.port}`:"—"}</td></tr>)}
      </tbody></table></div>:<p className="muted">A verified chain snapshot is required to list participants.</p>}
    </Card><Card title="On-chain weights">{chain?.weights?.length?<pre>{JSON.stringify(chain.weights,null,2)}</pre>:<p className="muted">No confirmed weight rows available.</p>}</Card></>;
}

export function Attack({baseline}:{baseline?:Probe[]}){
  const [history,setHistory]=useState<{id:string;result:Probe[]}[]>([]),[status,setStatus]=useState(""),[busy,setBusy]=useState(false);
  const [selected,setSelected]=useState(""),[active,setActive]=useState("");
  const run=history.find(item=>item.id===active);
  const rows=run?.result??baseline??[];
  const catalogue=useQuery({queryKey:["attack-cases"],queryFn:({signal})=>
    request<{cases:string[]}>("/api/v1/adversarial-tests",{},signal)});
  return <Card title="Validator test cases" detail={run?"Executed this session":baseline?"Recorded synthetic benchmark":"Recorded checks unavailable"}
    extra={<button className="pill gold" disabled={busy} onClick={async()=>{
      setStatus(selected?"Running the selected check…":"Running the validator suite…");setBusy(true);
      try{const job=await post<Job<Probe[]>>("/api/v1/adversarial-tests",selected?{case:selected}:{});
        const result=await waitForJob<Probe[]>(job.id);setHistory(previous=>[{id:job.id,result},...previous].slice(0,10));setActive(job.id);
        setStatus(`${result.filter(x=>x.passed).length} of ${result.length} checks passed.`);
      }catch(error){setStatus((error as Error).message);}finally{setBusy(false);}
    }}><FlaskConical size={15}/> Run checks</button>}>
    <div className="form-actions">
      <select aria-label="Validation case" value={selected} onChange={event=>setSelected(event.target.value)}>
        <option value="">All checks</option>
        {(catalogue.data?.cases??baseline?.map(row=>row.case)??[]).map(name=><option key={name}>{name}</option>)}
      </select>
      {!!history.length&&<select aria-label="Check history" value={active} onChange={event=>setActive(event.target.value)}>
        <option value="">Recorded checks</option>
        {history.map(({id,result},index)=><option key={id} value={id}>Run {history.length-index} · {result.length} checks</option>)}
      </select>}
      {!!rows.length&&<button className="action" onClick={()=>exportFile("gridflex-validation-report.json",
        JSON.stringify({provenance:run?"session-simulation":"recorded-synthetic-benchmark",job:run?.id,checks:rows},null,2),"application/json")}>Export report</button>}
    </div>
    <p role="status" className="feedback">{status}</p>
    <div className="probes">{rows.map(row=><details className="subnet-round" key={row.case}>
      <summary>{row.passed?<Check className="pass inline" size={16}/>:<X className="fail inline" size={16}/>} <strong>{row.case}</strong><span>{row.evidence}</span></summary>
      {row.category&&<dl className="data-list">
        <div><dt>Category</dt><dd>{row.category}</dd></div><div><dt>Input</dt><dd>{JSON.stringify(row.input)}</dd></div>
        <div><dt>Expected behavior</dt><dd>{row.expected}</dd></div>
        <div><dt>Reward before → after</dt><dd>{row.reward_before?.toFixed(3)} → {row.reward_after?.toFixed(3)??"—"}</dd></div>
        <div><dt>Executed</dt><dd>{row.executed_at}</dd></div><div><dt>Audit record</dt><dd>{run?.id??row.challenge_id}</dd></div>
      </dl>}
    </details>)}</div>
  </Card>;
}

export function Benchmark({recorded}:{recorded?:Bench}){
  const [latest,setLatest]=useState<Bench>(),[status,setStatus]=useState(""),[busy,setBusy]=useState(false),[filter,setFilter]=useState("");
  const bench=latest??recorded;
  const cost=(value:number|null)=>value===null?"—":money(value);
  return <><div className="kpis kpis-three"><KPI label="Scenarios" value={String(bench?.scenario_count??"—")}/>
    <KPI label="Wall clock" value={bench?number(bench.runtime_s,2):"—"} unit="s"/><KPI label="Peak process RSS" value={bench?number(bench.peak_rss_mib):"—"} unit="MiB"/></div>
    <Card title="Strategy results" detail={latest?"Executed this session":"Recorded synthetic benchmark"} extra={
      <button className="action" disabled={busy} onClick={async()=>{
        setStatus("Queuing a 15-scenario run…");setBusy(true);
        try{const job=await post<Job<Bench>>("/api/v1/benchmarks",{count:15});
          setLatest(await waitForJob<Bench>(job.id));setStatus("Benchmark completed.");
        }catch(error){setStatus((error as Error).message);}finally{setBusy(false);}
      }}>Run benchmark</button>}>
      <div className="form-actions"><label className="inline-label">Algorithm<select value={filter} onChange={e=>setFilter(e.target.value)}><option value="">All</option>
        {bench?.summary.map(x=><option key={x.name} value={x.name}>{x.name}</option>)}</select></label>
        {bench&&<>
          <button className="action" onClick={()=>exportFile("gridflex-benchmark.json",JSON.stringify(bench,null,2),"application/json")}>Export JSON</button>
          <button className="action" onClick={()=>{
            const names=["name","runs","valid","mean_reward","mean_cost","latency_ms","p95_latency_ms"] as const;
            const rows=bench.summary.map(row=>names.map(key=>row[key]??"").join(","));
            exportFile("gridflex-benchmark.csv",[names.join(","),...rows].join("\n"),"text/csv");
          }}>Export CSV</button>
        </>}</div>
      <p role="status" className="feedback">{status}</p>
      <div className="table-wrap" role="region" aria-label="Benchmark results" tabIndex={0}><table><thead><tr><th>Strategy</th><th>Valid runs</th><th>Mean reward</th><th>Mean cost</th><th>Latency</th></tr></thead>
        <tbody>{bench?.summary.filter(x=>!filter||x.name===filter).map(x=><tr key={x.name}><td>{x.name}</td><td>{x.valid}/{x.runs}</td>
          <td>{number(x.mean_reward,3)}</td><td>{x.mean_cost===undefined?"—":money(x.mean_cost)}</td><td>{number(x.latency_ms,2)} ms
          {x.p95_latency_ms!==undefined&&<small>p95 {number(x.p95_latency_ms,2)} ms</small>}</td></tr>)}</tbody></table></div>
    </Card>{bench?.aggregate&&<Card title="Paired comparison" detail={`${bench.aggregate.paired_runs} scenarios with a valid central optimizer and selected miner`}>
      <dl className="data-list"><div><dt>Business-as-usual</dt><dd>{cost(bench.aggregate.baseline_cost)}</dd></div>
        <div><dt>Central optimizer</dt><dd>{cost(bench.aggregate.centralized_cost)}</dd></div>
        <div><dt>Selected verified strategy</dt><dd>{cost(bench.aggregate.winner_cost)}</dd></div></dl></Card>}</>;
}
