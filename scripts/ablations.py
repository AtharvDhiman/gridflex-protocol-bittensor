"""Isolated counterfactuals. Production feasibility and scoring always use the full verifier."""

import json
from pathlib import Path
from statistics import mean

from gridflex.energy import check
from gridflex.optimization import optimize
from gridflex.protocol import WEIGHTS, Challenge
from gridflex.scenarios import Kind, ScenarioSettings, make_challenge, realized_step
from gridflex.simulation import run


def run_ablations(count=45):
    cases = []
    kinds = list(Kind)
    for i in range(count):
        settings = ScenarioSettings(
            kind=kinds[i % len(kinds)], seed=10000 + i, uncertainty=[0.05, 0.12, 0.24][i % 3]
        )
        seed = 65000 + i * 8
        result = run(settings, seed=seed)
        valid = [row for row in result["miners"] if row["report"]["valid"]]
        if not valid:
            continue
        selected = valid[0]
        best_no_stress = max(valid, key=lambda row: row["reward"] - row["contributions"]["robustness"])
        best_no_health = max(valid, key=lambda row: row["reward"] - row["contributions"]["battery"])
        unguarded = max(
            result["miners"], key=lambda row: sum(row["scores"][k] * w for k, w in WEIGHTS.items())
        )
        c = make_challenge(settings)
        observed = [realized_step(c, seed, h) for h in range(c.n)]
        raw = c.model_dump()
        raw.update(load_kw=[x[0] for x in observed], solar_kw=[x[1] for x in observed], buildings={})
        oracle = Challenge.model_validate(raw)
        metric = check(
            oracle,
            optimize(oracle),
            allowed_unserved=1e9 if any(limit == 0 for limit in c.grid_kw) else 0,
        )
        single = next((row for row in valid if row["name"] == "PowerX"), None)
        predictor = next((row for row in valid if row["name"] == "PredictGrid"), None)
        cases.append(
            {
                "seed": settings.seed,
                "full": selected["name"],
                "no_uncertainty": best_no_stress["name"],
                "no_battery_component": best_no_health["name"],
                "no_feasibility_gate_valid": unguarded["report"]["valid"],
                "full_reward": selected["reward"],
                "single_reward": single["reward"] if single else None,
                "forecast_cost": predictor["report"]["cost"] if predictor else None,
                "no_forecast_guidance_cost": single["report"]["cost"] if single else None,
                "scenario_oracle_cost": metric.cost if metric.valid else None,
            }
        )
    result = {
        "provenance": "synthetic-counterfactuals",
        "cases": cases,
        "uncertainty_changed_winner": sum(row["full"] != row["no_uncertainty"] for row in cases),
        "battery_changed_winner": sum(row["full"] != row["no_battery_component"] for row in cases),
        "ungated_invalid_winners": sum(not row["no_feasibility_gate_valid"] for row in cases),
        "mean_full_reward": mean(row["full_reward"] for row in cases),
        "mean_single_reward": mean(
            row["single_reward"] for row in cases if row["single_reward"] is not None
        ),
    }
    return result


if __name__ == "__main__":
    record = run_ablations()
    Path("benchmarks/ablations.json").write_text(json.dumps(record, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in record.items() if k != "cases"}, indent=2))
