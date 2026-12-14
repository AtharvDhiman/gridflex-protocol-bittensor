import csv
from statistics import mean

import pytest

from scripts.final_benchmark import METRICS, paired_contrasts, paired_estimate, write_csv
from scripts.incentive_benchmark import compare, concentration, rank_correlation


def test_pairing_excludes_infeasible_references_and_keeps_comparisons_separate(tmp_path):
    def evaluated(cost, valid=True):
        return {**dict.fromkeys(METRICS, 0), "cost": cost, "valid": valid, "violations": []}

    scenarios = [
        {
            "kind": "normal",
            "seed": 1,
            "uncertainty": 0.05,
            "status": "complete",
            "winner": "GridAlpha",
            "baseline": evaluated(45),
            "entries": [
                {"name": "GridAlpha", **evaluated(30)},
                {"name": "PowerX", **evaluated(35)},
            ],
        },
        {
            "kind": "outage",
            "seed": 2,
            "uncertainty": 0.12,
            "status": "complete",
            "winner": "GridAlpha",
            "baseline": evaluated(80, valid=False),
            "entries": [
                {"name": "GridAlpha", **evaluated(50)},
                {"name": "PowerX", **evaluated(51)},
            ],
        },
    ]
    report = paired_contrasts(scenarios)
    assert report["business_as_usual"]["excluded"] == 1
    assert report["business_as_usual"]["metrics"]["cost"] == {
        "paired": 1,
        "mean_delta": -15,
        "median_delta": -15,
        "reference_mean": 45,
        "winner_mean": 30,
    }
    cost = report["central_highs"]["metrics"]["cost"]
    assert cost["mean_delta"] == mean([-5, -1])
    assert cost["reference_mean"] == mean([35, 51])
    assert cost["winner_mean"] == mean([30, 50])
    file = tmp_path / "all-entries.csv"
    write_csv(file, scenarios)
    with file.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 6
    assert any(
        row["name"] == "BusinessAsUsual" and row["scenario"] == "outage" and row["valid"] == "False"
        for row in rows
    )


def test_stratification_and_rank_metrics_have_interpretable_boundaries():
    example = {"outage": [2, 2], "peak": [4, 4]}
    assert paired_estimate(example)["stratified_bootstrap_ci95"] == [3, 3]
    left = {"a": 0.75, "b": 0.25}
    assert rank_correlation(left, left) == pytest.approx(1)
    right = {"a": 0.25, "b": 0.75}
    assert compare(left, right) == {
        "kendall_tau_b": pytest.approx(-1),
        "weight_total_variation": 0.5,
        "top_agreement": False,
    }
    assert concentration({}) == {"hhi": 0, "maximum": 0, "positive_slots": 0}
