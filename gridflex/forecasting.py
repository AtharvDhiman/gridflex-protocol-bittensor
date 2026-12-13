import hashlib
import json
from functools import lru_cache
from pathlib import Path

MODELS = Path(__file__).resolve().parents[1] / "models"
KINDS = ("demand", "solar", "ev", "degradation", "anomaly")
FEATURES = ["daily_sin", "daily_cos", "recent_load_kw", "recent_solar_kw", "tariff"]


def metadata():
    path = MODELS / "registry.json"
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else []


def trained(kind):
    return (MODELS / f"{kind}.onnx").is_file()


def features(h, load, solar, tariff):
    from math import pi, sin, cos

    return [sin(2 * pi * h / 24), cos(2 * pi * h / 24), load, solar, tariff]


@lru_cache(maxsize=len(KINDS))
def session(kind):
    import onnxruntime as ort

    record = next(row for row in metadata() if row["id"] == kind)
    raw = (MODELS / f"{kind}.onnx").read_bytes()
    if hashlib.sha256(raw).hexdigest() != record["sha256"]:
        raise ValueError("model failed checksum verification")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    return ort.InferenceSession(raw, sess_options=options, providers=["CPUExecutionProvider"])


def predict(kind, rows):
    import numpy as np

    model = session(kind)
    return [
        float(y) for y in model.run(None, {"features": np.asarray(rows, dtype=np.float32)})[0].ravel()
    ]


def infer_window(kind, load, solar, tariff):
    rows = [features(h, load[max(0, h - 1)], solar[max(0, h - 1)], tariff[h]) for h in range(len(load))]
    return predict(kind, rows)
