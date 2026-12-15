"use client";

import dynamic from "next/dynamic";
import { Activity, ArrowUpRight, Battery, Network as NetworkIcon, Pause, Play } from "lucide-react";
import Link from "./site-link";
import { useCallback, useEffect, useState, type CSSProperties } from "react";
import { intervalClock, money, networkLabel, number, timeline, type Entry, type Run, type State } from "../lib/api";
import { Card, KPI, Plot } from "./visuals";

const TwinScene=dynamic(()=>import("./twin-scene").then(m=>m.TwinScene),{ssr:false,loading:()=> <div className="twin-loading">Loading 3D scene…</div>});
const energySeries=[{key:"grid",label:"Optimized import",area:true},{key:"solar",label:"Solar generation"},{key:"load",label:"Building load"},
  {key:"baseline",label:"Baseline import"}];

function changeFromBaseline(value:number|undefined,baseline:number){
  return value===undefined||baseline<=0?undefined:Math.round((value-baseline)/baseline*1000)/10;
}

export function Overview({run,entry,chain}:{run:Run;entry?:Entry;chain?:State}){
  const c=run.challenge,m=entry?.report;
  const renewable=c.solar_kw.reduce((a,b)=>a+b,0)*c.interval_h;
  const total=c.load_kw.reduce((a,b)=>a+b,0)*c.interval_h;
  const [range,setRange]=useState("24");
  const horizon=timeline(run,entry);
  const rows=horizon.slice(range==="12"?Math.floor(c.load_kw.length/2):0);
  return <>
    <div className="kpis overview-metrics">
      <KPI label="Operating cost" value={m?money(m.cost):"—"} detail={`Baseline ${money(run.baseline.cost)} per modeled day`}
        trace={{label:"Grid import spend per interval",values:horizon.map(r=>r.grid===undefined?undefined:r.grid*r.tariff*c.interval_h)}}
        change={changeFromBaseline(m?.cost,run.baseline.cost)}/>
      <KPI label="Peak grid import" value={m?number(m.peak):"—"} unit="kW" detail={`Baseline ${number(run.baseline.peak)} kW`}
        trace={{label:"Grid import in kW by interval",values:horizon.map(r=>r.grid)}}
        change={changeFromBaseline(m?.peak,run.baseline.peak)}/>
      <KPI label="Grid emissions" value={m?number(m.emissions):"—"} unit="kg CO₂" detail={`Baseline ${number(run.baseline.emissions)} kg CO₂`}
        trace={{label:"Grid emissions per interval",values:horizon.map(r=>r.carbon)}}
        change={changeFromBaseline(m?.emissions,run.baseline.emissions)}/>
      <KPI label="Solar generation" value={number(renewable)} unit="kWh" detail={`Building demand ${number(total,0)} kWh`}
        trace={{label:"Solar generation in kW by interval",values:c.solar_kw}}/>
    </div>
    <div className="detail-grid"><Card className="dispatch-card" title="Energy dispatch" detail="Power by interval (kW)" extra={<select aria-label="Time range" value={range} onChange={e=>setRange(e.target.value)}>
      <option value="24">Full horizon</option><option value="12">Final half</option></select>}>
      <Plot rows={rows} series={energySeries} interactive/></Card>
      <Card className="validator-card" title="Validator result" detail="Selected strategy">
        <div className="verification-tile">
          <div className="verification-score" style={{"--reward": `${Math.max(0,Math.min(1,entry?.reward??0))*100}%`} as CSSProperties}>
            <div><strong>{entry?number(entry.reward,3):"—"}</strong><small>Reward</small></div>
          </div>
          <div><strong>{entry?.name??"No feasible dispatch"}</strong><small>{entry?.method??run.status}</small></div>
        </div>
        <dl className="data-list">
          <div><dt>Physical checks</dt><dd className={m?.valid?"pass":undefined}>{m?.valid?"Passed":"Unavailable"}</dd></div><div><dt>Verified candidates</dt><dd>{run.miners.filter(x=>x.report.valid).length}/{run.miners.length}</dd></div>
          <div><dt>Network source</dt><dd>{networkLabel(chain)}</dd></div></dl>
        <Link href="/console/validators" className="small-link">Open validator center <ArrowUpRight size={15}/></Link></Card></div>
    <div className="detail-grid"><Card title="Dispatch decisions" detail="Derived from the verified schedule">
      <ul className="notes">{(entry?.explanation??["There is no feasible strategy for this run."]).map(x=><li key={x}>{x}</li>)}</ul></Card>
      <Card title="Battery state of charge"><Plot rows={rows} series={[{key:"soc",label:"Stored energy",area:true}]} yUnit=" kWh"/></Card></div>
  </>;
}

export function DispatchDetail({section,run,entry}:{section:string;run:Run;entry?:Entry}){
  if(!entry)return <div className="empty">There is no feasible dispatch for this scenario. Review the validator results.</div>;
  const m=entry.report,c=run.challenge,rows=timeline(run,entry);
  const fields:Record<string,{key:string;label:string;area?:boolean}[]>={
    battery:[{key:"soc",label:"State of charge",area:true},{key:"charge",label:"Charging kW"},{key:"discharge",label:"Discharging kW"}],
    ev:[{key:"ev",label:"EV charging",area:true}],
    carbon:[{key:"carbon",label:"Grid emissions kg CO₂",area:true},{key:"solar",label:"Solar power kW"}],
    blackout:[{key:"shed",label:"Unserved power",area:true},{key:"discharge",label:"Backup discharge"},{key:"grid",label:"Grid import"}],
  };
  const summary:Record<string,[string,string,string][]>={
    battery:[["Storage capacity",number(c.battery.capacity_kwh),"kWh"],["Final state of charge",number(m.soc.at(-1)??0),"kWh"],["Estimated cycling cost",money(m.wear),""]],
    ev:[["Energy delivered",number(m.ev_kwh),"kWh"],["Required energy",number(c.ev.energy_kwh),"kWh"],["Departure",intervalClock(c.ev.departure,c.interval_h),""]],
    carbon:[["Optimized emissions",number(m.emissions),"kg CO₂"],["Baseline emissions",number(run.baseline.emissions),"kg CO₂"],["Solar utilized",number(m.solar_use*100),"%"]],
    blackout:[["Critical load served",number(m.critical_fraction*100),"%"],["Noncritical unserved",number(m.shed_kwh),"kWh"],
      ["Outage intervals",number(c.grid_kw.filter(v=>v===0).length,0),""]],
  };
  return <><div className="kpis kpis-three">{summary[section].map(([label,value,unit])=><KPI key={label} label={label} value={value} unit={unit}/>)}</div>
    <Card title="Dispatch profile" detail={`${entry.name} · Verified simulation`}><Plot rows={rows} series={fields[section]}/></Card>
    <Card title="Dispatch decisions"><ul className="notes">{entry.explanation.map(x=><li key={x}>{x}</li>)}</ul></Card></>;
}

export function TwinPanel({run,entry}:{run:Run;entry?:Entry}){
  const [step,setStep]=useState(12),[playing,setPlaying]=useState(false),[speed,setSpeed]=useState(1);
  const [flat,setFlat]=useState(false),[compare,setCompare]=useState(false),[selected,setSelected]=useState("Substation");
  const showFlat=useCallback(()=>setFlat(true),[]);
  const n=run.challenge.load_kw.length,index=Math.min(step,n-1);
  useEffect(()=>{
    if(!playing||n<1)return;
    const clock=setInterval(()=>setStep(h=>(h+1)%n),900/speed);
    return ()=>clearInterval(clock);
  },[playing,speed,n]);
  const c=run.challenge,baseline=run.baseline_dispatch?.schedule;
  const showBaseline=compare&&baseline?.[index]!==undefined;
  const x=(showBaseline?baseline:entry?.dispatch.schedule)?.[index];
  if(!x)return <div className="empty">No dispatch is available for playback.</div>;
  const endingCharge=(showBaseline?run.baseline.soc:entry?.report.soc)?.[index+1];
  // A single-building scenario has no campus breakdown. Its full load
  // belongs to the chosen profile in both the 3D and 2D views.
  const demand=(label:string)=>c.buildings[label]?.[index]??(run.scenario.building===label.toLowerCase()?c.load_kw[index]:0);
  const items=[["Substation",x.grid_import-x.grid_export,"kW net import"],["Commercial",demand("Commercial"),"kW demand"],
    ["Residential",demand("Residential"),"kW demand"],["Industrial",demand("Industrial"),"kW demand"],
    ["Solar farm",c.solar_kw[index],"kW PV"],["Battery",x.charge-x.discharge,"kW net charge"],["EV charging",x.ev,"kW charging"]] as const;
  return <><div className="detail-grid twin-grid"><Card title="Microgrid topology" detail={c.grid_kw[index]===0?"Grid outage at this interval":"Simulated asset flows"}
    extra={<button className="action" onClick={()=>setFlat(v=>!v)}>{flat?"Show 3D":"Show 2D"}</button>}>
      <div className="twin-stage">{flat?<div className="twin-flat">{items.map(([label,value,unit])=><button className={selected===label?"selected":""} aria-pressed={selected===label}
          key={label} onClick={()=>setSelected(label)}><NetworkIcon size={18}/><span>{label}</span><b>{number(value)} {unit}</b></button>)}</div>
        :<TwinScene values={items.map(x=>x[1])} outage={c.grid_kw[index]===0} selected={selected} onSelect={setSelected} onUnavailable={showFlat}/>}</div>
      <div className="playback"><button className="action" onClick={()=>setPlaying(v=>!v)}>{playing?<Pause size={15}/>:<Play size={15}/>} {playing?"Pause":"Play"}</button>
        <label>Playback time<input type="range" min={0} max={n-1} value={index} onChange={e=>setStep(Number(e.target.value))}/></label>
        <output>{intervalClock(index,c.interval_h)}</output><select aria-label="Playback speed" value={speed} onChange={e=>setSpeed(Number(e.target.value))}><option value={.5}>0.5×</option><option value={1}>1×</option><option value={2}>2×</option></select>
      </div></Card><Card title={selected} detail="Interval readout" extra={<Activity size={17}/>}>
      <dl className="data-list">{items.map(([label,value,unit])=><div key={label}><dt><button className="text-button" onClick={()=>setSelected(label)}>{label}</button></dt><dd>{number(value)} {unit}</dd></div>)}</dl>
      <label className="checkline"><input type="checkbox" checked={showBaseline} disabled={!baseline?.length} onChange={e=>setCompare(e.target.checked)}/> Compare baseline dispatch</label>
      <div className="winner-tile"><span><Battery size={18}/></span><div><strong>{endingCharge===undefined?"—":`${number(endingCharge)} kWh`}</strong><small>End-of-interval battery energy</small></div></div>
    </Card></div><Card title="Grid comparison"><Plot rows={timeline(run,entry)} series={energySeries}/></Card></>;
}
