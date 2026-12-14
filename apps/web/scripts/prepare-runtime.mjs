import { copyFile, mkdir } from "node:fs/promises";
import { existsSync } from "node:fs";

// A web-only Docker build receives the checked-in public copy after npm ci.
for(const name of ["registration-721.json","deployment-721.json","weights-721.json"]){
  const receipt=new URL(`../../../benchmarks/testnet/${name}`,import.meta.url);
  if(existsSync(receipt)){
    await copyFile(receipt,new URL(`../public/${name}`,import.meta.url));
  }
}

const output=new URL("../public/ort/",import.meta.url);
await mkdir(output,{recursive:true});
for(const suffix of ["mjs","wasm"]){
  const file=`ort-wasm-simd-threaded.${suffix}`;
  await copyFile(new URL(`../node_modules/onnxruntime-web/dist/${file}`,import.meta.url),new URL(file,output));
}
