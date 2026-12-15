import { createFibreFallback } from "./fibre-fallback";
import type { FibreFrame } from "./fibres.worker";

// Shader compilation and the bloom passes run off the UI thread. Always keep
// at most one frame in flight and replace the pending one on fast scrolling.
export function createFibreScene(backup:HTMLCanvasElement){
  const layer=document.createElement("canvas");
  layer.className="fibre-canvas";
  const fallback=createFibreFallback(backup);
  let worker:Worker|undefined, busy=false, ready=false, warming=true;
  let latest:FibreFrame|undefined, pending:FibreFrame|undefined;
  function send(frame:FibreFrame){
    busy=true;
    worker!.postMessage(frame,frame.canvas?[frame.canvas]:[]);
  }
  function dispose(){
    if(worker){
      worker.onmessage=worker.onerror=null;
      worker.terminate();
      worker=undefined;
    }
    layer.remove();
    backup.hidden=false;
  }
  function switchToBackup(){
    dispose();
    if(latest)fallback(latest.t,latest.seconds,latest.reduced);
  }
  function acknowledge(event:MessageEvent<boolean>){
    if(!event.data){switchToBackup();return;}
    busy=false;
    if(!ready&&(!warming||!pending)){
      ready=true;
      backup.hidden=true;
      layer.hidden=false;
    }
    warming=false;
    if(pending){
      send(pending);
      pending=undefined;
    }
  }
  function viewport(){
    return {width:backup.parentElement!.clientWidth,height:backup.parentElement!.clientHeight,dpr:devicePixelRatio};
  }
  let size=viewport();
  if(typeof Worker!=="undefined"&&typeof layer.transferControlToOffscreen==="function"){
    try{
      worker=new Worker(new URL("./fibres.worker.ts",import.meta.url),{type:"module"});
      worker.onmessage=acknowledge;
      worker.onerror=switchToBackup;
      layer.hidden=true;
      backup.before(layer);
      const canvas=layer.transferControlToOffscreen();
      // Warm the first pipeline under the fully opaque intro before any wheel input.
      send({canvas,t:3.35,seconds:2.2,reduced:true,viewport:size});
    }catch{switchToBackup();}
  }
  return {
    resize(){size=viewport();},
    paint(t:number,seconds:number,reduced:boolean){
      latest={t,seconds,reduced,viewport:size};
      if(!worker||!ready)fallback(t,seconds,reduced);
      if(!worker)return;
      if(busy)pending=latest;
      else send(latest);
    },
    destroy:dispose,
  };
}
