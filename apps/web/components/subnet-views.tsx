"use client";

import { Check, FlaskConical, RefreshCw, X } from "lucide-react";
import { useState } from "react";
import { exportFile, labels, money, number, post, type Bench, type Entry, type Job, type Probe, type Run, type State } from "../lib/api";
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
  const result=Object.keys(base).reduce((sum,k)=>sum+(scores[k]??0)*base[k]/total,0)*(entry?.report.valid?1:0);
  return <Card title="Reward composition" detail={entry?`${entry.name} · Verified reward ${number(entry.reward,3)}`:"No active score"}>
    <div className="contributions">{Object.entries(base).map(([key,weight])=><div key={key}>
      <span>{labels[key]??key}</span><progress value={(scores[key]??0)*weight/total} max={.55}/><b>{number((scores[key]??0)*weight/total,3)}</b></div>)}</div>
    <div className="form-actions"><label className="inline-label">Carbon weight <input type="range" min={0} max={45} step={1} value={carbon} onChange={e=>setCarbon(Number(e.target.value))}/><b>{carbon}</b></label>
      <span className="mode">Sensitivity {number(result,3)}</span></div>
    <p className="muted">The feasibility gate sets the entire reward to zero on a material violation.</p>
  </Card>;
}

export function Network({chain,reload}:{chain?:State;reload:()=>void}){
  return <><div className="kpis kpis-three"><KPI label="Chain" value={chain?.network??"Unconfigured"} detail={chain?.fresh?"Fresh snapshot":"No fresh chain snapshot"}/>
    <KPI label="NetUID" value={chain?.netuid?.toString()??"—"}/><KPI label="Block" value={chain?.block?.toLocaleString()??"—"}/></div>
    <Card title="Registered participants" detail={chain?.status??"Network API unavailable"}
      extra={<button className="action" onClick={reload}><RefreshCw size={14}/> Refresh</button>}>
      {chain?.participants.length?<div className="table-wrap" role="region" aria-label="Network participants" tabIndex={0}><table><thead><tr><th>UID</th><th>Hotkey</th><th>Permit</th><th>Endpoint</th></tr></thead><tbody>
        {chain.participants.map(p=><tr key={p.uid}><td>{p.uid}</td><td><code>{p.hotkey}</code></td><td>{p.permit?"Yes":"No"}</td><td>{p.port?`${p.ip}:${p.port}`:"—"}</td></tr>)}
      </tbody></table></div>:<p className="muted">A verified chain snapshot is required to list participants.</p>}
    </Card><Card title="On-chain weights">{chain?.weights?.length?<pre>{JSON.stringify(chain.weights,null,2)}</pre>:<p className="muted">No confirmed weight rows available.</p>}</Card></>;
}

export function Attack({baseline}:{baseline?:Probe[]}){
  const [value,setValue]=useState<Probe[]>(),[status,setStatus]=useState(""),[busy,setBusy]=useState(false);
  const rows=value??baseline??[];
  return <Card title="Validator test cases" detail={value?"Executed this session":baseline?"Recorded synthetic benchmark":"Loading recorded tests"}
    extra={<button className="pill gold" disabled={busy} onClick={async()=>{
      setStatus("Running the validator suite…");setBusy(true);
      try{const job=await post<Job<Probe[]>>("/api/v1/adversarial-tests",{});
        const result=await waitForJob<Probe[]>(job.id);setValue(result);setStatus(`${result.filter(x=>x.passed).length} of ${result.length} checks passed.`);
      }catch(error){setStatus((error as Error).message);}finally{setBusy(false);}
    }}><FlaskConical size={15}/> Run checks</button>}>
    <p role="status" className="feedback">{status}</p>
    <div className="probes">{rows.map(row=><div className="probe" key={row.case}>{row.passed?<Check className="pass" size={16}/>:<X className="fail" size={16}/>}
      <strong>{row.case}</strong><span>{row.evidence}</span></div>)}</div>
  </Card>;
}

export function Benchmark({recorded}:{recorded?:Bench}){
  const [latest,setLatest]=useState<Bench>(),[status,setStatus]=useState(""),[busy,setBusy]=useState(false),[filter,setFilter]=useState("");
  const bench=latest??recorded;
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
        {bench&&<button className="action" onClick={()=>exportFile("gridflex-benchmark.json",JSON.stringify(bench,null,2),"application/json")}>Export JSON</button>}</div>
      <p role="status" className="feedback">{status}</p>
      <div className="table-wrap" role="region" aria-label="Benchmark results" tabIndex={0}><table><thead><tr><th>Strategy</th><th>Valid runs</th><th>Mean reward</th><th>Mean cost</th><th>Latency</th></tr></thead>
        <tbody>{bench?.summary.filter(x=>!filter||x.name===filter).map(x=><tr key={x.name}><td>{x.name}</td><td>{x.valid}/{x.runs}</td>
          <td>{number(x.mean_reward,3)}</td><td>{x.mean_cost===undefined?"—":money(x.mean_cost)}</td><td>{number(x.latency_ms,2)} ms</td></tr>)}</tbody></table></div>
    </Card>{bench?.aggregate&&<Card title="Paired comparison" detail={`${bench.aggregate.paired_runs} scenarios with a valid central optimizer and selected miner`}>
      <dl className="data-list"><div><dt>Business-as-usual</dt><dd>{money(bench.aggregate.baseline_cost)}</dd></div>
        <div><dt>Central optimizer</dt><dd>{money(bench.aggregate.centralized_cost)}</dd></div>
        <div><dt>Selected network strategy</dt><dd>{money(bench.aggregate.winner_cost)}</dd></div></dl></Card>}</>;
}
