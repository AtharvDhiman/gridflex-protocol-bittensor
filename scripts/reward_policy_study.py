"""Local, fixed-latency dispatch grouping controls. No peers, keys, ledger or chain."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from gridflex.energy import check
from gridflex.incentives import (
    DUPLICATE_POLICIES,
    EQUIVALENT_POLICY,
    WeightBook,
    evaluate,
    fingerprint,
)
from gridflex.protocol import Challenge, Dispatch
from gridflex.scenarios import Kind, ScenarioSettings
from gridflex.simulation import run
from scripts.benchmark import dump
from scripts.final_benchmark import environment

LATENCY_MS = 100.0
SEEDS = [11, 12, 13, 14]


def allocations(challenge, ranking, policy):
    book = WeightBook(duplicate_policy=policy)
    for block in range(1, 5):
        groups = book.record_round(challenge, block, ranking)
    return book.weights(4), groups


def interpolate(first, other, fraction):
    schedule = [
        a.model_copy(
            update={
                key: x * (1 - fraction) + getattr(b, key) * fraction for key, x in a.model_dump().items()
            }
        )
        for a, b in zip(first.schedule, other.schedule, strict=True)
    ]
    return first.model_copy(update={"schedule": schedule})


def compare(challenge, ranking):
    combined = {}
    for policy in DUPLICATE_POLICIES:
        weights, groups = allocations(challenge, ranking, policy)
        combined[policy] = weights.get(0, 0) + weights.get(2, 0)
        if policy == EQUIVALENT_POLICY:
            families = groups
    return {
        "rewards": [row["reward"] for row in ranking],
        "combined_weight_slots_0_and_2": combined,
        "groups": families,
    }


def study():
    controls, ordinary = {}, []
    for i, kind in enumerate(Kind):
        result = run(ScenarioSettings(kind=kind, seed=32000 + i), seed=97000 + 8 * i, extended=True)
        c = Challenge.model_validate(result["challenge"])
        baseline = check(c, Dispatch.model_validate(result["baseline_dispatch"]))
        cap = result["allowed_unserved_kwh"]
        plans = {row["name"]: Dispatch.model_validate(row["dispatch"]) for row in result["miners"]}

        def scored(uid, plan):
            return {
                "uid": uid,
                "dispatch": plan.model_dump(),
                "behavior_digest": fingerprint(plan),
                **evaluate(c, plan, baseline, LATENCY_MS, SEEDS, cap),
            }

        if kind == Kind.normal:
            first, other = plans["PowerX"], plans["LinearDispatch"]
            pair = [scored(0, first), scored(1, other)]
            controls["two_plans"] = compare(c, pair)
            for fraction in (0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.25):
                extra = scored(2, interpolate(first, other, fraction))
                controls[str(fraction)] = compare(c, [*pair, extra])

        names = sorted(plans)
        ranking = [scored(uid, plans[name]) for uid, name in enumerate(names)]
        _, groups = allocations(c, ranking, EQUIVALENT_POLICY)
        ordinary.append(
            {
                "challenge_id": c.challenge_id,
                "eligible": sum(row["reward"] > 0 for row in ranking),
                "groups": [[names[uid] for uid in group] for group in groups],
            }
        )

    return {
        "provenance": "local-synthetic-dispatch-replay",
        "chain_writes": False,
        "policy": EQUIVALENT_POLICY,
        "latency_ms_assumed": LATENCY_MS,
        "stress_seeds": SEEDS,
        "repetitions_per_case": 4,
        "controls": controls,
        "ordinary_strategies": ordinary,
        "ordinary_rounds_with_shared_credit": sum(len(r["groups"]) < r["eligible"] for r in ordinary),
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "environment": environment("scipy", "onnxruntime", "pydantic"),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=Path("benchmarks/reward-policy-v1.json"))
    args = cli.parse_args()
    data = study()
    dump(args.output, data)
    print(json.dumps({k: data[k] for k in ("controls", "ordinary_rounds_with_shared_credit")}, indent=2))
