# How much does solver choice matter?

GridFlex selected a feasible schedule in **180 of 180** new synthetic scenarios. Removing the most frequently selected solver from the candidate pool still left a feasible schedule in every case, with a mean cost increase of **$0.093** per modeled day. The study also identified a trade-off. Using LinearDispatch alone cost **$0.439 less** on average than the full competition, with a higher mean peak.

The study ran locally on one computer. All seven solvers used the same challenge and validation code. A central service could run the same selection policy. These results measure solver choice and redundancy. They cannot establish an advantage from decentralization, uptime on public infrastructure or savings on a customer's bill.

[Reproducible script](../scripts/heldout_dispatch.py) · [Measured report](../benchmarks/heldout/summary.json) · [All candidate results](../benchmarks/heldout/cases.jsonl)

## Cost and operating trade-offs

The following comparisons use only scenarios in which both sides returned a valid plan. Each delta is the GridFlex winner minus the reference. The costs include the modeled demand charge and battery cycling wear.

| Reference | Pairs | Reference mean | GridFlex mean | Mean cost delta and 95% interval | Mean peak delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| Business as usual | 164 | $265.74 | $213.60 | −$52.14 [−$52.53, −$51.73] | −19.80 kW |
| LinearDispatch alone | 180 | $214.88 | $215.32 | +$0.44 [+$0.21, +$0.66] | −0.46 kW |
| PowerX alone, HiGHS mixed-integer solver | 180 | $215.58 | $215.32 | −$0.26 [−$0.60, +$0.11] | −0.94 kW |
| Central portfolio choosing the lowest modeled cost | 180 | $214.87 | $215.32 | +$0.45 [+$0.22, +$0.67] | −0.43 kW |

Business as usual missed the feasibility gate on 12 grid outages and four constrained-grid cases. The 19.62% reduction relative to that baseline applies to the remaining 164 pairs. During grid outages the reference optimization sets a cap on noncritical shedding. The selected plans shed 80.93 kWh in total across the 12 outages. A feasible plan can involve unmet noncritical demand.

LinearDispatch won 140 times, ResilienceAI 31, PowerX five, PredictGrid twice and RollingReserve twice. Versus LinearDispatch alone, the competition reduced modeled cycling wear by $0.31 but increased emissions by 1.17 kg CO₂ per day. Mean robustness on the additional stress replays was 0.99697 for both. The mean peak reduction came mostly from the industrial profile (1.35 kW). It was 0.02 kW on campus and effectively zero in the commercial profile. A pilot should test the site's actual tariff, constraints and priorities before treating the peak difference as valuable.

The central portfolio applies the same feasibility and deadline checks and takes the lowest-cost submission from the same seven solvers. This gives a cost floor within the observed pool. It does not certify a mathematical optimum. The GridFlex score also values peak, robustness, emissions, wear and latency. The PowerX comparison spans zero, so this study gives no clear cost win over PowerX.

## What happens when replies disappear?

The evaluator removes replies after scoring and repeats the deterministic winner selection. It retains the same physical feasibility reference. No service was stopped. These comparisons cover missing replies while the validator remains available.

| Available responses | Feasible | Mean cost difference vs all seven | 95% interval |
| --- | ---: | ---: | ---: |
| Six, excluding LinearDispatch | 180/180 | +$0.093 (+0.043%) | [+$0.034, +$0.180] |
| Five, excluding LinearDispatch and PowerX | 180/180 | +$0.111 (+0.052%) | [+$0.052, +$0.197] |

A simple centralized fallback to PowerX also covered 180/180 scenarios. On those same cases the six-solver choice cost $0.168 less than PowerX on average, with a 95% interval of −$0.525 to +$0.210. This result leaves the cost advantage uncertain. The five other local strategies in the second experiment are **not deployed backups** for the two hosted miners. A shared host failure could take both miners and their validator offline.

## Reproduction and interpretation

From the repository root, use the locked Python 3.12 development environment. The first command recomputes the choices and paired statistics from the archived rows without running the optimizers. The next command performs a fresh measurement and saves it separately.

```sh
python -m scripts.heldout_dispatch --verify
python -m scripts.heldout_dispatch --output-dir .runtime/heldout-repeat
python -m scripts.heldout_dispatch --verify --output-dir .runtime/heldout-repeat
python -m pytest -q tests/test_heldout_dispatch.py
```

1. The fixed design uses 15 scenario types, three synthetic profiles and four replicates per cell. Campus, commercial and industrial profiles vary battery capacity, EV demand, solar generation, peak price and forecast uncertainty together. Effects of individual settings cannot be isolated from these three profiles.
2. The 180 scenario seeds start at 7,210,000 and are separate from the [previous benchmark](FINAL_BENCHMARK_REPORT.md). These are new draws from the same simulation family. They are public and can no longer serve as a blind test for future tuning.
3. The [simulation](../gridflex/simulation.py) ranks valid submissions using four stress realizations per case starting at seed 7,300,000. The script freezes all selections before testing on eight additional realizations per case starting at 7,400,000. Only the robustness metric uses these additional samples. Costs, peaks and emissions use the original forecast and planned dispatch.
4. The [paired estimator](../scripts/final_benchmark.py) resamples case differences within each building and scenario type 2,000 times. It reports percentile intervals for the mean. They describe variation in these fixed synthetic strata, with only four replicates per cell. They exclude model error, tariff uncertainty, host effects and the cost of operating a network.
5. The case file stores alternative choices, seeds, input digests, candidate metrics, timing and violations. Verification checks the file digest, design, selection rules and recomputed estimates. Full remeasurement solves the dispatches again. Timing affects the reward, so new runs can select different winners.
