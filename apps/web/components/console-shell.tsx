"use client";

import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { ArrowUpRight, Boxes, ChevronRight, Gauge, Grid2X2, Menu, PanelLeftClose, PanelsTopLeft, Radio, Zap } from "lucide-react";
import Link from "./site-link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Brand } from "./brand";
import { ConsoleSearch } from "./console-search";
import { browserEdition, networkLabel, request, type State } from "../lib/api";
import { ConsolePage } from "./console-page";
import { groups, route, sections } from "../lib/navigation";

const quickLinks = [
  { href: "/console", title: "Dashboard", icon: Gauge },
  { href: "/console/scenarios", title: "Scenarios", icon: Boxes },
  { href: "/console/twin", title: "Digital twin", icon: Grid2X2 },
  { href: "/console/live", title: "Live", icon: Radio },
];

function Shell({children}:{children:React.ReactNode}){
  const path=usePathname().replace(/\/index\.html$/,"").replace(/\/+$/,"")||"/";
  const [open,setOpen]=useState(false);
  const drawer=useRef<HTMLElement>(null);
  const closeButton=useRef<HTMLButtonElement>(null);
  const openedBy=useRef<HTMLButtonElement>(null);
  const item=sections.find(([key])=>route(key)===path);
  const group=groups.find(group=>group.items.some(([id])=>id===item?.[0]));
  const network=useQuery({queryKey:["network"],queryFn:({signal})=>request<State>("/api/v1/network/status",{},signal),
    staleTime:45000,retry:false,enabled:item?.[0]!=="live"});
  const mode=item?.[0]==="live"?"Testnet 721":network.isPending?"Connecting":networkLabel(network.data,network.isError);

  useEffect(()=>{
    try{
      const theme=localStorage.getItem("gridflex-theme");
      if(theme==="light"||theme==="dark")document.documentElement.dataset.theme=theme;
    }catch{/* Keep the default when storage is unavailable. */}
  },[]);

  useEffect(()=>{
    if(!browserEdition||!item)return;
    document.title=item[1]+" · GridFlex";
    if(location.hash==="#registration")document.getElementById("registration")?.scrollIntoView();
  },[path,item]);

  useEffect(()=>{
    if(!open)return;
    const media=matchMedia("(max-width: 860px), (max-width: 1024px) and (max-height: 500px) and (pointer: coarse)");
    const overflow=document.body.style.overflow;
    const trigger=openedBy.current;
    document.body.style.overflow="hidden";
    const focusFrame=requestAnimationFrame(()=>closeButton.current?.focus({preventScroll:true}));
    function onResize(event:MediaQueryListEvent){if(!event.matches)setOpen(false);}
    function onKey(event:KeyboardEvent){
      if(event.key==="Escape"){event.preventDefault();setOpen(false);return;}
      if(event.key!=="Tab")return;
      const targets=drawer.current?.querySelectorAll<HTMLElement>("a[href],button");
      if(!targets?.length)return;
      const first=targets[0],last=targets[targets.length-1];
      if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus();}
      else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}
    }
    media.addEventListener("change",onResize);
    document.addEventListener("keydown",onKey);
    return ()=>{
      media.removeEventListener("change",onResize);
      document.removeEventListener("keydown",onKey);
      document.body.style.overflow=overflow;
      cancelAnimationFrame(focusFrame);
      trigger?.focus({preventScroll:true});
    };
  },[open]);

  function showMenu(event:React.MouseEvent<HTMLButtonElement>){
    openedBy.current=event.currentTarget;
    setOpen(true);
  }

  return <div className="console-frame">
    <aside ref={drawer} id="console-navigation" className={`side ${open?"side-open":""}`}
      role={open?"dialog":undefined} aria-modal={open?true:undefined} aria-label={open?"Workspace menu":undefined}>
      <div className="side-logo"><Brand/><button ref={closeButton} aria-label="Close navigation" className="mobile-menu" onClick={()=>setOpen(false)}><PanelLeftClose size={20}/></button></div>
      <Link href="/console/workspace" className="side-project" onClick={()=>setOpen(false)}>
        <span className="project-icon"><Zap size={16}/></span><span><strong>GridFlex workspace</strong><small>Cloud &amp; saved scenarios</small></span><ArrowUpRight size={13}/>
      </Link>
      <nav aria-label="Console navigation">
        {groups.map(group=><div className="nav-group" key={group.name}><span>{group.name}</span>
          {group.items.map(([id,label,Icon])=><Link href={route(id)} key={id} className={route(id)===path?"current":""}
            aria-current={route(id)===path?"page":undefined} onClick={()=>setOpen(false)}><Icon size={16}/>{label}</Link>)}</div>)}
      </nav>
      <Link href="/" className="site-back" onClick={()=>setOpen(false)}>Product site <ArrowUpRight size={15}/></Link>
    </aside>
    {open&&<button className="side-overlay" onClick={()=>setOpen(false)} tabIndex={-1} aria-label="Close navigation overlay"/>}
    <div className="console-main" inert={open}>
      <header className="console-head"><div>
        <button className="mobile-menu" aria-label="Open navigation" aria-controls="console-navigation"
          aria-expanded={open} onClick={showMenu}><Menu size={21}/></button>
        <PanelsTopLeft className="workspace-crumb" size={16} aria-hidden/>
        <span className="workspace-crumb">{group?.name??"Workspace"}</span>
        <ChevronRight className="workspace-crumb" size={13} aria-hidden/>
        <strong>{item?.[1]??"Console"}</strong></div>
        <div className="console-toolbar"><ConsoleSearch disabled={open}/>
          <Link href="/console/network" className="mode"><Radio size={13}/> {mode}</Link>
        </div>
      </header>
      <main className="work-area">{browserEdition&&item?<ConsolePage key={item[0]} section={item[0]}/>:children}</main>
      <nav className="mobile-dock" aria-label="Quick navigation">
        {quickLinks.map(({href,title,icon:Icon})=><Link href={href} key={href} aria-current={path===href?"page":undefined}>
          <Icon size={20}/><span>{title}</span></Link>)}
        <button onClick={showMenu} aria-expanded={open} aria-controls="console-navigation">
          <Menu size={20}/><span>More</span></button>
      </nav>
    </div>
  </div>;
}

export function ConsoleShell({children}:{children:React.ReactNode}){
  const [client]=useState(()=>new QueryClient({defaultOptions:{queries:{retry:false,refetchOnWindowFocus:false,staleTime:30000}}}));
  return <QueryClientProvider client={client}><Shell>{children}</Shell></QueryClientProvider>;
}
