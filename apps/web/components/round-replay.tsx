"use client";

import { useQuery } from "@tanstack/react-query";
import { Download, FileJson } from "lucide-react";
import { useState } from "react";
import { exportCsvCell, exportFile, intervalClock, labels, money, number, request, type RoundReplay as Replay, type SubnetRound } from "../lib/api";
import { Plot } from "./visuals";

function downloadCsv(round:Replay){
  const headings=["provenance","network","netuid","block","challenge","validator","audit_commitment","uid","hotkey","strategy",
    "signature_verified","feasible","reward","proposed_weight","weight_status","extrinsic_id","submission_block_hash",
    "interval","elapsed","demand_kw","solar_kw","wind_kw","import_price","grid_limit_kw",
    "grid_import_kw","grid_export_kw","charge_kw","discharge_kw","stored_kwh","ev_kw","unserved_kw","violations","archive_context"];
  const c=round.challenge;
  const rows=round.ranking.flatMap(result=>{
    const common=[round.provenance??"recorded",round.mode,round.netuid,round.block,round.challenge_id,round.validator,
      round.commitment,result.uid,result.hotkey,result.strategy,result.response_signature_verified,result.verified,
      result.reward,round.proposed_weights[result.uid]??0,round.submission?.verification??round.submission?.status,
      round.submission?.extrinsic_id,round.submission?.block_hash];
    return c.load_kw.map((load,i)=>{
      const step=result.dispatch?.schedule[i];
      return [...common,i+1,intervalClock(i,c.interval_h),load,c.solar_kw[i],c.wind_kw?.[i],c.tariff[i],c.grid_kw[i],
        step?.grid_import,step?.grid_export,step?.charge,step?.discharge,result.report?.soc.at(i+1),
        step?.ev,step?.shed,result.violations.join("; ")||result.error,round.archive_context];
    });
  });
  exportFile("gridflex-round-audit.csv",[headings.join(","),...rows.map(row=>row.map(exportCsvCell).join(","))].join("\r\n"),"text/csv");
}

export function RoundReplay({summary}:{summary:SubnetRound}){
  const {mode,netuid,challenge_id:challengeId,commitment}=summary;
  const query=useQuery({queryKey:["subnet-round",mode,netuid,challengeId,commitment],
    queryFn:async({signal})=>{
      const round=await request<Replay>(`/api/v1/network/rounds/${encodeURIComponent(challengeId)}`,{},signal);
      if(round.mode!==mode||round.netuid!==netuid||round.challenge_id!==challengeId||round.commitment!==commitment){
        throw new Error("Round no longer matches the selected network and challenge");
      }
      return round;
    }});
  if(query.isPending)return <p className="muted" role="status">Loading round replay…</p>;
  if(query.isError)return <div className="form-actions"><p className="muted" role="status">Round replay is unavailable.</p>
    <button className="action" onClick={()=>void query.refetch()}>Retry replay</button></div>;
  if(!query.data.challenge?.load_kw.length)return <p className="muted">This round has no archived forecast or schedule details.</p>;
  return <ReplayBody key={challengeId} round={query.data}/>;
}

function ReplayBody({round}:{round:Replay}){
  const [miner,setMiner]=useState(()=>round.ranking.find(row=>row.verified)?.uid??round.ranking[0]?.uid);
  const [interval,setInterval]=useState(0);
  const {challenge:c}=round;
  const proposal=round.ranking.find(row=>row.uid===miner);
  const schedule=proposal?.dispatch?.schedule;
  const row=schedule?.[interval];
  const metrics=proposal?.report;
  const rows=c.load_kw.map((load,i)=>({hour:intervalClock(i,c.interval_h),load,solar:c.solar_kw[i],
    wind:c.wind_kw?.[i],limit:c.grid_kw[i],grid:schedule?.[i]?.grid_import}));
  const series=[{key:"load",label:"Demand",area:true},{key:"solar",label:"Solar forecast"},{key:"limit",label:"Import limit"}];
  if(c.wind_kw?.some(power=>power>0))series.push({key:"wind",label:"Wind forecast"});
  if(schedule?.length)series.push({key:"grid",label:"Proposed import"});
  const state=proposal?.response_signature_verified===true?"Verified":
    proposal?.response_signature_verified===false?"Failed":"Unavailable";
  const power=(value:number|undefined)=>value===undefined?"—":`${number(value)} kW`;
  return <section className="round-replay">
    {round.archive_context&&<p className="muted">Public testnet · NetUID {round.netuid} · Recorded round. {round.archive_context}</p>}
    <div className="card-head">
      <div><h3>Round replay</h3><p>{round.settings?.name??"Energy forecast"} · {c.load_kw.length} intervals, {c.interval_h} h each · Power in kW</p></div>
      <label>Miner proposal <select value={miner??""} disabled={!round.ranking.length} onChange={event=>setMiner(Number(event.target.value))}>
        {!round.ranking.length&&<option value="">No proposals</option>}
        {round.ranking.map(candidate=><option value={candidate.uid} key={candidate.uid}>
          UID {candidate.uid}{candidate.strategy?` · ${candidate.strategy}`:""}
        </option>)}</select></label>
    </div>
    <Plot rows={rows} series={series}/>
    <label className="round-slider">Replay interval
      <input type="range" min={0} max={c.load_kw.length-1} value={interval}
        aria-valuetext={`Interval ${interval+1}, ${intervalClock(interval,c.interval_h)} elapsed`}
        onChange={event=>setInterval(Number(event.target.value))}/>
      <span>{intervalClock(interval,c.interval_h)}</span>
    </label>
    <div className="round-readout">
      <div><h4>Interval {interval+1}</h4><dl className="data-list">
        <div><dt>Demand forecast</dt><dd>{power(c.load_kw[interval])}</dd></div>
        <div><dt>Solar forecast</dt><dd>{power(c.solar_kw[interval])}</dd></div>
        {c.wind_kw&&<div><dt>Wind forecast</dt><dd>{power(c.wind_kw[interval])}</dd></div>}
        <div><dt>Import tariff</dt><dd>{money(c.tariff[interval])}/kWh</dd></div>
        <div><dt>Grid import / export</dt><dd>{power(row?.grid_import)} / {power(row?.grid_export)}</dd></div>
        <div><dt>Battery charge / discharge</dt><dd>{power(row?.charge)} / {power(row?.discharge)}</dd></div>
        <div><dt>End-of-interval storage</dt><dd>{metrics?.soc[interval+1]===undefined?"—":`${number(metrics.soc[interval+1])} kWh`}</dd></div>
        <div><dt>EV charging / unserved load</dt><dd>{power(row?.ev)} / {power(row?.shed)}</dd></div>
      </dl></div>
      <div><h4>Validator findings</h4>{proposal?<dl className="data-list">
        <div><dt>Response signature</dt><dd>{state}</dd></div>
        <div><dt>Feasibility status</dt><dd className={proposal.verified?"pass":"fail"}>
          {proposal.verified?"Passed":proposal.violations.join(", ")||proposal.error||"Rejected"}</dd></div>
        {proposal.hotkey&&<div><dt>Miner hotkey</dt><dd><code>{proposal.hotkey}</code></dd></div>}
        <div><dt>Evaluated cost</dt><dd>{metrics?money(metrics.cost):"—"}</dd></div>
        <div><dt>Evaluated peak</dt><dd>{power(metrics?.peak)}</dd></div>
        <div><dt>Evaluated carbon</dt><dd>{metrics?`${number(metrics.emissions)} kg CO₂`:"—"}</dd></div>
        <div><dt>Battery wear cost</dt><dd>{metrics?money(metrics.wear):"—"}</dd></div>
        <div><dt>Final reward</dt><dd>{number(proposal.reward,3)}</dd></div>
        <div><dt>Proposed weight</dt><dd>{number(round.proposed_weights[proposal.uid]??0,4)}</dd></div>
        {Object.entries(proposal.contributions??{}).map(([key,value])=><div key={key}>
          <dt>{labels[key]??key} contribution</dt><dd>{number(value,4)}</dd></div>)}
      </dl>:<p className="muted">No miner result is available for this round.</p>}</div>
    </div>
    <div className="form-actions">
      <button className="action" onClick={()=>exportFile("gridflex-round-audit.json",JSON.stringify(round,null,2),"application/json")}>
        <FileJson size={15}/> Export round JSON</button>
      <button className="action" disabled={!round.ranking.length} onClick={()=>downloadCsv(round)}>
        <Download size={15}/> Export round CSV</button>
    </div>
  </section>;
}
