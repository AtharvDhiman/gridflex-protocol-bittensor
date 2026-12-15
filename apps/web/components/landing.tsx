"use client";

import Link from "./site-link";
import { ArrowDown, ArrowRight, BatteryCharging, CirclePlus, Cpu, Gauge, ShieldCheck, Sun, Zap } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Brand } from "./brand";
import { DispatchSignal } from "./dispatch-signal";
import { createFibres } from "../lib/fibres";
import { fade, storyTime } from "../lib/story";
import { createFibreFallback } from "../lib/fibre-fallback";
import { asset, money, number, type Run } from "../lib/api";

const stats = [
  {icon:Zap,label:"Energy balance",value:"kW",detail:"Dispatch at every interval"},
  {icon:BatteryCharging,label:"Battery storage",value:"kWh",detail:"Verified state of charge"},
  {icon:Gauge,label:"Peak load",value:"kW",detail:"Grid capacity and demand"},
  {icon:ShieldCheck,label:"Validator reward",value:"0–1",detail:"Feasibility-gated scoring"},
];

function storyScrollLength(){
  const documentScroller=document.scrollingElement;
  return Math.max(1,(documentScroller?.scrollHeight??innerHeight)-(documentScroller?.clientHeight??innerHeight));
}

export function Landing() {
  const [demo,setDemo]=useState<Run>();
  useEffect(()=>{const controller=new AbortController();void asset<Run>("/demo.json",controller.signal).then(setDemo).catch(()=>{});return ()=>controller.abort();},[]);
  const winner=demo?.miners.find(x=>x.name===demo.winner);
  const measured=winner?[{label:"Operating cost",value:money(winner.report.cost),detail:"Verified scenario cost"},{label:"Battery storage",value:number(winner.report.soc.at(-1)??0)+" kWh",detail:"Verified terminal charge"},{label:"Peak grid import",value:number(winner.report.peak)+" kW",detail:"Maximum interval import"},{label:"Validator reward",value:number(winner.reward,3),detail:winner.name}]:undefined;
  const canvas=useRef<HTMLCanvasElement>(null);
  const backup=useRef<HTMLCanvasElement>(null);
  const panels=useRef<(HTMLElement|null)[]>([]);
  const readout=useRef<HTMLDivElement>(null);
  const chapters=useRef<HTMLElement>(null);
  const scrollControl=useRef<HTMLButtonElement>(null);
  useEffect(()=>{
    const media=matchMedia("(prefers-reduced-motion: reduce)");
    let engine:ReturnType<typeof createFibres>;
    try{if(canvas.current)engine=createFibres(canvas.current);}catch(error){console.warn("Fibre renderer unavailable",error);}
    let travel=storyScrollLength();
    let previous=performance.now(),smoothed=scrollY/travel*18,frame=0,lastPaint=0,lastT=-1,lastChapter=-1;
    function resize(){travel=storyScrollLength();lastT=-1;}
    window.addEventListener("resize",resize);
    const start=previous;
    const fallback=backup.current?createFibreFallback(backup.current):undefined;
    const gl=canvas.current?.getContext("webgl2");
    const words=Array.from(document.querySelectorAll<HTMLElement>("[data-scramble]"))
      .map(element=>({element,word:element.textContent??"",start:-1}));
    const paint=(now:number)=>{
      const target=Math.max(0,Math.min(18,scrollY/travel*18));
      const dt=Math.min(100,now-previous);
      smoothed=media.matches?target:target+(smoothed-target)*Math.exp(-dt/150);
      previous=now;
      const t=storyTime(smoothed),seconds=(now-start)/1000;
      const opacity=[1-fade(t,3.6,3.95),fade(t,4.75,5.15)*(1-fade(t,7,7.9)),
        fade(t,13.95,14.37)*(1-fade(t,15.75,16.45)),fade(t,19.3,20.55)];
      const rise=fade(t,19.3,22.6);
      if(Math.abs(lastT-t)>.0001||lastT<0){
        panels.current.forEach((panel,i)=>{
          if(!panel)return;
          const visible=opacity[i]>.08;
          panel.inert=!visible;
          panel.style.opacity=String(opacity[i]);
          panel.style.visibility=visible?"visible":"hidden";
          const slide=[fade(t,3.6,3.95),fade(t,7,7.9),fade(t,15.75,16.45)][i]??0;
          panel.style.transform=media.matches?"":i===3
            ? `perspective(1400px) translateY(${(1-rise)*62}vh) rotateX(${(1-rise)*48}deg)`
            : `translateY(${-slide*(i===0?71:18)}vh)`;
        });
        if(scrollControl.current){scrollControl.current.style.opacity=String(1-fade(t,3.45,3.9));scrollControl.current.inert=t>3.85;}
        if(readout.current){
          const visible=opacity[0]>.08;
          readout.current.inert=!visible;
          readout.current.style.opacity=String(opacity[0]);
          readout.current.style.visibility=visible?"visible":"hidden";
        }
        const chapter=t<3.95?0:t<10?1:t<18?2:3;
        if(chapter!==lastChapter){
          chapters.current?.querySelectorAll("button").forEach((button,index)=>{
            if(chapter===index)button.setAttribute("aria-current","step");
            else button.removeAttribute("aria-current");
          });
          lastChapter=chapter;
        }
      }
      for(const row of words){
        const i=Number(row.element.dataset.scramble);
        const active=i===0?seconds>.13:i===1?t>4.75&&t<7.9:t>13.95&&t<16.45;
        if(!active){row.start=-1;continue;}
        if(row.start<0)row.start=now;
        const chars=media.matches?row.word.length:Math.floor((now-row.start)/27);
        const value=Array.from(row.word,(letter,j)=>j<chars||letter.trim()===""?letter:"FLEXGRID"[Math.floor((j*3+now/65)%8)]).join("");
        if(row.element.textContent!==value)row.element.textContent=value;
      }
      if(now-lastPaint>(innerWidth<850?32:22)&&(!media.matches||Math.abs(lastT-t)>.0001||lastPaint===0)){
        if(engine&&gl&&!gl.isContextLost()){engine.paint(t,seconds,media.matches);if(backup.current)backup.current.hidden=true;}
        else {if(backup.current)backup.current.hidden=false;fallback?.(t,seconds,media.matches);}
        lastPaint=now;
      }
      lastT=t;
      frame=requestAnimationFrame(paint);
    };
    frame=requestAnimationFrame(paint);
    return ()=>{cancelAnimationFrame(frame);window.removeEventListener("resize",resize);engine?.destroy();};
  },[]);
  function go(units:number){
    scrollTo({top:units/18*storyScrollLength(),behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"instant":"smooth"});
  }
  return <>
    <div className="story-track" aria-hidden="true"/>
    <main className="story-stage" id="stage">
      <canvas ref={canvas} className="fibre-canvas" aria-hidden="true"/>
      <canvas ref={backup} className="fibre-canvas" aria-hidden="true" hidden/>
      <div className="stage-shade" aria-hidden="true"/>
      <header className="story-nav"><Brand/><nav aria-label="Main">
        <button onClick={()=>go(2)}>Platform</button><button onClick={()=>go(10.5)}>Solution <span>+</span></button>
        <Link href="/console/benchmarks">Benchmarks</Link><Link href="/console/network">Network</Link>
        <Link className="story-live-link" href="/console/live">Live leaderboard</Link>
      </nav><Link href="/console" className="pill subdued">Open console <ArrowRight size={14}/></Link></header>
      <section className="story-copy hero-copy" ref={el=>{panels.current[0]=el;}}>
        <div className="eyebrow"><span aria-hidden="true"/>Grid intelligence</div>
        <h1 aria-label="Next-generation energy networks"><span data-scramble="0" aria-hidden="true">Next-generation</span><br/><span className="hero-accent" data-scramble="0" aria-hidden="true">energy networks.</span></h1>
        <p>Competing algorithms find better ways to route and store power. Independent validators check every dispatch against the physics of the grid.</p>
        <div className="hero-actions"><Link href="/console" className="pill primary">Launch GridFlex <CirclePlus size={24}/></Link>
          <button className="pill subdued" onClick={()=>go(18)}>View platform <ArrowRight size={15}/></button></div>
      </section>
      <div className="hero-readout" ref={readout}>
        {demo&&winner&&<DispatchSignal run={demo} entry={winner} source="Recorded simulation"/>}
      </div>
      <section className="story-copy platform-copy" ref={el=>{panels.current[1]=el;}}>
        <div className="eyebrow"><span aria-hidden="true"/>About the platform</div>
        <h2 aria-label="One platform. A more flexible grid."><span data-scramble="1" aria-hidden="true">One platform.</span><br/><span data-scramble="1" aria-hidden="true">A more flexible grid.</span></h2>
        <p>Coordinate generation, storage and demand. Run the same scenario across competing strategies, then see exactly where each one saves energy or fails a check.</p>
      </section>
      <section className="story-copy solution-copy" ref={el=>{panels.current[2]=el;}}>
        <div className="eyebrow"><span aria-hidden="true"/>The solution</div>
        <h2 aria-label="Every watt optimized. Every decision verified."><span data-scramble="2" aria-hidden="true">Every watt optimized.</span><br/><span data-scramble="2" aria-hidden="true">Every decision verified.</span></h2>
      </section>
      <section className="story-overview" ref={el=>{panels.current[3]=el;}}>
        <aside><Brand/><Link href="/console" className="active"><Gauge size={17}/> Dashboard</Link>
          <Link href="/console/scenarios"><Sun size={17}/> Scenarios</Link><Link href="/console/arena"><Cpu size={17}/> Miner arena</Link>
          <Link href="/console/validators"><ShieldCheck size={17}/> Validators</Link></aside>
        <div className="preview-body"><div className="preview-head">
          <div><div className="eyebrow"><span/>{winner?"Recorded simulation":"Product overview"}</div><h2>Energy Command Center</h2></div>
          <Link href="/console" className="pill gold">Open console <ArrowRight size={15}/></Link></div>
          <div className="preview-stats">{stats.map(({icon:Icon,label,value,detail},i)=><div key={label}>
            <span><Icon size={16}/>{measured?.[i].label??label}</span><strong>{measured?.[i].value??value}</strong><small>{measured?.[i].detail??detail}</small></div>)}</div>
          <div className="preview-links">
            <Link href="/console/twin"><Sun/><div><b>Digital twin</b><small>Play back verified dispatch</small></div><ArrowRight size={16}/></Link>
            <Link href="/console/benchmarks"><Gauge/><div><b>Benchmark lab</b><small>Compare recorded strategies</small></div><ArrowRight size={16}/></Link>
            <Link href="/console/attack"><ShieldCheck/><div><b>Attack lab</b><small>Test feasibility gates</small></div><ArrowRight size={16}/></Link>
          </div></div>
      </section>
      <button ref={scrollControl} onClick={()=>go(2)} className="story-scroll"><span><ArrowDown size={16}/></span>Explore the platform</button>
      <nav className="story-chapters" aria-label="Story chapters" ref={chapters}>
        <button onClick={()=>go(0)}>Intro</button>
        <button onClick={()=>go(2)}>Coordination</button>
        <button onClick={()=>go(10.5)}>Verification</button>
        <button onClick={()=>go(18)}>Preview</button>
      </nav>
    </main>
  </>;
}
