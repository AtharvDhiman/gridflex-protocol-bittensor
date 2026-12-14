# Final engineering audit

Baseline `cf97158`, 14 December 2026. See [implementation tracker](IMPLEMENTATION_TRACKER.md) for acceptance evidence.

| Priority | Area | Baseline and issue |
| --- | --- | --- |
| P0 | Chain | Bittensor SDK 11.3.11 signed HTTP and real localnet evidence exist. The independent verifier accepted a block hash and occupied index plus matching weights without examining signer, call or execution events. Public testnet preflight proves access, with GridFlex registration still pending. |
| P0 | Runtime and recovery | Standalone miners and a recurring validator exist. The ledger deduplicates completed evaluations. A crash around submission needs a durable intent state. Miner authentication and deadlines exist, with request lifecycle limits and readiness to verify. |
| P0 | Incentives | Independent feasibility and bounded reference scores exist. Restoring by UID drops legitimate history after a move and ignores history policy identity. Exact duplicate schedules are penalized even when they represent independent convergence. |
| P0 | Dashboard | The UI labels simulations and chain snapshots. Historical rounds lack scoped detailed replay and the public preview needs an explicit recorded evidence path. |
| P1 | Database | Local SQLite job storage and Supabase tenant isolation exist. The local validator ledger is not synchronized to hosted Postgres and hosted authentication must be separate from wallet signing. |
| P1 | Energy and datasets | The single-bus optimizer, CityLearn slices, Open-Meteo adapter and standalone AC feeder cases are reproducible. The optional network-level checks are not yet part of a compatible challenge reward gate. |
| P1 | Research | 105 synthetic scenarios, model registry, seven CityLearn slices and 100 in-process identities exist. Paired uncertainty, independent-validator sensitivity, model evidence and multi-process workload need separate measurements and limitations. |
| P1 | Development and security | Existing tests and container profiles establish a base. Clean setup, dependency checks and end-to-end dry runs need final acceptance evidence. Keep API independent of wallet and solver packages. |
| P2 | Submission | Demo and pitch exist. The source remote is private, testnet authorization and test TAO are outstanding, and final publishing or account changes require explicit permission. Gno remains in its existing scope. |
