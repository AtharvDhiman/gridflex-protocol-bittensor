"use client";

import Link from "./site-link";
import { Activity, ArrowDown, ArrowRight, ArrowUp, ArrowUpRight, BatteryCharging, Cpu, Gauge, Menu, Pause, Play, PlugZap, Radio, ShieldCheck, Sun, X, Zap } from "lucide-react";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Brand } from "./brand";
import { createEnergyGlobe } from "../lib/energy-globe";
import { createFibreScene } from "../lib/fibre-scene";
import { fade, storyTime } from "../lib/story";
import { asset, money, number, type Run } from "../lib/api";

const stats = [
  {icon:Zap,label:"Energy balance",value:"kW",detail:"Dispatch at every interval"},
  {icon:BatteryCharging,label:"Battery storage",value:"kWh",detail:"Verified state of charge"},
  {icon:Gauge,label:"Peak load",value:"kW",detail:"Grid capacity and demand"},
  {icon:ShieldCheck,label:"Validator reward",value:"0–1",detail:"Feasibility-gated scoring"},
];

const destinations=[0,2,10.5,18];
const filmUrl="/gridflex-testnet-721.mp4";
const subscribeToMount=()=>()=>{};
const mounted=()=>true;
const prerendered=()=>false;

function WatchDemo({onPlay}:{onPlay:()=>void}){
  // A plain media link works on the very first paint, before React can
  // handle a click. Upgrade to the in-page player once connected.
  const interactive=useSyncExternalStore(subscribeToMount,mounted,prerendered);
  const label=<><Play size={15} fill="currentColor"/>Watch demo</>;
  return interactive
    ? <button className="pill subdued" onClick={onPlay} aria-haspopup="dialog">{label}</button>
    : <a className="pill subdued" href={filmUrl}>{label}</a>;
}

function storyScrollLength(){
  const documentScroller=document.scrollingElement;
  return Math.max(1,(documentScroller?.scrollHeight??innerHeight)-(documentScroller?.clientHeight??innerHeight));
}

export function Landing() {
  const [demo,setDemo]=useState<Run>();
  const film=useRef<HTMLDialogElement>(null);
  const player=useRef<HTMLVideoElement>(null);
  function playFilm(){
    const video=player.current;
    if(!video||!film.current)return;
    film.current.showModal();
    if(!video.src){
      video.poster="/gridflex-cover.jpg";
      video.src=filmUrl;
    }
    // Native controls remain available if the browser blocks playback.
    void video.play().catch(()=>{});
  }
  const track=useRef<HTMLDivElement>(null);
  useEffect(()=>{const controller=new AbortController();void asset<Run>("/demo.json",controller.signal).then(setDemo).catch(()=>{});return ()=>controller.abort();},[]);
  const winner=demo?.miners.find(x=>x.name===demo.winner);
  const measured=winner?[{label:"Operating cost",value:money(winner.report.cost),detail:"Verified scenario cost"},{label:"Battery storage",value:number(winner.report.soc.at(-1)??0)+" kWh",detail:"Verified terminal charge"},{label:"Peak grid import",value:number(winner.report.peak)+" kW",detail:"Maximum interval import"},{label:"Validator reward",value:number(winner.reward,3),detail:winner.name}]:undefined;
  const backup=useRef<HTMLCanvasElement>(null);
  const panels=useRef<(HTMLElement|null)[]>([]);
  const readout=useRef<HTMLDivElement>(null);
  const orbitLinks=useRef<HTMLDivElement>(null);
  const [chapter,setChapter]=useState(0);
  const fibres=useRef<HTMLDivElement>(null);
  const globe=useRef<HTMLCanvasElement>(null);
  const menuButton=useRef<HTMLButtonElement>(null);
  const header=useRef<HTMLElement>(null);
  const [menu,setMenu]=useState(false);
  const [paused,setPaused]=useState(false);
  const stopped=useRef(false);
  const wake=useRef<()=>void>(()=>{});
  const destination=useRef<number|null>(null);
  function toggleAnimation(value:boolean) {
    stopped.current=value;
    setPaused(value);
    wake.current();
  }
  useEffect(()=>{
    if(!menu)return;
    function dismiss(event:Event){
      if(event.target instanceof Node&&!header.current?.contains(event.target))setMenu(false);
    }
    function escape(event:KeyboardEvent){
      if(event.key==="Escape"){setMenu(false);menuButton.current?.focus();}
    }
    document.addEventListener("pointerdown",dismiss);
    document.addEventListener("focusin",dismiss);
    document.addEventListener("keydown",escape);
    return ()=>{
      document.removeEventListener("pointerdown",dismiss);
      document.removeEventListener("focusin",dismiss);
      document.removeEventListener("keydown",escape);
    };
  },[menu]);
  useEffect(()=>{
    const media=matchMedia("(prefers-reduced-motion: reduce)");
    const syncMotion=()=>toggleAnimation(media.matches);
    syncMotion();
    media.addEventListener("change",syncMotion);
    const sphere=globe.current?createEnergyGlobe(globe.current):undefined;
    const scene=backup.current?createFibreScene(backup.current):undefined;
    const links=orbitLinks.current;
    let pointerX=0,pointerY=0,x=0,y=0,seconds=0,spin=0;
    let travel=storyScrollLength(),width=innerWidth,reflow=0;
    let previous=performance.now(),smoothed=scrollY/travel*18,frame=0,lastT=-1,lastChapter=-1;
    const states=[-1,-1,-1,-1];
    function move(event:PointerEvent){
      if(event.pointerType==="touch"||!event.isPrimary||stopped.current)return;
      pointerX=event.clientX/innerWidth-.5;
      pointerY=event.clientY/innerHeight-.5;
    }
    function resetRotation(){
      pointerX=0;pointerY=0;
    }
    function easeRotation(dt:number){
      if(x===pointerX&&y===pointerY)return;
      const follow=1-Math.exp(-dt/105);
      x=Math.abs(pointerX-x)<.0002?pointerX:x+(pointerX-x)*follow;
      y=Math.abs(pointerY-y)<.0002?pointerY:y+(pointerY-y)*follow;
    }
    function requestPaint(){
      if(!frame&&!document.hidden)frame=requestAnimationFrame(paint);
    }
    function cancelJump(){destination.current=null;}
    function visibility(){
      if(document.hidden){
        resetRotation();
        cancelAnimationFrame(frame);frame=0;
      }else{
        previous=performance.now();lastT=-1;requestPaint();
      }
    }
    // Recalculate svh after rotation. Toolbar resizing mustn't starve the
    // animation loop or cancel a native touch gesture.
    function resize(){
      reflow=width!==innerWidth?2:1;
      requestPaint();
    }
    const observer=new ResizeObserver(resize);
    if(track.current)observer.observe(track.current);
    function syncViewport(){
      const next=storyScrollLength();
      if(next!==travel&&(width!==innerWidth||Math.abs(next-travel)>travel*.15)){
        scrollTo({top:smoothed/18*next,behavior:"instant"});
      }
      travel=next;width=innerWidth;lastT=-1;
      scene?.resize();
    }
    function updatePanels(t:number){
      const slide=[fade(t,3.46,4.12),fade(t,8.8,10),fade(t,16.9,18.1)];
      const opacity=[1-slide[0],fade(t,4.25,5.15)*(1-slide[1]),
        fade(t,12.6,14.1)*(1-slide[2]),fade(t,19.3,20.55)];
      const rise=fade(t,19.3,22.6);
      panels.current.forEach((panel,i)=>{
        if(!panel)return;
        const alpha=opacity[i];
        const movingPreview=i===3&&alpha>0;
        if(lastT>=0&&states[i]===alpha&&!movingPreview)return;
        states[i]=alpha;
        const visible=alpha>.001;
        panel.inert=alpha<.15;
        panel.style.opacity=String(alpha);
        panel.style.visibility=visible?"visible":"hidden";
        panel.style.transform=stopped.current?"":i===3
          ? `perspective(1400px) translateY(${(1-rise)*62}vh) rotateX(${(1-rise)*48}deg)`
          : `translateY(${-slide[i]*9}vh)`;
        if(i===0&&readout.current){
          readout.current.inert=panel.inert;
          readout.current.style.opacity=panel.style.opacity;
          readout.current.style.visibility=panel.style.visibility;
        }
      });
      if(fibres.current)fibres.current.style.opacity=String(fade(t,3.34,4.12));
      const current=t<4.12?0:t<10?1:t<18?2:3;
      if(current!==lastChapter){
        lastChapter=current;
        setChapter(current);
      }
    }
    function paint(now:number){
      frame=0;
      if(film.current?.open)return;
      if(reflow>0&&--reflow===0)syncViewport();
      const target=Math.max(0,Math.min(18,scrollY/travel*18));
      const dt=Math.max(0,Math.min(50,now-previous));
      previous=now;
      if(!reflow){
        // Chapter links already use smooth native scrolling. Only ease raw
        // wheel deltas so a navigation doesn't have a second trailing glide.
        const goal=destination.current;
        const lag=smoothed-target;
        smoothed=stopped.current||goal!==null||Math.abs(lag)<.001?target:target+lag*Math.exp(-dt/68);
        if(goal!==null&&Math.abs(scrollY-goal)<1)cancelJump();
      }
      const t=storyTime(smoothed);
      if(!stopped.current){
        seconds+=dt/1000;
        // Only the links accept pointer events. Hold their targets steady
        // while the pointer or keyboard is on one, without stopping the light.
        if(t<4.12&&!links?.matches(":hover, :focus-within")){
          easeRotation(dt);
          spin+=dt*.000029;
        }
      }
      if(t!==lastT)updatePanels(t);
      if(t<4.12){
        const tilt=y*.44;
        const rotation=spin+x*1.8+tilt;
        sphere?.paint(seconds,rotation,tilt);
        links?.style.setProperty("--spin",rotation+"rad");
      }
      if(t>3.34)scene?.paint(t,seconds,stopped.current);
      lastT=t;
      // Follow the display refresh rate. Idle, reduced-motion and hidden
      // scenes sleep until input arrives, without advancing the animation clock.
      if(reflow||smoothed!==target||(!stopped.current&&t<13.7))requestPaint();
    }
    wake.current=()=>{previous=performance.now();lastT=-1;requestPaint();};
    window.addEventListener("pointermove",move,{passive:true});
    document.documentElement.addEventListener("pointerleave",resetRotation);
    window.addEventListener("blur",resetRotation);
    window.addEventListener("resize",resize);
    window.addEventListener("scroll",requestPaint,{passive:true});
    window.addEventListener("wheel",cancelJump,{passive:true});
    window.addEventListener("touchstart",cancelJump,{passive:true});
    window.addEventListener("scrollend",cancelJump);
    document.addEventListener("visibilitychange",visibility);
    requestPaint();
    return ()=>{
      cancelAnimationFrame(frame);
      window.removeEventListener("resize",resize);
      window.removeEventListener("scroll",requestPaint);
      window.removeEventListener("wheel",cancelJump);
      window.removeEventListener("touchstart",cancelJump);
      window.removeEventListener("scrollend",cancelJump);
      window.removeEventListener("pointermove",move);
      document.documentElement.removeEventListener("pointerleave",resetRotation);
      window.removeEventListener("blur",resetRotation);
      document.removeEventListener("visibilitychange",visibility);
      observer.disconnect();
      media.removeEventListener("change",syncMotion);
      wake.current=()=>{};
      sphere?.destroy();scene?.destroy();
    };
  },[]);
  function go(units:number){
    setMenu(false);
    const top=units/18*storyScrollLength();
    destination.current=stopped.current?null:top;
    scrollTo({top,behavior:stopped.current?"instant":"smooth"});
  }
  return <>
    <div className="story-track" ref={track} aria-hidden="true"/>
    <main className="story-stage" id="stage">
      <div className="fibre-scene" ref={fibres} aria-hidden="true">
        <canvas ref={backup} className="fibre-canvas"/>
        <div className="stage-shade"/>
      </div>
      <header className="story-nav" ref={header}>
        <Brand/>
        <button type="button" ref={menuButton} aria-label={menu?"Close menu":"Open menu"} aria-expanded={menu}
          aria-controls="story-navigation" className="story-menu" onClick={()=>setMenu(!menu)}>
          {menu?<X size={21}/>:<Menu size={21}/>}
        </button>
        <nav id="story-navigation" aria-label="Main" data-expanded={menu}>
          <button onClick={()=>go(2)}>Platform</button>
          <button onClick={()=>go(10.5)}>Solution</button>
          <Link href="/console/benchmarks">Benchmarks</Link>
          <Link href="/console/network">Network</Link>
          <Link className="leaderboard-link" href="/console/live"><Radio size={16}/>Live leaderboard</Link>
        </nav>
        <Link href="/console/live" className="compact-live" aria-label="Live leaderboard"><Radio size={17}/><span>Live</span></Link>
        <Link href="/console" className="pill subdued">Open console <ArrowUpRight size={16}/></Link>
      </header>
      <section className="story-copy hero-copy" ref={el=>{panels.current[0]=el;}}>
        <div className="eyebrow"><Activity size={18} aria-hidden="true"/>Decentralized grid intelligence</div>
        <h1 aria-label="Next-generation energy networks"><span aria-hidden="true">Next-generation</span><br/><span className="hero-accent" aria-hidden="true">energy networks.</span></h1>
        <p>AI miners compete to route and store power. Independent validators check each plan against the physical limits of the grid.</p>
        <div className="hero-actions"><Link href="/console" className="pill primary">Launch GridFlex <ArrowUpRight size={19}/></Link>
          <WatchDemo onPlay={playFilm}/></div>
      </section>
      <div className="orbital-scene" ref={readout}>
        <canvas className="orbit-canvas" aria-hidden="true" ref={globe}/>
        <svg viewBox="-325 -325 650 650" className="orbit-scale" aria-hidden="true" fill="none" stroke="currentColor">
          <circle r="304" strokeOpacity=".25"/>
          <circle r="296" strokeDasharray="1 6.75" strokeWidth="5" strokeOpacity=".45"/>
          <circle r="296" strokeDasharray="1.5 76" strokeWidth="12"/>
          <path d="M-315 0h22M315 0h-22M0-315v22M0 315v-22"/>
          <circle r="268" strokeDasharray="120 50 2 10 9 18" strokeOpacity=".32"/>
        </svg>
        <div className="orbit-links" ref={orbitLinks}>
          <Link href="/console/forecast" aria-label="Solar energy forecasting" className="energy-node solar-node"><Sun/><span>Solar</span></Link>
          <Link href="/console/battery" aria-label="Battery intelligence" className="energy-node battery-node"><BatteryCharging/><span>Storage</span></Link>
          <Link href="/console/ev" aria-label="EV intelligence" className="energy-node ev-node"><PlugZap/><span>EV</span></Link>
        </div>
      </div>
      <section className="story-copy platform-copy" ref={el=>{panels.current[1]=el;}}>
        <div className="eyebrow"><span aria-hidden="true"/>About the platform</div>
        <h2 aria-label="One platform. A more flexible grid."><span aria-hidden="true">One platform.</span><br/><span aria-hidden="true">A more flexible grid.</span></h2>
        <p>Coordinate generation, storage and demand. Run the same scenario across competing strategies, then see exactly where each one saves energy or fails a check.</p>
      </section>
      <section className="story-copy solution-copy" ref={el=>{panels.current[2]=el;}}>
        <div className="eyebrow"><span aria-hidden="true"/>The solution</div>
        <h2 aria-label="Every watt optimized. Every decision verified."><span aria-hidden="true">Every watt optimized.</span><br/><span aria-hidden="true">Every decision verified.</span></h2>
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
      <footer className="story-controls">
        <button onClick={()=>go(destinations[(chapter+1)%4])} className="story-scroll">
          {chapter===3?<><ArrowUp size={16}/>Back to top</>:<><ArrowDown size={16}/>{chapter===0?"Scroll to explore":"Next chapter"}</>}
        </button>
        <nav className="story-chapters" aria-label="Story chapters">
          {["Intro","Coordination","Verification","Preview"].map((label,i)=>
            <button key={label} aria-label={label} aria-current={chapter===i?"step":undefined} onClick={()=>go(destinations[i])}>
              <span aria-hidden="true">0{i+1}</span><span>{label}</span>
            </button>)}
        </nav>
        <div className="story-network">
          <Link href="/console/network">Bittensor testnet <span>721</span><ArrowUpRight size={14}/></Link>
          <button onClick={()=>toggleAnimation(!paused)} aria-label={paused?"Play animation":"Pause animation"}>
            {paused?<Play size={14} fill="currentColor"/>:<Pause size={14} fill="currentColor"/>}
          </button>
        </div>
      </footer>
    </main>
    <dialog ref={film} className="showcase-player" aria-labelledby="showcase-title"
      onClick={event=>{if(event.target===event.currentTarget)film.current?.close();}}
      onClose={()=>{player.current?.pause();wake.current();}}>
      <div className="showcase-toolbar">
        <h2 id="showcase-title">GridFlex Protocol <span>2:43</span></h2>
        <button type="button" aria-label="Close video" onClick={()=>film.current?.close()}><X size={20}/></button>
      </div>
      <video controls playsInline preload="none" ref={player} aria-label="GridFlex narrated showcase">
        <track kind="captions" src="/gridflex.en.vtt" srcLang="en" label="English"/>
      </video>
      <a href={filmUrl} target="_blank" rel="noopener">Open full HD video <ArrowUpRight size={14}/></a>
    </dialog>
  </>;
}
