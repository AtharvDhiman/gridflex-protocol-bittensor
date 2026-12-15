// Served from /compute/ on the static site only. User input is always JSON,
// never Python source, and no wallet or network client is installed.
import { loadPyodide } from "./v0.29.3/pyodide.mjs";

async function boot() {
  const [py, response] = await Promise.all([
    loadPyodide({indexURL:new URL("./v0.29.3/",import.meta.url).href}),
    fetch("./sources.json"),
  ]);
  if (!response.ok) throw Error("Simulation package unavailable");
  await py.loadPackage("pydantic");
  py.FS.mkdir("gridflex");
  py.FS.writeFile("gridflex/__init__.py", "");
  for(const [name, source] of Object.entries(await response.json())){
    if(!/^[a-z_]+$/.test(name)) throw Error("Invalid package name");
    py.FS.writeFile("gridflex/"+name+".py",source);
  }
  py.runPython(`
import json
from gridflex.scenarios import ScenarioSettings
from gridflex.simulation import run
from gridflex.adversarial import suite
from gridflex.economics import Assumptions, simulate

def evaluate_request(raw):
    msg = json.loads(raw)
    action, data = msg["action"], msg["data"]
    if action == "simulation":
        full = msg["full"] is True
        result = run(ScenarioSettings.model_validate(data), heavy=full, extended=full)
        result["execution"] = "browser-wasm"
    elif action == "attack":
        result = suite(heavy=False, case=data.get("case"))
    elif action == "economics":
        result = simulate(Assumptions.model_validate(data))
    else:
        raise ValueError("Unknown simulation type")
    return json.dumps(result, allow_nan=False)
`);
  return py;
}

let runtime;
self.onmessage=async({data})=>{
  try {
    const py=await (runtime ??= boot());
    if(data.action==="simulation" && data.full) await py.loadPackage("scipy");
    py.globals.set("incoming",JSON.stringify(data));
    try{
      self.postMessage({value:JSON.parse(py.runPython("evaluate_request(incoming)"))});
    }finally{
      py.globals.delete("incoming");
    }
  }catch(error){
    console.error("GridFlex browser worker failed",error);
    self.postMessage({error:"Computation failed. Check the connection and inputs, then retry."});
  }
};
