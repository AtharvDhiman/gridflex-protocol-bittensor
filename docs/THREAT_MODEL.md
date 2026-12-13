# Threat model

| Boundary | Threat | Implemented check |
| --- | --- | --- |
| Miner response | Fabricated savings or service | Recompute from the submitted dispatch and independent data |
| Neuron HTTP | Forgery, replay, stale challenge | Hotkey signed body, receiver binding, nonce store, deadline, validator allowlist |
| Solver | Oversized tasks and resource contention | Horizon/schema bounds, single concurrent solve per process and solver time limits |
| Job queue | Races and stale completions | Atomic claims, expiring leases and per-attempt completion token |
| Workspace | Cross-tenant reads | Token validation and owner filters in API, RLS at data layer |
| Browser | Model artifact substitution | SHA-256 check before WASM session |
| Chain | Wrong network or invented settlement | Explicit mode allowlist, SDK plans and separate inclusion and reveal evidence |

Remaining exposure includes formal Sybil identity, validator diversity, operator misconfiguration and HTTP metadata confidentiality on raw metagraph endpoints. Prefer HTTPS origins for explicitly configured public peers. Configure network ingress and environment per host.
