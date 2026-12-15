import { ArrowUpRight, Radio } from "lucide-react";
import Link from "./site-link";
import { number, type Entry, type Run } from "../lib/api";

function SignalBars({values, baseline}: {values:number[];baseline?:number[]}){
  const maximum=Math.max(1,...values,...(baseline??[]));
  return <div className="signal-bars" aria-hidden="true">
    {values.map((value,i)=><span key={i}>
      {baseline&&<i className="signal-baseline" style={{height:`${(baseline[i]??0)/maximum*100}%`}}/>}
      <i className="signal-value" style={{height:`${value/maximum*100}%`}}/>
    </span>)}
  </div>;
}

export function DispatchSignal({run,entry,source}:{run:Run;entry:Entry;source:string}){
  const values=entry.dispatch.schedule.map(row=>row.grid_import);
  const baseline=run.baseline_dispatch?.schedule.map(row=>row.grid_import);
  return <Link className="dispatch-signal" href="/console/twin">
    <div className="signal-head">
      <span><Radio size={15}/> Dispatch profile</span>
      <ArrowUpRight size={17}/>
    </div>
    <div className="signal-data"><div><strong>{number(entry.report.peak)}</strong> <small>kW peak</small></div>
      <span>{source}</span>
    </div>
    <SignalBars values={values} baseline={baseline}/>
    <div className="signal-footer"><span><i/> Selected dispatch</span>{baseline&&<span><i/> Baseline</span>}</div>
  </Link>;
}
