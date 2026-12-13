"use client";

import { useId, type ReactNode } from "react";
import { Area,CartesianGrid,ComposedChart,Line,ResponsiveContainer,Tooltip,XAxis,YAxis } from "recharts";

export const colors=["#e7bd64","#f7e6c4","#9ba67a","#be8151","#b899c4"];
type Plot=Record<string,string|number|undefined>;
export function Plot({rows,series,yUnit=""}:{rows:Plot[];series:{key:string;label:string;area?:boolean}[];yUnit?:string}){
  const gradient=useId();
  return <div className="plot" aria-label={series.map(x=>x.label).join(", ")} role="img">
    <div className="plot-chart">
    <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={160}>
      <ComposedChart data={rows} margin={{top:10,right:14,left:1,bottom:0}}>
        <defs><linearGradient id={gradient} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#e7bd64" stopOpacity=".34"/>
          <stop offset="100%" stopColor="#e7bd64" stopOpacity=".015"/></linearGradient></defs>
        <CartesianGrid stroke="#3a2b1b" strokeDasharray="3 5" vertical={false}/>
        <XAxis dataKey="hour" tickLine={false} axisLine={false} minTickGap={36} tick={{fill:"#aa9c89",fontSize:11}}/>
        <YAxis width={46} unit={yUnit} tickLine={false} axisLine={false} tick={{fill:"#aa9c89",fontSize:11}}/>
        <Tooltip formatter={(value)=>Number(value).toFixed(2)} contentStyle={{background:"#21170f",border:"1px solid #654b31",borderRadius:8,color:"#f7e6c4"}}/>
        {series.map(({key,label,area},i)=>area
          ?<Area key={key} type="monotone" dataKey={key} name={label} stroke={colors[i]} strokeWidth={2} fill={`url(#${gradient})`} isAnimationActive={false}/>
          :<Line key={key} type="monotone" dataKey={key} name={label} stroke={colors[i]} strokeWidth={2}
            strokeDasharray={i>1?"5 4":undefined} dot={false} isAnimationActive={false}/>)}
      </ComposedChart>
    </ResponsiveContainer>
    </div>
    <div className="chart-key">{series.map((row,i)=><span key={row.key}><i style={{background:colors[i]}}/>{row.label}</span>)}</div>
  </div>;
}

export function Card({title,detail,extra,children}:{title:string;detail?:string;extra?:ReactNode;children:ReactNode}){
  return <section className="card"><div className="card-head"><div><h2>{title}</h2>{detail&&<p>{detail}</p>}</div>{extra}</div>{children}</section>;
}

export function KPI({label,value,unit,detail,icon}:{label:string;value:string;unit?:string;detail?:string;icon?:ReactNode}){
  return <div className="kpi"><div>{label}{icon&&<span>{icon}</span>}</div><strong>{value}{unit&&<small>{unit}</small>}</strong>{detail&&<p>{detail}</p>}</div>;
}
