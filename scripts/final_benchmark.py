"""Measure the final paired benchmark and keep historical research artifacts intact."""

import argparse
import csv
import json
import platform
from collections import Counter, defaultdict
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from random import Random
from statistics import mean, median, stdev

import psutil

from scripts.benchmark import benchmark, dump

BOOTSTRAP_SEED = 46154
RESAMPLES = 2000
METRICS = ("cost", "peak", "emissions", "wear", "solar_use", "shed_kwh")


def environment(*packages):
    def installed(package):
        try:
            return version(package)
        except PackageNotFoundError:
            return None

    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor() or None,
        "python": platform.python_version(),
        "logical_cpus": psutil.cpu_count(),
        "physical_cpus": psutil.cpu_count(logical=False),
        "memory_bytes": psutil.virtual_memory().total,
        "versions": {name: installed(name) for name in packages},
    }


def paired_estimate(groups, *, resamples=RESAMPLES):
    values = [value for group in groups.values() for value in group]
    if not values:
        return {"paired": 0}
    average = mean(values)
    result = {"paired": len(values), "mean_delta": average, "median_delta": median(values)}
    if len(values) > 1:
        sd = stdev(values)
        rng = Random(BOOTSTRAP_SEED)
        estimates = sorted(
            sum(rng.choice(group) for group in groups.values() for _ in group) / len(values)
            for _ in range(resamples)
        )
        result.update(
            paired_standardized_effect=average / sd if sd else None,
            stratified_bootstrap_ci95=[
                estimates[round(0.025 * (resamples - 1))],
                estimates[round(0.975 * (resamples - 1))],
            ],
        )
    return result


def paired_contrasts(cases):
    pairs = defaultdict(lambda: {metric: defaultdict(list) for metric in METRICS})
    reference_values = defaultdict(lambda: {metric: [] for metric in METRICS})
    for case in cases:
        verified = {row["name"]: row for row in case["entries"] if row["valid"]}
        if not (winner := verified.get(case["winner"])):
            continue
        comparisons = {
            "business_as_usual": case["baseline"],
            "central_highs": verified.get("PowerX"),
            "linear_dispatch": verified.get("LinearDispatch"),
        }
        for label, reference in comparisons.items():
            if reference is None or not reference["valid"]:
                continue
            for metric in METRICS:
                difference = winner[metric] - reference[metric]
                pairs[label][metric][case["kind"]].append(0.0 if abs(difference) < 1e-9 else difference)
                reference_values[label][metric].append(reference[metric])
    result = {}
    for label, metrics in pairs.items():
        report = {}
        for key, deltas in metrics.items():
            estimate = paired_estimate(deltas)
            estimate["reference_mean"] = mean(reference_values[label][key])
            estimate["winner_mean"] = estimate["reference_mean"] + estimate["mean_delta"]
            report[key] = estimate
        result[label] = {"excluded": len(cases) - report["cost"]["paired"], "metrics": report}
    return result


def csv_rows(cases):
    for case in cases:
        headline = {
            "scenario": case["kind"],
            "seed": case["seed"],
            "uncertainty": case["uncertainty"],
            "result_status": case["status"],
        }
        yield {
            **headline,
            "name": "BusinessAsUsual",
            "selected": False,
            **{key: case["baseline"][key] for key in (*METRICS, "valid", "violations")},
        }
        yield from (
            {**headline, **entry, "selected": entry["name"] == case["winner"]}
            for entry in case["entries"]
        )


def write_csv(path, cases):
    rows = list(csv_rows(cases))
    fields = sorted({key for row in rows for key in row})
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: json.dumps(value, separators=(",", ":")) if isinstance(value, list) else value
                    for key, value in row.items()
                }
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=105, choices=range(1, 10001), metavar="1..10000")
    parser.add_argument("--output-dir", type=Path, default=Path("benchmarks/final"))
    args = parser.parse_args()
    result = benchmark(args.count, extended=True, seed_offset=21000, vary_uncertainty=True)
    cases = result.pop("cases")
    result.pop("aggregate")
    result.update(
        environment=environment("numpy", "scipy", "onnxruntime", "pydantic"),
        measured_at=datetime.now(timezone.utc).isoformat(),
        methodology={
            "scenario_seed_start": 21000,
            "stress_seed_start": 76000,
            "stress_seed_stride": 8,
            "uncertainty_bands": [0.05, 0.12, 0.24],
            "bootstrap_seed": BOOTSTRAP_SEED,
            "bootstrap_resamples": RESAMPLES,
        },
        paired_contrasts=paired_contrasts(cases),
        baseline_valid=sum(case["baseline"]["valid"] for case in cases),
        competitive_valid=sum(case["winner"] is not None for case in cases),
        selection_counts=dict(Counter(case["winner"] for case in cases if case["winner"] is not None)),
        central_solver_status={
            status: sum(
                row["solver_status"] == status
                for case in cases
                for row in case["entries"]
                if row["name"] == "PowerX"
            )
            for status in ("optimal", "feasible", "infeasible")
        },
    )
    dump(args.output_dir / "summary.json", result)
    write_csv(args.output_dir / "results.csv", cases)
    print(
        json.dumps(
            {key: row["metrics"]["cost"] for key, row in result["paired_contrasts"].items()}, indent=2
        )
    )


if __name__ == "__main__":
    main()
