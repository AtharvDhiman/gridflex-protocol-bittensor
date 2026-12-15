# GridFlex final test report

| Acceptance area | Status | Evidence |
| --- | --- | --- |
| Locked setup, native API, frontend and SQLite | PASS | Windows archive-based isolated checkout installed Python and frontend dependencies. Same-origin offline mode built 24 pages and verified a fresh campus simulation. |
| Python, solver, migration and security | PASS | 82 Python tests passed in the testnet update, including the recorded signed round and reveal checks. The earlier 36-test run included the AC profile, hosted publication authentication, owner history and receipt controls. Ruff passed. PostgreSQL 18 applied both migrations and passed lease validity, RLS, publisher permissions and idempotency checks. |
| Frontend | PASS | 12 Playwright tests. Lint, TypeScript, standalone build and static export passed. Actual archived localnet replay passed at 390, 768 and 1440 pixels with CSV export. |
| Live Render release | PASS | Eight [HTTP probes](benchmarks/testnet/render-721.json) and Chromium checks at 320, 390, 768 and 1440 pixels passed. Live readback matched both historical hashes, the owner, all three participant keys and recorded weights. Public testnet replay exported 48 rows. Earlier localnet replay and all 24 Attack Lab fixtures passed. |
| Miner and validator, off-chain and localnet | PASS | Signed SDK loopback, duplicate and unsigned rejection, and separate three-process miners. Two registered localnet miners produced a fresh round at local NetUID 2, block 1321. |
| Historical chain verification | BLOCKED | The strict verifier declined to certify archived local extrinsic 104-0010 because the current RPC has pruned historical state. Unit cases verified wrong signer, wrong call, wrong event index, unfinalized block, wrong historical weights and separate commit status. Previous measured readback is preserved. |
| Official testnet connectivity | PASS | Pinned SDK read best block 8,660,111, finalized 8,660,109 and quoted 1 test TAO at that observation. No GridFlex subnet account or NetUID was assumed. |
| Public testnet registration | PASS | 2 free test TAO received, ₹0 personal spend. [NetUID 721](benchmarks/testnet/registration-721.json) registered at extrinsic `8660749-0006` on 15 December 2026 IST. Finalized head was 8,660,751 at verification. |
| Public activation, profile and miner registration | PASS | The [deployment replay](benchmarks/testnet/deployment-721.json) verified eight finalized transactions, activation, identity, proof of work, two miner UIDs and balance reconciliation. |
| Public signed ingress and weights | PASS | [Four signatures, two feasible schedules, a permitted validator and one finalized reveal](hackathon/TESTNET_EVIDENCE.md). The verifier matched `8661150-0006` with block 8,661,474. Both temporary HTTPS endpoints stopped after the round. |
| Hosted energy worker | PASS | The [Altare worker](DEVELOPMENT_STATUS.md) verified two signed replies per cycle over public HTTPS in consecutive rounds. Both miner profiles and health checks responded, and unsigned submissions were rejected. Testnet access was read-only. |
| Independent operators | BLOCKED | All three participating keys were operated by one person. Third-party participation has not been demonstrated. |
| Analytics | PASS | New and historical 105-case benchmarks, 24 controlled checks, seven CityLearn slices, ONNX and PPO audit, 100 simulated peers and timed soak. Three requests timed out in the 1,355-request three-minute experiment. |
| Hosted Supabase | BLOCKED | Both migrations passed in PostgreSQL 18 locally. No configured Supabase project was used for hosted acceptance. |
| CI and containers | PASS | The first run's browser dependency install failed on Ubuntu 26.04. After pinning Ubuntu 24.04 for Playwright 1.58.2, backend, frontend, subnet and Docker all passed. CI built the profiles, started the preview container and verified its public-demo status. [Passing GitHub Actions run](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49392387356) |
| Submission account | BLOCKED | Organizer eligibility confirmation and submission itself remain open. |

[Benchmark artifacts](benchmarks/final/) · [Testnet records](hackathon/TESTNET_EVIDENCE.md) · [Owner actions](REMAINING_OWNER_ACTIONS.md)
