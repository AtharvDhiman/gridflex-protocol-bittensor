// ES module entry point for a local runtime that supports the Agentic Web
// registerActions interface. The site loads its own classic runtime.js first.
const client = globalThis.GridFlexAgents;
if (!client?.mcp) throw new Error("Load the GridFlex site runtime before registering its actions.");
let sequence = 0;
async function invoke(method, params) {
  const response = await client.mcp({jsonrpc:"2.0", id:++sequence, method, params});
  if (response.error) throw new Error(response.error.message);
  return response.result;
}

const {tools} = await invoke("tools/list");
export function registerActions(registry) {
  for (const {name,description,inputSchema} of tools) {
    registry.register({
      name: name.replace(/^website_/, ""),
      description,
      effect: "read",
      inputSchema: structuredClone(inputSchema),
      async execute(args) {
        const result = await invoke("tools/call", {name, arguments:args});
        return result.structuredContent;
      }
    });
  }
}
