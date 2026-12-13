import { cp } from "node:fs/promises";
const root=new URL("../",import.meta.url);
await cp(new URL("public/",root),new URL(".next/standalone/public/",root),{recursive:true,force:true});
await cp(new URL(".next/static/",root),new URL(".next/standalone/.next/static/",root),{recursive:true,force:true});
process.env.HOSTNAME=process.env.GRIDFLEX_WEB_HOST??"127.0.0.1";
process.env.PORT??="3000";
await import("../.next/standalone/server.js");
