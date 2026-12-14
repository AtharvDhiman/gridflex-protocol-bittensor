# GridFlex Protocol

See the [final engineering report](FINAL_DEVELOPMENT_REPORT.md), [implementation tracker](docs/IMPLEMENTATION_TRACKER.md) and [hackathon readiness](HACKATHON_READINESS.md) for verified features and deployment gates. The [Bittensor testnet guide](docs/TESTNET_GUIDE.md) covers subnet registration and verification. The [Gno.land runbook](docs/GNO_DEPLOYMENT.md) covers the separate Dispatch Audit realm and zero-personal-cost sponsorship workflow.

**Every Watt Optimized. Every Decision Verified.**

GridFlex compares competing energy dispatch strategies. A validator independently verifies constraint compliance and recomputes cost, emissions, peak import, battery wear and operating resilience. The application is a decision-support sandbox for modeled buildings and microgrids.

## Public testnet and demo

GridFlex registered and activated **NetUID 721** on the official Bittensor testnet on 15 December 2026 IST. The [finalized registration receipt](benchmarks/testnet/registration-721.json) records `SubtensorModule.NetworkAdded` at extrinsic `8660749-0006`. The [deployment record](benchmarks/testnet/deployment-721.json) verifies activation, the public profile and two free miner registrations through proof of work. The project received 2 free test TAO and spent ₹0 of personal funds.

Use the [testnet evidence](hackathon/TESTNET_EVIDENCE.md) to check registration, miner connectivity and weight settlement separately. The [Render demo](https://gridflex-protocol.onrender.com/) runs simulations and offers historical localnet replay. For a read-only check of the public subnet with the pinned CLI, run this in the Linux or WSL subnet environment.

```sh
btcli subnet show 721 --network test --fallback-endpoints none --json
```

## Run locally

Requires Node.js 22, Python 3.12 and [uv](https://docs.astral.sh/uv/).

```powershell
./scripts/setup.ps1
uv run --locked uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

In another terminal, run `cd apps/web` and `npm run dev`. Open [the landing page](http://127.0.0.1:3000), [the console](http://127.0.0.1:3000/console) or [the API](http://127.0.0.1:8000/docs). Choose Scenario Studio, configure a site and run a simulation. The command center, miner arena, validator center and digital twin use the selected run. Bundled benchmark and demo artifacts work without a wallet.

## Reproduce the evidence

```sh
uv run --locked python -m scripts.train_models
uv run --locked python -m scripts.benchmark --count 105
uv run --locked pytest -q
cd apps/web
npm run lint
npm run typecheck
npm run build
npm test
```

Keep the API and frontend running for Playwright. Read [current status](DEVELOPMENT_STATUS.md), [blockers](BLOCKERS.md), [architecture](docs/ARCHITECTURE.md), [testnet onboarding](docs/TESTNET_GUIDE.md) and the [hackathon checklist](hackathon/FINAL_SUBMISSION_CHECKLIST.md).

## Data and scope

Benchmark and model samples use generated profiles. Model output is experimental, and the simulator has no equipment control interface. The local dashboard distinguishes recorded simulations from current runs and chain snapshots. The repository includes original energy protocol implementations and a GridFlex adaptation of the user-provided Energy Fibres design brief. Third-party dependencies and fonts are disclosed in [notices](docs/THIRD_PARTY.md).

[MIT License](LICENSE)

[Watch the local product walkthrough](artifacts/gridflex-walkthrough.webm) · [Measured benchmark](benchmarks/measured.json)
