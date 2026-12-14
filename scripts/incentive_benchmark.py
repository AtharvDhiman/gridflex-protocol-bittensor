"""Replay dispatches through independent scoring configurations in a local simulation."""

import argparse
import itertools
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pvariance

from scipy.stats import kendalltau

from gridflex.energy import check
from gridflex.incentives import WeightBook, evaluate, fingerprint, reward_weights
from gridflex.protocol import WEIGHTS, Challenge, Dispatch
from gridflex.scenarios import Kind, ScenarioSettings
from gridflex.simulation import run
from scripts.benchmark import dump
from scripts.final_benchmark import environment

POLICIES = {
    "balanced": WEIGHTS,
    "carbon_priority": reward_weights(
        {"cost": 22, "peak": 13, "robustness": 15, "carbon": 35, "battery": 10, "latency": 5}
    ),
    "resilience_priority": reward_weights(
        {"cost": 25, "peak": 15, "robustness": 35, "carbon": 10, "battery": 10, "latency": 5}
    ),
}


def row_scores(challenge, reference, candidates, cap, seeds, policy):
    return {
        name: evaluate(challenge, dispatch, reference, latency, seeds, cap, weights=policy)["reward"]
        for name, (dispatch, latency) in candidates.items()
    }


def rank_correlation(left, right):
    common = sorted(set(left) & set(right))
    if len(common) < 2:
        return None
    a, b = ([values[name] for name in common] for values in (left, right))
    if a == b and len(set(a)) < 2:
        return 1.0
    result = kendalltau(a, b)
    return float(result.statistic) if result.statistic == result.statistic else None


def compare(left, right):
    groups = set(left) | set(right)
    return {
        "kendall_tau_b": rank_correlation(left, right),
        "weight_total_variation": sum(abs(left.get(k, 0) - right.get(k, 0)) for k in groups) / 2,
        "top_agreement": max(left, key=left.get) == max(right, key=right.get)
        if left and right
        else None,
    }


def concentration(weights):
    return {
        "maximum": max(weights.values(), default=0),
        "hhi": sum(value**2 for value in weights.values()),
        "positive_slots": sum(value > 0 for value in weights.values()),
    }


def control_dispatch(challenge, first, other, cap):
    # A feasible numerically close dispatch may keep a different exact schedule signature.
    t = 0.01
    near = first.model_copy(
        update={
            "schedule": [
                a.model_copy(
                    update={
                        key: value * (1 - t) + getattr(b, key) * t
                        for key, value in a.model_dump().items()
                    }
                )
                for a, b in zip(first.schedule, other.schedule, strict=True)
            ]
        }
    )
    return (
        near if check(challenge, near, cap).valid and fingerprint(near) != fingerprint(first) else None
    )


def controls(cases):
    for challenge, reference, dispatches, cap in cases:
        primary = dispatches.get("PowerX")
        if not primary:
            continue
        first = primary[0]
        for name, (other, _) in dispatches.items():
            if name == "PowerX":
                continue
            if near := control_dispatch(challenge, first, other, cap):
                break
        else:
            continue
        honest = (first, 100.0)
        scenarios = {
            "two_independent": {"primary": honest, "other": (other, 100.0)},
            "exact_duplicate": {"primary": honest, "other": (other, 100.0), "candidate": honest},
            "near_duplicate": {"primary": honest, "other": (other, 100.0), "candidate": (near, 100.0)},
            "deadline": {
                "primary": honest,
                "other": (other, 100.0),
                "candidate": (first, challenge.budget_ms + 1),
            },
            "infeasible": {
                "primary": honest,
                "other": (other, 100.0),
                "candidate": (first.model_copy(update={"solver_status": "infeasible"}), 100.0),
            },
        }
        result = {}
        for label, players in scenarios.items():
            scores = row_scores(challenge, reference, players, cap, [11, 12, 13, 14], WEIGHTS)
            result[label] = {"scores": scores}
            names = list(players)
            for policy in ("observe", "share"):
                book = WeightBook(duplicate_policy=policy)
                for block in range(1, 5):
                    for uid, player in enumerate(names):
                        book.add(uid, block, scores[player], fingerprint(players[player][0]))
                weights = {names[uid]: value for uid, value in book.weights(4).items()}
                result[label][policy] = {"weights": weights, "concentration": concentration(weights)}
        churn = WeightBook()
        churn.add(0, 1, result["two_independent"]["scores"]["primary"])
        churn.add(1, 1, result["two_independent"]["scores"]["other"])
        churn.add(0, 2, 0)
        churn.add(1, 2, result["two_independent"]["scores"]["other"])
        churn.add(0, 3, result["two_independent"]["scores"]["primary"])
        churn.add(1, 3, result["two_independent"]["scores"]["other"])
        result["churn"] = {
            label: churn.weights(block)
            for label, block in (("before", 1), ("missed_round", 2), ("rejoined", 3), ("expired", 69))
        }
        return {"challenge_id": challenge.challenge_id, "other_strategy": name, "cases": result}
    raise RuntimeError("No compatible feasible dispatch pair for the numerical similarity control")


def study(count):
    categories = list(Kind)
    cases, replays = [], []
    for index in range(count):
        settings = ScenarioSettings(kind=categories[index % len(categories)], seed=32000 + index)
        result = run(settings, seed=97000 + index * 8, extended=True)
        if not result["miners"]:
            continue
        challenge = Challenge.model_validate(result["challenge"])
        entries = {
            row["name"]: (Dispatch.model_validate(row["dispatch"]), row["verified_latency_ms"])
            for row in result["miners"]
        }
        reference = check(challenge, Dispatch.model_validate(result["baseline_dispatch"]))
        cap = result["allowed_unserved_kwh"]
        cases.append((challenge, reference, entries, cap))
        variants = {
            "balanced-repeat": ("balanced", 0),
            "balanced-different-seeds": ("balanced", 4),
            "carbon-priority": ("carbon_priority", 0),
            "resilience-priority": ("resilience_priority", 0),
        }
        scores = {
            name: row_scores(
                challenge,
                reference,
                entries,
                cap,
                [97000 + index * 8 + shift + j for j in range(4)],
                POLICIES[policy],
            )
            for name, (policy, shift) in {"balanced": ("balanced", 0), **variants}.items()
        }
        replays.append({"kind": settings.kind, "seed": settings.seed, "scores": scores})
    names = list(replays[0]["scores"])
    miners = sorted({miner for row in replays for miner in row["scores"]["balanced"]})
    books = {name: WeightBook() for name in names}
    profile_rows = []
    for index, record in enumerate(replays, 1):
        for name, values in record["scores"].items():
            for uid, miner in enumerate(miners):
                dispatch_pair = cases[index - 1][2].get(miner)
                books[name].add(
                    uid,
                    index,
                    values.get(miner, 0),
                    fingerprint(dispatch_pair[0]) if dispatch_pair else None,
                )
        profile_rows.append(
            {
                name: {miners[uid]: weight for uid, weight in book.weights(index).items()}
                for name, book in books.items()
            }
        )
    distinct = [name for name in names if name != "balanced-repeat"]
    pairs = []
    for left, right in itertools.combinations(names, 2):
        correlations = [rank_correlation(row["scores"][left], row["scores"][right]) for row in replays]
        comparisons = [compare(weights[left], weights[right]) for weights in profile_rows]
        agreements = [row["top_agreement"] for row in comparisons if row["top_agreement"] is not None]
        pairs.append(
            {
                "validators": [left, right],
                "mean_round_kendall_tau_b": mean(corr for corr in correlations if corr is not None),
                "mean_weight_total_variation": mean(
                    row["weight_total_variation"] for row in comparisons
                ),
                "top_weight_agreement_rate": mean(agreements) if agreements else None,
                "final": comparisons[-1],
            }
        )
    totals = {
        name: dict(
            Counter(
                max(values, key=values.get) for weights in profile_rows if (values := weights.get(name))
            )
        )
        for name in names
    }
    stability = {
        name: mean(
            compare(previous[name], following[name])["weight_total_variation"]
            for previous, following in zip(profile_rows, profile_rows[1:])
        )
        for name in names
    }
    distribution = {
        kind: dict(
            Counter(
                max(scores["balanced"], key=scores["balanced"].get)
                for row in replays
                if row["kind"] == kind and (scores := row["scores"])
            )
        )
        for kind in categories
    }
    return {
        "provenance": "local-multiple-validator-score-replay",
        "seed_range": [32000, 32000 + count - 1],
        "attempted": count,
        "replayed": len(replays),
        "coefficients": POLICIES,
        "pairs": pairs,
        "final_weights": profile_rows[-1],
        "final_concentration": {
            name: concentration(values) for name, values in profile_rows[-1].items()
        },
        "rank_stability_mean_adjacent_weight_distance": stability,
        "mean_per_round_score_variance_across_policies": mean(
            pvariance(row["scores"][name][miner] for name in distinct)
            for row in replays
            for miner in row["scores"]["balanced"]
        ),
        "top_weight_slot_counts": totals,
        "top_round_scores_by_scenario_kind": distribution,
        "resilience_outlier_distance_from_other_validator_mean": sum(
            abs(
                profile_rows[-1]["resilience-priority"].get(miner, 0)
                - mean(
                    profile_rows[-1][name].get(miner, 0)
                    for name in distinct
                    if name != "resilience-priority"
                )
            )
            for miner in miners
        )
        / 2,
        "controls": controls(cases),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=45, choices=range(15, 151), metavar="15..150")
    parser.add_argument("--output", type=Path, default=Path("benchmarks/final/incentives.json"))
    args = parser.parse_args()
    result = study(args.rounds)
    result["measured_at"] = datetime.now(timezone.utc).isoformat()
    result["environment"] = environment("scipy", "onnxruntime", "pydantic")
    dump(args.output, result)
    print(
        json.dumps(
            {"replayed": result["replayed"], "concentration": result["final_concentration"]}, indent=2
        )
    )


if __name__ == "__main__":
    main()
