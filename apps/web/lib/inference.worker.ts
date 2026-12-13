import * as ort from "onnxruntime-web/wasm";

ort.env.wasm.numThreads=1;
ort.env.wasm.wasmPaths="/ort/";
const sessions=new Map<string,Promise<ort.InferenceSession>>();

async function getSession(id:string,expected:string){
  const key=id+":"+expected;
  if(!sessions.has(key)){
    const result=(async()=>{
      const response=await fetch("/models/"+encodeURIComponent(id)+".onnx");
      if(!response.ok)throw Error("ONNX file unavailable");
      const raw=await response.arrayBuffer();
      const sha=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",raw)),b=>b.toString(16).padStart(2,"0")).join("");
      if(sha!==expected)throw Error("Model checksum mismatch");
      return ort.InferenceSession.create(raw,{executionProviders:["wasm"]});
    })();
    sessions.set(key,result);
    result.catch(()=>sessions.delete(key));
  }
  return sessions.get(key)!;
}
self.onmessage=async({data}:{data:{id:string;sha:string;rows:number[][]}})=>{
  try{
    if(!/^[a-z]+$/.test(data.id)||!data.rows.length||data.rows.length>96||
        data.rows.some(row=>row.length!==5||row.some(x=>!Number.isFinite(x))))throw Error("Invalid inference inputs");
    const session=await getSession(data.id,data.sha);
    const start=performance.now(),tensor=new ort.Tensor("float32",Float32Array.from(data.rows.flat()),[data.rows.length,5]);
    const result=await session.run({features:tensor});
    self.postMessage({values:Array.from(result[session.outputNames[0]].data as Float32Array),latency:performance.now()-start});
  }catch(error){self.postMessage({error:(error as Error).message});}
};
