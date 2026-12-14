"""Check every tracked ONNX graph and reproduce held-out comparisons without retraining artifacts."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

import numpy as np
import onnx
from sklearn.linear_model import Ridge
from sklearn.metrics import average_precision_score, f1_score

from gridflex.energy import check
from gridflex.forecasting import KINDS, MODELS, metadata, predict
from gridflex.optimization import baseline, optimize
from gridflex.ppo_inference import experimental_dispatch
from gridflex.scenarios import Kind, ScenarioSettings, make_challenge
from scripts.benchmark import dump
from scripts.final_benchmark import environment
from scripts.train_models import dataset, errors


def read_graph(path, checksum):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != checksum:
        raise ValueError(f"{path.name} differs from the registered SHA-256")
    graph = onnx.load_model_from_string(raw)
    onnx.checker.check_model(graph)
    return graph


def forecast_audit():
    x, y, residual = dataset()
    split, fit = 150 * 24, 120 * 24
    records = {record["id"]: record for record in metadata()}
    browser = Path("apps/web/public/models")
    browser_summary = {row["id"]: row for row in json.loads((browser / "registry.json").read_text())}
    rows = []
    for index, name in enumerate(KINDS):
        record = records[name]
        file = MODELS / f"{name}.onnx"
        graph = read_graph(file, record["sha256"])
        if browser_summary[name] != record or (browser / file.name).read_bytes() != file.read_bytes():
            raise ValueError(f"{file.name} browser payload or metadata differs from the tracked model")
        design = x.copy()
        if name == "anomaly":
            design[:, 4] = residual
        actual = y[split:, index]
        classic = Ridge(alpha=4).fit(design[:fit], y[:fit, index])
        expected = classic.predict(design[split:])
        onnx_result = np.asarray(predict(name, design[split:]), dtype=np.float32)
        if not np.isfinite(onnx_result).all():
            raise ValueError(f"{name} returned a nonfinite prediction")
        np.testing.assert_allclose(onnx_result, expected, rtol=0, atol=0.0003)
        persisted = x[split:, 2 + index] if index < 2 else y[split - 1 : -1, index]
        seasonal = y[split - 24 : -24, index]
        evaluation = {
            "model": errors(actual, onnx_result),
            "persistence": errors(actual, persisted),
            "seasonal": errors(actual, seasonal),
        }
        if name == "anomaly":
            evaluation["classification"] = {
                label: {
                    "average_precision": float(average_precision_score(actual, values)),
                    "f1": float(f1_score(actual, values > threshold)),
                }
                for label, values, threshold in (
                    ("model", onnx_result, record["metrics"]["threshold"]),
                    ("persistence", persisted, 0.5),
                    ("seasonal", seasonal, 0.5),
                )
            }
        if abs(evaluation["model"]["mae"] - record["metrics"]["mae"]) > 0.0003:
            raise ValueError(f"{name} held-out MAE differs from the model card")
        rows.append(
            {
                "id": name,
                "sha256": record["sha256"],
                "features": record["features"],
                "size_bytes": file.stat().st_size,
                "operators": [node.op_type for node in graph.graph.node],
                "inputs": [item.name for item in graph.graph.input],
                "outputs": [item.name for item in graph.graph.output],
                "browser_payload_identical": True,
                "max_abs_delta_refit_ridge": float(np.max(abs(expected - onnx_result))),
                "held_out_rows": len(actual),
                "interval_coverage": float(np.mean(abs(actual - onnx_result) <= record["interval_kwh"])),
                "metrics": evaluation,
            }
        )
    return rows


def ppo_audit():
    registered = json.loads((MODELS / "ppo-experimental.json").read_text(encoding="utf-8"))
    graph = read_graph(MODELS / "ppo-experimental.onnx", registered["sha256"])
    rows = []
    for recorded in registered["cases"]:
        challenge = make_challenge(
            ScenarioSettings(kind=Kind(recorded["kind"]), seed=recorded["seed"]), "ppo-held-out"
        )
        report = check(challenge, experimental_dispatch(challenge))
        reference = check(challenge, baseline(challenge))
        central = check(challenge, optimize(challenge))
        rows.append(
            {
                "kind": recorded["kind"],
                "seed": recorded["seed"],
                "valid": report.valid,
                "policy_cost": report.cost,
                "baseline_cost": reference.cost,
                "optimizer_cost": central.cost,
                "absolute_policy_cost_delta_from_registry": abs(report.cost - recorded["policy_cost"]),
            }
        )
    return {
        "sha256": registered["sha256"],
        "inputs": [item.name for item in graph.graph.input],
        "outputs": [item.name for item in graph.graph.output],
        "valid": sum(row["valid"] for row in rows),
        "tested": len(rows),
        "mean": {
            field: mean(row[field] for row in rows)
            for field in ("policy_cost", "baseline_cost", "optimizer_cost")
        },
        "max_cost_delta_from_registry": max(
            row["absolute_policy_cost_delta_from_registry"] for row in rows
        ),
        "cases": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("benchmarks/final/models.json"))
    parser.add_argument("--skip-ppo", action="store_true", help="Use when gymnasium is unavailable")
    args = parser.parse_args()
    result = {
        "provenance": "held-out-synthetic-model-reproduction",
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "environment": environment("numpy", "scipy", "onnx", "onnxruntime", "scikit-learn", "gymnasium"),
        "forecast": forecast_audit(),
        "ppo": None if args.skip_ppo else ppo_audit(),
    }
    dump(args.output, result)
    print(
        json.dumps(
            {
                "forecast": [row["id"] for row in result["forecast"]],
                "ppo_verified": result["ppo"]["valid"] if result["ppo"] else None,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
