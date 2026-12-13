import hashlib
import json
import time
from datetime import date
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import psutil
from onnxruntime.quantization import QuantType, quantize_dynamic
from sklearn.linear_model import Ridge
from sklearn.metrics import average_precision_score, f1_score
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType

from gridflex.forecasting import FEATURES, KINDS, MODELS, features
from gridflex.scenarios import Kind, ScenarioSettings, make_challenge


def dataset():
    rng = np.random.default_rng(712)
    inputs, targets, residuals = [], [], []
    categories = list(Kind)
    for day in range(180):
        c = make_challenge(
            ScenarioSettings(kind=categories[day % len(categories)], seed=day), "training-data"
        )
        for h in range(24):
            prior = max(0, h - 1)
            load = c.load_kw[h] * (1 + 0.045 * np.sin(day / 15)) + rng.normal(0, 0.95)
            solar = max(0, c.solar_kw[h] + rng.normal(0, 1.2))
            ev = max(
                0,
                (
                    c.ev.energy_kwh / (c.ev.departure - c.ev.arrival)
                    if c.ev.arrival <= h < c.ev.departure
                    else 0
                )
                + rng.normal(0, 0.68),
            )
            stress = max(0, (load - solar) * 0.004 + c.tariff[h] * 0.25)
            injected = float(rng.random() < 0.045)
            if injected:
                load += 15
            inputs.append(features(h, c.load_kw[prior], c.solar_kw[prior], c.tariff[h]))
            targets.append([load, solar, ev, stress, injected])
            residuals.append(load - c.load_kw[h])
    return tuple(np.asarray(value, dtype=np.float32) for value in (inputs, targets, residuals))


def errors(actual, prediction):
    residual = abs(actual - prediction)
    return {
        "mae": float(residual.mean()),
        "rmse": float(np.sqrt(np.mean(residual**2))),
        "wape": float(residual.sum() / max(0.001, abs(actual).sum())),
    }


def main():
    MODELS.mkdir(exist_ok=True)
    browser = Path("apps/web/public/models")
    browser.mkdir(parents=True, exist_ok=True)
    x, y, residual = dataset()
    fit, calibrate = 120 * 24, 150 * 24
    sessions = ort.SessionOptions()
    sessions.intra_op_num_threads = 1
    sessions.inter_op_num_threads = 1
    records = []
    for j, kind in enumerate(KINDS):
        design = x.copy()
        properties = {}
        labels = FEATURES.copy()
        if kind == "anomaly":
            design[:, -1] = residual
            labels[-1] = "observed_load_minus_expected_kw"
        model = Ridge(alpha=4.0).fit(design[:fit], y[:fit, j])
        filename = MODELS / f"{kind}.onnx"
        graph = convert_sklearn(
            model, initial_types=[("features", FloatTensorType([None, len(FEATURES)]))], target_opset=17
        )
        onnx.checker.check_model(graph)
        filename.write_bytes(graph.SerializeToString())
        test = design[calibrate:]
        actual = y[calibrate:, j]
        expected = model.predict(test)
        band = float(np.quantile(abs(y[fit:calibrate, j] - model.predict(design[fit:calibrate])), 0.9))
        rss_before = psutil.Process().memory_info().rss
        session = ort.InferenceSession(
            str(filename), sess_options=sessions, providers=["CPUExecutionProvider"]
        )
        started = time.perf_counter()
        result = session.run(None, {"features": test})[0].ravel()
        latency = (time.perf_counter() - started) * 1000
        assert np.allclose(expected, result, atol=3e-4)
        qpath = MODELS / f"{kind}.int8.onnx"
        try:
            quantize_dynamic(str(filename), str(qpath), weight_type=QuantType.QInt8)
            qgraph = onnx.load(qpath)
            qm = ort.InferenceSession(
                str(qpath), sess_options=sessions, providers=["CPUExecutionProvider"]
            )
            actual_q = qm.run(None, {"features": test})[0].ravel()
            quantized = {
                "accepted": False,
                "int8_nodes": sum("Integer" in node.op_type for node in qgraph.graph.node),
                "size_bytes": qpath.stat().st_size,
                "mae": errors(actual, actual_q)["mae"],
            }
            qpath.unlink()
        except ValueError as error:
            quantized = {"accepted": False, "reason": str(error)}
        persisted = x[calibrate:, 2 if j == 0 else 3] if j < 2 else y[calibrate - 1 : -1, j]
        seasonal = y[calibrate - 24 : -24, j]
        if kind == "anomaly":
            calibration_y = y[fit:calibrate, j]
            threshold = float(
                np.quantile(model.predict(design[fit:calibrate])[calibration_y == 0], 0.975)
            )
            properties = {
                "average_precision": float(average_precision_score(actual, result)),
                "threshold": threshold,
                "f1": float(f1_score(actual, result > threshold)),
            }
        artifact = filename.read_bytes()
        (browser / filename.name).write_bytes(artifact)
        records.append(
            {
                "id": kind,
                "version": "1.0.0",
                "dataset": "synthetic-v1",
                "format": "ONNX FP32",
                "status": "validated-synthetic",
                "provider": "ONNX Runtime CPU",
                "size_bytes": len(artifact),
                "sha256": hashlib.sha256(artifact).hexdigest(),
                "features": labels,
                "trained_on": date.today().isoformat(),
                "fit_rows": fit,
                "test_rows": len(actual),
                "metrics": {**errors(actual, result), **properties},
                "persistence": errors(actual, persisted),
                "seasonal": errors(actual, seasonal),
                "interval_kwh": band,
                "coverage": float(np.mean(abs(actual - result) <= band)),
                "batch_ms": latency,
                "runtime_rss_delta_bytes": max(0, psutil.Process().memory_info().rss - rss_before),
                "max_conversion_error": float(max(abs(expected - result))),
                "quantization": quantized,
                "example": {
                    "features": test[:24].tolist(),
                    "actual": actual[:24].tolist(),
                    "predicted": result[:24].tolist(),
                },
            }
        )
    (MODELS / "registry.json").write_text(json.dumps(records, indent=2), encoding="utf8")
    (browser / "registry.json").write_text(json.dumps(records), encoding="utf8")
    for row in records:
        print(
            row["id"],
            "MAE",
            round(row["metrics"]["mae"], 4),
            "bytes",
            row["size_bytes"],
            "parity",
            row["max_conversion_error"],
        )


if __name__ == "__main__":
    main()
