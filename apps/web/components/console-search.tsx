"use client";

import { ArrowUpRight, Search, X } from "lucide-react";
import Link from "./site-link";
import { useEffect, useRef, useState } from "react";
import { groups, route } from "../lib/navigation";

const destinations=groups.flatMap(group=>group.items.map(([id,title,Icon])=>({id,title,Icon,group:group.name})));

export function ConsoleSearch({disabled}:{disabled:boolean}){
  const dialog=useRef<HTMLDialogElement>(null);
  const field=useRef<HTMLInputElement>(null);
  const [query,setQuery]=useState("");
  function show(){
    if(!dialog.current||dialog.current.open)return;
    setQuery("");
    dialog.current.showModal();
    field.current?.focus();
  }
  useEffect(()=>{
    function shortcut(event:KeyboardEvent){
      if(disabled||event.key.toLowerCase()!=="k"||(!event.ctrlKey&&!event.metaKey))return;
      event.preventDefault();
      show();
    }
    window.addEventListener("keydown",shortcut);
    return ()=>window.removeEventListener("keydown",shortcut);
  },[disabled]);
  const words=query.toLowerCase().trim().split(/\s+/);
  const results=destinations.filter(({id,title,group})=>words.every(word=>`${id} ${title} ${group}`.toLowerCase().includes(word)));
  return <>
    <button className="search-trigger" aria-label="Search workspace" onClick={show}>
      <Search size={16}/><span>Search workspace</span><kbd>Ctrl K</kbd>
    </button>
    <dialog ref={dialog} className="workspace-search" aria-label="Search workspace"
      onClick={event=>{if(event.target===event.currentTarget)dialog.current?.close();}}>
      <div className="search-content">
        <div className="search-header">
          <Search size={21}/>
          <input ref={field} placeholder="Find a page…" aria-label="Find a page" value={query}
            onChange={event=>setQuery(event.target.value)}
            onKeyDown={event=>{
              if(event.key==="ArrowDown"){
                event.preventDefault();
                dialog.current?.querySelector<HTMLAnchorElement>(".search-result")?.focus();
              }
            }}/>
          <button aria-label="Close search" onClick={()=>dialog.current?.close()}><X size={19}/></button>
        </div>
        <div className="search-results">
          {results.length===0&&<p role="status">No pages match your search.</p>}
          {results.map(({id,title,group,Icon})=><Link className="search-result" key={id} href={route(id)} onClick={()=>dialog.current?.close()}>
            <Icon size={18}/><span>{title}<small>{group}</small></span><ArrowUpRight size={15}/>
          </Link>)}
        </div>
      </div>
    </dialog>
  </>;
}
