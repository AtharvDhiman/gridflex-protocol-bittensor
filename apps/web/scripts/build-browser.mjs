import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";

const require=createRequire(import.meta.url);
const {status,error}=spawnSync(process.execPath,[require.resolve("next/dist/bin/next"),"build"],{
  stdio:"inherit",
  env:{
    ...process.env,
    NEXT_TELEMETRY_DISABLED:"1",
    GRIDFLEX_STATIC_EXPORT:"1",
    NEXT_PUBLIC_GRIDFLEX_BROWSER:"1",
    NEXT_PUBLIC_GRIDFLEX_API:"https://gridflex-protocol.onrender.com",
  },
});
if(error)throw error;
if(status!==0)process.exit(status??1);
await import("./prepare-browser.mjs");
