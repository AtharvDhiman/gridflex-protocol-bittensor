const rpc = "wss://test.finney.opentensor.ai:443";
const hash = /^0x[a-f0-9]{64}$/i;
type Anchor = {storage_path:string;value:string};
export type ReadbackProof = {
  receipt_block:number;
  receipt_block_hash:string;
  verification_block:number;
  verification_block_hash:string;
  readback:{
    genesis_hash:string;
    anchors:Record<"owner"|"validator"|"miner1"|"miner2"|"weights",Anchor>;
  };
};
export type LiveReadback = {height:number; checkedAt:number; identities:boolean; weights:boolean};

// A user-triggered RPC read. All storage comparisons are pinned to one
// finalized head. No wallet, subscriptions, remote URLs or transaction calls.
export function readTestnet(proof:ReadbackProof, signal:AbortSignal):Promise<LiveReadback>{
  return new Promise((resolve,reject)=>{
    if(signal.aborted){reject(new Error("Aborted"));return;}
    const socket=new WebSocket(rpc);
    const timer=setTimeout(fail,15000);
    const results=new Map<number,unknown>();
    const anchors=proof.readback.anchors;
    const labels=["owner","validator","miner1","miner2","weights"] as const;
    let closed=false;
    function finish(){
      closed=true;
      clearTimeout(timer);
      signal.removeEventListener("abort",fail);
      socket.close();
    }
    function fail(){
      if(closed)return;
      finish();
      reject(new Error("Testnet readback unavailable"));
    }
    function send(id:number,method:string,params:unknown[]){
      socket.send(JSON.stringify({jsonrpc:"2.0",id,method,params}));
    }
    signal.addEventListener("abort",fail,{once:true});
    socket.onerror=socket.onclose=fail;
    socket.onopen=()=>{
      send(1,"chain_getBlockHash",[0]);
      send(2,"chain_getFinalizedHead",[]);
      send(3,"chain_getBlockHash",[proof.receipt_block]);
      send(4,"chain_getBlockHash",[proof.verification_block]);
    };
    socket.onmessage=event=>{
      if(closed)return;
      try{
        if(typeof event.data!=="string"||event.data.length>65536)return fail();
        const {id,result,error,jsonrpc}=JSON.parse(event.data);
        if(jsonrpc!=="2.0"||error||!Number.isInteger(id)||id<1||id>10||results.has(id)||result===undefined)return fail();
        results.set(id,result);
        if(results.size===4){
          const head=results.get(2);
          if(typeof head!=="string"||!hash.test(head)||results.get(1)!==proof.readback.genesis_hash||
            results.get(3)!==proof.receipt_block_hash||results.get(4)!==proof.verification_block_hash)return fail();
          send(5,"chain_getHeader",[head]);
          labels.forEach((label,i)=>send(i+6,"state_getStorageAt",[anchors[label].storage_path,head]));
        }else if(results.size===10){
          const number=(results.get(5) as {number?:string})?.number;
          if(!number||!/^0x[0-9a-f]{1,12}$/i.test(number))return fail();
          const height=parseInt(number,16);
          if(height<proof.verification_block)return fail();
          const matches=labels.map((label,i)=>anchors[label].value===results.get(i+6));
          finish();
          resolve({height,checkedAt:Date.now(),identities:matches.slice(0,4).every(Boolean),weights:matches[4]});
        }
      }catch{fail();}
    };
  });
}
