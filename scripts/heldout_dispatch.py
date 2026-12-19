"""Compare GridFlex and centralized selection on an offline, fixed synthetic holdout."""

import argparse
import json
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from statistics import mean

from gridflex.energy import check
from gridflex.incentives import evaluate
from gridflex.optimization import baseline
from gridflex.protocol import WEIGHTS, Dispatch
from gridflex.scenarios import Kind, ScenarioSettings, make_challenge
from gridflex.simulation import run
from scripts.benchmark import dump
from scripts.final_benchmark import BOOTSTRAP_SEED, RESAMPLES, environment, paired_estimate

SEED_START = 7_210_000
RANK_START = 7_300_000
EVAL_START = 7_400_000
BLIND_REPLAYS = 8
REPEATS = 4
PROFILES = (
    dict(
        building="campus", battery_kwh=120, ev_kwh=82, solar_scale=1, peak_price=0.39, uncertainty=0.12
    ),
    dict(
        building="commercial",
        battery_kwh=85,
        ev_kwh=38,
        solar_scale=1.15,
        peak_price=0.32,
        uncertainty=0.05,
    ),
    dict(
        building="industrial",
        battery_kwh=165,
        ev_kwh=115,
        solar_scale=0.8,
        peak_price=0.5,
        uncertainty=0.24,
    ),
)
LINEAR = "LinearDispatch"
POWER = "PowerX"
BASE = "BusinessAsUsual"
SOLVERS = {LINEAR, POWER, "GridAlpha", "EcoMind", "PredictGrid", "ResilienceAI", "RollingReserve"}
METRICS = ("cost", "peak", "emissions", "wear", "shed_kwh", "blind_robustness")
COMPARISONS = (
    ("competition", BASE),
    ("competition", LINEAR),
    ("competition", POWER),
    ("competition", "central_portfolio"),
    ("without_linear", "competition"),
    ("without_linear", POWER),
    ("without_both", "competition"),
)


def scenarios():
    seed = SEED_START
    for _ in range(REPEATS):
        for profile in PROFILES:
            for kind in Kind:
                yield ScenarioSettings(seed=seed, kind=kind, **profile)
                seed += 1


def choose(rows):
    """Freeze choices using only the submitted, deadline-verified information."""
    valid = {name: row for name, row in rows.items() if row["valid"]}
    pool = set(valid) - {BASE}

    def winner(excluded=()):
        return min(pool.difference(excluded), key=lambda k: (-valid[k]["reward"], k), default=None)

    return {
        "competition": winner(),
        "central_portfolio": min(pool, key=lambda k: (valid[k]["cost"], k), default=None),
        "without_linear": winner({LINEAR}),
        "without_both": winner({LINEAR, POWER}),
        **{name: name if name in valid else None for name in (BASE, LINEAR, POWER)},
    }


def measure(settings):
    index = settings.seed - SEED_START
    ranking_seed = RANK_START + index * 4
    blind_seed = EVAL_START + index * BLIND_REPLAYS
    result = run(settings, heavy=True, seed=ranking_seed, extended=True)
    challenge = make_challenge(settings)
    if result["challenge"] != challenge.model_dump():
        raise ValueError("Challenge mismatch")
    candidates = {item["name"]: item for item in result["miners"]}
    if result["status"] != "reference-unavailable" and set(candidates) != SOLVERS:
        raise ValueError("Expected all seven solvers. Check demand.onnx and training dependencies.")
    base = baseline(challenge)
    reference = check(challenge, base)
    rows = {}
    for name, item in candidates.items():
        rows[name] = {
            "reward": item["reward"],
            "latency_ms": item["verified_latency_ms"],
            "solver_status": item["dispatch"]["solver_status"],
            **{k: item["report"][k] for k in (*METRICS[:-1], "valid", "violations")},
        }
    rows[BASE] = {k: result["baseline"][k] for k in (*METRICS[:-1], "valid", "violations")}
    choices = choose(rows)
    if choices["competition"] != result["winner"]:
        raise ValueError("Selection differs from the simulation")
    # Only now test each valid schedule against the same unseen realizations.
    for name, row in rows.items():
        if not row["valid"]:
            continue
        dispatch = base if name == BASE else Dispatch.model_validate(candidates[name]["dispatch"])
        test = evaluate(
            challenge,
            dispatch,
            reference,
            row.get("latency_ms", 0),
            list(range(blind_seed, blind_seed + BLIND_REPLAYS)),
            result.get("allowed_unserved_kwh", 0),
        )
        if not test["report"]["valid"]:
            raise ValueError(f"Frozen dispatch failed revalidation: {name}")
        row["blind_robustness"] = test["scores"]["robustness"]
    return {
        "seed": settings.seed,
        "kind": settings.kind.value,
        "building": settings.building,
        "ranking_seed": ranking_seed,
        "blind_seed": blind_seed,
        "challenge_digest": challenge.digest(),
        "status": result["status"],
        "allowed_unserved_kwh": result.get("allowed_unserved_kwh"),
        "choices": choices,
        "rows": rows,
    }


def comparison(cases, policy, reference, *, resamples=RESAMPLES):
    pairs = []
    for case in cases:
        left, right = (case["choices"][key] for key in (policy, reference))
        if left is not None and right is not None:
            pairs.append(((case["building"], case["kind"]), case["rows"][left], case["rows"][right]))
    metrics = {}
    if pairs:
        for metric in METRICS:
            groups = defaultdict(list)
            for stratum, winner, control in pairs:
                diff = winner[metric] - control[metric]
                groups[stratum].append(0.0 if abs(diff) < 1e-9 else diff)
            metrics[metric] = {
                "policy_mean": mean(row[1][metric] for row in pairs),
                "reference_mean": mean(row[2][metric] for row in pairs),
                **paired_estimate(groups, resamples=resamples),
            }
    return {"paired": len(pairs), "excluded": len(cases) - len(pairs), "metrics": metrics}


def summarize(cases, *, resamples=RESAMPLES):
    selections = {}
    for key in cases[0]["choices"]:
        choices = Counter(case["choices"][key] for case in cases)
        missing = choices.pop(None, 0)
        selections[key] = {"feasible": len(cases) - missing, "missing": missing, "counts": dict(choices)}
    return {
        "provenance": "offline-synthetic-holdout-v1",
        "method": {
            "profiles": list(PROFILES),
            "kind_order": list(Kind),
            "replicates_per_cell": REPEATS,
            "first_seed": SEED_START,
            "ranking_seed_start": RANK_START,
            "ranking_replays": 4,
            "blind_seed_start": EVAL_START,
            "blind_replays": BLIND_REPLAYS,
            "reward_weights": WEIGHTS,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "resamples": resamples,
            "strata": ["building", "kind"],
            "delta": "policy minus reference on feasible pairs",
            "outage_method": "Remove solver replies after local simulation, retaining the feasibility reference.",
        },
        "scenario_count": len(cases),
        "statuses": dict(Counter(case["status"] for case in cases)),
        "selections": selections,
        "comparisons": {
            f"{policy}_vs_{reference}": comparison(cases, policy, reference, resamples=resamples)
            for policy, reference in COMPARISONS
        },
    }


def verify(directory):
    """Audit the frozen selection and statistics without timing solvers again."""
    data = (directory / "cases.jsonl").read_bytes().replace(b"\r\n", b"\n")
    report = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    if sha256(data).hexdigest() != report["cases_sha256_lf"]:
        raise ValueError("The case rows differ from the reported input")
    cases = [json.loads(line) for line in data.splitlines()]
    for i, (case, settings) in enumerate(zip(cases, scenarios(), strict=True)):
        if (
            case["seed"] != settings.seed
            or case["kind"] != settings.kind
            or case["building"] != settings.building
            or case["ranking_seed"] != RANK_START + 4 * i
            or case["blind_seed"] != EVAL_START + BLIND_REPLAYS * i
            or case["choices"] != choose(case["rows"])
            or any(
                not 0 <= row["blind_robustness"] <= 1 for row in case["rows"].values() if row["valid"]
            )
        ):
            raise ValueError(f"Unexpected case or selection at index {i}")
    for key, result in summarize(cases).items():
        if report[key] != result:
            raise ValueError(f"Recalculation mismatch for {key}")
    return len(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("benchmarks/heldout"))
    parser.add_argument(
        "--verify", action="store_true", help="Recompute choices and paired intervals only"
    )
    args = parser.parse_args()
    output = args.output_dir
    if args.verify:
        print(f"Reproduced selections and paired estimates for {verify(output)} archived cases")
        return
    started = time.perf_counter()
    cases = []
    for index, settings in enumerate(scenarios(), 1):
        cases.append(measure(settings))
        if index % len(Kind) == 0:
            print(f"Measured {index} held-out cases", flush=True)
    data = b"".join(
        (json.dumps(case, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        for case in cases
    )
    summary = {
        "environment": environment("numpy", "scipy", "onnxruntime", "pydantic"),
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "simulation_time_s": time.perf_counter() - started,
        "cases_sha256_lf": sha256(data).hexdigest(),
        **summarize(cases),
    }
    output.mkdir(exist_ok=True, parents=True)
    (output / "cases.jsonl").write_bytes(data)
    dump(output / "summary.json", summary)
    print(json.dumps(summary["selections"], indent=2))


if __name__ == "__main__":
    main()
