import argparse
import json
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean

import psutil

from gridflex.adversarial import suite
from gridflex.scenarios import Kind, ScenarioSettings
from gridflex.simulation import run


def benchmark(count=105):
    from gridflex.forecasting import metadata

    started = time.perf_counter()
    process = psutil.Process()
    cases, samples = [], defaultdict(list)
    peak = process.memory_info().rss
    categories = list(Kind)
    for i in range(count):
        kind = categories[i % len(categories)]
        settings = ScenarioSettings(kind=kind, seed=10000 + i, uncertainty=[0.05, 0.12, 0.24][i % 3])
        result = run(settings, seed=65000 + i * 8)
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
                robustness=miner["scores"]["robustness"],
                stress=miner["stress"],
                response_bytes=len(json.dumps(miner["dispatch"], separators=(",", ":"))),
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
        }
        if valid:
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
    args = cli.parse_args()
    demo = run(ScenarioSettings(), seed=4492)
    dump(Path("apps/web/public/demo.json"), demo)
    results = benchmark(args.count)
    dump(Path("benchmarks/measured.json"), results)
    public = {k: v for k, v in results.items() if k != "cases"}
    dump(Path("apps/web/public/benchmarks.json"), public)
    print(
        json.dumps(
            {k: v for k, v in public.items() if k not in ("adversarial", "forecast_ablation")}, indent=2
        )
    )


if __name__ == "__main__":
    main()
