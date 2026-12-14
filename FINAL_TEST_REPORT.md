# GridFlex final test report

| Acceptance area | Status | Evidence |
| --- | --- | --- |
| Locked setup, native API, frontend and SQLite | PASS | Windows archive-based isolated checkout installed Python and frontend dependencies. Same-origin offline mode built 24 pages and verified a fresh campus simulation. |
| Python, solver, migration and security | PASS | 36 Python tests including AC profile, hosted publication authentication, owner history and receipt controls. Ruff passed. PostgreSQL 18 applied both migrations and passed lease validity, RLS, publisher permissions and idempotency checks. |
| Frontend | PASS | 10 Playwright tests. Lint, TypeScript, standalone build and static export passed. Actual archived localnet replay passed at 390, 768 and 1440 pixels with CSV export. |
| Live Render release | PASS | Eight HTTP probes and live Chromium checks passed. Desktop and phone replayed archived block 605 with 24 intervals and no page errors. The public Attack Lab passed all 24 fixtures. |
| Miner and validator, off-chain and localnet | PASS | Signed SDK loopback, duplicate and unsigned rejection, and separate three-process miners. Two registered localnet miners produced a fresh round at local NetUID 2, block 1321. |
| Historical chain verification | BLOCKED | The strict verifier declined to certify archived local extrinsic 104-0010 because the current RPC has pruned historical state. Unit cases verified wrong signer, wrong call, wrong event index, unfinalized block, wrong historical weights and separate commit status. Previous measured readback is preserved. |
| Official testnet connectivity | PASS | Pinned SDK read best block 8,660,111, finalized 8,660,109 and quoted 1 test TAO at that observation. No GridFlex subnet account or NetUID was assumed. |
| Public testnet registration, signed ingress and weights | BLOCKED | Free funding, wallet and authorized public testnet transaction are pending. |
| Analytics | PASS | New and historical 105-case benchmarks, 24 controlled checks, seven CityLearn slices, ONNX and PPO audit, 100 simulated peers and timed soak. Three requests timed out in the 1,355-request three-minute experiment. |
| Bundled Gno compatibility | PASS | Three local Gno VM tests and lint passed from current workspace. |
| Hosted Supabase | BLOCKED | Both migrations passed in PostgreSQL 18 locally. No configured Supabase project was used for hosted acceptance. |
| CI and containers | PASS | The first run's browser dependency install failed on Ubuntu 26.04. After pinning Ubuntu 24.04 for Playwright 1.58.2, backend, frontend, subnet and Docker all passed. CI built the profiles, started the preview container and verified its public-demo status. [Passing GitHub Actions run](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49335637794) |
| Submission account | BLOCKED | Live public testnet, any organizer eligibility confirmation and submission itself remain open. |

[Benchmark artifacts](benchmarks/final/) · [Historical testnet records](hackathon/TESTNET_EVIDENCE.md) · [Owner actions](REMAINING_OWNER_ACTIONS.md)
