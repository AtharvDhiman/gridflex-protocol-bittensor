import { createFibres } from "./fibres";

export type FibreFrame = {
  t:number;
  seconds:number;
  reduced:boolean;
  viewport:{width:number;height:number;dpr:number};
  canvas?:OffscreenCanvas;
};

let engine:ReturnType<typeof createFibres>;
self.onmessage=({data}:MessageEvent<FibreFrame>)=>{
  const {canvas,t,seconds,reduced,viewport}=data;
  try{
    if(canvas)engine=createFibres(canvas);
    self.postMessage(engine?.paint(t,seconds,reduced,viewport)??false);
  }catch{
    // The page keeps a separate 2D canvas for a failed or lost WebGL context.
    self.postMessage(false);
  }
};
