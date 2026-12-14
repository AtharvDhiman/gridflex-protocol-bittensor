# GridFlex final development report

The GridFlex repository is public and the product can demonstrate independently checked energy dispatch, signed miner responses and labeled historical replay. Public-chain registration and active testnet settlement remain outstanding. See the [release status](FINAL_DEPLOYMENT_STATUS.md) and [owner actions](REMAINING_OWNER_ACTIONS.md).

## Engineering changes

- **Bittensor:** Added explicit mode, endpoint and NetUID validation, action-specific lifecycle dry runs, a bounded preflight, a finalized historical weight verifier and persistent settlement reservations. The verifier fails closed if the block is pruned, the signer or receipt does not match, or the commit's reveal cannot be attributed.
- **Mining and validation:** Added readiness with protocol and SDK versions, a bounded body deadline and solver, duplicate challenge handling and signed response validation. Historical scoring follows a hotkey across UID moves and includes policy versioning through stored parameters. Exact duplicates are observed by default. Weights are restricted to feasible candidates in the current round.
- **Energy and research:** Added a compatible optional campus AC gate, a 24-step causal synthetic replay and Open-Meteo quality metadata. The benchmark compared seven strategies on 105 new cases, repeated the 105 historical cases and verified seven external CityLearn slices. The 98 valid baseline pairs averaged $47.67 savings. The central HiGHS comparison averaged $1.44 in savings. LinearDispatch alone essentially matched competitive selection. [Final benchmark](docs/FINAL_BENCHMARK_REPORT.md)
- **Backend and frontend:** Added scoped replay detail, historical data provenance, owner-scoped Attack Lab history and an optional authorized publisher and Postgres migration. The console adds rank sensitivity, miner comparisons, a judge walkthrough, scenario presets and audit exports. The free preview replays bundled localnet records and does not require the heavy solver or wallet dependencies.
- **Operations:** Added cross-platform launchers, same-origin offline demo, read-only deployment verification, a complete local check runner and validated Compose profiles. The isolated setup and native tests passed. The [test report](FINAL_TEST_REPORT.md) identifies the hosted checks still blocked.

## Reproduce

```sh
bash scripts/setup.sh
bash scripts/start_demo.sh
uv run --locked python -m scripts.run_all_checks
uv run --locked --group subnet python -m scripts.miner_competition
uv run --locked --group subnet python -m scripts.signed_http_smoke
uv run --locked --group subnet python -m scripts.testnet_preflight
uv run --locked --group grid pytest -q
```

In a separate operator environment after setting wallet and allowed validator inputs, use `bash scripts/start_miner.sh --help` and `bash scripts/start_validator.sh --help` for the launch options. Windows equivalents and offline operation are in the [quickstart](docs/QUICKSTART.md). The [network runbook](docs/NETWORK_OPERATIONS.md) explains verifying receipts, registering hotkeys, configuring the dashboard and publishing authenticated round evidence.

[Detailed audit](docs/FINAL_ENGINEERING_AUDIT.md) · [Source and tests](FINAL_TEST_REPORT.md) · [Judging matrix and remaining gates](HACKATHON_READINESS.md)
