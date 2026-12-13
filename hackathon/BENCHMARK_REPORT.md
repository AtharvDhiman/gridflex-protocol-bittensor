# Benchmark report

The [machine-readable benchmark](../benchmarks/measured.json) contains all 105 synthetic scenarios, per-strategy feasibility and resource samples. The independent attack suite passed 24 of 24 modeled probes. The training pipeline reports CPU original/ONNX parity and baseline comparisons for five models. The separate PPO run reports 30 feasible held-out cases and worse modeled cost than the compared baselines.

Recorded averages are synthetic. Different latency on a different host can change the reward-selected winner. The marginal difference from the strong centralized optimizer cannot establish a decentralization benefit. The aggregate report exposes both comparisons and all invalid runs.
