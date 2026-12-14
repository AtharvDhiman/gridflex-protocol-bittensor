# GridFlex deployment status

| Surface | State |
| --- | --- |
| GitHub | Owner authorized public visibility. The unauthenticated GitHub metadata read confirmed the repository is public on main. |
| Render Free | Deploy `dep-dcg1i7o473hc73ac6cig` serves commit `e8a9f52` with the lightweight simulation profile. Live desktop and phone checks replayed the archived localnet block 605 through all 24 intervals. CSV export and all 24 feasibility probes passed. The public preview reports unconfigured live subnet state. |
| Subtensor localnet | NetUID 2 signed round at block 1321. Previous weight extrinsic 104-0010 was recorded in the local evidence set. Independent historical recheck is unavailable through the pruned endpoint. |
| Official Bittensor testnet | [NetUID 721](benchmarks/testnet/deployment-721.json) registered and activated. The public profile and proof-of-work admission are verified. Miner UIDs 1 and 2 registered for free. UID 0 had no permit at block 8,660,804. Public miner ingress and weights remain unverified. |
| Hosted Supabase | Schema and tenant access were exercised locally in PostgreSQL 18. Hosted activation depends on owner configuration. |
| GitHub Actions | Backend, frontend, subnet and container jobs passed. The Docker preview was started and checked on the runner. [Passing run](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49335637794) |
| Gno.land | Existing realm tested locally. Public-chain deployment state remains in the separate runbook. |

[Public repository](https://github.com/AtharvDhiman/gridflex-protocol-bittensor) · [Render preview](https://gridflex-protocol.onrender.com/) · [Owner actions](REMAINING_OWNER_ACTIONS.md)
