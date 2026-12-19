# GridFlex Protocol · A backup plan for energy dispatch

**Bittensor Global Hackathon · Track 1 · Testnet 721**

[Try the evidence lab](https://gridflex-protocol.onrender.com/console/evidence/) · [Watch the 2:43 walkthrough](https://gridflex-protocol.onrender.com/gridflex-testnet-721.mp4) · [Inspect the live worker](https://gridflex-protocol.onrender.com/console/live/)

## 1. The problem
A building has a battery, rooftop solar and a fleet that must charge before departure. At 6 pm, a cheap plan that overloads the grid connection is useless. What happens if the scheduling service stops answering just as the site needs a decision?

## 2. The product
GridFlex gives each solver identical constraints and prices. A validator checks every interval, rejects impossible actions and ranks the remaining plans. A surviving verified plan can serve as an advisory during a transport outage. When both solvers fail, the validator withholds a recommendation.

## 3. Why a subnet
An energy manager can compare competing approaches without accepting a solver's cost claims. Algorithm developers can earn credit for distinct feasible plans with a shared scoring rule. Bittensor provides the registration and weight mechanism. A centralized portfolio can also offer redundancy, so the next test is whether outside operators deliver new strategies and better availability at a lower total cost.

## 4. What we deployed
On [public testnet 721](TESTNET_EVIDENCE.md), one operator ran two miners and a validator. Four signatures, two dispatches and a weight reveal at block 8,661,474 are available for replay. The current three-minute evaluation loop uses delegated off-chain signatures and observes the testnet. The live site separates this feed from historical settlement and browser simulation.

## 5. Incentives
Late or infeasible plans score zero. Valid plans compete on cost, peak demand, stress performance, emissions, battery wear and latency. Equivalent schedules now share credit. In a [controlled near-copy trial](../docs/REWARD_POLICY.md), combined weight fell from 66.62% to 49.94%. Two honest optimizers also converged in one of 15 ordinary cases. We publish the threshold and that trade-off.

## 6. Evidence
| Question | Observed result |
| --- | --- |
| What if the most frequent winner disappears? | [180/180 simulated cases](../docs/HELDOUT_DISPATCH.md) still had a feasible plan. Removing LinearDispatch increased mean cost by 0.043% against the full pool. |
| Is the competition cheaper? | Across 164 comparable cases modeled cost fell 19.62% vs business as usual. Across 180 cases it cost $0.44 more per day than LinearDispatch alone, with 0.46 kW less peak demand on average. |
| Did backup work outside a spreadsheet? | [Two separate CI runners](../docs/CONTINUITY.md) each passed five signed process stages, including a total outage and restart. Each separately verified 100 simulated in-process peers. A third job replayed the signatures and scores. |

## 7. Commercial path
Our first buyer is a facilities manager with storage, an interval meter and demand charges. A [historical household replay](../docs/SITE_ECONOMICS.md) saved a modeled €7.31 over three months against idle storage. Charging €5 each month would have erased those savings. We will test willingness to pay with a free read-only commercial trial, including existing schedules, staff effort, peak charges and service failures in the comparison.

## 8. Milestones
Recruit an [independent operator](../docs/INDEPENDENT_TRIAL.md) and an [authorized site](../docs/METER_PILOT.md). Require two complete billing cycles, independent verification and positive value after fees before expansion. The [commercial model](GO_TO_MARKET.md) needs 15 paying sites at €5 per month under illustrative costs and zero token revenue. A mainnet decision depends on independent operation and measured margins.
