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
  Browser --> Gateway
  Gateway --> Db
  Worker --> Gateway
  Gateway --> Worker
  Validator <--> Miners
  Validator <--> Chain
  Gateway -. snapshot .-> Chain
```

| Mode | Evidence | Execution |
| --- | --- | --- |
| Simulation | Independent local computation | FastAPI, SQLite and optimization worker |
| Localnet | Isolated Subtensor chain and its blocks | SDK adapter and signed neurons |
| Public testnet | Official test chain and observed NetUID | SDK adapter, registered hotkeys, validator permits and reachable miners |
| Public demo | Recorded simulation and optional chain snapshot | Static Next.js assets, optional hosted API |

The FastAPI deployment can serve health, benchmark and discovery requests without training libraries. A worker claims jobs with a renewable-by-retry lease and a unique completion token. An interrupted claim is eligible again after expiry. An optional Supabase instance stores tenant data and queue records. The browser inference worker reads checksum-verified model assets and uses one WASM thread.
