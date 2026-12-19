"use strict";
const el = id => document.getElementById(id);
const controls = el("controls");
const title = key => key.replaceAll("-", " ").replace(/^./, c => c.toUpperCase()).replace(/\bev\b/i, "EV");
const money = x => "$" + x.toFixed(2);
const sign = x => x < 0 ? "−" : x > 0 ? "+" : "";
const direction = x => x < 0 ? "down" : x > 0 ? "up" : "";
function add(parent, tag, content, klass) {
  const node = document.createElement(tag);
  node.textContent = content ?? "";
  if (klass) node.className = klass;
  parent.append(node);
  return node;
}
function plot(pairs) {
  const chart = el("plot");
  chart.replaceChildren();
  const max = Math.max(.01, ...pairs.map(p => Math.abs(p.delta)));
  const dx = 580 / Math.max(1, pairs.length);
  function draw(tag, props) {
    const item = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [name, value] of Object.entries(props)) item.setAttribute(name, value);
    chart.append(item);
    return item;
  }
  for (const y of [4, 54, 104, 154, 204]) {
    draw("line", {x1:0, x2:580, y1:y, y2:y, stroke:y === 104 ? "#757a7c" : "#303336"});
  }
  pairs.forEach(({delta}, i) => {
    const height = Math.max(1.5, 100 * Math.abs(delta) / max);
    const width = Math.min(42, dx * .8);
    draw("rect", {x:(i + .5) * dx - width / 2, y:104 - (delta > 0 ? height : 0),
      width, height, fill:delta === 0 ? "#989da0" : delta > 0 ? "#f2c77d" : "#8edab5"});
  });
}
function render(data) {
  const {paired, total, feasible, means, pairs, unmet, wins} = data;
  for (const [name, options] of [["site",data.sites],["condition",data.conditions]]) {
    const select = controls.elements[name];
    if (select.options.length === 1) {
      options.forEach(value => select.add(new Option(title(value), value)));
    }
  }
  el("count").textContent = total;
  el("message").textContent = paired ?
    paired + " of " + total + " cases comparable. Differences show selected plans minus reference." :
    "No comparable cases. The reference or selected plan was infeasible for every case in this selection.";
  el("metrics").replaceChildren();
  const card = (label, number, description, color) => {
    const article = add(el("metrics"), "article");
    add(article, "p", label);
    add(article, "strong", number, color);
    add(article, "small", description);
  };
  for (const [key,label,unit] of [["cost","Daily cost",""],["peak","Peak import"," kW"],["emissions","Daily CO₂"," kg"]]) {
    const item = means[key];
    const fmt = n => key === "cost" ? money(n) : n.toFixed(2);
    if (!item) card(label, "—", "No paired cases");
    else card(label, sign(item.delta) + fmt(Math.abs(item.delta)) + unit,
      fmt(item.selected) + " vs " + fmt(item.reference), direction(item.delta));
  }
  card("Feasible plans", feasible + " / " + total, unmet + " with load shedding");
  el("summary").textContent = paired ?
    pairs.filter(p => p.delta < 0).length + " of " + paired + " paired days cost less. Range " +
    [pairs[0],pairs.at(-1)].map(p => sign(p.delta)+money(Math.abs(p.delta))).join(" to ") + "." :
    "Choose a different reference to compare costs.";
  plot(pairs);
  el("plot").style.display = paired ? "block" : "none";
  document.querySelector(".legend").hidden = paired === 0;
  el("wins").replaceChildren();
  el("note").textContent = "Selections across all " + feasible + " feasible plans.";
  for (const [name,n] of Object.entries(wins).sort((a,b) => b[1]-a[1])) {
    const item = add(el("wins"),"li");
    add(item,"span",name);
    add(add(item,"div"),"i").style.width = (100*n/feasible) + "%";
    add(item,"strong",n);
  }
  el("rows").replaceChildren();
  for (const p of pairs) {
    const tr = add(el("rows"),"tr");
    for (const label of [p.id,title(p.site),title(p.condition),p.winner,p.reference,money(p.cost)]) add(tr,"td",label);
    add(tr,"td",sign(p.delta)+money(Math.abs(p.delta)),direction(p.delta));
  }
  document.querySelector("details").hidden = !paired;
  el("results").hidden = false;
}
let epoch = 0;
async function compare() {
  const active = ++epoch;
  const url = "/study?" + new URLSearchParams(new FormData(controls));
  el("message").textContent = "Comparing recorded plans…";
  el("results").hidden = true;
  el("count").textContent = "—";
  try {
    const response = await fetch(url, {signal:AbortSignal.timeout(15000)});
    if (!response.ok) throw Error();
    const data = await response.json();
    if (active !== epoch) return;
    if (data.provenance !== "offline-synthetic-holdout-v1") throw Error();
    render(data);
    el("data").href = url;
  } catch {
    if (active === epoch) el("message").textContent = "No data available. Reset to retry.";
  }
}
controls.addEventListener("change", compare);
controls.addEventListener("reset", () => setTimeout(compare, 0));
compare();
