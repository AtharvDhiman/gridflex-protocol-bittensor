# Subnet scalability

## Five minutes with 100 simulated miners

On 19 December 2026, one Linux environment under WSL ran 100 persistent GridAlpha services in one event loop. The [generated result](../benchmarks/continuity/sustained-100-20261219.json) records **23,900 verified responses from 23,900 attempts** in 239 rounds over 300.05 seconds. The slowest round's 95th percentile was 545.63 ms. Peak memory sampled at round boundaries was 88.52 MiB. We used eight concurrent requests with a one-second pause between rounds.

This test stresses local signature verification and dispatch. The machine also ran other development work. The run does not measure independent operators, wide-area transport, settlement, or 100 heavy optimizers. The [hosted pair and two cloud reproductions](CONTINUITY.md) cover separate workloads. Older samples below include timeouts.

To repeat on Linux, write to a new output path and compare the `soak` section. The separate `recovery` control deliberately makes one peer unavailable before the sustained sample.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run --locked --no-default-groups --group optimizer --group subnet \
  python -m scripts.measure_subnet --soak-seconds 300 --soak-peers 100 --pause-seconds 1 \
  --output .runtime/my-sustained-100.json
```

## Earlier measurements

On 14 December 2026 `uv run --group subnet python -m scripts.measure_subnet` ran 10, 25, 50 and 100 distinct local signing identities through in-process ASGI at concurrency eight. Every response verified. This measures application signing, dispatch and checks on one host and excludes WAN latency, process scheduling across hosts and chain capacity.

| Simulated miners | Verified | p95 round-trip | Wall time |
| ---: | ---: | ---: | ---: |
| 10 | 10 | 53.54 ms | 0.092 s |
| 25 | 25 | 43.19 ms | 0.143 s |
| 50 | 50 | 43.46 ms | 0.264 s |
| 100 | 100 | 57.26 ms | 0.661 s |

The real validator uses bounded concurrent HTTP connections and a round deadline. Slower WAN peers and solver contention require separate observations. Per-validator evidence writes use an indexed SQLite ledger for one host, while scenario and job storage uses a separate store.

## Final signed-transport samples

The expanded ASGI run used distinct SDK development signers at concurrency eight. The table covers one signed challenge round at each size. Each response passed the physical validator and all six rounds were timeout-free. CPU and RSS include the in-process miner services and verifier while excluding other processes.

| Peers | Verified/s | Median ms | p95 ms | p99 ms | Mean verification ms | CPU s | Final RSS MiB | HTTP bytes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 50.3 | 19.63 | 50.52 | 53.27 | 0.22 | 0.03 | 74.85 | 21,517 |
| 5 | 99.7 | 31.49 | 43.84 | 44.97 | 0.15 | 0.04 | 75.12 | 35,862 |
| 10 | 112.9 | 33.52 | 60.00 | 62.31 | 0.16 | 0.07 | 75.48 | 71,745 |
| 25 | 112.8 | 47.85 | 70.05 | 73.73 | 0.17 | 0.14 | 76.06 | 179,365 |
| 50 | 103.0 | 41.36 | 91.40 | 106.59 | 0.13 | 0.30 | 77.12 | 358,736 |
| 100 | 147.8 | 40.59 | 56.53 | 60.30 | 0.13 | 0.46 | 78.70 | 717,681 |

At most eight miners were queried at a time. Signed HTTP bytes include header and body estimates and omit any actual network framing. The non-monotonic tail latencies reflect single-run samples, async scheduling and limited sample counts. The 503 control recovered to all five verified replies on the next round.

The five-peer soak ran **180.012 seconds** through the same miner app objects and nonce stores. It completed 271 rounds and verified 1,352 of 1,355 requests. Three requests timed out, a 0.22% timeout rate. The maximum sampled round p95 was 3,665 ms and peak boundary RSS was 80.78 MiB. The run exercised three minutes on a shared development machine and leaves long-run WAN behavior untested.

The initial environment used SDK 11.3.11 with Pydantic 2.14.4. An isolated lockfile rerun with Pydantic 2.12.5 verified all six peer counts and 280/280 requests in a 30-second soak. The 100-peer locked sample measured 47.25 ms p95 and 176.58 verified responses per second on the same development host. [Locked-version reproduction](../benchmarks/final/scalability-locked.json)

The separate three-process loopback sample verified GridAlpha, LinearDispatch and PowerX over TCP. Round-trip timing ranged from 32 ms to 1.66 s for those specific responses. The two samples belong to distinct environments and timings should be compared within each experiment.

[Original samples](../benchmarks/subnet-refresh/subnet-scale.json) · [Expanded scale, recovery and soak artifact](../benchmarks/final/scalability.json) · [Three-process artifact](../benchmarks/final/local-processes.json) · [Reproduction commands](EXPERIMENT_METHODOLOGY.md)
