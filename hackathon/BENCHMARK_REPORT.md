# Benchmark report

The 19 December extension adds a [180-case comparison](../docs/HELDOUT_DISPATCH.md), [signed recovery and cloud trials](../docs/CONTINUITY.md), a [near-duplicate credit study](../docs/REWARD_POLICY.md) and a [three-month replay](../docs/SITE_ECONOMICS.md). Each has its own dataset, comparison and limitations. The [interactive results](https://gridflex-protocol.onrender.com/console/evidence/) keep the modeled customer bill separate from the solver competition.

The [machine-readable benchmark](../benchmarks/measured.json) contains all 105 synthetic scenarios, per-strategy feasibility and resource samples. The independent attack suite passed 24 of 24 modeled probes. The training pipeline reports CPU original/ONNX parity and baseline comparisons for five models. The separate PPO run reports 30 feasible held-out cases and worse modeled cost than the compared baselines.

Recorded averages are synthetic. Different latency on a different host can change the reward-selected winner. The marginal difference from the strong centralized optimizer cannot establish a decentralization benefit. The aggregate report exposes both comparisons and all invalid runs.
