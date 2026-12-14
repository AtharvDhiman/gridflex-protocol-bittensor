import argparse
import csv
import json
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, pstdev, quantiles

import psutil

from gridflex.adversarial import suite
from gridflex.scenarios import Kind, ScenarioSettings
from gridflex.simulation import run


def benchmark(count=105, *, extended=False, seed_offset=10000, vary_uncertainty=False):
    from gridflex.forecasting import metadata

    started = time.perf_counter()
    process = psutil.Process()
    cases, samples = [], defaultdict(list)
    peak = process.memory_info().rss
    categories = list(Kind)
    for i in range(count):
        kind = categories[i % len(categories)]
        uncertainty_index = (i + i // len(categories)) % 3 if vary_uncertainty else i % 3
        settings = ScenarioSettings(
            kind=kind,
            seed=seed_offset + i,
            uncertainty=[0.05, 0.12, 0.24][uncertainty_index],
        )
        result = run(settings, seed=55000 + seed_offset + i * 8, extended=extended)
        row = {
            "kind": kind,
            "seed": settings.seed,
            "uncertainty": settings.uncertainty,
            "winner": result["winner"],
            "status": result["status"],
            "baseline": {k: v for k, v in result["baseline"].items() if k != "soc"},
            "entries": [],
        }
        for miner in result["miners"]:
            record = {
                key: miner["report"][key]
                for key in (
                    "cost",
                    "peak",
                    "emissions",
                    "wear",
                    "valid",
                    "solar_use",
                    "critical_fraction",
                    "ev_kwh",
                    "shed_kwh",
                    "violations",
                )
            }
            record.update(
                name=miner["name"],
                reward=miner["reward"],
                latency_ms=miner["verified_latency_ms"],
                validator_ms=miner.get("validator_ms"),
                solver_status=miner["dispatch"]["solver_status"],
                robustness=miner["scores"]["robustness"],
                stress=miner["stress"],
                response_bytes=len(json.dumps(miner["dispatch"], separators=(",", ":"))),
                cost_delta_vs_baseline=miner["report"]["cost"] - result["baseline"]["cost"],
                peak_delta_vs_baseline=miner["report"]["peak"] - result["baseline"]["peak"],
            )
            samples[miner["name"]].append(record)
            row["entries"].append(record)
        cases.append(row)
        peak = max(peak, process.memory_info().rss)
        if (i + 1) % 15 == 0:
            print(f"Verified scenarios: {i + 1}/{count}", flush=True)
    summary = []
    for name, values in samples.items():
        valid = [row for row in values if row["valid"]]
        item = {
            "name": name,
            "runs": len(values),
            "valid": len(valid),
            "mean_reward": mean(v["reward"] for v in values),
            "latency_ms": mean(v["latency_ms"] for v in values),
            "failure_rate": 1 - len(valid) / len(values),
            "median_latency_ms": median(v["latency_ms"] for v in values),
        }
        if len(values) > 1:
            item["p95_latency_ms"] = quantiles(
                [v["latency_ms"] for v in values], n=20, method="inclusive"
            )[-1]
        if valid:
            costs = [v["cost"] for v in valid]
            item.update(median_cost=median(costs), worst_cost=max(costs), cost_stddev=pstdev(costs))
            timings = [v["validator_ms"] for v in valid if v["validator_ms"] is not None]
            if timings:
                item["mean_validator_ms"] = mean(timings)
            item.update(
                {
                    f"mean_{key}": mean(v[key] for v in valid)
                    for key in (
                        "cost",
                        "peak",
                        "emissions",
                        "wear",
                        "solar_use",
                        "robustness",
                        "response_bytes",
                    )
                }
            )
        summary.append(item)
    paired = [
        (
            row["baseline"]["cost"],
            next((x["cost"] for x in row["entries"] if x["name"] == row["winner"]), None),
            next((x["cost"] for x in row["entries"] if x["name"] == "PowerX" and x["valid"]), None),
        )
        for row in cases
    ]
    common = [
        (base, winner, solver)
        for base, winner, solver in paired
        if winner is not None and solver is not None
    ]
    return {
        "provenance": "recorded-synthetic-benchmark",
        "scenario_count": len(cases),
        "cases": cases,
        "summary": sorted(summary, key=lambda x: -x["mean_reward"]),
        "adversarial": suite(),
        "aggregate": {
            "paired_runs": len(common),
            "baseline_cost": mean(v[0] for v in common) if common else None,
            "winner_cost": mean(v[1] for v in common) if common else None,
            "centralized_cost": mean(v[2] for v in common) if common else None,
        },
        "runtime_s": time.perf_counter() - started,
        "peak_rss_mib": peak / 1024**2,
        "forecast_ablation": [
            {
                "model": m["id"],
                "fp32": m["metrics"],
                "persistence": m["persistence"],
                "seasonal": m["seasonal"],
                "int8": m["quantization"],
            }
            for m in metadata()
        ],
    }


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf8")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--count", type=int, default=105)
    cli.add_argument(
        "--extended", action="store_true", help="Include the LP and rolling-horizon strategies"
    )
    cli.add_argument("--output", type=Path, help="Write JSON and CSV without refreshing public assets")
    args = cli.parse_args()
    if not 1 <= args.count <= 10000:
        cli.error("--count must be between 1 and 10000")
    results = benchmark(args.count, extended=args.extended)
    dump(args.output or Path("benchmarks/measured.json"), results)
    public = {k: v for k, v in results.items() if k != "cases"}
    if args.output:
        rows = [
            {"scenario": row["kind"], "seed": row["seed"], **entry}
            for row in results["cases"]
            for entry in row["entries"]
        ]
        if rows:
            with args.output.with_suffix(".csv").open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
    else:
        dump(Path("apps/web/public/demo.json"), run(ScenarioSettings(), seed=4492))
        dump(Path("apps/web/public/benchmarks.json"), public)
    print(
        json.dumps(
            {k: v for k, v in public.items() if k not in ("adversarial", "forecast_ablation")}, indent=2
        )
    )


if __name__ == "__main__":
    main()
