import { ArrowUpRight, Radio } from "lucide-react";
import Link from "./site-link";
import { number, type Entry, type Run } from "../lib/api";

/** A projected surface between the two schedules. Only the front and rear edges are data series. */
export function DispatchRelief({run,entry,source}:{run:Run;entry:Entry;source:string}){
  const selected=entry.dispatch.schedule.map(row=>row.grid_import);
  const comparison=run.baseline_dispatch?.schedule.map(row=>row.grid_import);
  const baseline=comparison?.length===selected.length?comparison:undefined;
  if(selected.length<2)return null;
  const maximum=Math.max(...selected,...(baseline??[]));
  function point(index:number,depth:number,value:number){
    const fraction=index/(selected.length-1);
    const x=8+fraction*356+depth*58;
    const y=154-fraction*12-depth*38-value/Math.max(1,maximum)*96;
    return [x.toFixed(2),y.toFixed(2)];
  }
  const layers=baseline?18:0;
  const contours=Array.from({length:layers+1},(_,layer)=>{
    const depth=layers?(layers-layer)/layers:0;
    return selected.map((value,i)=>point(i,depth,value+depth*((baseline?.[i]??value)-value)).join(",")).join(" ");
  });
  const peakAt=baseline?.includes(maximum)?baseline.indexOf(maximum):selected.indexOf(maximum);
  const peakDepth=baseline?.includes(maximum)?1:0;
  const [cx,cy]=point(peakAt,peakDepth,maximum);
  return <Link className="dispatch-signal dispatch-relief" href="/console/twin"
    aria-label={source+" dispatch profile. Peak import "+number(entry.report.peak)+" kW. Open digital twin."}>
    <div className="signal-head"><span><Radio size={14}/>Dispatch profile</span><ArrowUpRight size={16}/></div>
    <svg className="dispatch-surface" viewBox="0 0 430 160" preserveAspectRatio="none" fill="none" aria-hidden>
      <g stroke="currentColor" strokeWidth=".8" opacity=".24">
        {Array.from({length:6},(_,i)=><polyline key={i} points={point(0,i/5,0)+" "+point(selected.length-1,i/5,0)}/>)}
        {selected.map((_,i)=><polyline key={i} points={point(i,0,0)+" "+point(i,1,0)}/>)}
      </g>
      {baseline&&<g stroke="var(--series-baseline)" strokeWidth=".85" opacity=".52">
        {selected.map((value,i)=><polyline key={i} points={point(i,0,value)+" "+point(i,1,baseline[i])}/>)}
      </g>}
      <g stroke="var(--series-primary)" strokeLinejoin="round">
        {contours.map((points,i)=><polyline key={i} points={points}
          stroke={baseline&&i===0?"var(--series-baseline)":undefined}
          strokeWidth={i===layers?2.2:i===0?1.8:.85}
          opacity={i===0||i===layers?1:.24+.48*i/layers}/>)}
        <polyline strokeDasharray="2 4" opacity=".7" points={cx+","+cy+" "+point(peakAt,peakDepth,0)}/>
      </g>
      {maximum>0&&<g fill={peakDepth?"var(--series-baseline)":"var(--series-primary)"}>
        <circle cx={cx} cy={cy} r="8" opacity=".23"/><circle cx={cx} cy={cy} r="3" stroke="var(--light)"/>
      </g>}
    </svg>
    <div className="signal-footer">
      <span><i/>Selected peak <b>{number(entry.report.peak)} kW</b></span>
      {baseline&&<span><i/>Baseline <b>{number(run.baseline.peak)} kW</b></span>}
    </div>
  </Link>;
}
