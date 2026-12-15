"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, Check, ChevronDown, CircleAlert, Layers, RefreshCw, ShieldCheck, Timer } from "lucide-react";
import { memo, useEffect, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { feedState, loadLiveSnapshot, type LiveSnapshot, type RankedMiner } from "../lib/live";
import { LIVE_ORIGIN } from "../lib/live-origin";
import { Card, colors } from "./visuals";
import Link from "./site-link";

const percent = (value: number) => (value * 100).toFixed(2) + "%";
const clock = (seconds: number) => new Date(seconds * 1000).toLocaleTimeString("en-GB", {hour12: false});
const when = (seconds: number) => new Date(seconds * 1000).toLocaleString("en-GB", {
  day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZoneName: "short",
});
const age = (seconds: number) => {
  const s = Math.max(0, Math.floor(seconds));
  if (s < 60) return s + "s ago";
  if (s < 3600) return Math.floor(s / 60) + "m " + s % 60 + "s ago";
  return Math.floor(s / 3600) + "h ago";
};

const states = {
  online: ["Online", ""],
  loading: ["Loading", "Connecting to the hosted validator…"],
  starting: ["Starting", "Waiting for the validator to complete a signed round."],
  paused: ["Paused", "Validation is paused. Any scores below are from the last completed round."],
  offline: ["Offline", "The live feed is unavailable. Retrying every 30 seconds."],
  expired: ["Expired", "The signing certificate has expired. New rounds require renewal."],
  stale: ["Stale", "The validator has missed three rounds. Showing the last known scores."],
} as const;

function MinerRankings({miners}: {miners: RankedMiner[]}) {
  const ranked = [...miners].sort((a,b) => b.reward - a.reward || a.uid - b.uid);
  return <Card title="Miner rankings" detail="Sorted by reward in the latest signed round" className="live-rankings">
    <ol aria-label="Miner rankings">
      {ranked.map(miner => {
        const rank = ranked.findIndex(entry => entry.reward === miner.reward) + 1;
        return <li key={miner.uid} data-uid={miner.uid}>
          <div className="live-scoreline">
            <span className="live-place" aria-label={`Rank ${rank}`}>0{rank}</span>
            <div className="live-identity">
              <h3><a href={LIVE_ORIGIN + "/miners/" + miner.uid} target="_blank" rel="noreferrer"
                title={"Open " + miner.strategy + " public profile"}>{miner.strategy}</a></h3>
              <span>UID {miner.uid} <i/> <span className={miner.valid ? "pass" : "fail"}>
                {miner.valid ? "Feasible" : "Infeasible"}</span></span>
            </div>
            <div className="live-score"><small>Reward</small><strong>{percent(miner.reward)}</strong></div>
          </div>
          <div className="live-gauge" aria-hidden="true"><span style={{width:percent(miner.reward)}}/></div>
          <div className="live-metrics">
            <span><Timer size={14}/> {miner.latency_ms.toFixed(1)} ms</span>
            <span>Proposed weight <b>{percent(miner.weight)}</b></span>
            <a className="small-link" href={LIVE_ORIGIN + "/miners/" + miner.uid + "/health/ready"}
              target="_blank" rel="noreferrer" aria-label={miner.strategy + " health"}>Health <ArrowUpRight size={14}/></a>
          </div>
        </li>;
      })}
    </ol>
    <p className="live-note">Weights are local proposals. See <Link href="/console/network#registration">testnet evidence</Link> for settled weights.</p>
  </Card>;
}

function ValidatorMonitor({data,now}:{data: LiveSnapshot; now: number}) {
  const {validator,last_round: round} = data;
  const permit = validator.permit === null ? "Unknown" : validator.permit ? "Granted" : "Missing";
  return <Card title="Validator monitor" detail="UID 0 · Bittensor testnet" className="live-validator" extra={<ShieldCheck size={25}/>}>
    {round && <div className="live-verified">
      <span className="live-pair" aria-hidden="true"><Check size={24}/></span>
      <div><strong>{round.verified_replies} / {round.miners.length}</strong><span>Signed replies verified</span></div>
    </div>}
    <dl className="data-list">
      <div><dt>Last evaluation</dt><dd>{round ? <time title={when(round.evaluated_at)} dateTime={new Date(round.evaluated_at*1000).toISOString()}>
        {age(now - round.evaluated_at)}</time> : "Pending"}</dd></div>
      <div><dt>Observed block</dt><dd>{round ? round.block.toLocaleString("en-US") : "—"}</dd></div>
      <div><dt>Last permit check</dt><dd>{permit}</dd></div>
      {data.transport && <div><dt>Miner connection</dt><dd>{data.transport === "public-https" ? "Public HTTPS" : "Internal"}</dd></div>}
      <div><dt>Round interval</dt><dd>{data.interval_s / 60} min</dd></div>
      <div><dt>Signing expires</dt><dd>{when(validator.expires_at)}</dd></div>
    </dl>
    <details className="live-keys">
      <summary>Public keys <ChevronDown size={15}/></summary>
      {[validator, ...(round?.miners ?? [])].map(participant => <div key={participant.uid}>
        <strong>{participant.uid === 0 ? "Validator" : "Miner"} · UID {participant.uid}</strong>
        <span>Registered hotkey</span><code>{participant.hotkey}</code>
        <span>Off-chain session</span><code>{participant.session}</code>
      </div>)}
    </details>
  </Card>;
}

function HistoricalRankings({history, miners}: {history: LiveSnapshot["history"]; miners: RankedMiner[]}) {
  // Each accepted history entry contains one verified reply per UID. Include
  // infeasible replies in both denominators, independent of the current rank.
  const ranked = history.length ? miners.map(({uid, strategy}) => {
    const scores = history.map(round => round.miners.find(miner => miner.uid === uid)!);
    return {
      uid, strategy,
      average: scores.reduce((sum, miner) => sum + miner.reward, 0) / scores.length,
      feasibility: scores.filter(miner => miner.valid).length / scores.length,
    };
  }).sort((a,b) => b.average - a.average || a.uid - b.uid) : [];
  return <section className="live-rolling">
    <div><h3>Historical rankings</h3><span>{history.length} completed {history.length === 1 ? "pair" : "pairs"}</span></div>
    {ranked.length > 0 && <>
      <p>Sorted by average reward across retained rounds.</p>
      <ol aria-label="Historical rankings">
        {ranked.map(miner => <li key={miner.uid} data-uid={miner.uid}>
          <span>Rank {ranked.findIndex(entry => entry.average === miner.average) + 1}</span>
          <strong>{miner.strategy}</strong>
          <span>Average reward <b>{percent(miner.average)}</b></span>
          <span>Feasibility rate <b>{percent(miner.feasibility)}</b></span>
        </li>)}
      </ol>
    </>}
  </section>;
}

const RoundHistory = memo(function RoundHistory({data, miners}: {data: LiveSnapshot; miners: RankedMiner[]}) {
  const [metric,setMetric] = useState<"reward" | "latency_ms">("reward");
  const series = [...miners].sort((a,b) => a.uid - b.uid);
  const reward = metric === "reward";
  const rows = data.history.map(round => ({
    block:round.block, time:round.evaluated_at,
    ...Object.fromEntries(round.miners.map(m => ["miner"+m.uid, reward ? 100 * m.reward : m.latency_ms])),
  }));
  const unit = reward ? "%" : " ms";
  return <Card className="live-history" title="Round history"
    detail={rows.length > 1 ? `${rows.length} rounds · Local time` : "Waiting for another round to compare"}
    extra={<div className="live-tabs" role="group" aria-label="Chart metric">
      <button aria-pressed={reward} onClick={()=>setMetric("reward")}>Reward</button>
      <button aria-pressed={!reward} onClick={()=>setMetric("latency_ms")}>Latency</button>
    </div>}>
    {rows.length > 1 && <>
      <div className="live-plot">
        <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={{width:300,height:160}}>
          <LineChart data={rows} margin={{top:10,bottom:0,left:0,right:12}}>
            <CartesianGrid vertical={false} stroke="var(--line)" strokeDasharray="3 5"/>
            <XAxis dataKey="time" tickFormatter={v=>clock(v).slice(0,5)} axisLine={false} tickLine={false}
              tick={{fontSize:11,fill:"var(--muted)"}} minTickGap={25}/>
            <YAxis domain={["auto","auto"]} width={62} tickLine={false} axisLine={false}
              tick={{fontSize:11,fill:"var(--muted)"}} tickFormatter={v=>v + unit}/>
            <Tooltip labelFormatter={(_,items)=>items.length ? clock(items[0].payload.time)+" · Block "+
              items[0].payload.block.toLocaleString("en-US") : ""} formatter={v=>Number(v).toFixed(reward?2:1)+unit}
              contentStyle={{background:"var(--panel2)",border:"1px solid var(--line)",borderRadius:10,fontSize:12,color:"var(--light)"}}/>
            {series.map(m => <Line key={m.uid} dataKey={"miner"+m.uid} name={m.strategy}
              type="linear" isAnimationActive={false} dot={rows.length < 24 ? {r:2.5} : false}
              stroke={colors[m.uid - 1]} strokeWidth={2} strokeDasharray={m.uid === 2 ? "6 3" : undefined}/>)}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="chart-key">{series.map(m=><span key={m.uid}><i style={{background:colors[m.uid - 1]}}/>{m.strategy}</span>)}</div>
    </>}
    <HistoricalRankings history={data.history} miners={series}/>
  </Card>;
});

export function LiveLeaderboard() {
  const query = useQuery({
    queryKey:["live",721], queryFn:({signal})=>loadLiveSnapshot(signal),
    retry:false, refetchInterval:30_000, refetchOnWindowFocus:"always", staleTime:0, networkMode:"always",
  });
  const {data,dataUpdatedAt} = query;
  const [tick,setTick] = useState(0);
  useEffect(()=>{
    const timer = window.setInterval(()=>setTick(Date.now()),1000);
    return ()=>window.clearInterval(timer);
  },[]);
  // Use server time for age and expiry, including on phones with clock drift.
  const now = data ? data.server_time + Math.max(0,tick - dataUpdatedAt)/1000 : 0;
  const status = query.isError ? "offline" : data ? feedState(data, now) : "loading";
  const [title,message] = states[status];
  const round = data?.last_round;
  return <div className="live-feed">
    <div className="live-toolbar">
      <span role="status" data-status={status}><i/>{title}</span>
      <div className="live-origin"><span>Off-chain</span><span>Single operator</span><span>No chain writes</span></div>
      <div className="live-refresh">
        <span>Auto-refresh every 30s</span>
        <button className="action" onClick={()=>void query.refetch()} aria-label="Refresh live data" disabled={query.isFetching}>
          <RefreshCw size={14}/> Refresh</button>
      </div>
    </div>
    {message && <div className="live-notice" data-status={status}>
      {status === "loading" || status === "starting" ? <Layers size={17}/> : <CircleAlert size={17}/>}
      <span>{message}{(status === "offline" || status === "starting") && round && " Showing the last successful snapshot."}</span>
    </div>}
    {data && <div className={round ? "live-grid" : undefined}>
      {round && <MinerRankings miners={round.miners}/>}
      <ValidatorMonitor data={data} now={now}/>
    </div>}
    {data && round && <RoundHistory data={data} miners={round.miners}/>}
  </div>;
}
