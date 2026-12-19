# Economics of a verified dispatch

## Can the service pay its costs without tokens?

The [monthly model](SITE_ECONOMICS.md) sets token revenue to zero. Its monthly cost assumptions in EUR are €12 for miners, €8 for validation, €15 for hosting and €25 for support. This €60 pool is illustrative. A further €0.03 per site per daily recommendation covers variable service costs. No provider was paid and no measured margin or customer commitment is implied.

For each pricing option, subtract monthly variable cost per site from the fee per site. Break-even volume equals fixed costs divided by that contribution, rounded up to a whole site. Zero or negative contribution produces a null break-even count. Surplus equals contribution times modeled sites less fixed costs. A single subscription and a per-plan charge are alternatives.

| Assumed price | Monthly plans per site | Contribution per site | Break-even sites | Monthly surplus at 20 sites |
| --- | ---: | ---: | ---: | ---: |
| €5 per month | 30 | €4.10 | 15 | €22.00 |
| €0.20 per plan | 30 | €5.10 | 12 | €42.00 |
| €5 per month | 29 | €4.13 | 15 | €22.60 |
| €0.20 per plan | 29 | €4.93 | 13 | €38.60 |

At double the fixed cost, the €5 subscription would need 30 sites for 30 plans each. Offering €0.20 per plan while spending €0.20 per plan cannot cover the fixed pool at any volume. Replace each input with observed costs, including operator retention, acquisition, support, lost uptime, monitoring and data handling before using the model for launch planning.

**Buyer economics matter independently.** In the [three historical months](../benchmarks/commercial/months.json) the portfolio saved only €7.31 versus idle before charging service fees. A constant fee above €2.44 per month would already exceed that aggregate benefit. The best fixed solver cost €0.63 less than the portfolio before fees. Neither proposed price passed this test. The site must retain value after wear and fees compared with its incumbent and the strongest feasible alternative. No positive price is validated by this study.

## Earlier synthetic and compute estimates

GridFlex's customer-facing outcome is a dispatch plan with independently checked physical constraints. The current prototype measures modeled energy cost and the computational work to produce and verify a dispatch. Proposed weights are dimensionless shares. Conversion to miner revenue requires chain emissions, payout rules, token value, stake and participant costs observed at deployment.

The final 105-scenario synthetic study records 98 pairs where both business-as-usual and the competitive winner passed. Selection reduced modeled cost by $47.67 per paired scenario from a $255.39 reference and lowered peak import by about 21.61 kW. It increased modeled battery wear cost by about $3.34. Against the single HiGHS strategy on 105 matched cases, the mean measured gap was about $1.44. Against the strongest single available miner by mean cost, LinearDispatch, the observed difference rounds to zero cents. These values describe synthetic site inputs. Field savings and incremental decentralization value require a distinct evaluation. [Paired energy evidence](../benchmarks/final/summary.json)

The same study observed strategy round computational latencies from roughly 1 ms to 93 ms on average, and the verifier averaged about 2.3–2.4 ms per valid submission. A hypothetical fully occupied worker charged at $0.05 per compute hour would assign approximately $0.0000013 to a 93 ms solve and $0.00000003 to a 2.4 ms verification. The illustrative conversion multiplies elapsed local compute time by a stated usage rate. It excludes idle capacity, networking, monitoring, scheduling, redundancy and support. Validator work increases with the number of evaluated submissions. Network health and sustained deployment measurements are needed to budget a service. [Measured local computation](../benchmarks/final/results.csv) · [Scale report](SCALABILITY_REPORT.md)

For a miner, model monthly participation surplus as verified service payments plus observed chain payouts less hosting, equipment, electricity and maintenance. For a validator, use verified service or contracted verification payments plus observed payouts less compute, storage, bandwidth, support and stake opportunity cost. A sustainability scenario assumes zero token emissions and solves for the per-dispatch fee or subscription contribution needed to meet those costs. A separate scenario can vary observed payouts after a funded testnet demonstrates complete operations. Sensitivity across those assumptions is more informative than an assumed token price. [Economic simulator assumptions](ECONOMICS.md) · [Pilot and pricing hypotheses](../hackathon/GO_TO_MARKET.md)

Seven strategies competed in the earlier off-chain study. Its recorded local scoring profile left seven slots positive in its 45-round replay. The largest modeled weight share was 15.22% and HHI was 0.14382. Competition quality depends on how strategies differ and how rewards guide their work. Evidence for operating margins, willingness to pay and customer retention requires a pilot. [Generated incentive evidence](../benchmarks/final/incentives.json)
