# Verifiable energy dispatch on Bittensor

## Commodity and verification

A challenge describes finite-horizon dispatch for a shared electric bus. The response includes one action per interval and reserve responsiveness. It is inexpensive to independently verify deterministic conservation, service, power ratings and cyclic terminal conditions. Compare validation time separately from solver time. Every required check applies before any reward.

## Incentive design

Each plan earns an individual score against fixed references. Minimum normalization bands handle zero and negative prices. The validator evaluates service under four withheld scenarios, combining mean and lower-tail performance. Expiring history and an initial confidence discount determine each miner's credit.

New validator rounds use [equivalent-v1](../docs/REWARD_POLICY.md). Plans with closely matching actions and independently measured outcomes share a budget equal to the strongest group member’s credit. In one local synthetic control, adding a near-identical plan raised combined credit from 49.94% to 66.62% under the old rule. The new rule kept that credit at 49.94%. Two ordinary optimizers also shared credit in one of 15 synthetic scenarios. Honest convergence is possible and the rule makes no determination about operator identity.

## Deployment and research

The browser renders dispatch and runs small ONNX models. The gateway orchestrates audits and jobs. Workers handle optimization and training. The [public testnet weight reveal](TESTNET_EVIDENCE.md) on NetUID 721 used the earlier observation policy with two synthetic schedules from one operator. Recurring delegated rounds run off-chain. Independent participation and a consented commercial pilot remain open research tasks. [Architecture](../docs/ARCHITECTURE.md) · [Benchmark method](../docs/BENCHMARKS.md)
