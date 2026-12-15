"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, ChevronLeft, ChevronRight, RefreshCw } from "lucide-react";
import Link from "./site-link";
import { useState } from "react";
import { networkLabel, number, request, type RoundPage, type State, type SubnetRound } from "../lib/api";
import { RoundReplay } from "./round-replay";
import { Card } from "./visuals";

const pageSize=5;
const receiptLabels:Record<string,string>={"matched-values":"Matched on-chain values","matched-destinations":"Matched on-chain UIDs",
  "verified-reveal":"Finalized commit and reveal verified",
  "readback-required":"Readback required","pending-reveal":"Commit submitted · awaiting reveal",pending:"Awaiting readback",
  "awaiting-reconciliation":"Reconciliation required",
  submitted:"Submitted",failed:"Failed",planned:"Planned"};

function roundNetwork(round:SubnetRound){
  return round.mode==="localnet"?"Localnet":"Public testnet";
}

function roundSource(round:SubnetRound,fallback:string){
  return `${roundNetwork(round)} · ${(round.provenance??fallback)==="recorded"?"Recorded round":"Observed round"}`;
}

export function SubnetRounds({showEmpty=false,rankings=false,overview=false,chain,chainOffline=false}:{
  showEmpty?:boolean;rankings?:boolean;overview?:boolean;chain?:State;chainOffline?:boolean;
}){
  const [offset,setOffset]=useState(0);
  const query=useQuery({queryKey:["subnet-rounds",offset],queryFn:({signal})=>
    request<RoundPage>(`/api/v1/network/rounds?limit=${pageSize}&offset=${offset}`,{},signal),
    refetchInterval:30000});
  const rounds=query.data?.rounds??[];
  if(!showEmpty&&!overview&&!rounds.length&&!offset)return null;
  const scopes=new Map<string,SubnetRound[]>();
  for(const round of rounds){
    const scope=`${round.mode}:${round.netuid}`;
    if(!scopes.has(scope))scopes.set(scope,[]);
    scopes.get(scope)?.push(round);
  }
  const status=query.data?.status??"recorded";
  const detail=scopes.size>1?"Recorded rounds from public testnet and localnet":
    rounds.length?roundSource(rounds[0],status):undefined;
  return <>
    {overview&&<NetworkOverview chain={chain} offline={chainOffline} rounds={rounds}/>}
    {rankings&&Array.from(scopes,([scope,rows])=><RoundLeaderboard key={scope} rounds={rows}
      detail={`${roundSource(rows[0],status)} · NetUID ${rows[0].netuid}`}/>)}
    <Card title="Subnet rounds" detail={detail} extra={<button className="action" aria-label="Refresh subnet rounds"
      disabled={query.isFetching} onClick={()=>void query.refetch()}><RefreshCw size={15}/></button>}>
    {query.isPending&&<p className="muted" role="status">Loading subnet rounds…</p>}
    {query.isError&&<p className="muted" role="status">Validator history is unavailable.</p>}
    {query.data&&!rounds.length&&<p className="muted">No subnet evaluations are available in this environment.</p>}
    {rounds.map(round=><RoundDetails key={`${round.mode}:${round.netuid}:${round.challenge_id}`}
      round={round} source={roundSource(round,status)}/>)}
    {(offset>0||query.data?.next_offset!=null)&&<div className="form-actions">
      <button className="action" disabled={offset===0} onClick={()=>setOffset(Math.max(0,offset-pageSize))}><ChevronLeft size={15}/> Newer</button>
      <button className="action" disabled={query.data?.next_offset==null} onClick={()=>setOffset(query.data?.next_offset??offset)}>Older <ChevronRight size={15}/></button>
    </div>}
  </Card></>;
}

function RoundDetails({round,source}:{round:SubnetRound;source:string}){
  const [replay,setReplay]=useState(false);
  const weightState=round.submission?.verification??round.submission?.status;
  return <details className="subnet-round" data-mode={round.mode} data-netuid={round.netuid}>
      <summary><strong>{roundNetwork(round)} · NetUID {round.netuid} · Block {round.block.toLocaleString()}</strong>{" "}
        {round.archive_context&&<span>Single operator · Synthetic scenario · HTTPS offline</span>}
        <span>{round.ranking.filter(row=>row.verified).length}/{round.ranking.length} verified</span>{" "}
        <time dateTime={new Date(round.observed_at*1000).toISOString()}>{new Date(round.observed_at*1000).toLocaleString()}</time></summary>
      {round.archive_context&&<p className="muted">{round.archive_context}</p>}
      <dl className="data-list">
        <div><dt>Round source</dt><dd>{source}</dd></div>
        <div><dt>Subnet</dt><dd>NetUID {round.netuid}</dd></div>
        <div><dt>Challenge</dt><dd>{round.challenge_id}</dd></div>
        <div><dt>Validator</dt><dd>{round.validator}</dd></div>
        <div><dt>Audit commitment</dt><dd>{round.commitment}</dd></div>
        <div><dt>Weight submission</dt><dd>{weightState?(receiptLabels[weightState]??weightState):"No submission recorded"}</dd></div>
        {round.submission?.extrinsic_id&&<div><dt>Extrinsic</dt><dd>{round.submission.extrinsic_id}</dd></div>}
        {round.submission?.verification_block!==undefined&&<div><dt>Readback block</dt><dd>{round.submission.verification_block.toLocaleString()}</dd></div>}
        {round.submission?.block_hash&&<div><dt>Block hash</dt><dd>{round.submission.block_hash}</dd></div>}</dl>
      <div className="table-wrap" role="region" aria-label="Subnet round results" tabIndex={0}>
        <table><thead><tr><th>Miner</th><th>Strategy</th><th>Verification</th><th>Latency</th><th>Reward</th><th>Proposed weight</th></tr></thead>
          <tbody>{round.ranking.map(row=><tr key={row.uid}>
            <td>UID {row.uid}<small className="round-hotkey"><code>{row.hotkey}</code></small></td><td>{row.strategy??"—"}</td>
            <td className={row.verified?"pass":"fail"}>{row.verified?"Passed":row.violations.join(", ")||row.error||"Rejected"}</td>
            <td>{row.latency_ms===null?"—":`${number(row.latency_ms,1)} ms`}</td>
            <td>{number(row.reward,3)}</td><td>{number(round.proposed_weights[row.uid]??0,4)}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <div className="form-actions"><button className="action" aria-expanded={replay} onClick={()=>setReplay(open=>!open)}>
        {replay?"Hide replay":"Open round replay"}
      </button></div>
      {replay&&<RoundReplay summary={round}/>}
    </details>;
}

function NetworkOverview({chain,offline,rounds}:{chain?:State;offline:boolean;rounds:SubnetRound[]}){
  const miners=chain?.netuid!=null?chain.participants.filter(participant=>!participant.permit).length:undefined;
  const validators=chain?.netuid!=null?chain.participants.filter(participant=>participant.permit&&participant.active).length:undefined;
  const validated=rounds.reduce((count,round)=>count+round.ranking.filter(row=>row.verified).length,0);
  const readback=rounds.find(round=>round.submission?.extrinsic_id&&
    ["matched-values","verified-reveal"].includes(round.submission.verification??""));
  return <Card title="Network operations" detail={networkLabel(chain,offline)} extra={<Link href="/console/network" className="small-link">
    Open explorer <ArrowUpRight size={15}/></Link>}>
    <dl className="data-list network-facts">
      <div><dt>NetUID</dt><dd>{chain?.netuid??"—"}</dd></div>
      <div><dt>Observed block</dt><dd>{chain?.block?.toLocaleString()??"—"}</dd></div>
      <div><dt>Snapshot time</dt><dd>{chain?.snapshot_at?new Date(chain.snapshot_at*1000).toLocaleString():"—"}</dd></div>
      <div><dt>Registered miners</dt><dd>{miners??"—"}</dd></div>
      <div><dt>Active validators</dt><dd>{validators??"—"}</dd></div>
      <div><dt>Rounds on this page</dt><dd>{rounds.length}</dd></div>
      <div><dt>Verified submissions on this page</dt><dd>{validated}</dd></div>
      <div><dt>Verified weight readback on this page</dt>
        <dd>{readback?`${roundNetwork(readback)} · NetUID ${readback.netuid} · ${readback.submission?.extrinsic_id}`:"—"}</dd></div>
    </dl>
  </Card>;
}

function RoundLeaderboard({rounds,detail}:{rounds:SubnetRound[];detail?:string}){
  const byHotkey=new Map<string,{
    uid:number;hotkey:string;strategy:string|null;count:number;verified:number;reward:number;
    latencies:number[];weights:number[];
  }>();
  for(const round of rounds){
    for(const row of round.ranking){
      const id=row.hotkey;
      const miner=byHotkey.get(id)??{uid:row.uid,hotkey:row.hotkey,strategy:row.strategy,count:0,verified:0,reward:0,latencies:[],weights:[]};
      miner.count++;
      miner.verified+=Number(row.verified);
      miner.reward+=row.reward;
      if(row.latency_ms!==null)miner.latencies.push(row.latency_ms);
      miner.weights.push(round.proposed_weights[row.uid]??0);
      byHotkey.set(id,miner);
    }
  }
  const leaders=[...byHotkey.values()].sort((a,b)=>b.reward/b.count-a.reward/a.count||a.uid-b.uid);
  return <Card title="Round leaderboard" detail={`${detail??"Recorded"} · Aggregates from ${rounds.length} visible ${rounds.length===1?"round":"rounds"}`}>
    {rounds[0].archive_context&&<p className="muted">{rounds[0].archive_context}</p>}
    {!leaders.length&&<p className="muted">These rounds have no miner results.</p>}
    {leaders.length>0&&<div className="table-wrap" role="region" aria-label="Round leaderboard results" tabIndex={0}>
      <table><thead><tr><th>Miner</th><th>Strategy</th><th>Mean reward</th><th>Feasible</th><th>Mean latency</th><th>Rounds</th><th>Proposed weights</th></tr></thead>
        <tbody>{leaders.map(miner=><tr key={`${miner.uid}:${miner.hotkey}`}>
          <td>UID {miner.uid}<small className="round-hotkey"><code>{miner.hotkey}</code></small></td><td>{miner.strategy??"—"}</td>
          <td>{number(miner.reward/miner.count,3)}</td><td>{number(miner.verified/miner.count*100,0)}%</td>
          <td>{miner.latencies.length?`${number(miner.latencies.reduce((sum,value)=>sum+value,0)/miner.latencies.length)} ms`:"—"}</td>
          <td>{miner.count}</td><td>{miner.weights.map(weight=>number(weight,4)).join(" · ")}</td>
        </tr>)}</tbody>
      </table>
    </div>}
  </Card>;
}
