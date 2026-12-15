# Architecture

```mermaid
flowchart LR
  Browser["Next.js · Fiber landing · 3D twin · ONNX Web worker"]
  Gateway["FastAPI · validation · auth · orchestration"]
  Db["SQLite local / Supabase PostgreSQL"]
  Worker["Local compute worker · solver and evaluation"]
  Miners["Hotkey-signed miner HTTP services"]
  Validator["Validator · feasibility · reward"]
  Chain["Bittensor localnet / testnet"]
  Ledger["SQLite · validator round evidence"]
  Browser --> Gateway
  Gateway --> Db
  Worker --> Gateway
  Gateway --> Worker
  Validator <--> Miners
  Validator <--> Chain
  Gateway -. snapshot .-> Chain
  Validator --> Ledger
  Ledger --> Gateway
```

| Mode | Evidence | Execution |
| --- | --- | --- |
| Simulation | Independent local computation | FastAPI, SQLite and optimization worker |
| Localnet | Isolated Subtensor chain and its blocks | SDK adapter and signed neurons |
| Public testnet | Official test chain and observed NetUID | SDK adapter, registered hotkeys, validator permits and reachable miners |
| Private off-chain rounds | Signed schedules with a read-only observation of NetUID 721 | Two solvers and a validator in one [hosted worker](NETWORK_OPERATIONS.md#compact-worker-with-delegated-signing) with limited session keys |
| Public demo | Recorded simulation and optional chain snapshot | Static Next.js assets, optional hosted API |

The FastAPI deployment can serve health, benchmark and discovery requests without training libraries. A worker claims jobs with a renewable-by-retry lease and a unique completion token. An interrupted claim is eligible again after expiry. An optional Supabase instance stores tenant data and queue records. The browser inference worker reads checksum-verified model assets and uses one WASM thread.

```mermaid
sequenceDiagram
    participant V as Validator
    participant B as Bittensor
    participant M as Independent miners
    participant L as Evidence ledger
    V->>B: Read metagraph and permit
    V->>M: Sign expiring challenge with forecast digest
    M-->>V: Sign dispatch and challenge digest
    V->>V: Recompute balances, metrics and gated reward
    V->>L: Record round and normalized proposals
    opt Owner-approved test-network write
        V->>B: Submit eligible weights
        B-->>V: Receipt and readback
        V->>L: Record submission evidence
    end
```
