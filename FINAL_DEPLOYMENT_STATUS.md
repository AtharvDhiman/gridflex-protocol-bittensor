# GridFlex deployment status

| Surface | State |
| --- | --- |
| GitHub | Owner authorized public visibility. The unauthenticated GitHub metadata read confirmed the repository is public on main. |
| Private Altare worker | Singapore, Always Free. Two private energy solvers and one validator use separate session keys in one app. Both responses verified after restart. Original hotkeys stay offline between renewals. [Renewal and recovery](docs/NETWORK_OPERATIONS.md#altare-always-free). |
| Private Railway worker | A trial deployment on 15 December 2026 verified two off-chain energy schedules with session keys. The [operator guide](docs/NETWORK_OPERATIONS.md#compact-worker-with-delegated-signing) describes the signing limits and credit expiry. There is no public ingress or settlement. |
| Hugging Face Static Space | [Browser edition](https://atharvdhiman-gridflex-protocol.static.hf.space/) · [Full optimizer](https://atharvdhiman-gridflex-protocol.static.hf.space/console/scenarios/index.html) · [Network evidence](https://atharvdhiman-gridflex-protocol.static.hf.space/console/network/index.html#registration). Public static files, computation on the visitor's device and optional read-only testnet verification. Personal deployment cost ₹0. |
| Render Free | [Lightweight API preview](https://gridflex-protocol.onrender.com/console/scenarios/) and [captioned demo](https://gridflex-protocol.onrender.com/gridflex-testnet-721.mp4). [Network explorer](https://gridflex-protocol.onrender.com/console/network/#registration) checks on deploy `dep-dcg5qj2vcj2c73d2gk70` at four viewport sizes verified every public receipt, direct chain comparison, signed round replay and 48-row CSV export. |
| Subtensor localnet | NetUID 2 signed round at block 1321. Previous weight extrinsic 104-0010 was recorded in the local evidence set. Independent historical recheck is unavailable through the pruned endpoint. |
| Official Bittensor testnet | [NetUID 721](benchmarks/testnet/deployment-721.json) registered and activated. The public profile and proof-of-work admission are verified. Miner UIDs 1 and 2 registered for free. UID 0 gained its permit and verified two signed miners via temporary HTTPS. [Commit `8661150-0006` and reveal block 8,661,474](benchmarks/testnet/weights-721.json) are independently verified. Both temporary endpoints are closed. |
| Hosted Supabase | Schema and tenant access were exercised locally in PostgreSQL 18. Hosted activation depends on owner configuration. |
| GitHub Actions | Backend, frontend, subnet and container jobs passed. The Docker preview was started and checked on the runner. [Passing release run](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49395374056) |
| Gno.land | Existing realm tested locally. Public-chain deployment state remains in the separate runbook. |

[Public repository](https://github.com/AtharvDhiman/gridflex-protocol-bittensor) · [Render preview](https://gridflex-protocol.onrender.com/) · [Owner actions](REMAINING_OWNER_ACTIONS.md)
