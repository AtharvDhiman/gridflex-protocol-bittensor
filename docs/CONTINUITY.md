# How GridFlex responds when a solver stops

On 19 December 2026 we ran the same signed recovery drill on a development machine and two GitHub-hosted Linux runners. Each ran its own two local solver processes. A third CI job checked the signed pairs from both runners. One project operator controlled the experiment. No production services were deliberately stopped for the drill.

[Interactive replay](https://gridflex-protocol.onrender.com/console/evidence/) · [Local measurements](../benchmarks/continuity/summary.json) · [Signed test messages](../benchmarks/continuity/pairs.json) · [Cloud trial](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/50463099031)

## Process recovery

Each miner runs in a separate process on an ephemeral loopback port. The test warms up the optimizer before it reports ready, then uses a fresh signed challenge with the same synthetic campus inputs at each step. It stops the actual test processes, checks that the missing connections fail, and launches replacement processes. The primary label describes the order of the drill. Both solvers compete normally when available.

| Stage | Verified responses | Decision |
| --- | --- | --- |
| Initial pair | 2 | Compare valid plans |
| LinearDispatch stopped | 1 | PowerX advisory |
| Both stopped | 0 | Withhold the plan |
| Only LinearDispatch restarted | 1 | LinearDispatch advisory |
| PowerX restarted | 2 | Compare fresh valid plans |

The local run took 21.93 seconds including setup and restarts. Round time in the interactive view excludes process startup. In an earlier cold run the opening pair failed the selection check. That run did not record a precise cause. The drill now warms up before accepting requests and reports failure details. These timings cannot predict production recovery time.

The hosted worker makes its selection only after the validator verifies the response, checks the physical schedule and confirms a positive reward. With a missing peer it requires a recognized transient transport error and the expected remaining signer and strategy. It keeps the leaderboard paused and publishes only short-lived selection metadata at [the continuity endpoint](https://gridflex-energy.go.altare.global/v1/continuity). It cannot control equipment or write to the blockchain. The worker retries once after 12 seconds with fresh authorization checks. Failed authentication produces no advisory. The last complete pair remains visible as historical data. A total host outage still interrupts both solvers.

## What the public worker reported during the release

The [rolling public sample](../benchmarks/continuity/public-worker-20261219.json) covers 05:24:35 to 08:25:29 UTC on 19 December. All 60 stored pairs reported two verified, feasible submissions. Observed testnet blocks increased from 8,692,803 to 8,693,708. The median gap between stored rounds was 184.18 seconds and the largest was 184.80 seconds. Reported latency at the 95th percentile was 415.36 ms for UID 1 and 509.77 ms for UID 2, using the 57th sorted observation per solver.

These are summaries from the single operator running two solvers on the same host with synthetic data. The window spans a worker update and two reward policies. A recorded block timestamps the roster check. There was no weight submission. This feed stores recent pairs, so it cannot count every failed attempt or establish uninterrupted access. The public endpoint briefly returned HTTP 503 during replacement. The [separate 48-hour external checks](NETWORK_OPERATIONS.md#measured-ten-minute-coverage) also record failures.

To inspect a newer window use the [public feed](https://gridflex-energy.go.altare.global/v1/live) and select only `schema`, `netuid`, `mode`, `operator_count`, `transport`, `interval_s`, `status`, `chain_writes`, `server_time` and `history`. The [offline checks](../tests/test_monitor_coverage.py) recalculate timing and counts for the archived window. They cannot independently verify signatures from public summaries.

## Reproduction on separate runners

| Recorded run | Local process stages | Simulated peers verified | p95 at 100 peers | 15-second sample |
| --- | --- | --- | --- | --- |
| [Ubuntu 22.04](../benchmarks/continuity/ci-50463099031/trial-ubuntu-22.04/scale.json) | 5/5 | 100/100 | 16.6 ms | 290/290 |
| [Ubuntu 24.04](../benchmarks/continuity/ci-50463099031/trial-ubuntu-24.04/scale.json) | 5/5 | 100/100 | 16.1 ms | 290/290 |

The scale test runs separately using GridAlpha, signed in-process HTTP, eight concurrent requests and ten peers for the short sustained sample. The 100-peer results measure software throughput per machine. They exclude internet transport, remote operator costs and testnet settlement. The replay job rechecks signatures and scores from the two full pairs on each runner, using recorded latency. It cannot authenticate a real operator through a public development identity or prove why a missing response was absent.

## Run it yourself

Use Linux or WSL and the locked Python environment. No wallet, RPC or account is needed. The run only stops the child processes it starts. Keep the recorded evidence intact.

```sh
export UV_PROJECT_ENVIRONMENT=.runtime/continuity-env
uv sync --locked --no-default-groups --group optimizer --group subnet
PY=.runtime/continuity-env/bin/python
"$PY" -m scripts.continuity_trial --folder .runtime/my-trial
"$PY" -m scripts.continuity_trial --folder benchmarks/continuity --verify
"$PY" -m scripts.compare_trials benchmarks/continuity/ci-50463099031
for host in ubuntu-22.04 ubuntu-24.04; do
  "$PY" -m scripts.continuity_trial --folder "benchmarks/continuity/ci-50463099031/trial-$host" --verify
done
```

An outside developer may reproduce the [workflow](../.github/workflows/continuity.yml) in a public fork with standard runners. Use the [existing operator invitation](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/issues/1) to share a public run URL and revision if comfortable. A reproducibility check is separate from participating as a miner or validator. See the [independent operator trial](INDEPENDENT_TRIAL.md) for the next step.
