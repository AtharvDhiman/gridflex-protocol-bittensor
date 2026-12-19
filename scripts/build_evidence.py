"""Create the browser's compact, reproducible evidence snapshot from public records."""

import json
from pathlib import Path

from scripts.compare_trials import validate_summary

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "apps/web/public/validation.json"


def record(path):
    return json.loads((ROOT / "benchmarks" / path).read_text(encoding="utf-8"))


def build():
    recovery = record("continuity/summary.json")
    validate_summary(recovery)
    trial = record("heldout/summary.json")
    control = record("reward-policy-v1.json")
    meter = record("commercial/months.json")
    if (
        trial["provenance"] != "offline-synthetic-holdout-v1"
        or control["chain_writes"] is not False
        or control["policy"] != "equivalent-v1"
        or control["provenance"] != "local-synthetic-dispatch-replay"
        or meter["source"]["doi"] != "https://doi.org/10.24432/C58K54"
        or set(meter["periods"]) != {"2007-05", "2008-04", "2008-09"}
        or not meter["scope"].startswith("Simulated battery, tariff and fees.")
    ):
        raise ValueError("Unexpected benchmark provenance")
    comparisons = {}
    for label, key in (
        ("LinearDispatch", "competition_vs_LinearDispatch"),
        ("PowerX", "competition_vs_PowerX"),
        ("Central portfolio", "competition_vs_central_portfolio"),
        ("Business as usual", "competition_vs_BusinessAsUsual"),
        ("Without LinearDispatch", "without_linear_vs_competition"),
        ("Without both", "without_both_vs_competition"),
    ):
        comparison = trial["comparisons"][key]
        values = comparison["metrics"]
        comparisons[label] = {
            "paired": comparison["paired"],
            "delta": {k: round(values[k]["mean_delta"], 4) for k in ("cost", "peak", "emissions", "wear")},
            "interval": [round(v, 4) for v in values["cost"]["stratified_bootstrap_ci95"]],
            "mean": round(values["cost"]["policy_mean"], 4),
            "reference": round(values["cost"]["reference_mean"], 4),
        }
    return {
        "recorded": recovery["completed_at"],
        "steps": recovery["steps"],
        "comparisons": comparisons,
        "cases": trial["scenario_count"],
        "wins": trial["selections"]["competition"]["counts"],
        "withoutPrimary": trial["selections"]["without_linear"]["counts"],
        "withoutBoth": trial["selections"]["without_both"]["counts"],
        "credits": {
            key: row["combined_weight_slots_0_and_2"]
            for key, row in control["controls"].items()
            if key in ("two_plans", "0", "0.01", "0.02")
        },
        "site": {
            "source": meter["source"],
            "demandRate": meter["assumptions"]["demand_eur_kw"],
            "months": [
                {
                    "month": month,
                    "days": row["days"],
                    "saving": row["bills"]["idle"]["portfolio_saving_before_fee_eur"],
                    "vsSpread": row["bills"]["Spread"]["portfolio_saving_before_fee_eur"],
                }
                for month, row in meter["periods"].items()
            ],
        },
    }


if __name__ == "__main__":
    OUTPUT.write_text(json.dumps(build(), indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
