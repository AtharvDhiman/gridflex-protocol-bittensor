import argparse
import hashlib
import json
from statistics import mean
from time import perf_counter

import numpy as np
import onnx
import onnxruntime as ort
import torch
from stable_baselines3 import PPO

from gridflex.energy import check
from gridflex.forecasting import MODELS
from gridflex.optimization import baseline, optimize
from gridflex.rl import GridEnv, dispatch
from gridflex.scenarios import Kind, ScenarioSettings, make_challenge


class Actor(torch.nn.Module):
    def __init__(self, policy):
        super().__init__()
        self.features = policy.features_extractor
        self.mlp = policy.mlp_extractor
        self.action = policy.action_net

    def forward(self, x):
        return self.action(self.mlp.forward_actor(self.features(x))).clamp(-1.0, 1.0)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--steps", type=int, default=6144)
    args = cli.parse_args()
    torch.set_num_threads(1)
    model = PPO(
        "MlpPolicy",
        GridEnv(),
        seed=78,
        device="cpu",
        n_steps=128,
        batch_size=64,
        n_epochs=4,
        policy_kwargs={"net_arch": [32, 32]},
    )
    started = perf_counter()
    model.learn(total_timesteps=args.steps)
    model.policy.eval()
    artifact = MODELS / "ppo-experimental.onnx"
    torch.onnx.export(
        Actor(model.policy),
        torch.zeros(1, 12),
        str(artifact),
        input_names=["observation"],
        output_names=["action"],
        opset_version=17,
        dynamo=False,
    )
    onnx.checker.check_model(onnx.load(artifact))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    session = ort.InferenceSession(str(artifact), options, providers=["CPUExecutionProvider"])

    def predict(x):
        return session.run(None, {"observation": np.asarray([x], dtype=np.float32)})[0][0]

    rows = []
    delta = 0.0
    for i in range(30):
        kind = [Kind.campus, Kind.peak, Kind.carbon, Kind.heatwave, Kind.ev_surge][i % 5]
        c = make_challenge(ScenarioSettings(kind=kind, seed=5000 + i), "ppo-held-out")
        env = GridEnv(c)
        x, _ = env.reset()
        expected = model.predict(x, deterministic=True)[0]
        delta = max(delta, float(np.max(np.abs(predict(x) - expected))))
        policy = check(c, dispatch(c, predict))
        ref = check(c, baseline(c))
        optimal = check(c, optimize(c))
        rows.append(
            {
                "kind": kind,
                "seed": 5000 + i,
                "valid": policy.valid,
                "policy_cost": policy.cost,
                "baseline_cost": ref.cost,
                "optimizer_cost": optimal.cost,
            }
        )
    assert delta < 0.0001
    report = {
        "status": "experimental",
        "steps": args.steps,
        "seconds": perf_counter() - started,
        "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
        "bytes": artifact.stat().st_size,
        "max_action_delta": delta,
        "valid_runs": sum(row["valid"] for row in rows),
        "cases": rows,
        "means": {
            key: mean(row[key] for row in rows)
            for key in ("policy_cost", "baseline_cost", "optimizer_cost")
        },
    }
    (MODELS / "ppo-experimental.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in report.items() if k != "cases"}, indent=2))


if __name__ == "__main__":
    main()
