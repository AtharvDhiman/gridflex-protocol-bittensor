# GridFlex Protocol

**Event branch and attribution** · The [Bittensor baseline](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/tree/b5707ae2c827f8991c933c01cf26ecabd18ab8b0) predates the two new applications in this branch. [GridFlex Dispatch Room](editions/agentic/) implements a browser agent network for the Cognizant Open Agentic Web Challenge. [Dispatch Explorer](editions/codestorm/) uses Dart and Serverpod to compare daily outcomes for CodeStorm. Both reuse GridFlex's published synthetic records and branding. The applications were developed with OpenAI Codex assistance. They do not add testnet evidence, independent operators, or measured customer savings to the Bittensor project.

**Every Watt Optimized. Every Decision Verified.**

GridFlex Protocol is a Bittensor subnet for energy scheduling. Miners propose dispatch schedules for modeled buildings and microgrids. Validators check each schedule against physical constraints and recompute cost, emissions, peak import, battery wear and operating resilience.

**Bittensor Global Hackathon · Track 1, Build a Subnet.** The repository history starts on 13 December 2026 with the dispatch prototype and a console adapted from the supplied Energy Fibres design brief. The December subnet work added signed competition, validator checks, replay and the public testnet deployment. See the [change log](CHANGELOG.md) and [third-party notices](docs/THIRD_PARTY.md).

See the [engineering report](FINAL_DEVELOPMENT_REPORT.md), [implementation tracker](docs/IMPLEMENTATION_TRACKER.md) and [hackathon readiness](HACKATHON_READINESS.md) for verified features and remaining work. The [Bittensor testnet guide](docs/TESTNET_GUIDE.md) covers subnet registration and verification.

## Public testnet and demo

**Try the [Evidence lab](https://gridflex-protocol.onrender.com/console/evidence/).** Stop a solver in a recorded [signed recovery drill](docs/CONTINUITY.md), compare [180 synthetic cases](docs/HELDOUT_DISPATCH.md), inspect [reward sharing](docs/REWARD_POLICY.md) and adjust the modeled fee on [three historical household bills](docs/SITE_ECONOMICS.md). [Browser edition](https://atharvdhiman-gridflex-protocol.static.hf.space/console/evidence/index.html) · [Short pitch](hackathon/PITCH_DECK.md).

With LinearDispatch removed, the seven-strategy study still found 180 feasible plans at 0.043% higher mean cost than the full pool. With all solvers, competition cost $0.44 more per day than LinearDispatch alone and reduced peak import by 0.46 kW on average. The project has one operator. Independent adoption and site savings remain open questions.

[Watch the film](https://gridflex-protocol.onrender.com/gridflex-testnet-721.mp4) or open the [cloud workspace](https://gridflex-protocol.onrender.com/console/workspace/). Choose **Continue with GitHub** to save up to 50 scenarios and results across devices. Private simulations run in your browser. Only an explicit save sends the inputs and optional result to Supabase. [Account access and limits](docs/PRIVATE_WORKSPACE.md)

The [household meter replay](docs/METER_REPLAY.md) tests how battery dispatch affects cost and peak demand across 27 days of measured consumption under two hypothetical tariffs.

For reproducible tests outside the hosted pair, see the [independent operator trial](docs/INDEPENDENT_TRIAL.md). It covers offline reproduction and an optional single round limited to agreed miners. The hosted deployment still has one operator.

We welcome [independent miners and validators](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/issues/1) and [volunteers for a read-only meter pilot](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/issues/2). The [pilot guide](docs/METER_PILOT.md) explains how to check intervals and model battery dispatch locally. Comment only to express interest. Keep readings, contact details and credentials private.

Open [GridFlex on Hugging Face](https://atharvdhiman-gridflex-protocol.static.hf.space/) or go straight to [Scenario studio](https://atharvdhiman-gridflex-protocol.static.hf.space/console/scenarios/index.html). The free browser edition runs the verifier and optimizer on your device, including when the Render API is asleep. Choose **Quick** for two strategies or **Full** for six. Use [Network](https://atharvdhiman-gridflex-protocol.static.hf.space/console/network/index.html#registration) to compare the archived receipts with finalized testnet state. Running a scenario creates a simulation and never signs a transaction.

GridFlex registered and activated **NetUID 721** on the official Bittensor testnet on 15 December 2026 IST. The [finalized registration receipt](benchmarks/testnet/registration-721.json) records `SubtensorModule.NetworkAdded` at extrinsic `8660749-0006`. The [deployment record](benchmarks/testnet/deployment-721.json) verifies activation, the public profile and two free miner registrations through proof of work. The project received 2 free test TAO and spent ₹0 of personal funds.

Validator UID 0 submitted **one finalized weight commitment** at `8661150-0006`. The [automatic reveal](benchmarks/testnet/weights-721.json) at block 8,661,474 assigned 50.11% to UID 1 and 49.89% to UID 2. Both miners ran under one operator over temporary HTTPS tunnels, now closed. The data was synthetic.

Open the [live leaderboard and validator monitor](https://atharvdhiman-gridflex-protocol.static.hf.space/console/live/index.html) to follow [LinearDispatch · UID 1](https://gridflex-energy.go.altare.global/miners/1) and [PowerX · UID 2](https://gridflex-energy.go.altare.global/miners/2). UID 0 checks the testnet roster and permit, then verifies both signed HTTPS replies about every three minutes. The page refreshes every 30 seconds. A single operator runs all three sessions with synthetic challenges. Scores and proposed weights are off-chain. See the [public feed](https://gridflex-energy.go.altare.global/v1/live) or the [operator guide](docs/NETWORK_OPERATIONS.md#altare-always-free).

Open the [Render network explorer](https://gridflex-protocol.onrender.com/console/network/#registration) to compare the latest finalized testnet state with the receipt, replay either archived network and export the schedules. The scenario studio runs simulations. Follow the [testnet evidence guide](hackathon/TESTNET_EVIDENCE.md) or run these read-only checks in the Linux or WSL subnet environment.

```sh
btcli subnet show 721 --network test --fallback-endpoints none --json
python -m scripts.verify_round_721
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

[Watch the narrated GridFlex demo (2m 43s)](https://gridflex-protocol.onrender.com/gridflex-testnet-721.mp4) · [Original local demo](artifacts/gridflex-walkthrough.webm) · [Measured benchmark](benchmarks/measured.json)
