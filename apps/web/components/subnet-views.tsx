"use client";

import { Check, FlaskConical, RefreshCw, X } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { exportCsvCell, exportFile, labels, lightPreview, money, networkLabel, number, post, request, timeline,
  type Bench, type Entry, type Job, type Probe, type Run, type State } from "../lib/api";
import { waitForJob } from "./scenario-studio";
import { Card, KPI, Plot } from "./visuals";

export function Arena({run,entry,select}:{run:Run;entry?:Entry;select:(name:string)=>void}){
  const [sort,setSort]=useState("reward");
  const [comparison,setComparison]=useState("");
  const list=[...run.miners].sort((a,b)=>sort==="cost"?a.report.cost-b.report.cost:
    sort==="carbon"?a.report.emissions-b.report.emissions:sort==="latency"?a.verified_latency_ms-b.verified_latency_ms:b.reward-a.reward);
  const alternatives=list.filter(row=>row.name!==entry?.name);
  const compared=alternatives.find(row=>row.name===comparison)??alternatives[0];
  return <><Card title="Strategy ranking" detail="Independent physical verification" extra={<select aria-label="Sort strategies" value={sort} onChange={e=>setSort(e.target.value)}>
    <option value="reward">Reward</option><option value="cost">Cost</option><option value="carbon">Emissions</option><option value="latency">Latency</option></select>}>
    <div className="table-wrap" role="region" aria-label="Miner strategy results" tabIndex={0}><table><thead><tr><th>Strategy</th><th>Status</th><th>Reward</th><th>Cost</th><th>Carbon</th><th>Latency</th></tr></thead>
      <tbody>{list.map(row=><tr key={row.name} className={entry?.name===row.name?"selected":""}>
        <td><button className="text-button" onClick={()=>select(row.name)}>{row.name}</button><small>{row.method}</small></td>
        <td><span className={row.report.valid?"pass":"fail"}>{row.report.valid?"Verified":"Rejected"}</span></td>
        <td>{number(row.reward,3)}</td><td>{money(row.report.cost)}</td><td>{number(row.report.emissions)} kg</td>
        <td>{number(row.verified_latency_ms,2)} ms</td></tr>)}</tbody></table></div>
    {!list.length&&<p className="muted">No scoreable candidates for this scenario.</p>}
  </Card>
    {entry&&compared&&<DispatchComparison run={run} entry={entry} compared={compared} select={setComparison}/>}
    {entry&&<Incentives entry={entry} candidates={list}/>}</>;
}

function DispatchComparison({run,entry,compared,select}:{run:Run;entry:Entry;compared:Entry;select:(name:string)=>void}){
  const other=timeline(run,compared);
  const rows=timeline(run,entry).map((row,i)=>({...row,alternate:other[i]?.grid}));
  const results=[entry,compared].map(candidate=>[candidate.report.valid?"Verified":"Rejected",money(candidate.report.cost),
    `${number(candidate.report.emissions)} kg CO₂`,money(candidate.report.wear),`${number(candidate.report.peak)} kW`]);
  return <Card title="Compare dispatches" detail={`${entry.name} and ${compared.name} · ${run.scenario.name}`}
    extra={<select aria-label="Compare with strategy" value={compared.name} onChange={event=>select(event.target.value)}>
      {run.miners.filter(row=>row.name!==entry.name).map(row=><option key={row.name} value={row.name}>{row.name}</option>)}
    </select>}>
    <Plot rows={rows} series={[{key:"grid",label:entry.name,area:true},{key:"alternate",label:compared.name}]} yUnit=" kW"/>
    <div className="table-wrap" role="region" aria-label="Dispatch comparison metrics" tabIndex={0}>
      <table><thead><tr><th>Dispatch metric</th><th>{entry.name}</th><th>{compared.name}</th></tr></thead><tbody>
        {["Feasibility","Cost","Emissions","Battery wear cost","Peak import"].map((label,i)=><tr key={label}>
          <th scope="row">{label}</th><td>{results[0][i]}</td><td>{results[1][i]}</td></tr>)}
      </tbody></table>
    </div>
  </Card>;
}

export function Validator({run,entry,network}:{run:Run;entry?:Entry;network?:State}){
  const invalid=run.miners.filter(x=>!x.report.valid);
  return <><div className="detail-grid"><Card title="Verification checks" detail="Selected strategy">
    <dl className="data-list">{["Dispatch schema and horizon","Interval energy balance","Battery power and terminal SOC",
      "EV service and flexible load","Grid limits and critical service"].map(x=><div key={x}><dt>{x}</dt>
        <dd className={entry?.report.valid?"pass":""}>{entry?.report.valid?"Passed":entry?"Review violations":"Unavailable"}</dd></div>)}</dl>
  </Card><Card title="Audit trail" detail="Post-round evaluation data">
    <dl className="data-list"><div><dt>Challenge</dt><dd>{run.challenge.challenge_id}</dd></div><div><dt>Revealed seed</dt><dd>{run.revealed_seed??"—"}</dd></div>
      <div><dt>Validator environment</dt><dd>{run.provenance}</dd></div><div><dt>Chain validators</dt><dd>{network?.participants.filter(x=>x.permit).length??"—"}</dd></div></dl>
    {run.commitment&&<code className="hash">{run.commitment}</code>}</Card></div>
    <Card title="Rejected submissions" detail={invalid.length?"Independent rejection reasons":"No rejected dispatches in this run"}>
      {invalid.map(x=><div className="probe" key={x.name}><X size={16}/><strong>{x.name}</strong><span>{x.report.violations.join(", ")}</span></div>)}
    </Card></>;
}

export function Incentives({entry,candidates=[]}:{entry?:Entry;candidates?:Entry[]}){
  const [carbon,setCarbon]=useState(15);
  const [cost,setCost]=useState(35);
  const scores=entry?.scores??{};
  const base:Record<string,number>={cost:35,peak:20,robustness:15,carbon,battery:10,latency:5};
  const other=Object.entries(base).filter(([key])=>key!=="carbon"&&key!=="cost");
  const otherTotal=other.reduce((sum,[,weight])=>sum+weight,0);
  const reweight=(scores:Record<string,number>,valid:boolean)=>valid?
    (carbon*(scores.carbon??0)+cost*(scores.cost??0)+other.reduce(
      (sum,[key,weight])=>sum+(scores[key]??0)*weight*(100-carbon-cost)/otherTotal,0))/100:0;
  const result=reweight(scores,Boolean(entry?.report.valid));
  const verified=entry?.contributions??{};
  const ranks=candidates.map(row=>({name:row.name,score:reweight(row.scores,row.report.valid)}))
    .sort((a,b)=>b.score-a.score||a.name.localeCompare(b.name));
  return <Card title="Reward composition" detail={entry?`${entry.name} · Verified reward ${number(entry.reward,3)}`:"No active score"}>
    <div className="contributions">{Object.entries(base).map(([key,weight])=><div key={key}>
      <span>{labels[key]??key}</span><progress value={verified[key]??0} max={weight/100}/><b>{number(verified[key]??0,3)}</b></div>)}</div>
    <div className="form-actions">
      <label className="inline-label">Cost weight <input type="range" min={0} max={55} step={1} value={cost} onChange={e=>setCost(Number(e.target.value))}/><b>{cost}%</b></label>
      <label className="inline-label">Carbon weight <input type="range" min={0} max={45} step={1} value={carbon} onChange={e=>setCarbon(Number(e.target.value))}/><b>{carbon}%</b></label>
      <span className="mode">Hypothetical reward {number(result,3)}</span></div>
    {ranks.length>1&&<details className="subnet-round"><summary>Hypothetical ranking</summary>
      <ol className="notes">{ranks.map(row=><li key={row.name}>{row.name} · {number(row.score,3)}</li>)}</ol>
    </details>}
    <p className="muted">The feasibility gate sets the entire reward to zero on a material violation.</p>
  </Card>;
}

export function Network({chain,reload,unavailable=false,loading=false}:{chain?:State;reload:()=>void;unavailable?:boolean;loading?:boolean}){
  const status=loading?"Loading network status…":networkLabel(chain,unavailable);
  return <><div className="kpis kpis-three"><KPI label="Chain snapshot" value={chain?.network??"Unavailable"} detail={chain?.snapshot_at?
    `${chain.fresh&&!unavailable?"Synced":"Last observed"} ${new Date(chain.snapshot_at*1000).toLocaleString()}`:status}/>
    <KPI label="NetUID" value={chain?.netuid?.toString()??"—"}/><KPI label="Block" value={chain?.block?.toLocaleString()??"—"}/></div>
    <Card title="Registered participants" detail={status}
      extra={<button className="action" disabled={loading} onClick={reload}><RefreshCw size={14}/> Refresh</button>}>
      {chain?.participants.length?<div className="table-wrap" role="region" aria-label="Network participants" tabIndex={0}><table><thead><tr><th>UID</th><th>Hotkey</th><th>Validator permit</th><th>Activity</th><th>Endpoint</th></tr></thead><tbody>
        {chain.participants.map(p=><tr key={p.uid}><td>{p.uid}</td><td><code>{p.hotkey}</code></td><td>{p.permit?"Yes":"No"}</td>
          <td>{p.active===undefined?"Unavailable":p.active?"Active":"Inactive"}</td><td>{p.ip&&p.port?`${p.ip}:${p.port}`:"—"}</td></tr>)}
      </tbody></table></div>:<p className="muted">A verified chain snapshot is required to list participants.</p>}
    </Card><Card title="On-chain weights" detail={chain?.commit_reveal===undefined?status:
      `${status} · Commit-reveal ${chain.commit_reveal?"enabled":"disabled"}`}>
      {chain?.weights?.length?<div className="table-wrap" role="region" aria-label="Observed chain weights" tabIndex={0}>
        <table><thead><tr><th>Validator UID</th><th>Miner UID</th><th>Weight readback</th></tr></thead>
          <tbody>{chain.weights.flatMap(row=>row.weights.map(([uid,weight])=><tr key={`${row.uid}:${uid}`}>
            <td>{row.uid}</td><td>{uid}</td><td>{number(weight,6)}</td></tr>))}</tbody>
        </table></div>:<p className="muted">No confirmed weight rows available.</p>}</Card></>;
}

export function Attack({baseline}:{baseline?:Probe[]}){
  const [history,setHistory]=useState<{id:string;result:Probe[]}[]>([]),[status,setStatus]=useState(""),[busy,setBusy]=useState(false);
  const [selected,setSelected]=useState(""),[active,setActive]=useState("");
  const [category,setCategory]=useState("");
  const qc=useQueryClient();
  const archived=useQuery({queryKey:["attack-history"],queryFn:({signal})=>
    request<{jobs:Job<Probe[]>[]}>("/api/v1/adversarial-tests/history?limit=10",{},signal)});
  const archivedRuns=archived.data?.jobs.flatMap(item=>item.status==="complete"&&item.result?.length?
    [{id:item.id,result:item.result}]:[])??[];
  const available=[...history,...archivedRuns.filter(item=>!history.some(run=>run.id===item.id))];
  const run=available.find(item=>item.id===active);
  const rows=run?.result??baseline??[];
  const categories=[...new Set(rows.flatMap(row=>row.category?[row.category]:[]))].sort();
  const visible=category?rows.filter(row=>row.category===category):rows;
  const catalogue=useQuery({queryKey:["attack-cases"],queryFn:({signal})=>
    request<{cases:string[]}>("/api/v1/adversarial-tests",{},signal)});
  const provenance=run?"simulation-check":"recorded-synthetic-benchmark";
  return <Card title="Validator test cases" detail={run?"Executed validator checks · Simulation":baseline?"Recorded synthetic benchmark":"Recorded checks unavailable"}
    extra={<button className="pill gold" disabled={busy} onClick={async()=>{
      setStatus(selected?"Running the selected check…":"Running the validator suite…");setBusy(true);
      try{const job=await post<Job<Probe[]>>("/api/v1/adversarial-tests",selected?{case:selected}:{});
        const result=job.result??await waitForJob<Probe[]>(job.id);setHistory(previous=>[{id:job.id,result},...previous].slice(0,10));
        setActive(job.id);setCategory("");void qc.invalidateQueries({queryKey:["attack-history"]});
        setStatus(`${result.filter(x=>x.passed).length} of ${result.length} checks passed.`);
      }catch(error){setStatus((error as Error).message);}finally{setBusy(false);}
    }}><FlaskConical size={15}/> Run checks</button>}>
    <div className="form-actions">
      <select aria-label="Validation case" value={selected} onChange={event=>setSelected(event.target.value)}>
        <option value="">All checks</option>
        {(catalogue.data?.cases??baseline?.map(row=>row.case)??[]).map(name=><option key={name}>{name}</option>)}
      </select>
      {!!available.length&&<select aria-label="Check history" value={active} onChange={event=>{setActive(event.target.value);setCategory("");}}>
        <option value="">Recorded checks</option>
        {available.map(({id,result})=><option key={id} value={id}>{id.slice(0,8)} · {result.length} checks</option>)}
      </select>}
      {categories.length>1&&<select aria-label="Filter report category" value={category} onChange={event=>setCategory(event.target.value)}>
        <option value="">All categories</option>{categories.map(name=><option key={name}>{name}</option>)}
      </select>}
      {!!visible.length&&<>
        <button className="action" onClick={()=>exportFile("gridflex-validation-report.json",
          JSON.stringify({provenance,job:run?.id,category:category||null,checks:visible},null,2),"application/json")}>Export report</button>
        <button className="action" onClick={()=>{
          const headers=["provenance","job","case","category","passed","expected","evidence","reward_before","reward_after","executed_at","duration_ms","challenge_id"];
          const cells=visible.map(row=>[provenance,run?.id,row.case,row.category,row.passed,row.expected,row.evidence,
            row.reward_before,row.reward_after,row.executed_at,row.duration_ms,row.challenge_id]);
          exportFile("gridflex-validation-report.csv",[headers.join(","),...cells.map(row=>row.map(exportCsvCell).join(","))].join("\r\n"),"text/csv");
        }}>Export CSV</button>
      </>}
    </div>
    <p role="status" className="feedback">{status}</p>
    {!!rows.length&&<p className="muted">{visible.filter(row=>row.passed).length} / {visible.length} checks passed in this report</p>}
    <div className="probes">{visible.map(row=><details className="subnet-round" key={row.case}>
      <summary>{row.passed?<Check className="pass inline" size={16}/>:<X className="fail inline" size={16}/>} <strong>{row.case}</strong><span>{row.evidence}</span></summary>
      {row.category&&<dl className="data-list">
        <div><dt>Category</dt><dd>{row.category}</dd></div><div><dt>Input</dt><dd>{JSON.stringify(row.input)}</dd></div>
        <div><dt>Expected behavior</dt><dd>{row.expected}</dd></div>
        <div><dt>Reward before → after</dt><dd>{row.reward_before?.toFixed(3)} → {row.reward_after?.toFixed(3)??"—"}</dd></div>
        {row.duration_ms!==undefined&&<div><dt>Evaluation time</dt><dd>{number(row.duration_ms,2)} ms</dd></div>}
        <div><dt>Executed</dt><dd>{row.executed_at}</dd></div><div><dt>Audit record</dt><dd>{run?.id??row.challenge_id}</dd></div>
      </dl>}
    </details>)}</div>
  </Card>;
}

export function Benchmark({recorded,loading=false}:{recorded?:Bench;loading?:boolean}){
  const [latest,setLatest]=useState<Bench>(),[status,setStatus]=useState(""),[busy,setBusy]=useState(false),[filter,setFilter]=useState("");
  const bench=latest??recorded;
  const cost=(value:number|null)=>value===null?"—":money(value);
  return <><div className="kpis kpis-three"><KPI label="Scenarios" value={String(bench?.scenario_count??"—")}/>
    <KPI label="Wall clock" value={bench?number(bench.runtime_s,2):"—"} unit="s"/><KPI label="Peak process RSS" value={bench?number(bench.peak_rss_mib):"—"} unit="MiB"/></div>
    <Card title="Strategy results" detail={latest?"Executed this session":recorded?"Recorded synthetic benchmark":loading?"Loading benchmark…":"Recorded benchmark unavailable"} extra={!lightPreview&&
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
