"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, ChartNoAxesColumn, ChevronDown, CircleAlert, KeyRound, Layers, RefreshCw, ScanLine, ShieldCheck, Timer } from "lucide-react";
import { memo, useEffect, useId, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { labels } from "../lib/api";
import { contributionKeys, feedState, loadContinuity, loadLiveSnapshot, loadWorkerCheck, rejectionReasons, type LiveSnapshot, type RankedMiner, type ScoredRound, type WorkerCheck } from "../lib/live";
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

function RewardTrace({scores, low, range}: {scores: number[]; low: number; range: number}) {
  const gradient = useId();
  if (scores.length < 2) return null;
  const height = (v: number) => 34 - 28 * (v - low) / range;
  const path = scores.map((score, i) =>
    (i ? "L" : "M") + i * 128 / (scores.length - 1) + " " + height(score)
  ).join(" ");
  const label = `Reward over ${scores.length} rounds, from ${percent(scores[0])} to ${percent(scores.at(-1)!)}`;
  return <div className="live-trace" role="img" aria-label={label} title={label}>
    <svg viewBox="0 0 128 40" preserveAspectRatio="none" aria-hidden="true">
      <defs>
        <linearGradient id={gradient} x1="0" x2="0" y1="0" y2="1">
          <stop stopColor="currentColor" stopOpacity=".28"/>
          <stop offset="1" stopColor="currentColor" stopOpacity="0"/>
        </linearGradient>
      </defs>
      <path d={path + " L128 40 H0 Z"} fill={`url(#${gradient})`}/>
      <path d={path} fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" vectorEffect="non-scaling-stroke"/>
    </svg>
    <i style={{top:height(scores.at(-1)!) / 40 * 100 + "%"}}/>
  </div>;
}

const MinerRankings = memo(function MinerRankings({miners, history}: {miners: RankedMiner[]; history: LiveSnapshot["history"]}) {
  const ranked = [...miners].sort((a,b) => b.reward - a.reward || a.uid - b.uid);
  // Both traces share one vertical scale. Keep tiny fluctuations close to flat.
  const recent = history.slice(-18);
  const rewards = recent.flatMap(round => round.miners.map(m => m.reward));
  const min = Math.min(...rewards), max = Math.max(...rewards);
  const range = Math.max(.04, max - min);
  const low = Math.max(0, Math.min(1 - range, (min + max - range) / 2));
  return <Card title="Miner rankings" detail="By reward in the latest signed round" className="live-rankings"
    extra={<ChartNoAxesColumn aria-hidden="true" size={23}/>}>
    <ol aria-label="Miner rankings">
      {ranked.map(miner => {
        const rank = ranked.findIndex(entry => entry.reward === miner.reward) + 1;
        const scores = recent.map(round => round.miners.find(entry => entry.uid === miner.uid)!.reward);
        return <li key={miner.uid} data-uid={miner.uid}>
          <div className="live-scoreline">
            <span className="live-place" aria-label={`Rank ${rank}`}>0{rank}</span>
            <div className="live-identity">
              <h3><a href={LIVE_ORIGIN + "/miners/" + miner.uid} target="_blank" rel="noreferrer"
                title={"Open " + miner.strategy + " public profile"}>{miner.strategy}<ArrowUpRight size={13} aria-hidden="true"/></a></h3>
              <span>UID {miner.uid} <i/> <span className={miner.valid ? "pass" : "fail"}>
                {miner.valid ? "Feasible" : "Infeasible"}</span></span>
            </div>
            <RewardTrace scores={scores} low={low} range={range}/>
            <div className="live-score"><small>Reward</small><strong>{percent(miner.reward)}</strong></div>
          </div>
          <div className="live-metrics">
            <span title="Response latency"><Timer aria-hidden="true" size={14}/> {miner.latency_ms.toFixed(1)} ms</span>
            <span>Proposed weight <b>{percent(miner.weight)}</b></span>
            <a className="small-link" href={LIVE_ORIGIN + "/miners/" + miner.uid + "/health/ready"}
              target="_blank" rel="noreferrer" aria-label={miner.strategy + " health"}>Health <ArrowUpRight size={14}/></a>
          </div>
        </li>;
      })}
    </ol>
    <p className="live-note">Weights are local proposals. <Link href="/console/network#registration">View settled weights <ArrowUpRight size={13}/></Link></p>
  </Card>;
});

function VerifiedPair({round}: {round: ScoredRound<RankedMiner>}) {
  return <div className="live-verified">
    <div className="live-pair" aria-hidden="true">
      <svg viewBox="0 0 80 80" fill="none">
        <circle cx="40" cy="40" r="38" stroke="currentColor" strokeDasharray="1 4" opacity=".4"/>
        <circle cx="40" cy="40" r="32" stroke="currentColor" opacity=".2"/>
        <path d="M11 26a32 32 0 0 1 58 0" stroke="var(--miner-a)" strokeWidth="2"/>
        <path d="M69 54a32 32 0 0 1-58 0" stroke="var(--miner-b)" strokeWidth="2"/>
        <circle cx="8" cy="40" r="2" fill="currentColor"/>
        <circle cx="72" cy="40" r="2" fill="currentColor"/>
      </svg>
      <ShieldCheck size={31} strokeWidth={1.5}/>
    </div>
    <div><strong>{round.verified_replies} / {round.miners.length}</strong><span>Signed replies verified</span></div>
  </div>;
}

const checkLabels = {starting:"Pending", pass:"Passed", fail:"Failed", stale:"Stale", unavailable:"Unavailable"};

function ValidatorMonitor({data,now,check}:{data: LiveSnapshot; now: number; check: WorkerCheck | null | undefined}) {
  const {validator,last_round: round} = data;
  const permit = validator.permit === null ? "Unknown" : validator.permit ? "Granted" : "Missing";
  const checkedAt = check?.checkedAt;
  // Allow the independent monitor request to finish slightly after the live snapshot.
  const checkState = check === null ? "unavailable" : !check ? "starting" :
    checkedAt && (now - checkedAt >= 120 || checkedAt > now + 15) ? "stale" : check.status;
  return <Card title="Validator monitor" detail="UID 0 · Bittensor testnet" className="live-validator"
    extra={<span className="live-permit" data-permit={permit} title="Last permit check"><ShieldCheck size={14}/> Permit · {permit}</span>}>
    {round && <VerifiedPair round={round}/>}
    <dl className="data-list">
      <div><dt>Last evaluation</dt><dd>{round ? <time title={when(round.evaluated_at)} dateTime={new Date(round.evaluated_at*1000).toISOString()}>
        {age(now - round.evaluated_at)}</time> : "Pending"}</dd></div>
      <div><dt>Observed block</dt><dd>{round ? round.block.toLocaleString("en-US") : "—"}</dd></div>
      {data.transport && <div><dt>Miner connection</dt><dd>{data.transport === "public-https" ? "Public HTTPS" : "Internal"}</dd></div>}
      <div className="live-worker-check">
        <dt>Worker self-check<small>Every minute</small></dt>
        <dd><strong aria-live="polite" data-check={checkState}>{checkLabels[checkState]}</strong>
          {checkedAt && <small><time title={when(checkedAt)} dateTime={new Date(checkedAt*1000).toISOString()}>
            {clock(checkedAt)}</time></small>}
        </dd>
      </div>
      <div><dt>Round interval</dt><dd>{data.interval_s / 60} min</dd></div>
      <div><dt>Signing expires</dt><dd>{when(validator.expires_at)}</dd></div>
    </dl>
    <details className="live-keys">
      <summary><KeyRound aria-hidden="true" size={15}/> Public keys <ChevronDown size={15}/></summary>
      {[validator, ...(round?.miners ?? [])].map(participant => <div key={participant.uid}>
        <strong>{participant.uid === 0 ? "Validator" : "Miner"} · UID {participant.uid}</strong>
        <span>Registered hotkey</span><code>{participant.hotkey}</code>
        <span>Off-chain session</span><code>{participant.session}</code>
      </div>)}
    </details>
  </Card>;
}

const RoundDiagnostics = memo(function RoundDiagnostics({round}: {round: ScoredRound<RankedMiner>}) {
  const entries = round.miners.filter(m => m.contributions || m.violations?.length).sort((a,b) => a.uid - b.uid);
  if (!entries.length && !round.challenge_digest) return null;
  return <details className="card live-diagnostics">
    <summary><ScanLine size={18} aria-hidden="true"/> Round diagnostics <ChevronDown size={17}/></summary>
    <div className="live-digest">
      <span>Block {round.block.toLocaleString("en-US")}</span>
      {round.challenge_digest && <><span>Challenge digest</span><code>{round.challenge_digest}</code></>}
    </div>
    <div className="live-breakdowns">
      {entries.map(({uid, strategy, contributions, violations}) =>
        <section key={uid} data-uid={uid} aria-label={strategy + " diagnostics"}>
          <h3>{strategy} <span>UID {uid}</span></h3>
          {!!violations?.length && <>
            <h4 className="fail">Rejection reasons</h4>
            {violations.map(code => <p key={code}><code>{code}</code> {rejectionReasons[code]}</p>)}
          </>}
          {contributions && <>
            <h4>Reward contributions</h4>
            <dl>{contributionKeys.map(key => <div key={key}>
              <dt>{labels[key]}</dt>
              <dd><span className="live-gauge" aria-hidden="true">
                <span style={{width:percent(contributions[key])}}/></span>{percent(contributions[key])}</dd>
            </div>)}</dl>
          </>}
        </section>)}
    </div>
  </details>;
});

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

const chartLabels = {reward:"Reward", latency_ms:"Latency", weight:"Proposed weight"};
const RoundHistory = memo(function RoundHistory({data, miners}: {data: LiveSnapshot; miners: RankedMiner[]}) {
  const [selected,setMetric] = useState<keyof typeof chartLabels>("reward");
  const [highlight,setHighlight] = useState<RankedMiner["uid"] | null>(null);
  const series = [...miners].sort((a,b) => a.uid - b.uid);
  const canPlotWeights = data.history.length > 1 && data.history.every(round => round.miners.every(m => m.weight !== undefined));
  const metric = selected === "weight" && !canPlotWeights ? "reward" : selected;
  const latency = metric === "latency_ms";
  const rows = data.history.map(round => ({
    block:round.block, time:round.evaluated_at,
    ...Object.fromEntries(round.miners.map(m => ["miner"+m.uid, latency ? m.latency_ms : 100 * m[metric]!])),
  }));
  const unit = latency ? " ms" : "%";
  return <Card className="live-history" title="Round history"
    detail={rows.length > 1 ? `${rows.length} rounds · Local time` : "Waiting for another round to compare"}
    extra={<div className="live-tabs" role="group" aria-label="Chart metric">
      {(["reward","latency_ms","weight"] as const).map(key => (key !== "weight" || canPlotWeights) &&
        <button key={key} aria-pressed={metric === key} onClick={()=>setMetric(key)}>{chartLabels[key]}</button>)}
    </div>}>
    {rows.length > 1 && <>
      <div className="live-plot" role="group" aria-label={chartLabels[metric] + " history"}>
        <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={{width:300,height:160}}>
          <LineChart data={rows} margin={{top:10,bottom:0,left:0,right:12}}>
            <CartesianGrid vertical={false} stroke="var(--line)" strokeDasharray="3 5"/>
            <XAxis dataKey="time" tickFormatter={v=>clock(v).slice(0,5)} axisLine={false} tickLine={false}
              tick={{fontSize:11,fill:"var(--muted)"}} minTickGap={25}/>
            <YAxis domain={["auto","auto"]} width={62} tickLine={false} axisLine={false}
              tick={{fontSize:11,fill:"var(--muted)"}} tickFormatter={v=>v + unit}/>
            <Tooltip cursor={{stroke:"var(--muted)",strokeDasharray:"2 4"}} labelFormatter={(_,items)=>items.length ? clock(items[0].payload.time)+" · Block "+
              items[0].payload.block.toLocaleString("en-US") : ""} formatter={v=>Number(v).toFixed(latency?1:2)+unit}
              contentStyle={{background:"var(--panel2)",border:"1px solid var(--line)",borderRadius:10,fontSize:12,color:"var(--light)"}}/>
            {series.map(m => <Line key={m.uid} dataKey={"miner"+m.uid} name={m.strategy}
              type="linear" isAnimationActive={false} dot={rows.length < 24 ? {r:2.5,fill:"var(--panel)"} : false}
              activeDot={{r:4,stroke:"var(--panel)",strokeWidth:2}}
              opacity={highlight && highlight !== m.uid ? .24 : 1}
              stroke={colors[m.uid - 1]} strokeWidth={highlight === m.uid ? 2.6 : 2} strokeDasharray={m.uid === 2 ? "6 3" : undefined}/>)}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="live-legend" role="group" aria-label="Highlight a miner">
        {series.map(m=><button key={m.uid} data-uid={m.uid} aria-pressed={highlight === m.uid}
          title={highlight === m.uid ? "Show both miners" : "Highlight " + m.strategy}
          onClick={()=>setHighlight(highlight === m.uid ? null : m.uid)}><i/>{m.strategy}</button>)}
      </div>
      {metric === "weight" && <p className="live-note">Proposed weights are off-chain estimates.</p>}
    </>}
    <HistoricalRankings history={data.history} miners={series}/>
  </Card>;
});

export function LiveLeaderboard() {
  const polling = {
    retry:false, refetchInterval:30_000, refetchOnWindowFocus:"always", staleTime:0, networkMode:"always",
  } as const;
  const query = useQuery({
    ...polling, queryKey:["live",721], queryFn:({signal})=>loadLiveSnapshot(signal),
  });
  const {data,dataUpdatedAt} = query;
  const check = useQuery({
    ...polling, queryKey:["worker-check",721], queryFn:({signal})=>loadWorkerCheck(signal), enabled:!!data,
  });
  function refresh() {
    void query.refetch();
    if (data) void check.refetch();
  }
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
  const paused=status==="paused"||status==="stale";
  const backup=useQuery({
    ...polling,enabled:paused, queryKey:["continuity",721,dataUpdatedAt],
    queryFn:({signal})=>loadContinuity(signal),gcTime:0,refetchInterval:false,
  });
  const plan=backup.isSuccess&&paused?backup.data:null;
  return <div className="live-feed" data-state={status}>
    <div className="live-toolbar">
      <span role="status" data-status={status}><i/>{title}</span>
      <div className="live-origin"><span>Off-chain</span><span>Single operator</span><span>No chain writes</span></div>
      <div className="live-refresh">
        <span>Auto-refresh every 30s</span>
        <button className="action" onClick={refresh} aria-label="Refresh live data" disabled={query.isFetching}>
          <RefreshCw size={14}/> Refresh</button>
      </div>
    </div>
    {message && <div className="live-notice" data-status={status}>
      {status === "loading" || status === "starting" ? <Layers size={17}/> : <CircleAlert size={17}/>}
      <span>{message}{(status === "offline" || status === "starting") && round && " Showing the last successful snapshot."}</span>
    </div>}
    {plan&&data&&plan.block>(round?.block??0)&&plan.start<=now&&plan.expires>now&&
      plan.expires<=data.validator.expires_at&&<div className="live-notice" data-status="paused">
        <ShieldCheck size={17}/><span>Backup plan from {plan.strategy} · Advisory only. The validator verified
          one reply. Scores below are from the last complete round.</span>
      </div>}
    {data && <div className={round ? "live-grid" : undefined}>
      {round && <MinerRankings miners={round.miners} history={data.history}/>}
      <ValidatorMonitor data={data} now={now} check={check.isError ? null : check.data}/>
    </div>}
    {round && <RoundDiagnostics round={round}/>}
    {data && round && <RoundHistory data={data} miners={round.miners}/>}
  </div>;
}
