// Rebuild the public, read-only projection from the generated benchmark record.
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const source = "../../benchmarks/heldout/";
const read = file => readFileSync(new URL(source + file, import.meta.url), "utf8").replaceAll("\r\n", "\n");
const raw = read("cases.jsonl");
const digest = createHash("sha256").update(raw).digest("hex");
const summary = JSON.parse(read("summary.json"));
if (summary.cases_sha256_lf !== digest) throw new Error("Benchmark and generation record differ");

const columns = ["valid", "cost", "peak", "emissions", "reward", "shed_kwh"];
const cases = raw.trim().split("\n").map(line => {
  const { seed, building, kind, rows, allowed_unserved_kwh } = JSON.parse(line);
  const scores = Object.fromEntries(Object.entries(rows).map(([name, row]) =>
    [name, columns.map(key => row[key] ?? null)]));
  return { seed, site: building, scenario: kind, allowed: allowed_unserved_kwh, scores };
});
if (cases.length !== 180) throw new Error("Unexpected benchmark coverage");
const bundle = { source: "benchmarks/heldout/cases.jsonl", provenance: summary.provenance,
  sha256: digest, columns, cases };
const target = new URL("./agent-cases.json", import.meta.url);
const output = JSON.stringify(bundle) + "\n";
if (pathToFileURL(process.argv[1]).href !== import.meta.url || process.argv.includes("--check")) {
  if (readFileSync(target, "utf8").replaceAll("\r\n", "\n") !== output) throw new Error("Stale agent-cases.json");
} else writeFileSync(target, output);
console.log(`${cases.length} synthetic trials projected from ${digest}`);
