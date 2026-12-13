# Incentive mechanism

The response commodity is the dispatch plus a bounded storage reserve policy. The reward is:

```
G × (0.35 C + 0.20 P + 0.15 R + 0.15 E + 0.10 B + 0.05 L)
```

G is the gate for identity, schema, physical feasibility and elapsed deadline. C, P and E use `clip(0.5 + 0.5 × (reference − observed) / max(abs(reference), floor), 0, 1)` with floors of 5 USD, 3 kW and 3 kg. The fixed reference is immediate EV service, no tariff-driven storage and unshifted flexible load. B is inverse wear relative to capacity-scaled units. L uses validator-measured elapsed time. R is 55% mean and 45% lower quartile across withheld realized profiles.

`WeightBook` applies EMA with decay .84, confidence up to two observations, a 64-block freshness window, immediate zero after the latest invalid response and a proportional cap across identical dispatch fingerprints. Distinct independent strategies can legitimately converge to the same response. The validator records the reduction as a policy choice. Actual chain formatting uses SDK constraints and commit-reveal selection.

The console recalculates reward sensitivity for varying carbon weight. Latency differences can change tightly matched rankings across machines. Freeze a measured-latency input to reproduce reward exactly.
