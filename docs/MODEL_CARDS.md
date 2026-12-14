# GridFlex model cards

Run `uv run --locked --group rl python -m scripts.audit_models` to reproduce the measured artifact audit. It validates ONNX graphs and digests, compares the browser copies and metadata, reproduces the reference Ridge fit and reruns the PPO artifact. It does not overwrite trained artifacts. [Generated model re-evaluation](../benchmarks/final/models.json)

The five Ridge artifacts were trained on synthetic 24-hour scenarios using 120 training days, 30 calibration days and 30 held-out days without splitting the same day across sets. Scenario generation and synthetic measurement noise use the fixed seed documented in the training script. The model inputs are sine and cosine of local time, previous modeled load, previous modeled solar output, and the current scheduled tariff. At the start of each day the first base-profile sample is used as its own prior. This boundary simplification and the use of synthetic priors make the experiment unsuitable for extrapolating prediction accuracy to customer data. Anomaly detection intentionally uses a residual from the **current** observation because it is a detector.

| Artifact | Intended output | Limits |
| --- | --- | --- |
| Demand | Next step load in kW | Demand model slightly trails the reported persistence MAE on the held-out split. |
| Solar | Next step solar output in kW | Can predict nonphysical values near zero and requires application-side bounds for control. |
| EV | Synthetic station charging power in kW | Reflects one generated charging schedule distribution. |
| Degradation | Synthetic cycling stress proxy | The reference is a modeled indicator rather than observed battery aging or remaining life. |
| Anomaly | Relative detection score | Its target is detection of injected positive load events with the residual already available. It does not quantify real incident frequency. |
| PPO | Three bounded control actions from a 12-element state | Experimental single-bus controller. It relies on explicit feasibility projection and independent energy checks. |

The signed dispatch path continues to use independently recomputed feasibility before assigning reward. The forecast-guided optimizer retains published solar and load schedules as physical constraints and uses ONNX guidance in the objective. Inspect the [model registry](../models/registry.json) for the checksums, reported errors, prediction intervals and calibrated anomaly threshold. ONNX Runtime CPU is used by the Python inference route where enabled, and the browser WASM worker runs the published bytes. The PPO file is distinct from the five browser models.

Use `uv run --locked python -m scripts.train_models` to retrain the Ridge artifacts and refresh the browser copies. Use `uv run --locked --group rl python -m scripts.train_ppo --steps 6144` only when deliberately replacing the experimental PPO artifacts. The prior evaluation and reproduced results should remain separate when publishing a new model version. [Training and quantization details](MODEL_OPTIMIZATION.md)
