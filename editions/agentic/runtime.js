/* GridFlex agent runtime, classic script. No dependencies, cookies, storage or writes. */
(() => {
  "use strict";
  const base = new URL(".", document.currentScript.src);
  const ROUTER = "https://openrouter.ai/api/v1";
  const MODEL = "openrouter/free";
  const HASH = "03b994c237e3ffa6a024d5d375646c617198289b94168f896ce5c56e1ff6014e";
  const PROJECTION = "7d108fabf2daeb163a771867fd1c81e5652b2065deaca45322c6c08fb05d9f25";
  const DEFAULT = {site: "campus", scenario: "peak", goal: "balanced", offline: []};
  const METRICS = ["valid", "cost", "peak", "emissions", "reward", "shed_kwh"];
  const NODES = {
    site_planner: ["peak_analyst", "website_read_trials"],
    peak_analyst: ["website_read_trials", "verifier"],
    verifier: ["website_audit_selection"]
  };
  const ACTIONS = {
    website_read_trials: "Filter public synthetic trials and calculate solver metrics.",
    website_audit_selection: "Check eligibility, matched baseline comparisons and the load-shedding cap."
  };

  function requireValue(value, message) {
    if (!value) throw new Error(message);
  }

  function record(x) {
    return !!x && typeof x === "object" && !Array.isArray(x);
  }

  function exactKeys(x, keys) {
    return record(x) && Object.keys(x).length === keys.length && keys.every(k => Object.hasOwn(x, k));
  }

  // Enforce the bounded subset of JSON Schema used by the published network.
  function validate(x, schema, field = "request") {
    const check = value => requireValue(value, "Invalid " + field + ".");
    if (schema.type === "object") {
      check(exactKeys(x, schema.required));
      for (const name of schema.required) validate(x[name], schema.properties[name], name);
    } else if (schema.type === "array") {
      check(Array.isArray(x) && x.length <= schema.maxItems && new Set(x).size === x.length);
      for (const item of x) validate(item, schema.items, field);
    } else {
      check(schema.type === "string" && typeof x === "string");
      if (schema.enum) check(schema.enum.includes(x));
      else check(x.trim() && x.length <= schema.maxLength);
    }
    return x;
  }

  function graphFor(manifest, graph, name) {
    const entries = manifest?.networks;
    requireValue(Array.isArray(entries) && entries.filter(n => n.name === name).length === 1,
      "No exact, unique published network by that name.");
    const entry = entries.find(n => n.name === name);
    requireValue(entry.front_man === "site_planner" && graph?.metadata?.name === name &&
      graph.metadata.front_man === entry.front_man, "Invalid front agent.");
    requireValue(exactKeys(graph, ["metadata", "llm_config", "max_steps", "tools"]) &&
      Array.isArray(graph.tools) && graph.tools.length === 5 &&
      Number.isInteger(graph.max_steps) && graph.max_steps > 0 && graph.max_steps <= 12,
      "Unsupported network profile or step limit.");
    const nodes = new Map(), actions = new Set();
    for (const node of graph.tools) {
      if (exactKeys(node, ["name", "toolbox"])) {
        requireValue(Object.hasOwn(ACTIONS, node.name) && node.name === node.toolbox &&
          !actions.has(node.name), "Unsupported or duplicate site action.");
        actions.add(node.name);
        continue;
      }
      requireValue(exactKeys(node, ["name", "function", "instructions", "tools", "allow"]) &&
        Object.hasOwn(NODES, node.name) && !nodes.has(node.name) &&
        typeof node.instructions === "string" && node.instructions.length > 0 &&
        node.instructions.length < 4000 && typeof node.function?.description === "string" &&
        node.function.parameters?.type === "object" && Array.isArray(node.tools) &&
        node.allow?.to_downstream?.sly_data === false && node.allow?.from_downstream?.sly_data === false,
        "Invalid, unsupported or duplicate agent.");
      nodes.set(node.name, node);
    }
    requireValue(nodes.size === 3 && actions.size === 2, "Incomplete agent or action registry.");
    const visit = (id, chain = []) => {
      requireValue(!chain.includes(id), "Agent composition cycle rejected.");
      requireValue(chain.length < 3, "Network depth limit exceeded.");
      const node = nodes.get(id);
      requireValue(node, "Missing agent reference.");
      for (const ref of node.tools) {
        if (!actions.has(ref)) visit(ref, [...chain, id]);
      }
      requireValue(node.tools.length === NODES[id].length &&
        NODES[id].every(t => node.tools.includes(t)), "Unsupported agent delegation.");
    };
    visit(entry.front_man);
    const schema = nodes.get("peak_analyst").function.parameters;
    const solvers = schema.properties.offline.items.enum;
    requireValue(Array.isArray(solvers) && solvers.length === 7 && new Set(solvers).size === 7 &&
      solvers.every(s => typeof s === "string" && /^[A-Z][A-Za-z]{2,23}$/.test(s)),
      "Invalid solver catalog.");
    validate(DEFAULT, schema);
    return {entry, nodes, solvers, schema, graph};
  }

  async function validateDataset(data, network) {
    requireValue(window.crypto?.subtle, "Open this page over HTTPS or localhost to verify the trial archive.");
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(JSON.stringify(data)));
    const digest = Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
    requireValue(digest === PROJECTION, "The synthetic trial archive differs from its recorded digest.");
    requireValue(data?.sha256 === HASH && data.provenance === "offline-synthetic-holdout-v1" &&
      data.source === "benchmarks/heldout/cases.jsonl" &&
      JSON.stringify(data.columns) === JSON.stringify(METRICS) && data.cases?.length === 180,
      "Expected the 180-case GridFlex synthetic release.");
    const seen = new Set(), counts = new Map();
    for (const trial of data.cases) {
      const {seed, site, scenario, scores, allowed} = trial;
      requireValue(Number.isInteger(seed) && !seen.has(seed) && Number.isFinite(allowed) && allowed >= 0 &&
        exactKeys(scores, ["BusinessAsUsual", ...network.solvers]), "Unexpected or duplicate trial.");
      validate({...DEFAULT, site, scenario}, network.schema);
      requireValue(site !== "all" && scenario !== "all", "Invalid trial label.");
      seen.add(seed);
      const label = site + "/" + scenario;
      counts.set(label, 1 + (counts.get(label) || 0));
      for (const [name, row] of Object.entries(scores)) {
        requireValue(Array.isArray(row) && row.length === 6 && typeof row[0] === "boolean" &&
          [row[1], row[2], row[3], row[5]].every(Number.isFinite) && row[2] >= 0 &&
          row[5] >= 0 && (name === "BusinessAsUsual" ? row[4] === null :
            Number.isFinite(row[4]) && row[4] >= 0 && row[4] <= 1), "Malformed benchmark metrics.");
      }
    }
    requireValue(counts.size === 45 && [...counts.values()].every(n => n === 4), "Incomplete trial coverage.");
    return data;
  }

  // Arbitrary network code and redirects are never executed, including with user consent.
  function safeURL(value, parent) {
    const url = new URL(value, parent);
    const development = url.protocol === "http:" && ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
    requireValue((url.protocol === "https:" || development) && !url.username && !url.password &&
      !url.hash && !url.search, "Only public HTTPS links or local test hosts are supported.");
    return url;
  }

  async function consent(url, purpose, approve) {
    if (url.origin === location.origin) return;
    const accepted = approve ? await approve({origin: url.origin, purpose}) :
      window.confirm("Allow contact with " + url.origin + "?\n" + purpose);
    requireValue(accepted === true, "Contact denied for " + url.origin + ".");
  }

  async function readBody(response, limit) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let total = 0, text = "";
    try {
      for (;;) {
        const {done, value} = await reader.read();
        if (done) break;
        total += value.length;
        requireValue(total <= limit, "Response exceeds the permitted size.");
        text += decoder.decode(value, {stream:true});
      }
      return text + decoder.decode();
    } finally {
      await reader.cancel().catch(() => {});
    }
  }

  function parse(text) {
    try { return JSON.parse(text); }
    catch { throw new Error("Expected valid JSON data."); }
  }

  const publicFetch = {credentials:"omit", redirect:"error", referrerPolicy:"no-referrer"};
  async function artifact(url, reason, approve, limit = 48000) {
    await consent(url, reason, approve);
    let response;
    try {
      response = await fetch(url, {...publicFetch, signal: AbortSignal.timeout(12000)});
    } catch {
      throw new Error("Could not load the public agent data. Check connectivity and CORS.");
    }
    requireValue(response.ok, "Agent data unavailable (HTTP " + response.status + ").");
    return parse(await readBody(response, limit));
  }

  let cached;
  function load() {
    if (!cached) cached = (async () => {
      const manifest = await artifact(safeURL("./agent-manifest.json", base), "Get site agent definitions.");
      const entry = manifest.networks?.find(n => n.name === "gridflex");
      requireValue(entry?.hocon === "./agent-network.json" && manifest.data === "./agent-cases.json" &&
        manifest.llm_router?.byok_router === ROUTER && manifest.llm_router.default_model === MODEL &&
        manifest.actions?.agentTools?.join(",") === "read_trials,audit_selection",
        "Unrecognized local manifest.");
      const [graph, data] = await Promise.all([
        artifact(safeURL(entry.hocon, base), "Load the site graph."),
        artifact(safeURL(manifest.data, base), "Read synthetic trials.", null, 300000)
      ]);
      const network = graphFor(manifest, graph, "gridflex");
      return {network, data: await validateDataset(data, network)};
    })().catch(error => { cached = undefined; throw error; });
    return cached;
  }

  // Domain-specific, reproducible local intent model. Ambiguous requests retain active controls.
  function infer(text, active, network) {
    const options = structuredClone(active);
    const q = text.toLowerCase().replace(/[-_]/g, " ");
    if (/all (sites|buildings|profiles)/.test(q)) options.site = "all";
    else if (/\b(campus|school|college|university)\b/.test(q)) options.site = "campus";
    else if (/\b(industrial|industry|factory|plant)\b/.test(q)) options.site = "industrial";
    else if (/\b(commercial|office|mall|retail)\b/.test(q)) options.site = "commercial";
    const scenarios = [
      ["all", /\b(all (scenarios|cases|trials|conditions)|full dataset)\b/],
      ["outage", /\b(outage|blackout|power cut|grid down|islanded)\b/],
      ["displaced-ev", /\b(displaced ev|delayed charging)\b/],
      ["heatwave", /\b(heat ?wave|extreme heat)\b/],
      ["solar-drop", /\b(solar drop|solar dip|low solar|solar loss)\b/],
      ["ev-surge", /\b(ev surge|charging surge|surge in ev)\b/],
      ["negative-prices", /\bnegative pric/], ["carbon-spike", /\bcarbon spike/],
      ["aging", /\bag(e)?ing\b/], ["cloudy", /\bcloud/],
      ["constrained", /\b(constrained|grid limit)\b/], ["uncertain", /\buncertain/],
      ["industrial", /\bindustrial (load|event|conditions)\b/],
      ["campus", /\bcampus (load|event|conditions)\b/],
      ["normal", /\b(normal|ordinary|regular)\b/], ["peak", /\bpeak (days?|events?|conditions|hours?|scenario)\b/]
    ];
    for (const [key, re] of scenarios) if (re.test(q)) { options.scenario = key; break; }
    if (/\b(balanced?|reward|overall)\b/.test(q)) options.goal = "balanced";
    else if (/\b(cheap\w*|cost|costs|price|bill|tariff|save money|affordable)\b/.test(q)) options.goal = "cost";
    else if (/\b(emissions?|co2|co₂|cleanest|greenest)\b/.test(q) ||
             /\bcarbon\b(?! spike)/.test(q)) options.goal = "carbon";
    else if (/\bpeak\b|\b(lowest|minimi[sz]e|cut|reduce|lower) (grid )?demand\b/.test(q)) options.goal = "peak";
    if (/all (solvers|strategies) (online|available)|restore (all|both)/.test(q)) options.offline = [];
    else if (/\b(without|offline|exclude|unavailable|disabled?|down)\b/.test(q)) {
      const compact = q.replace(/\s/g, "");
      const requested = network.solvers.filter(name => compact.includes(name.toLowerCase()));
      if (/(both (hosted )?(solvers|miners)|hosted pair)/.test(q)) requested.push("LinearDispatch","PowerX");
      if (requested.length) options.offline = [...new Set(requested)];
    }
    return validate(options, network.schema);
  }

  const usable = (trial, name) => trial.scores[name][0] && trial.scores[name][5] <= trial.allowed + 1e-6;
  const subset = (data, {site, scenario}) => data.cases.filter(t =>
    (site === "all" || t.site === site) && (scenario === "all" || t.scenario === scenario));
  function metrics(trials, name) {
    const mean = i => trials.length ? trials.reduce((s,t) => s + t.scores[name][i], 0) / trials.length : null;
    return {cost: mean(1), peak: mean(2), emissions: mean(3), shed: mean(5)};
  }

  function order(goal) {
    const key = {cost:"cost", peak:"peak", carbon:"emissions", balanced:"reward"}[goal];
    return (a,b) => {
      if (a.eligible !== b.eligible) return a.eligible ? -1 : 1;
      if (a.available !== b.available) return a.available ? -1 : 1;
      if (a.valid !== b.valid) return b.valid - a.valid;
      const delta = (goal === "balanced" ? -1 : 1) * (a[key] - b[key]);
      if (Math.abs(delta) > 1e-9) return delta;
      return b.reward - a.reward || a.name.localeCompare(b.name, "en");
    };
  }

  function readTrials(data, network, options) {
    const trials = subset(data, options);
    requireValue(trials.length, "No compatible trial records.");
    const strategies = network.solvers.map(name => {
      const valid = trials.filter(t => usable(t, name));
      const available = !options.offline.includes(name);
      return { name, available, valid: valid.length, total: trials.length,
        eligible: available && valid.length === trials.length,
        reward: valid.length ? valid.reduce((s,t) => s + t.scores[name][4], 0) / valid.length : null,
        ...metrics(valid, name) };
    }).sort(order(options.goal));
    return {cases: trials.length, strategies};
  }

  function audit(data, options, candidate) {
    const trials = subset(data, options);
    const pairs = trials.filter(t => usable(t, "BusinessAsUsual"));
    if (candidate !== "none") {
      requireValue(!options.offline.includes(candidate) &&
        trials.every(t => usable(t,candidate) && t.scores[candidate][4] > 0),
        "Verifier rejected this plan.");
    }
    const selected = candidate === "none" ? null : candidate;
    const baseline = {...metrics(pairs, "BusinessAsUsual"), count:pairs.length};
    const matched = {...metrics(selected ? pairs : [], selected), count:selected ? pairs.length : 0};
    const difference = key => matched.count ? baseline[key] - matched[key] : null;
    return {selected, baseline, matched, ...metrics(selected ? trials : [], selected),
      savings:difference("cost"), peakReduction:difference("peak"), carbonReduction:difference("emissions")};
  }

  function streamedMessage(text) {
    const calls = [];
    let content = "";
    for (const line of text.split(/\r?\n/)) {
      if (!line.startsWith("data:")) continue;
      const body = line.slice(5).trim();
      if (!body || body === "[DONE]") continue;
      const chunk = parse(body);
      requireValue(!chunk.error, "Model stream interrupted.");
      const delta = chunk.choices?.[0]?.delta;
      if (typeof delta?.content === "string") content += delta.content;
      for (const call of delta?.tool_calls || []) {
        requireValue(call.index === 0, "Expected only one delegated tool call.");
        const item = (calls[0] ??= {id:"",function:{name:"",arguments:""}});
        item.id += call.id || "";
        const fn = item.function;
        fn.name += call.function?.name || "";
        fn.arguments += call.function?.arguments || "";
      }
    }
    return {tool_calls:calls, content};
  }

  // One user-initiated turn, with one strictly bounded tool call. No retries, persisted
  // credentials or alternative providers. The second request carries only public results
  // in addition to the question and settings already sent by the visitor.
  async function plannerModel(network, text, active, config) {
    const {router = ROUTER, model = MODEL, key, confirm} = config;
    requireValue(router === ROUTER && model === MODEL, "Only the free OpenRouter model is enabled.");
    requireValue(typeof key === "string" && key.trim() && key.length <= 512 && !/\s/.test(key),
      "Enter a valid temporary OpenRouter key or use local analysis.");
    requireValue(!text.includes(key), "Keep the key separate from the question.");
    const endpoint = new URL(ROUTER + "/chat/completions");
    await consent(endpoint, "Send this question, public settings and synthetic metrics to OpenRouter Free " +
      "for filter selection and a short explanation (up to two requests).", confirm);
    const analyst = network.nodes.get("peak_analyst").function;
    const tools = [
      {type:"function", function:{name:"peak_analyst", ...analyst}},
      {type:"function", function:{name:"website_read_trials", description:ACTIONS.website_read_trials,
        parameters:analyst.parameters}}
    ];
    const messages = [
      {role:"system", content:network.nodes.get(network.entry.front_man).instructions},
      {role:"user", content:JSON.stringify({request:text, filters:active})}
    ];
    const message = await modelRequest(endpoint, key, tools, messages, "required");
    const calls = message?.tool_calls;
    requireValue(Array.isArray(calls) && calls.length === 1, "Expected one tool call from the selected model.");
    const {id, function:fn} = calls[0];
    requireValue(typeof id === "string" && /^[\w.:-]{1,180}$/.test(id) && !id.includes(key) &&
      tools.some(tool => tool.function.name === fn?.name) &&
      typeof fn.arguments === "string" && fn.arguments.length < 1500, "Unsupported model tool request.");
    const options = validate(parse(fn.arguments), network.schema);
    return {name:fn.name, options, explain:async result => {
      const plan = s => s && {name:s.name, cost:s.cost, peak:s.peak, emissions:s.emissions,
        reward:s.reward, shed:s.shed};
      const eligible = result.strategies.filter(s => s.eligible);
      const summary = {
        synthetic:true, days:result.cases, selected:plan(eligible[0]), alternative:plan(eligible[1]),
        validBaselinePairs:result.matched.count, dailyCostSavings:result.savings,
        peakReduction:result.peakReduction, emissionsReduction:result.carbonReduction
      };
      const tool = {id, type:"function", function:{name:fn.name, arguments:JSON.stringify(options)}};
      const answer = await modelRequest(endpoint, key, tools, [
        ...messages, {role:"assistant",tool_calls:[tool],content:null},
        {role:"tool", tool_call_id:id, content:JSON.stringify(summary)}
      ], "none");
      const note = answer?.content;
      requireValue(!answer?.tool_calls?.length && typeof note === "string" && note.trim() &&
        !note.includes(key) && !/sk-or-|https?:\/\/|[\u202a-\u202e\u2066-\u2069]/i.test(note),
        "Model comment unavailable.");
      return note.trim().replace(/\s+/g," ").slice(0,600);
    }};
  }

  async function modelRequest(endpoint, key, tools, messages, choice) {
    const body = JSON.stringify({model:MODEL, tools, stream:true, max_tokens:512,
      tool_choice:choice, messages});
    let response, message;
    try {
      response = await fetch(endpoint, {...publicFetch, method:"POST", body,
        signal:AbortSignal.timeout(30000),
        headers:{"Content-Type":"application/json", "Authorization":"Bearer " + key}});
      if (response.ok) {
        const raw = await readBody(response, 128000);
        message = response.headers.get("content-type")?.includes("text/event-stream") ?
          streamedMessage(raw) : parse(raw).choices?.[0]?.message;
      }
    } catch {
      throw new Error("OpenRouter could not return a complete response. You can still use local planning.");
    }
    requireValue(response.ok, "OpenRouter request failed (HTTP " + response.status + "). Use local planning.");
    return message;
  }

  function summarize(r) {
    if (!r.selected) return "No available strategy passed every selected trial. Recommendation withheld.";
    const facts = r.selected + " passed all " + r.cases + " synthetic trials. Mean daily cost $" +
      r.cost.toFixed(2) + ", peak " + r.peak.toFixed(2) + " kW and emissions " + r.emissions.toFixed(2) + " kg CO₂.";
    let comparison = " No valid business-as-usual comparison.";
    if (r.matched.count) {
      const cost = Math.abs(r.savings) < 0.005 ? "the same cost as" :
        "$" + Math.abs(r.savings).toFixed(2) + (r.savings > 0 ? " less than" : " more than");
      comparison = " On " + r.matched.count + " paired days, that is " + cost + " business as usual per day.";
    }
    const shed = r.shed > 0.000001 ? " Mean permitted unserved load: " + r.shed.toFixed(2) + " kWh per day." : "";
    return facts + comparison + shed;
  }

  // Handlers are chosen only from the local registry. Neither peer data nor model text is executable.
  async function execute(bundle, patch, text, config, peer) {
    const {network, data} = bundle;
    const {nodes, schema, entry, graph} = network;
    const trace = [], started = performance.now();
    let budget = graph.max_steps;
    let options = validate({...DEFAULT, ...structuredClone(patch)}, schema);
    const advance = (caller, id) => {
      requireValue(--budget >= 0 && performance.now() - started < 45000, "Execution budget exceeded.");
      requireValue(caller ? nodes.get(caller).tools.includes(id) : id === entry.front_man,
        "Unregistered capability or delegation denied.");
    };
    const step = (agent, message, action) => {
      const detail = {agent, message, action};
      trace.push(detail);
      window.dispatchEvent(new CustomEvent("gridflex:step", {detail:{...detail}}));
    };
    const router = config?.key ? MODEL : "gridflex-intent-v1";
    const front = entry.front_man;
    advance(null, front);
    let firstTool = "peak_analyst", explain;
    if (text !== undefined) {
      validate({request:text}, nodes.get(front).function.parameters);
      if (config?.key) {
        const proposed = await plannerModel(network, text, options, config);
        options = proposed.options;
        firstTool = proposed.name;
        explain = proposed.explain;
      } else options = infer(text,options,network);
    }
    step("Site planner", options.site + " / " + options.scenario + " · " + options.goal +
      (options.offline.length ? " · Exclude " + options.offline.join(", ") : " · All solvers available"), firstTool);
    let rank;
    if (firstTool === "website_read_trials") {
      advance(front, firstTool);
      rank = readTrials(data, network, options);
    }
    advance(front, "peak_analyst");
    if (!rank) {
      advance("peak_analyst", "website_read_trials");
      rank = readTrials(data, network, options);
    }
    const eligible = rank.strategies.filter(s => s.eligible);
    const winner = eligible[0];
    const lead = winner && {
      balanced: winner.reward.toFixed(4) + " mean reward",
      peak: winner.peak.toFixed(2) + " kW",
      cost: "$" + winner.cost.toFixed(2) + " per day",
      carbon: winner.emissions.toFixed(2) + " kg CO₂ per day"
    }[options.goal];
    step("Peak analyst", eligible.length + " of " + rank.strategies.length + " strategies eligible across " +
      rank.cases + " trials." + (winner ? " " + winner.name + " leads at " +
        lead + "." : " No plan qualified."), "website_read_trials");
    advance("peak_analyst", "verifier");
    const {candidate} = validate({candidate:winner?.name || "none"}, nodes.get("verifier").function.parameters);
    advance("verifier", "website_audit_selection");
    const auditResult = audit(data, options, candidate);
    step("Verifier", winner ? "Checked all " + rank.cases + " feasibility records and shedding caps. " +
      auditResult.matched.count + " valid baseline pairs." : "No admissible plan. No recommendation.",
      "website_audit_selection");
    const result = {...options, ...rank, ...auditResult, reward:winner?.reward ?? null, trace,
      model:router, source:data.source, provenance:data.provenance, peer:peer || null,
      modelNote: config?.key ? "OpenRouter Free selected the filters. GridFlex checked the measurements locally." : "",
      modelExplanation:""};
    result.summary = summarize(result);
    if (explain) {
      try { result.modelExplanation = await explain(result); }
      catch { result.modelNote += " The optional explanation was unavailable."; }
    }
    window.dispatchEvent(new CustomEvent("gridflex:result", {detail:structuredClone(result)}));
    return result;
  }

  // The GridFlex profile accepts only compatible data-only peers, with the caller's own
  // inference policy and local read actions. No private context, peer keys or peer code.
  async function peerBundle(address, approve) {
    const url = safeURL(address);
    const name = url.pathname.split("/").pop();
    requireValue(/^[A-Za-z][\w-]{0,63}$/.test(name), "Peer URL must end in the network's name.");
    const folder = new URL(".", url);
    const manifest = await artifact(new URL("agent-manifest.json",folder), "Read the named peer manifest.", approve);
    const entries = manifest.networks;
    requireValue(Array.isArray(entries) && entries.filter(n => n.name === name).length === 1,
      "No unique, exact peer match.");
    const entry = entries.find(n => n.name === name);
    requireValue(typeof entry.hocon === "string" && entry.hocon, "Peer network data is missing.");
    const target = safeURL(entry.hocon, folder);
    requireValue(target.origin === folder.origin, "Cross-origin network redirection is disabled.");
    const graph = await artifact(target, "Read the peer's declarative network without running its code.", approve);
    const local = await load();
    const network = graphFor(manifest, graph, name);
    for (const [id, node] of network.nodes) {
      requireValue(JSON.stringify(node.function.parameters) ===
        JSON.stringify(local.network.nodes.get(id).function.parameters), "Unsupported peer input schema.");
    }
    return {network, data:local.data};
  }

  // Read-only, in-page MCP adapter. This is not an HTTP endpoint or remote MCP server.
  async function mcp(request) {
    const {network,data} = await load();
    requireValue(record(request) && request.jsonrpc === "2.0" &&
      (Number.isSafeInteger(request.id) || typeof request.id === "string"), "Invalid MCP envelope.");
    const envelope = {jsonrpc:"2.0", id:request.id};
    if (request.method === "initialize") return {...envelope, result:{
      protocolVersion:"2025-06-18", capabilities:{tools:{}}, serverInfo:{name:"gridflex", version:"1.0.0"}}};
    if (request.method === "tools/list") return {...envelope, result:{tools:Object.entries(ACTIONS)
      .map(([name,description]) => ({name,description,inputSchema:structuredClone(network.schema),
        annotations:{readOnlyHint:true,destructiveHint:false,openWorldHint:false}}))}};
    if (request.method !== "tools/call") return {...envelope, error:{code:-32601, message:"Unknown method."}};
    try {
      const {name, arguments:args} = request.params;
      requireValue(Object.hasOwn(ACTIONS,name), "Unknown site action.");
      const options = validate(structuredClone(args), network.schema);
      const rank = readTrials(data, network, options);
      const lead = rank.strategies.find(s => s.eligible);
      const result = name === "website_read_trials" ? rank : audit(data, options, lead?.name || "none");
      return {...envelope, result:{content:[{type:"text",text:JSON.stringify(result)}],structuredContent:result}};
    } catch {
      return {...envelope,error:{code:-32602, message:"Invalid site action or arguments."}};
    }
  }

  let active = 0;
  async function invoke(patch, text, config, peer) {
    requireValue(active < 4, "Too many concurrent planning requests.");
    active++;
    try {
      const bundle = peer ? await peerBundle(peer.url, peer.approve) : await load();
      return await execute(bundle, patch, text, config, peer?.url);
    } catch (error) {
      window.dispatchEvent(new CustomEvent("gridflex:error", {detail:{message:error.message}}));
      throw error;
    } finally {
      active--;
    }
  }
  window.GridFlexAgents = Object.freeze({
    ready: async () => { await load(); return true; },
    run: (options = {}) => invoke(options),
    ask: (text, options = {}, config = {}) => invoke(options, text, config),
    askPeer: (url, text, options = {}, approve) => invoke(options, text, null, {url, approve}),
    mcp
  });
})();
