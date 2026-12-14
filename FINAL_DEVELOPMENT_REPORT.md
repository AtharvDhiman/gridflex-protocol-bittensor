# GridFlex final development report

The GridFlex repository is public and the product can demonstrate independently checked energy dispatch, signed miner responses and labeled historical replay. **GridFlex registered NetUID 721** on the official Bittensor testnet on 15 December 2026 IST. The [finalized registration](benchmarks/testnet/registration-721.json) records `8660749-0006` and a creation cost of 1 test TAO. The project received 2 free test TAO and spent ₹0 of personal funds. The updated suite passed 82 Python tests and 12 browser flows. The [single-operator public round](benchmarks/testnet/round-721.json) used two temporary HTTPS origins. [Verified settlement](benchmarks/testnet/weights-721.json) confirmed one encrypted submission and its automatic reveal.

See [public testnet evidence](hackathon/TESTNET_EVIDENCE.md) for independent checks of activation, miner connectivity and weights, [release status](FINAL_DEPLOYMENT_STATUS.md) for the hosted demo and [owner actions](REMAINING_OWNER_ACTIONS.md) for submission.

## Engineering changes

- **Bittensor:** Added explicit mode, endpoint and NetUID validation, action-specific lifecycle dry runs, a bounded preflight, a finalized historical weight verifier and persistent settlement reservations. The verifier fails closed if the block is pruned, the signer or receipt does not match, or the commit's reveal cannot be attributed.
- **Mining and validation:** Added readiness with protocol and SDK versions, a bounded body deadline and solver, duplicate challenge handling and signed response validation. Historical scoring follows a hotkey across UID moves and includes policy versioning through stored parameters. Exact duplicates are observed by default. Weights are restricted to feasible candidates in the current round.
- **Energy and research:** Added a compatible optional campus AC gate, a 24-step causal synthetic replay and Open-Meteo quality metadata. The benchmark compared seven strategies on 105 new cases, repeated the 105 historical cases and verified seven external CityLearn slices. The 98 valid baseline pairs averaged $47.67 savings. The central HiGHS comparison averaged $1.44 in savings. LinearDispatch alone essentially matched competitive selection. [Final benchmark](docs/FINAL_BENCHMARK_REPORT.md)
- **Backend and frontend:** Added scoped replay detail, historical data provenance, owner-scoped Attack Lab history and an optional authorized publisher and Postgres migration. The console adds rank sensitivity, miner comparisons, a judge walkthrough, scenario presets and audit exports. The free preview replays separate localnet and testnet records and does not require the heavy solver or wallet dependencies.
- **Operations:** Added cross-platform launchers, same-origin offline demo, read-only deployment verification, a complete local check runner and validated Compose profiles. The isolated setup and native tests passed. The [test report](FINAL_TEST_REPORT.md) identifies the hosted checks still blocked.

## Reproduce

```sh
bash scripts/setup.sh
bash scripts/start_demo.sh
uv run --locked python -m scripts.run_all_checks
uv run --locked --group subnet python -m scripts.miner_competition
uv run --locked --group subnet python -m scripts.signed_http_smoke
uv run --locked --group subnet python -m scripts.subnet_lifecycle inspect --mode public-testnet --netuid 721
uv run --locked --group subnet python -m scripts.verify_round_721
uv run --locked --group grid pytest -q
```

In a separate operator environment after setting wallet and allowed validator inputs, use `bash scripts/start_miner.sh --help` and `bash scripts/start_validator.sh --help` for the launch options. Windows equivalents and offline operation are in the [quickstart](docs/QUICKSTART.md). The [network runbook](docs/NETWORK_OPERATIONS.md) explains verifying receipts, registering hotkeys, configuring the dashboard and publishing authenticated round evidence.

[Detailed audit](docs/FINAL_ENGINEERING_AUDIT.md) · [Source and tests](FINAL_TEST_REPORT.md) · [Judging matrix and remaining gates](HACKATHON_READINESS.md)
