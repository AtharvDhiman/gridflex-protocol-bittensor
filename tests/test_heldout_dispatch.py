import json
from collections import Counter
from pathlib import Path

import pytest

from gridflex.scenarios import Kind
from scripts import heldout_dispatch as study


def test_balanced_holdout_and_disjoint_stress_seeds():
    settings = list(study.scenarios())
    cells = Counter((s.building, s.kind) for s in settings)
    assert len(cells) == len(Kind) * len(study.PROFILES)
    assert set(cells.values()) == {study.REPEATS}
    scenarios = {s.seed for s in settings}
    assert len(scenarios) == len(settings)
    old = set(range(10_000, 10_105)) | set(range(21_000, 21_105))
    ranking = set(range(study.RANK_START, study.RANK_START + len(settings) * 4))
    evaluation = set(range(study.EVAL_START, study.EVAL_START + len(settings) * study.BLIND_REPLAYS))
    assert not old.intersection(scenarios)
    assert not scenarios.intersection(ranking | evaluation)
    assert not evaluation.intersection(ranking)


def test_frozen_choices_respect_validity_and_keep_central_portfolio_separate():
    rows = {
        study.BASE: {"valid": True, "cost": 2},
        study.LINEAR: {"valid": True, "reward": 0.99, "cost": 9},
        study.POWER: {"valid": True, "reward": 0.89, "cost": 7},
        "EcoMind": {"valid": True, "reward": 0.8, "cost": 8},
        "GridAlpha": {"valid": False, "reward": 1, "cost": 1},
    }
    selections = study.choose(rows)
    assert selections["competition"] == study.LINEAR
    assert selections["central_portfolio"] == study.POWER
    assert selections["without_linear"] == study.POWER
    assert selections["without_both"] == "EcoMind"
    rows["EcoMind"]["blind_robustness"] = 1
    assert study.choose(rows) == selections
    del rows["EcoMind"]
    assert study.choose(rows)["without_both"] is None
    rows[study.LINEAR]["valid"] = rows[study.POWER]["valid"] = False
    assert study.choose(rows)["competition"] is None
    assert study.choose(rows)["central_portfolio"] is None


def test_comparisons_exclude_missing_pairs_and_report_sign():
    def case(cost, ref_cost):
        return {
            "building": "campus",
            "kind": "outage",
            "choices": {"policy": "A" if cost is not None else None, "control": "B"},
            "rows": {
                "A": dict.fromkeys(study.METRICS, cost),
                "B": dict.fromkeys(study.METRICS, ref_cost),
            },
        }

    data = study.comparison(
        [case(9, 8), case(15, 12), case(None, 100)], "policy", "control", resamples=50
    )
    assert data["paired"] == 2 and data["excluded"] == 1
    assert data["metrics"]["cost"]["mean_delta"] == 2
    assert data["metrics"]["cost"]["reference_mean"] == 10
    assert study.comparison([case(None, 100)], "policy", "control")["metrics"] == {}


def test_real_dispatch_scoring_uses_unseen_stress_replays(monkeypatch):
    seen = []
    evaluate = study.evaluate

    def inspect(challenge, dispatch, reference, latency, seeds, cap):
        seen.append(seeds)
        return evaluate(challenge, dispatch, reference, latency, seeds, cap)

    monkeypatch.setattr(study, "evaluate", inspect)
    case = study.measure(next(study.scenarios()))
    assert set(case["rows"]) == {study.BASE} | study.SOLVERS
    assert len(seen) == sum(item["valid"] for item in case["rows"].values())
    assert seen and all(seeds == list(range(study.EVAL_START, study.EVAL_START + 8)) for seeds in seen)
    assert case["choices"] == study.choose(case["rows"])


def test_recorded_comparisons_reproduce_from_heldout_candidate_rows():
    directory = Path(__file__).resolve().parents[1] / "benchmarks/heldout"
    assert study.verify(directory) == 180


def test_recalculation_rejects_a_mismatched_archive(tmp_path):
    (tmp_path / "cases.jsonl").write_bytes(b"{}\n")
    (tmp_path / "summary.json").write_text(json.dumps({"cases_sha256_lf": "0" * 64}), encoding="utf-8")
    with pytest.raises(ValueError, match="case rows differ"):
        study.verify(tmp_path)
