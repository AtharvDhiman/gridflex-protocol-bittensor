(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const make = (tag, text = "") => {
    const element = document.createElement(tag);
    element.textContent = text;
    return element;
  };
  const conditions = {
    peak:"Peak demand", normal:"Normal", heatwave:"Heatwave", "solar-drop":"Solar drop",
    cloudy:"Cloudy", industrial:"Industrial load", "ev-surge":"EV surge", aging:"Battery aging",
    constrained:"Grid limit", outage:"Grid outage", "carbon-spike":"Carbon spike", uncertain:"Uncertain supply",
    "negative-prices":"Negative prices", campus:"Campus load", "displaced-ev":"Delayed EVs", all:"All conditions"
  };
  const fields = [
    ["cost","Daily cost","$","","savings"],["peak","Peak import","","kW","peakReduction"],
    ["emissions","CO₂","","kg","carbonReduction"]
  ];
  const priorities = { balanced:"Highest average reward", peak:"Lowest mean peak import",
    carbon:"Lowest mean emissions", cost:"Lowest mean cost" };
  for (const [value,text] of Object.entries(conditions)) byId("scenario").add(new Option(text,value));
  const buttons = [...document.querySelectorAll("[data-goal]")];
  const start = {site:"campus",scenario:"peak",goal:"balanced",offline:[]};
  let state = start, last = null, busy = false;
  const fmt = (n, prefix) => n == null ? "—" : prefix + n.toFixed(2);
  function figures(r) {
    byId("metrics").replaceChildren(...fields.map(([field,label,prefix,unit,change]) => {
      const metric = make("div",label), value = make("b",fmt(r[field],prefix)), delta = r[change];
      if (unit && r[field] != null) value.append(make("small"," " + unit));
      const compare = make("span","—");
      if (delta != null) {
        const sign = Math.abs(delta) < .005 ? "" : delta > 0 ? "−" : "+";
        compare.textContent = sign + fmt(Math.abs(delta),prefix) + (unit ? " " + unit : "");
        compare.className = sign ? delta > 0 ? "good" : "bad" : "";
      }
      metric.append(value,compare);
      return metric;
    }));
    let note = r.matched.count ? "Daily means · Changes vs. business as usual on " +
      r.matched.count + " of " + r.cases + " comparable days." :
      r.selected ? "No valid baseline for these days. Differences withheld." : "Enable a strategy that meets every constraint.";
    if (r.shed > 1e-6) note += " Unserved load averages " + r.shed.toFixed(2) + " kWh/day.";
    byId("comparison").textContent = note;
  }
  function rows(r) {
    const focusName = document.activeElement?.dataset.strategy;
    const body = byId("rows");
    body.replaceChildren(...r.strategies.map(strategy => {
      const row = make("tr");
      if (strategy.name === r.selected) row.className = "picked";
      else if (!strategy.eligible) row.className = "missing";
      const name = make("td"), label = make("label"), toggle = make("input");
      toggle.type = "checkbox";
      toggle.checked = strategy.available;
      toggle.dataset.strategy = strategy.name;
      toggle.setAttribute("aria-label", "Enable " + strategy.name);
      label.append(toggle, strategy.name);
      name.append(label);
      row.append(name);
      for (const [field,caption,prefix,unit] of fields) {
        const column = make("td"), track = make("i"), bar = make("b");
        column.dataset.caption = caption;
        const max = Math.max(1, ...r.strategies.map(s => Math.abs(s[field] || 0)));
        bar.style.width = 100 * Math.abs(strategy[field] || 0) / max + "%";
        track.append(bar);
        column.append(track,fmt(strategy[field],prefix) + (strategy[field] != null && unit ? " " + unit : ""));
        row.append(column);
      }
      row.append(make("td",strategy.valid + " / " + strategy.total));
      return row;
    }));
    if (focusName) [...body.querySelectorAll("input")].find(x=>x.dataset.strategy === focusName)?.focus({preventScroll:true});
  }
  function render(r) {
    last = r;
    state = {site:r.site,scenario:r.scenario,goal:r.goal,offline:[...r.offline]};
    byId("site").value = r.site;
    byId("scenario").value = r.scenario;
    buttons.forEach(b => b.setAttribute("aria-pressed",String(b.dataset.goal === r.goal)));
    byId("scope").textContent = byId("site").selectedOptions[0].text + " · " + conditions[r.scenario];
    byId("count").textContent = r.cases + " synthetic days";
    const qualified = r.strategies.filter(s=>s.eligible).length;
    byId("pickLabel").textContent = r.selected ? "Selected strategy" : "Decision withheld";
    byId("winner").textContent = r.selected || "No valid plan";
    byId("why").textContent = r.selected ? priorities[r.goal] + " among " + qualified +
      (qualified === 1 ? " eligible strategy." : " eligible strategies.") :
      "No available strategy passed every day.";
    byId("outage").disabled = !r.selected;
    byId("restore").disabled = !r.offline.length;
    byId("download").disabled = false;
    byId("status").textContent = "";
    byId("modelNote").textContent = r.modelNote +
      (r.modelExplanation ? " Unverified OpenRouter comment — " + r.modelExplanation : "");
    byId("agentMode").textContent = r.model === "openrouter/free" ?
      "OpenRouter Free with local verification." : "Local rules and verification in this browser.";
    byId("trace").replaceChildren(...r.trace.map(step => {
      const li = make("li");
      li.append(make("strong",step.agent),step.message);
      return li;
    }));
    figures(r);
    rows(r);
  }
  window.addEventListener("gridflex:result", e=>render(e.detail));
  function fail(message) {
    byId("status").textContent = (last ? "Last verified result shown. " : "No decision. ") + message;
    if (!last) byId("winner").textContent = "Unavailable";
  }
  window.addEventListener("gridflex:error", e=>fail(e.detail.message));
  const interactive = [document.querySelector(".controls"),byId("compare")];
  async function update(options, question, key) {
    if (busy) return;
    busy = true;
    const pending = !!key || !last;
    if (pending) {
      interactive.forEach(x=>{x.inert=true;});
      byId("status").textContent = key ? "Waiting for OpenRouter Free…" : "Checking the archive…";
    }
    try {
      if (question) {
        const config = key ? {key,confirm:async ({origin})=>origin === "https://openrouter.ai"} : {};
        const answer = await GridFlexAgents.ask(question, options, config);
        byId("status").textContent = answer.summary;
      } else await GridFlexAgents.run(options);
    } catch(e) {
      if (last) render(last);
      fail(e.message);
    } finally {
      busy = false;
      if (pending) interactive.forEach(x=>{x.inert=false;});
    }
  }
  byId("questionForm").onsubmit = e => {
    e.preventDefault();
    const question = byId("query").value.trim();
    if (!question) return fail("Please type a question.");
    const key = byId("modelPanel").open ? byId("apiKey").value.trim() : "";
    byId("apiKey").value = "";
    update(state,question,key);
  };
  byId("apiKey").onkeydown = e => {
    if (e.key === "Enter") {
      e.preventDefault();
      byId("query").focus();
    }
  };
  byId("query").onkeydown = e => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      byId("questionForm").requestSubmit();
    }
  };
  byId("modelPanel").ontoggle = () => { if (!byId("modelPanel").open) byId("apiKey").value = ""; };
  byId("rows").onchange = e => {
    const name = e.target.dataset.strategy;
    const offline = e.target.checked ? state.offline.filter(s=>s!==name) : [...state.offline,name];
    update({...state, offline});
  };
  for (const id of ["site","scenario"]) byId(id).onchange = e=>update({...state,[id]:e.target.value});
  buttons.forEach(b=>{b.onclick=()=>update({...state,goal:b.dataset.goal});});
  byId("outage").onclick = () => {
    if (last?.selected) update({...state,offline:[...state.offline,last.selected]});
  };
  byId("restore").onclick = ()=>update({...state,offline:[]});
  byId("reset").onclick = () => {
    byId("questionForm").reset();
    byId("modelPanel").open = false;
    update(start);
  };
  byId("download").onclick = () => {
    if (!last) return;
    const link = make("a");
    const {modelExplanation, ...verified} = last;
    link.href = URL.createObjectURL(new Blob([JSON.stringify(verified,null,2)], {type:"application/json"}));
    link.download = "gridflex-" + state.site + "-" + state.scenario + "-" + state.goal + ".json";
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),10000);
  };
  byId("download").disabled = true;
  update(start);
})();
