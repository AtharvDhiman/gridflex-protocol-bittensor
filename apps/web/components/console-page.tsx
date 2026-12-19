"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import { ArrowRight, Download, FileJson, Play, Plus, Radio } from "lucide-react";
import Link from "./site-link";
import { useState } from "react";
import { asset, exportFile, initial, request, timeline, type Bench, type Entry, type Model, type Run, type State } from "../lib/api";
import { sections,type Section } from "../lib/navigation";
import { Overview, DispatchDetail, TwinPanel } from "./operations";
import { DispatchRelief } from "./dispatch-signal";
import { LiveLeaderboard } from "./live-leaderboard";
import { RegistrationLink, RegistrationProof } from "./registration-proof";
import { SubnetRounds } from "./subnet-rounds";
import { ScenarioStudio, Workspace } from "./scenario-studio";
import { Arena, Attack, Benchmark, Incentives, Network, Validator } from "./subnet-views";
import { Developer, Economics, Forecast, Health, ModelRegistry, ROI, SettingsView } from "./tools-views";
import { Card } from "./visuals";

const CloudWorkspace=dynamic(()=>import("./cloud-workspace").then(module=>module.CloudWorkspace),{
  loading:()=> <p className="muted" role="status">Opening your workspace…</p>,
});
const EvidenceLab=dynamic(()=>import("./evidence-lab"), {
  loading:()=> <p role="status" className="muted">Opening the recorded trials…</p>,
});

const blurbs:Partial<Record<Section,string>>={
  overview:"Compare energy dispatch and validator results for the active scenario.",
  scenarios:"Set demand conditions and compare candidate dispatch schedules.",
  twin:"Play back the grid, storage and EV flows from a verified simulation.",
  arena:"Compare competing strategies under the same physical constraints.",
  live:"Follow both miners and the validator on NetUID 721. Scores come from signed off-chain rounds.",
  evidence:"Replay a solver outage, compare scheduling costs and check how duplicate plans share credit.",
  validators:"Review independent checks, commitments and submission evidence.",
  battery:"Track storage dispatch, state of charge and estimated wear.",
  ev:"Inspect charging allocation and departure requirements.",
  blackout:"Model outages and inspect the impact on critical power.",
  carbon:"Inspect grid emissions and renewable energy utilization.",
  forecast:"Compare held-out forecasts with observed synthetic data.",
  models:"Inspect the trained artifacts, metrics and runtime compatibility.",
  network:"Inspect recorded or connected Bittensor chain state.",
  benchmarks:"Inspect the recorded comparison or queue a reproducible run.",
  incentives:"Trace each contribution to the final miner reward.",
  attack:"Evaluate controlled dispatch mutations against the verification gates.",
  economics:"Compare modeled central and distributed operating costs.",
  workspace:"Save scenarios, load configurations and export simulation reports.",
  health:"Check API resources, storage and worker availability.",
  roi:"Estimate illustrative energy savings from your own assumptions.",
  developers:"Explore the API, protocol schema and subnet setup.",
  settings:"Manage display preferences and workspace access.",
};

function exportsFor(run:Run,entry?:Entry){
  const rows=timeline(run,entry);
  if(!rows.length)return "";
  const keys=Object.keys(rows[0]);
  return keys.join(",")+"\n"+rows.map(row=>Object.values(row).map(x=>x??"").join(",")).join("\n");
}

function JudgeWalkthrough(){
  return <div id="judge-walkthrough" className="judge-anchor">
    <Card title="Judge walkthrough" detail="About three minutes" className="judge-walkthrough">
      <p className="muted">Solve a campus dispatch and see how GridFlex verifies EV deadlines, battery constraints and grid limits before scoring proposals.</p>
      <ol className="judge-steps">
        <li><Link href="/console/scenarios"><strong>Run a campus scenario</strong><span>Keep the default inputs or choose a template, then run the simulation.</span></Link></li>
        <li><Link href="/console/arena"><strong>Compare the dispatch schedules</strong><span>Inspect cost, emissions and battery usage from two strategies.</span></Link></li>
        <li><Link href="/console/validators"><strong>Inspect verification and rewards</strong><span>Open a subnet round to review the forecast, checks and reward breakdown.</span></Link></li>
        <li><Link href="/console/network"><strong>Review Bittensor evidence</strong><span>Check the source and open available subnet rounds to export the audit.</span></Link></li>
      </ol>
      <div className="form-actions">
        <Link className="pill gold" href="/console/scenarios"><Play size={15}/> Start with a scenario</Link>
        <Link className="pill subdued" href="/console/evidence">Replay an outage <ArrowRight size={15}/></Link>
        <a className="pill subdued" href="/gridflex-testnet-721.mp4">Watch narrated demo · 2:43 <ArrowRight size={15}/></a>
      </div>
    </Card>
  </div>;
}

export function ConsolePage({section}:{section:Section}){
  const qc=useQueryClient();
  const demo=useQuery({queryKey:["demo"],queryFn:({signal})=>asset<Run>("/demo.json",signal),
    enabled:["overview","scenarios","twin","arena","validators","battery","ev","blackout","carbon","incentives","workspace"].includes(section)});
  const current=useQuery<Run>({queryKey:["current-run"],queryFn:()=>Promise.reject(),enabled:false});
  const recorded=useQuery({queryKey:["benchmarks"],queryFn:({signal})=>asset<Bench>("/benchmarks.json",signal),
    enabled:["benchmarks","attack","incentives"].includes(section)});
  const models=useQuery({queryKey:["models"],queryFn:({signal})=>asset<Model[]>("/models/registry.json",signal),
    enabled:["forecast","models"].includes(section)});
  const chain=useQuery({queryKey:["network"],queryFn:({signal})=>request<State>("/api/v1/network/status",{},signal),
    enabled:["overview","network","validators"].includes(section),refetchInterval:45000});
  const [selection,setSelection]=useState("");
  const run=current.data??demo.data;
  const best=run?.miners.find(x=>x.name===(selection||run.winner))??run?.miners.find(x=>x.name===run.winner);
  const title=sections.find(([id])=>id===section)![1];
  const chooseRun=(result:Run)=>{qc.setQueryData(["current-run"],result);setSelection("");};
  const liveRun=Boolean(current.data);
  const content=(()=>{
    switch(section){
      case "evidence": return <EvidenceLab/>;
      case "live": return <LiveLeaderboard/>;
      case "scenarios": return <ScenarioStudio initialSettings={run?.scenario??initial} onRun={chooseRun}/>;
      case "blackout": return <><ScenarioStudio initialSettings={{...(run?.scenario??initial),kind:"outage"}} onRun={chooseRun} blackout/>{run?.scenario.kind==="outage"&&<DispatchDetail section="blackout" run={run} entry={best}/>}</>;
      case "workspace": return <CloudWorkspace guestRun={current.data}>
        <Workspace run={run} onRun={chooseRun} liveRun={liveRun}/>
      </CloudWorkspace>;
      case "network": return <Network chain={chain.data} unavailable={chain.isError} loading={chain.isPending}
        reload={()=>void chain.refetch()}/>;
      case "attack": return <Attack baseline={recorded.data?.adversarial}/>;
      case "benchmarks": return <Benchmark recorded={recorded.data} loading={recorded.isPending}/>;
      case "economics": return <Economics/>;
      case "roi": return <ROI/>;
      case "developers": return <Developer/>;
      case "health": return <Health/>;
      case "settings": return <SettingsView/>;
      case "forecast": return models.isError?<div className="empty" role="status">Forecast model data is unavailable.</div>:
        models.isPending?<div className="empty" role="status">Loading forecast models…</div>:<Forecast models={models.data??[]}/>;
      case "models": return models.isError?<div className="empty" role="status">Model registry data is unavailable.</div>:
        models.isPending?<div className="empty" role="status">Loading model registry…</div>:<ModelRegistry models={models.data??[]}/>;
    }
    if(!run)return <div className="empty" role="status">{demo.isError?"Recorded simulation unavailable.":"Loading recorded simulation…"}</div>;
    switch(section){
      case "overview": return <Overview run={run} entry={best} chain={chain.data}/>;
      case "twin": return <TwinPanel run={run} entry={best}/>;
      case "arena": return <Arena run={run} entry={best} select={setSelection}/>;
      case "validators": return <Validator run={run} entry={best} network={chain.data}/>;
      case "incentives": return <Incentives entry={best}/>;
      default:return <DispatchDetail section={section} run={run} entry={best}/>;
    }
  })();
  return <>
    <div className={section==="overview"?"page-intro overview-intro":"page-intro"}><div><div className="intro-brand">
      <div className="eyebrow"><span/> GridFlex Protocol</div>{section==="overview"&&<RegistrationLink/>}</div>
      <h1>{title}</h1><p>{blurbs[section]}</p></div>
      <div className="actions">
        {["benchmarks","live","validators","incentives","network"].includes(section)&&
          <Link href="/console/evidence" className="pill subdued">View trial results <ArrowRight size={14}/></Link>}
        {section==="overview"&&<><Link className="pill gold" href="/console/scenarios"><Plus size={16}/> New simulation</Link>
          <Link className="pill subdued" href="/console/twin">Digital twin <ArrowRight size={14}/></Link>
          <a className="pill subdued" href="#judge-walkthrough">Judge walkthrough <ArrowRight size={14}/></a></>}
        {["overview","arena","validators","network"].includes(section)&&
          <Link href="/console/live" className="pill subdued" aria-label="Open live leaderboard"><Radio size={15}/> Live leaderboard</Link>}
        {run&&["twin","battery","ev","carbon","arena","validators"].includes(section)&&<>
          <button className="action" onClick={()=>exportFile("gridflex-dispatch.csv",exportsFor(run,best),"text/csv")}><Download size={14}/> CSV</button>
          <button className="action" onClick={()=>exportFile("gridflex-run.json",JSON.stringify(run,null,2),"application/json")}><FileJson size={14}/> JSON</button>
        </>}
      </div>
      {section==="overview"&&run&&best&&<DispatchRelief run={run} entry={best} source={liveRun?"Simulation run":"Recorded simulation"}/>}
    </div>
    {run&&["overview","twin","arena","validators","battery","ev","carbon","incentives"].includes(section)&&
      <div className="context"><span className="status-dot"/><strong>{liveRun?"Simulation run":"Recorded simulation"}</strong><i/> {run.scenario.name}
        <small>{run.challenge.load_kw.length} intervals · {run.challenge.interval_h} h per interval</small></div>}
    {section==="network"&&<RegistrationProof/>}
    {content}
    {["overview","arena","validators","incentives","network"].includes(section)&&
      <SubnetRounds showEmpty={["validators","network"].includes(section)} rankings={section==="arena"}
        overview={section==="overview"} chain={chain.data} chainOffline={chain.isError}/>}
    {section==="overview"&&<JudgeWalkthrough/>}
  </>;
}
