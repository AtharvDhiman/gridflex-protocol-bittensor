# How GridFlex credits equivalent schedules

The validator first checks each schedule and calculates its own cost, peak, service, wear, emissions and response time. Late or infeasible plans earn zero. Under `equivalent-v1`, miners with essentially the same valid plan share one allocation. Their individual quality scores remain visible. This affects proposed weights only. It neither selects a different operating plan nor establishes common ownership of the miners.

## Local measurements

The [generated study](../benchmarks/reward-policy-v1.json) replays two strategies on the synthetic `public-normal-32000` challenge. Slot 0 runs PowerX and slot 1 runs LinearDispatch. Where present, slot 2 supplies a copy of PowerX or an interpolation toward LinearDispatch. All plans use the same assumed 100 ms latency and the same four stress seeds. Each comparison starts with fresh history and repeats the case four times.

| Slot 2 input | Combined credit for slots 0 and 2 under historical observation | Exact sharing | Equivalent v1 |
| --- | ---: | ---: | ---: |
| Absent | 49.94% | 49.94% | 49.94% |
| Same plan | 66.62% | 49.94% | 49.94% |
| 1% interpolation | 66.62% | 66.62% | 49.94% |
| 2% interpolation | 66.62% | 66.62% | 66.62% |

The interpolation percentage describes a blend between the two schedules. The actual grouping test uses the physical and economic limits below. The 2% case shows the boundary of this control. It is possible for economically similar dispatches to receive separate allocations.

The study also measured seven ordinary strategies across 15 synthetic challenges without adding copies. In one challenge, `public-cloudy-32004`, LinearDispatch and PredictGrid converged closely enough to share credit. An honest miner can receive less weight in this situation. These local observations cannot establish a false-positive rate on a public network, prove collusion or guarantee resistance to multiple identities.

## Decision rule

Only verified plans with positive rewards from the same challenge enter the groups. For every pair in a group the following limits must all hold.

| Validator measurement | Maximum difference |
| --- | --- |
| Modeled total cost, peak, emissions and wear cost | 1% of the larger absolute measurement, with minimum comparison scales of 5 currency units, 3 kW, 3 kg CO₂ and 1 currency unit respectively |
| Robustness score | 0.01 on a 0–1 scale |
| Unserved demand | 0.01 kWh per interval and 0.01 kWh over the full schedule |
| Grid import and export, charging, discharging, EVs, flexible load and curtailment | 1% of each applicable power limit in every interval, with a 1 kW minimum scale |

Import and export scales use the smaller of the connection limit and the physical load or supply envelope. The other scales use the device power rating, twice available flexible load or renewable generation. Miner names, reported costs and reported runtime have no role in grouping. The validator sorts by measured outcomes and normalized actions, then uses the first group for which every member is within tolerance. If A matches B and B matches C but A differs materially from C, the three cannot form one group. Worst-case comparison work is quadratic in the number of distinct replies and linear in the horizon.

Let `qᵢ` be miner i’s history-adjusted score after decay and cold-start confidence. A group's combined credit is `max(qᵢ)` over its eligible members. Each member receives a fraction `qᵢ / sum(q)` of this credit. Finally the validator normalizes credits across groups. A duplicate with equal or lower quality cannot increase a fixed group's budget. If all plans converge into one group, the eligible members divide the entire allocation. Eligibility and group membership are recalculated on every round.

## Reproduction and migration

```sh
python -m scripts.reward_policy_study --output .runtime/reward-study.json
python -m pytest -q tests/test_reward_groups.py
```

The [validator CLI](../neurons/validator.py) defaults to `--duplicate-policy equivalent-v1`. Both hosted evaluator entry points explicitly request that policy. The [weight book](../gridflex/incentives.py) retains its historical `observe` constructor default so older experiments remain reproducible. The old `share` option groups matching four-decimal schedule fingerprints. The raw evaluation record now includes the policy and, for equivalent v1, the round's UID groups in `reward_groups`.

When the policy changes, the next evaluation starts with fresh score history. Subsequent restarts recover matching history by hotkey. Previously recorded rounds and the separate monitoring chart retain their historical data. An interrupted delegated evaluation cannot advance the saved score history.

The [archived NetUID 721 round](../benchmarks/testnet/round-721.json) used `observe`. Its signed replay command stays unchanged. For a new standalone, grid-connected round under equivalent v1, pass `--duplicate-policy equivalent-v1` to [the signed replay tool](../scripts/verify_signed_round.py). It checks group membership and the proposed weights from the verified responses. Reproducing a rolling weight history additionally requires the prior rounds.
