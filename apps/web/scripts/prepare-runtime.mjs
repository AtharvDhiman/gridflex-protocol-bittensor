import { copyFile, mkdir } from "node:fs/promises";
const output=new URL("../public/ort/",import.meta.url);
await mkdir(output,{recursive:true});
for(const suffix of ["mjs","wasm"]){
  const file=`ort-wasm-simd-threaded.${suffix}`;
  await copyFile(new URL(`../node_modules/onnxruntime-web/dist/${file}`,import.meta.url),new URL(file,output));
}
