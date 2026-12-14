"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState } from "react";
import { number, request, type RoundPage } from "../lib/api";
import { Card } from "./visuals";

const pageSize=5;
export function SubnetRounds({showEmpty=false}:{showEmpty?:boolean}){
  const [offset,setOffset]=useState(0);
  const query=useQuery({queryKey:["subnet-rounds",offset],queryFn:({signal})=>
    request<RoundPage>(`/api/v1/network/rounds?limit=${pageSize}&offset=${offset}`,{},signal),
    refetchInterval:30000});
  const rounds=query.data?.rounds??[];
  if(!showEmpty&&!rounds.length&&!offset)return null;
  const detail=query.data?.status==="recorded"?"Recorded rounds · chain snapshot is stale":
    query.data?.mode==="public-testnet"?"Public testnet evaluations":"Localnet evaluations";
  return <Card title="Subnet rounds" detail={rounds.length?detail:undefined}>
    {query.isPending&&<p className="muted" role="status">Loading subnet rounds…</p>}
    {query.isError&&<p className="muted" role="status">Validator history is unavailable.</p>}
    {query.data&&!rounds.length&&<p className="muted">No subnet evaluations are available in this environment.</p>}
    {rounds.map(round=><details className="subnet-round" key={round.challenge_id}>
      <summary><strong>Block {round.block.toLocaleString()}</strong>
        <span>{round.ranking.filter(row=>row.verified).length}/{round.ranking.length} verified</span>
        <time dateTime={new Date(round.observed_at*1000).toISOString()}>{new Date(round.observed_at*1000).toLocaleString()}</time></summary>
      <dl className="data-list"><div><dt>Challenge</dt><dd>{round.challenge_id}</dd></div>
        <div><dt>Validator</dt><dd>{round.validator}</dd></div>
        <div><dt>Audit commitment</dt><dd>{round.commitment}</dd></div>
        <div><dt>Weight submission</dt><dd>{round.submission?.verification??round.submission?.status??"No submission recorded"}</dd></div>
        {round.submission?.extrinsic_id&&<div><dt>Extrinsic</dt><dd>{round.submission.extrinsic_id}</dd></div>}
        {round.submission?.block_hash&&<div><dt>Block hash</dt><dd>{round.submission.block_hash}</dd></div>}</dl>
      <div className="table-wrap" role="region" aria-label="Subnet round results" tabIndex={0}>
        <table><thead><tr><th>Miner</th><th>Strategy</th><th>Verification</th><th>Latency</th><th>Reward</th><th>Proposed weight</th></tr></thead>
          <tbody>{round.ranking.map(row=><tr key={row.uid}>
            <td title={row.hotkey}>UID {row.uid}</td><td>{row.strategy??"—"}</td>
            <td className={row.verified?"pass":"fail"}>{row.verified?"Passed":row.violations.join(", ")||row.error||"Rejected"}</td>
            <td>{row.latency_ms===null?"—":`${number(row.latency_ms,1)} ms`}</td>
            <td>{number(row.reward,3)}</td><td>{number(round.proposed_weights[row.uid]??0,4)}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </details>)}
    {(offset>0||query.data?.next_offset!=null)&&<div className="form-actions">
      <button className="action" disabled={offset===0} onClick={()=>setOffset(Math.max(0,offset-pageSize))}><ChevronLeft size={15}/> Newer</button>
      <button className="action" disabled={query.data?.next_offset==null} onClick={()=>setOffset(query.data?.next_offset??offset)}>Older <ChevronRight size={15}/></button>
    </div>}
  </Card>;
}
