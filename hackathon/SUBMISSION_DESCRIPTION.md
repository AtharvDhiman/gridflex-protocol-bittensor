# Submission description draft

**GridFlex Protocol · Track 1, Build a Subnet**

GridFlex turns a forecast and a set of site constraints into a competitive engineering task. Each miner submits a schedule with grid, PV, battery, EV and flexible demand actions. Validators independently reject infeasible dispatch, recompute cost and emissions and test withheld realizations before deriving weights. The product includes a scenario studio, command center, digital twin, model registry and reproducible benchmark.

GridFlex registered [NetUID 721](../benchmarks/testnet/registration-721.json) on the official Bittensor testnet on 15 December 2026 IST. Validator UID 0 verified two synthetic schedules over signed HTTPS. Commitment `8661150-0006` revealed at block 8,661,474. One operator ran both miners. The original temporary endpoints are closed. The [live leaderboard and validator monitor](https://atharvdhiman-gridflex-protocol.static.hf.space/console/live/index.html) now shows recurring off-chain rounds between two hosted HTTPS solvers and a single validator. The [public demo](https://gridflex-protocol.onrender.com/console/network/#registration) offers a live chain check and separate localnet and public testnet replay. Review the [testnet evidence](TESTNET_EVIDENCE.md) for on-chain activity and the [final checklist](FINAL_SUBMISSION_CHECKLIST.md) for submission status.

The [Evidence lab](https://gridflex-protocol.onrender.com/console/evidence/) replays a signed process outage, tests how similar schedules share proposed credit and compares the costs of seven strategies across 180 new simulations. Removing LinearDispatch left 180 feasible plans at 0.043% higher average cost than the full pool. A separate household replay found that illustrative fees exceeded modeled savings. Pilot recruitment remains open.

The source history begins with the dispatch prototype and Energy Fibres console on 13 December. The interface adapts a supplied design brief. The December Bittensor work includes signed competition, scoring, on-chain settlement and replay.

[Public source](https://github.com/AtharvDhiman/gridflex-protocol-bittensor) · [Narrated walkthrough](https://gridflex-protocol.onrender.com/gridflex-testnet-721.mp4) · [Short pitch](PITCH_DECK.md)
