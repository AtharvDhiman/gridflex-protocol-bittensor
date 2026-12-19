import { Activity, BatteryCharging, Boxes, Calculator, ChartNoAxesCombined, CircleDollarSign, Code2,
  Cpu, Database, FlaskConical, Gauge, Grid2X2, Landmark, PlugZap, Radar, Radio, Settings, ShieldCheck, Sun, TriangleAlert } from "lucide-react";
export const groups=[
  {name:"Operations",items:[
    ["overview","Command center",Gauge],["twin","Digital twin",Grid2X2],["scenarios","Scenario studio",Boxes],
    ["workspace","Enterprise workspace",Landmark],["health","System health",Activity],
  ]},
  {name:"Intelligence",items:[
    ["forecast","Energy forecasting",Radar],["battery","Battery intelligence",BatteryCharging],
    ["ev","EV intelligence",PlugZap],["blackout","Blackout simulator",TriangleAlert],
    ["carbon","Carbon intelligence",Sun],["models","Model registry",Database],
  ]},
  {name:"Subnet",items:[
    ["live","Live leaderboard",Radio],["evidence","Evidence lab",Activity],
    ["arena","AI miner arena",Cpu],["validators","Validator center",ShieldCheck],["incentives","Incentive explorer",CircleDollarSign],
    ["network","Blockchain explorer",Grid2X2],["attack","Attack lab",FlaskConical],["benchmarks","Benchmark lab",ChartNoAxesCombined],
  ]},
  {name:"Resources",items:[
    ["economics","Economic simulator",Landmark],["roi","ROI calculator",Calculator],
    ["developers","Developer portal",Code2],["settings","Settings",Settings],
  ]},
] as const;
export type Section=(typeof groups)[number]["items"][number][0];
export const sections=groups.flatMap(group=>Array.from(group.items as readonly (readonly [Section,string,typeof Gauge])[]));
export const route=(section:Section)=>section==="overview"?"/console":`/console/${section}`;
