# Incentive mechanism

Miners return a dispatch and a bounded storage reserve policy. GridFlex computes the individual reward using this formula.

```
G × (0.35 C + 0.20 P + 0.15 R + 0.15 E + 0.10 B + 0.05 L)
```

G is the gate for identity, schema, physical feasibility and elapsed deadline. C, P and E use `clip(0.5 + 0.5 × (reference − observed) / max(abs(reference), floor), 0, 1)` with floors of 5 USD, 3 kW and 3 kg. The fixed reference is immediate EV service, no tariff-driven storage and unshifted flexible load. B is inverse wear relative to capacity-scaled units. L uses validator-measured elapsed time. R is 55% mean and 45% lower quartile across withheld realized profiles.

`WeightBook` applies an EMA with default decay 0.84, scales cold-start confidence up to two observations and expires samples after 64 blocks. The latest invalid result immediately excludes the miner. Each validator restricts weights to feasible peers in the current round. It restores history across a UID move using the signing hotkey, and separates history when the reward or history policy changes.

The validator CLI and hosted evaluators now use [equivalent-v1](REWARD_POLICY.md). Eligible schedules that agree within the stated physical and economic limits share a group budget. Each group receives the strongest member's history-adjusted credit, divided in proportion to the members' credits before global normalization. Two honest solvers can converge on the same plan. The method cannot infer who operates them. The [recorded testnet reveal](../hackathon/TESTNET_EVIDENCE.md) used the earlier observation policy, which recorded matching fingerprints and credited each slot separately.

Battery quality is `1 / (1 + wear / max(1, capacity × 0.035))`. Latency is `max(0, 1 − observed_ms / deadline_ms)`, defaults to 5% and is capped at 15% in configurable policies. The validator measures elapsed time. A deadline violation zeroes the reward. The console can recalculate hypothetical ranks under different reward coefficients. Freeze the measured timings and seed to reproduce an individual score.
