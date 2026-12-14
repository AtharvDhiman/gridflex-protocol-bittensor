# Final GridFlex benchmark

The December 14 run evaluated **105 new synthetic cases across seven submitted strategies**. Every case produced a feasible selected schedule, every central HiGHS schedule passed verification, and 24 of 24 controlled feasibility checks passed. The suite ran for 65.92 seconds with sampled peak RSS of 103.39 MiB on an AMD Ryzen 5 5600H development host. [Full scenario data and measurement metadata](../benchmarks/final/summary.json) · [Per-dispatch CSV](../benchmarks/final/results.csv)

The original 105-case synthetic suite reproduced its recorded feasibility counts and mean cost to the cent. Its older aggregation keeps business-as-usual values even when a baseline schedule fails feasibility. The new paired comparisons below report the physically valid comparison set. [Historical reproduction](../benchmarks/final/historical-reproduction.json)

## Paired cost results

| Comparison | Valid pairs | Reference mean | Selection mean | Mean delta | 95% stratified bootstrap interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| Business-as-usual | 98 | $255.39 | $207.73 | −$47.67 | [−$48.13, −$47.22] |
| Single central HiGHS | 105 | $208.59 | $207.15 | −$1.44 | [−$1.94, −$0.93] |
| Single LinearDispatch | 105 | $207.15 | $207.15 | +$0.00045 | [$0.00000, +$0.00134] |

Seven business-as-usual outage schedules failed the physics check and are retained in the CSV. The central contrast yields a paired standardized effect of −0.238. LinearDispatch was selected in 103 scenarios and PredictGrid in two. Against the strongest single available strategy by mean modeled cost, the observed incremental savings from selection were effectively zero. A stronger centralized comparator and an independent participation study are necessary to evaluate the causal effect of decentralization.

In feasible business-as-usual pairs, selected schedules reduced mean peak by 21.61 kW and emissions by 33.64 kg CO₂ while raising modeled wear cost by $3.34. This baseline does not cycle the battery, so that wear difference is expected. In central HiGHS pairs, competitive schedules reduced average peak by 1.01 kW and emissions by 6.92 kg CO₂. These outcomes depend on the generator, assumed input tariffs and model.

## Strategy outcomes

| Strategy | Verified | Mean cost | Median cost | Cost SD | Mean peak kW | Mean CO₂ kg |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LinearDispatch | 105/105 | $207.15 | $198.97 | $21.75 | 41.31 | 303.58 |
| PredictGrid | 105/105 | $207.98 | $199.46 | $22.15 | 42.46 | 308.39 |
| ResilienceAI | 105/105 | $208.04 | $199.22 | $21.26 | 41.89 | 311.19 |
| PowerX | 105/105 | $208.59 | $199.66 | $22.08 | 42.32 | 310.51 |
| RollingReserve | 98/105 | $218.05 | $207.46 | $22.76 | 44.08 | 325.59 |
| EcoMind | 98/105 | $229.85 | $215.76 | $25.85 | 54.86 | 304.91 |
| GridAlpha | 98/105 | $261.79 | $253.93 | $21.95 | 79.69 | 326.81 |

Strategy means use feasible responses, so moving between individual rows can change the set of cases. The CSV includes all submitted rewards, latency, wear, violations and reliability outcomes. Optimizer status is retained for each case. A certified optimality gap for the winning schedules is unavailable.

## External profiles, incentives and model evidence

- The seven CityLearn slices reproduced feasibility and mean modeled cost of $9.22 for business-as-usual and $6.76 for optimized schedules. This is a small single-building benchmark with GridFlex physics, separate from the synthetic cases. [CityLearn reproduction](../benchmarks/final/citylearn.json)
- The default local reward replay reproduced identical rank and weights on identical cases and seeds. Changing carbon weights moved mean rank agreement from 1.000 to 0.901. Deadline and infeasibility controls received zero reward. [Replay evidence](../benchmarks/final/incentives.json) · [Anti-gaming analysis](ANTI_GAMING_ANALYSIS.md)
- The five classical ONNX artifacts reproduced their held-out outputs. The seven-strategy benchmark included a forecast-guided optimizer. The separate PPO audit passed 30/30 feasibility checks. PPO cost averaged $290.23 against $265.44 for business-as-usual and $215.38 for central HiGHS on its own split. [Model audit](../benchmarks/final/models.json) · [Model cards](MODEL_CARDS.md)
- One-host ASGI completed all six scale counts through 100 simulated miners. The three-process experiment and the three-minute soak are separately labeled against the public testnet requirement. [Scalability evidence](SCALABILITY_REPORT.md)

[Experiment methodology and reproduction commands](EXPERIMENT_METHODOLOGY.md)
