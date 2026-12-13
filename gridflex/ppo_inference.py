import hashlib
import json
from functools import lru_cache

from gridflex.forecasting import MODELS


@lru_cache(maxsize=1)
def ppo_session():
    import onnxruntime as ort

    record = json.loads((MODELS / "ppo-experimental.json").read_text(encoding="utf-8"))
    raw = (MODELS / "ppo-experimental.onnx").read_bytes()
    if hashlib.sha256(raw).hexdigest() != record["sha256"]:
        raise ValueError("policy checksum mismatch")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    return ort.InferenceSession(raw, options, providers=["CPUExecutionProvider"])


def experimental_dispatch(c):
    import numpy as np

    from gridflex.rl import dispatch

    session = ppo_session()
    return dispatch(
        c, lambda x: session.run(None, {"observation": np.asarray([x], dtype=np.float32)})[0][0]
    )
