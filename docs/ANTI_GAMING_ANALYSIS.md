# Anti-gaming analysis

The independent verifier checks balance, battery and EV feasibility before a dispatch earns a score. That result remains separate from similarity or validator-agreement signals. The signed test path and protocol audit cover response binding, identity, expiry and verifier-provided latency. [Threat model](THREAT_MODEL.md) · [Validation implementation](../gridflex/energy.py) · [Signed transport](../gridflex/transport.py)

## Current validator policy

[Equivalent v1](REWARD_POLICY.md) limits the combined credit of a group of closely matching plans to its best member's credit before normalization. In a [local synthetic replay](../benchmarks/reward-policy-v1.json), the exact and 1% interpolation controls both received 49.94% combined weight, close to the original two-plan distribution. A 2% interpolation fell outside the matching limits and the combined share reached 66.62%. Two unmodified optimizers shared credit in one of 15 ordinary scenarios, illustrating the cost of grouping honest solutions. This rule does not establish identity or independence.

## Historical local controls

The final optimization run passed all 24 existing controlled feasibility probes. In the incentive replay, an out-of-time candidate and an explicitly infeasible candidate each received reward zero and no normalized weight. A temporary missing response removed the test slot's weight for that round. The slot resumed at 40.07% on its first verified return in this two-slot example. Both histories expired after the freshness interval.

| Observed condition | Historical observation policy | Optional exact-sharing policy |
| --- | ---: | ---: |
| Two independent slots, primary share | 49.94% | 49.94% |
| Exact duplicate, combined matching-slot share | 66.62% | 49.94% |
| Nearby feasible alternative, combined tested-slot share | 66.62% | 66.62% |

The observation policy preserved each slot's credit. The earlier sharing policy only grouped matching four-decimal fingerprints, so it left the nearby alternative separate. Both options remain available for historical comparisons. [Generated incentive controls](../benchmarks/final/incentives.json)

## Validator agreement

The 45-round balanced replay reproduced the same scores and weight vectors given identical inputs and configuration. Changing only the stress seed produced mean weight distance of about 0.00002 on this sample. Changing the reward coefficients reduced mean Kendall tau-b to 0.901 for the carbon profile and 0.992 for the resilience profile. The resilience profile's final vector was 0.0048 in total variation from the mean of the other distinct profiles. Identical synthetic schedules and shared implementation remain important common dependencies. Diversity of infrastructure, private held-out scenarios and independent operating practices need separate evidence. [Generated agreement results](../benchmarks/final/incentives.json)
