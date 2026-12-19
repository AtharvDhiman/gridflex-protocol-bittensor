"use client";

import {useState} from "react";
import {ArrowUpRight, Check, ChevronRight, CircuitBoard, Download, ShieldCheck, Unplug} from "lucide-react";
import data from "../public/validation.json";
import {Card} from "./visuals";
import Link from "./site-link";

const repo="https://github.com/AtharvDhiman/gridflex-protocol-bittensor";
const docs=repo+"/blob/main/docs/";
const names=["Both online","Primary offline","Both offline","Backup offline","Restored"];
const compare=data.comparisons;
const blendLabels={"two_plans":"No copy","0":"Exact copy","0.01":"1% blend","0.02":"2% blend"};
const percent=(x:number)=>(100*x).toFixed(2)+"%";
const signed=(x:number,currency="",digits=2)=>(x<0?"−":x>0?"+":"")+currency+Math.abs(x).toFixed(digits);

function Recovery(){
  const [index,step]=useState(1);
  const point=data.steps[index];
  return <Card title="When a solver goes offline" detail="Recorded TCP trial · Local processes · Synthetic campus load"
      className="ev-recovery" extra={<a className="ev-link" href="/validation.json" download><Download size={14}/> Data</a>}>
    <div className="ev-stages" role="group" aria-label="Recovery stage">
      {names.map((name,i)=><button key={name} type="button" onClick={()=>step(i)} aria-pressed={index===i}>
        <span>0{i+1}</span>{name}</button>)}
    </div>
    <div className="ev-signal" aria-live="polite">
      <div className="ev-nodes">{["LinearDispatch","PowerX"].map((name,i)=>{
        const offline=point.offline.includes(i+1);
        return <div className={offline?"ev-node off":"ev-node"} key={name}>
          {offline?<Unplug size={19}/>:<CircuitBoard size={19}/>}
          <span><b>{name}</b><small>{offline?"Stopped":"Signed reply verified"}</small></span>
        </div>;
      })}</div>
      <div className="ev-wire" aria-hidden="true"><ChevronRight/></div>
      <div className="ev-result"><span><ShieldCheck size={16}/> Validator decision</span>
        <strong>{point.selected??"No valid plan"}</strong>
        <p>{point.outcome==="pair"?"Two verified replies":point.selected?"Advisory only · No score update":"Selection paused · No stale plan"}</p>
        <small>{point.elapsed_ms.toFixed(0)} ms round time · {point.verified.length}/2 verified</small>
      </div>
    </div>
    <div className="ev-note">One operator stopped and restarted two test processes. Round times exclude startup. Selecting a stage replays the measurement and leaves the public service untouched.</div>
    <div className="ev-links"><a href={docs+"CONTINUITY.md"}>Reproduce the drill <ArrowUpRight/></a>
      <Link href="/console/live">Live off-chain scores <ArrowUpRight/></Link>
      <Link href="/console/network#registration">Testnet 721 receipt <ArrowUpRight/></Link></div>
  </Card>;
}

function Comparisons(){
  const [basis,select]=useState<keyof typeof compare>("LinearDispatch");
  const row=compare[basis],delta=row.delta;
  const removed=basis.startsWith("Without");
  const wins=basis==="Without both"?data.withoutBoth:removed?data.withoutPrimary:data.wins;
  return <Card title="What did competition change?" detail={data.cases+" held-out synthetic cases · Seven local strategies"}>
    <label className="ev-select">Comparison
      <select value={basis} onChange={e=>select(e.target.value as keyof typeof compare)}>
        {Object.keys(compare).map(name=><option key={name} value={name}>{name==="Without both"?"Without LinearDispatch and PowerX":name}</option>)}
      </select>
    </label>
    <div aria-live="polite">
      <div className="ev-kpis">
        <span>Daily cost<b>{signed(delta.cost,"$",3)}</b></span>
        <span>Peak import<b>{signed(delta.peak)} kW</b></span>
        <span>CO₂<b>{signed(delta.emissions)} kg</b></span>
        <span>Battery wear<b>{signed(delta.wear,"$")}</b></span>
      </div>
      <p className="ev-note">{removed?"Reduced pool minus all seven strategies":"GridFlex minus "+basis} · {row.paired}/{data.cases} comparable cases. Mean cost ${row.mean.toFixed(2)} vs ${row.reference.toFixed(2)}. The 95% bootstrap interval for the change runs from {signed(row.interval[0],"$",3)} to {signed(row.interval[1],"$",3)}.</p>
    </div>
    <strong className="ev-head">Winning plans in the {removed?"reduced":"full"} pool · {data.cases} cases</strong>
    <div className="ev-wins" role="group" aria-label="Winning strategies">
      {Object.entries(wins).map(([winner,n])=><div key={winner}><span>{winner}</span><i><b style={{width:percent(n/data.cases)}}/></i><strong>{n}</strong></div>)}
    </div>
    <p className="ev-note">Removing responses simulates unavailable algorithms. The public worker has two solvers. The cost of running the full network is excluded.</p>
    <a className="ev-link" href={docs+"HELDOUT_DISPATCH.md"}>Read the paired results <ArrowUpRight/></a>
  </Card>;
}

function Rewards(){
  const [blend,pick]=useState<keyof typeof data.credits>("0.01");
  const shares=data.credits[blend];
  return <Card title="Should two similar plans earn twice?" detail="Combined weight of the original solver and its variation">
    <label className="ev-select">Variation
      <select value={blend} onChange={e=>pick(e.target.value as keyof typeof data.credits)}>
        {(["two_plans","0","0.01","0.02"] as const).map(choice=><option key={choice} value={choice}>{blendLabels[choice]}</option>)}
      </select>
    </label>
    <div className="ev-bars" aria-live="polite">
      {([["Historical policy","observe"],["Exact matches only","share"],["Equivalent v1","equivalent-v1"]] as const).map(([label,key])=>
        <div key={key}><span>{label}<b>{percent(shares[key])}</b></span><i><b style={{width:percent(shares[key])}}/></i></div>)}
    </div>
    <p className="ev-note">This synthetic control blends one schedule toward another. The 2% blend crosses a grouping limit. Honest solvers can also converge. Similarity alone cannot establish collusion.</p>
    <p className="ev-note">The archived testnet round used the historical policy. This comparison replays the policies locally.</p>
    <a className="ev-link" href={docs+"REWARD_POLICY.md"}>See the grouping rules <ArrowUpRight/></a>
  </Card>;
}

function Pilot(){
  const [fee,setFee]=useState(5);
  const site=data.site, gross=site.months.reduce((s,x)=>s+x.saving,0);
  const net=gross-fee*site.months.length;
  const spread=site.months.reduce((s,m)=>s+m.vsSpread,0);
  return <Card title="Would a subscription pay for itself?" detail="Three historical household months · Simulated battery and tariff">
    <div className="ev-pilot">
      <div><div className="ev-months">{site.months.map(m=><span key={m.month}>{m.month}<b>{signed(m.saving,"€")}</b></span>)}</div>
        <p className="ev-note">Savings against an idle battery after wear and a €{site.demandRate}/kW monthly peak charge. Compared with the fixed Spread strategy, portfolio savings before fees were {signed(spread,"€")}.</p>
        <p className="ev-note">Load data from <a href={site.source.doi}>Hébrail &amp; Bérard, UCI</a> · <a href={site.source.license}>CC BY 4.0</a>. No equipment control or commercial customer results.</p>
      </div>
      <div className="ev-pricing">
        <label htmlFor="trial-fee">Monthly fee <b>€{fee.toFixed(2)}</b></label>
        <input id="trial-fee" type="range" min="0" max="10" step="0.1" value={fee} onChange={e=>setFee(Number(e.target.value))}/>
        <small>Net modeled savings across three months</small>
        <output htmlFor="trial-fee" className={net<0?"ev-loss":""}>{signed(net,"€")}</output>
        <p className="ev-note">Break-even fee vs idle · €{(gross/site.months.length).toFixed(2)} per month</p>
      </div>
    </div>
    <div className="ev-links">
      <a href={docs+"SITE_ECONOMICS.md"}>Check tariff assumptions <ArrowUpRight/></a>
      <a href={repo+"/issues/2"}>Volunteer a site <ArrowUpRight/></a>
      <a href={repo+"/issues/1"}>Run an operator trial <ArrowUpRight/></a>
    </div>
    <p className="ev-note">Share only your interest publicly. Keep raw readings, contact details and keys private.</p>
  </Card>;
}

export default function EvidenceLab(){
  return <div className="ev-lab">
    <div className="ev-head"><Check size={15}/> Recorded trials · {data.recorded.slice(0,10)} · No blockchain writes</div>
    <Recovery/>
    <div className="ev-grid"><Comparisons/><Rewards/></div>
    <Pilot/>
  </div>;
}
