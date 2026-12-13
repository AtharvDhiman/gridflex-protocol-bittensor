import { notFound } from "next/navigation";
import { ConsolePage } from "../../../components/console-page";
import { sections } from "../../../lib/navigation";

export function generateStaticParams(){return sections.filter(([id])=>id!=="overview").map(([id])=>({section:id}));}
export async function generateMetadata({params}:{params:Promise<{section:string}>}){
  const {section}=await params;return {title:sections.find(([id])=>id===section)?.[1]??"Console"};
}
export default async function Page({params}:{params:Promise<{section:string}>}) {
  const {section}=await params;
  const entry=sections.find(([id])=>id===section);
  if(!entry)notFound();
  return <ConsolePage section={entry[0]}/>;
}
