"use client";

import NextLink from "next/link";
import type { ComponentPropsWithoutRef } from "react";
import { browserEdition } from "../lib/api";

type Props=ComponentPropsWithoutRef<"a">&{href:string};

export default function SiteLink({href,onClick,...rest}:Props){
  if(!browserEdition)return <NextLink href={href} onClick={onClick} {...rest}/>;
  // Static Spaces resolve exact filenames only. Keep ordinary links for opening
  // new tabs and use the browser's history within an active console session.
  const [path,fragment]=href.split("#");
  const target=path.startsWith("/console")?path.replace(/\/$/,"")+"/index.html"+(fragment?"#"+fragment:""):href;
  return <a {...rest} href={target} onClick={event=>{
    onClick?.(event);
    if(event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||
      event.altKey||rest.target||!location.pathname.startsWith("/console/")||!target.startsWith("/console/"))return;
    event.preventDefault();
    history.pushState(null,"",target);
    window.scrollTo(0,0);
  }}/>;
}
