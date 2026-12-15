"use client";

import { useId, useState, type ReactNode } from "react";
import { Area,CartesianGrid,ComposedChart,Line,ResponsiveContainer,Tooltip,XAxis,YAxis } from "recharts";

export const colors=["var(--series-primary, #e7bd64)","var(--series-secondary, #9fcab4)","var(--series-tertiary, #bdb8b0)","var(--series-baseline, #be8151)","#b899c4"];
type Plot=Record<string,string|number|undefined>;
export function Plot({rows,series,yUnit="",interactive=false}:{rows:Plot[];series:{key:string;label:string;area?:boolean}[];yUnit?:string;interactive?:boolean}){
  const gradient=useId();
  const [hidden,setHidden]=useState<string[]>([]);
  const available=series.map((s,i)=>({...s,i})).filter(s=>!interactive||rows.some(row=>typeof row[s.key]==="number"));
  const selected=available.filter(s=>!hidden.includes(s.key));
  const visible=selected.length?selected:available;
  return <div className="plot" aria-label={visible.map(x=>x.label).join(", ")} role={interactive?"group":"img"}>
    <div className="plot-chart">
    <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={160}>
      <ComposedChart data={rows} margin={{top:10,right:14,left:1,bottom:0}}>
        <defs><linearGradient id={gradient} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={colors[0]} stopOpacity=".33"/>
          <stop offset="100%" stopColor={colors[0]} stopOpacity=".015"/></linearGradient></defs>
        <CartesianGrid stroke="var(--line)" strokeDasharray="3 5" vertical={false}/>
        <XAxis dataKey="hour" tickLine={false} axisLine={false} minTickGap={36} tick={{fill:"var(--muted)",fontSize:11}}/>
        <YAxis width={46} unit={yUnit} tickLine={false} axisLine={false} tick={{fill:"var(--muted)",fontSize:11}}/>
        <Tooltip formatter={(value)=>Number(value).toFixed(2)} contentStyle={{background:"var(--panel2)",border:"1px solid var(--line)",borderRadius:8,color:"var(--light)"}}/>
        {visible.map(({key,label,area,i})=>area
          ?<Area key={key} type="monotone" dataKey={key} name={label} stroke={colors[i]} strokeWidth={2} fill={`url(#${gradient})`} isAnimationActive={false}/>
          :<Line key={key} type="monotone" dataKey={key} name={label} stroke={colors[i]} strokeWidth={2}
            strokeDasharray={i>1?"5 4":undefined} dot={false} isAnimationActive={false}/>)}
      </ComposedChart>
    </ResponsiveContainer>
    </div>
    <div className="chart-key">{available.map(row=>{
      const label=<><i style={{background:colors[row.i]}}/>{row.label}</>;
      if(!interactive)return <span key={row.key}>{label}</span>;
      const pressed=visible.includes(row);
      const locked=pressed&&visible.length===1;
      return <button type="button" key={row.key} aria-pressed={pressed} aria-disabled={locked}
        title={locked?"Keep at least one series visible":(pressed?"Hide ":"Show ")+row.label}
        onClick={()=>{
          if(locked)return;
          const previous=selected.length?hidden:[];
          setHidden(pressed?[...previous,row.key]:previous.filter(key=>key!==row.key));
        }}>{label}</button>;
    })}</div>
  </div>;
}

export function Card({title,detail,extra,className,children}:{title:string;detail?:string;extra?:ReactNode;className?:string;children:ReactNode}){
  return <section className={className?`card ${className}`:"card"}><div className="card-head"><div><h2>{title}</h2>{detail&&<p>{detail}</p>}</div>{extra}</div>{children}</section>;
}

type Trace={label:string;values:(number|undefined)[]};

function Sparkline({label,values}:Trace){
  const gradient=useId();
  const data=values.filter((v):v is number=>typeof v==="number"&&Number.isFinite(v));
  if(data.length<2||data.length!==values.length)return null;
  const min=Math.min(...data),max=Math.max(...data);
  const points=data.map((value,i)=>{
    const x=i*88/(data.length-1);
    const y=max===min?16:27-(value-min)/(max-min)*22;
    return x.toFixed(2)+","+y.toFixed(2);
  }).join(" ");
  return <svg className="metric-trace" viewBox="0 0 88 32" preserveAspectRatio="none" role="img" aria-label={label}>
    <title>{label}</title>
    <defs><linearGradient id={gradient} x1="0" y1="0" x2="0" y2="1">
      <stop stopColor="currentColor" stopOpacity=".38"/><stop offset="1" stopColor="currentColor" stopOpacity="0"/>
    </linearGradient></defs>
    <polygon points={"0,32 "+points+" 88,32"} fill={"url(#"+gradient+")"}/>
    <polyline points={points} vectorEffect="non-scaling-stroke" fill="none" stroke="currentColor" strokeWidth="1.45" strokeLinejoin="round"/>
  </svg>;
}

export function KPI({label,value,unit,detail,icon,change,trace}:{label:string;value:string;unit?:string;detail?:string;icon?:ReactNode;change?:number;trace?:Trace}){
  return <div className="kpi">
    <div>{label}{trace?<Sparkline {...trace}/>:icon&&<span>{icon}</span>}</div>
    <strong>{value}{unit&&<small>{unit}</small>}</strong>
    {change!==undefined&&<span className="kpi-change" data-direction={change===0?"flat":change<0?"down":"up"}>
      {change===0?"0%":`${change<0?"−":"+"}${Math.abs(change)}%`} vs baseline
    </span>}
    {detail&&<p>{detail}</p>}
  </div>;
}
