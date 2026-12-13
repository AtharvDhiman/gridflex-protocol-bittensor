"use client";

import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { ArrowUpRight, PanelLeftClose, PanelLeftOpen, Radio, Zap } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Brand } from "./brand";
import { request, type State } from "../lib/api";
import { groups, route, sections } from "../lib/navigation";

function Shell({children}:{children:React.ReactNode}){
  const path=usePathname();
  const [open,setOpen]=useState(false);
  const item=sections.find(([key])=>route(key)===path);
  const network=useQuery({queryKey:["network"],queryFn:({signal})=>request<State>("/api/v1/network/status",{},signal),
    staleTime:45000,retry:false});
  const mode=network.data?.mode??"public-demo";
  return <div className="console-frame">
    <aside id="console-navigation" className={`side ${open?"side-open":""}`}>
      <div className="side-logo"><Brand/><button aria-label="Close navigation" className="mobile-menu" onClick={()=>setOpen(false)}><PanelLeftClose size={20}/></button></div>
      <Link href="/console/scenarios" className="side-project" onClick={()=>setOpen(false)}>
        <span className="project-icon"><Zap size={16}/></span><span><strong>GridFlex workspace</strong><small>Energy intelligence</small></span><ArrowUpRight size={13}/>
      </Link>
      <nav aria-label="Console navigation">
        {groups.map(group=><div className="nav-group" key={group.name}><span>{group.name}</span>
          {group.items.map(([id,label,Icon])=><Link href={route(id)} key={id} className={route(id)===path?"current":""}
            aria-current={route(id)===path?"page":undefined} onClick={()=>setOpen(false)}><Icon size={16}/>{label}</Link>)}</div>)}
      </nav>
      <Link href="/" className="site-back">Product site <ArrowUpRight size={15}/></Link>
    </aside>
    {open&&<button className="side-overlay" onClick={()=>setOpen(false)} aria-label="Close navigation overlay"/>}
    <div className="console-main">
      <header className="console-head"><div><button className="mobile-menu" aria-label="Open navigation" aria-controls="console-navigation"
        aria-expanded={open} onClick={()=>setOpen(true)}><PanelLeftOpen size={21}/></button><span>Workspace</span><i>/</i><strong>{item?.[1]??"Console"}</strong></div>
        <Link href="/console/network" className="mode"><Radio size={13}/> {mode==="simulation"?"Simulation":mode==="localnet"?"Localnet":
          mode==="public-testnet"?"Public testnet":"Public demo"}</Link>
      </header>
      <main className="work-area">{children}</main>
    </div>
  </div>;
}

export function ConsoleShell({children}:{children:React.ReactNode}){
  const [client]=useState(()=>new QueryClient({defaultOptions:{queries:{retry:false,refetchOnWindowFocus:false,staleTime:30000}}}));
  return <QueryClientProvider client={client}><Shell>{children}</Shell></QueryClientProvider>;
}
