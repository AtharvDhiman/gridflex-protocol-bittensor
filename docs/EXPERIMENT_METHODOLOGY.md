# Experiment methodology

## Reproduction

Use the pinned Python and dependency lock. Run the scale and independent-process commands on Linux or WSL with Bittensor 11.3.11. These commands produce off-chain evidence without a wallet account or a chain write.

```sh
uv run --locked python -m scripts.final_benchmark --count 105 --output-dir benchmarks/final
uv run --locked python -m scripts.incentive_benchmark --rounds 45 --output benchmarks/final/incentives.json
uv run --locked --group subnet python -m scripts.measure_subnet --concurrency 8 --soak-seconds 180 --output benchmarks/final/scalability.json
uv run --locked --no-default-groups --group subnet --group optimizer python -m scripts.measure_subnet --soak-seconds 30 --output benchmarks/final/scalability-locked.json
uv run --locked --group subnet python -m scripts.miner_competition --base-port 9150 --output benchmarks/final/local-processes.json
uv run --locked --group rl python -m scripts.audit_models --output benchmarks/final/models.json
uv run --locked python -m scripts.citylearn_benchmark PATH_TO_PINNED_CITYLEARN_DATA --output benchmarks/final/citylearn.json
uv run --locked python -m scripts.benchmark --count 105 --extended --output .runtime/historical-benchmark-20261214.json
```

Use a separate output directory for subsequent runs if preserving these observations. [Dataset revision and unit conventions](DATASET_SOURCES.md)

## Energy scheduling

The final suite covers 15 synthetic scenario categories and seeds 21000–21104 over one 24-hour simulated schedule per case. Forecast uncertainty rotates across 5%, 12% and 24% within categories. Four stress replays use disjoint seeds starting at 76000 with stride eight between cases. The business-as-usual profile charges EVs in arrival order and does not move battery energy or flexible load. The central comparator is the single PowerX solution computed by HiGHS. The competition selects the highest gated reward among feasible baseline, forecast-guided, carbon-aware and mathematical approaches in the candidate set. Business-as-usual is the external baseline for this comparison; the submitted rule-based miner is GridAlpha.

Each schedule is checked against the same battery, availability, demand and EV constraints. The CSV keeps failed outcomes visible and includes business-as-usual rows. Strategy means in `summary.json` apply to valid runs. Reported failure rates divide invalid runs by attempted submissions. The business-as-usual, central and carbon-aware linear contrasts each restrict to pairs where both comparator and winner pass the energy check. They report how many cases were excluded. Differences are winner minus reference. The 95% percentile intervals use 2,000 paired bootstrap draws with replacement after stratification by scenario kind. Standardized effect is the mean paired difference divided by its sample standard deviation. Seeded draws quantify variability within this synthetic study. The measured outputs include solver status and runtime. A solver dual bound for the winner is unavailable.

The CityLearn rerun uses the pinned Building_1 input files, their SHA-256 hashes and seven one-day slices. It adapts the building's load, PV, battery, prices and intensity measurements or profiles to GridFlex's single-bus model. The slices come from one building and never enter the synthetic aggregate.

## Incentives and scale

The incentive replay independently verifies shared candidate schedules across 45 scenario seeds, five policy variants and distinct per-variant weight histories. Default coefficients and stress seeds are evaluated twice as a deterministic control. Other evaluators change stress seeds, carbon weighting or reliability weighting. Kendall tau-b measures ranking agreement on common slots. Total variation measures how far normalized vectors move. HHI measures concentration and the maximum share reports the strongest slot. The round packet includes local controls for deadline, infeasibility, solution similarity and temporary participation loss. These comparisons describe local score aggregation and leave real chain consensus unmeasured.

`measure_subnet` invokes the production signed-HTTP client and miner app in one event loop through HTTPX ASGI. Each peer has a separate development signing identity. Requests and responses are measured as serialized HTTP bodies plus header-size estimates, excluding actual TCP, TLS and framing. Round time includes verification. Latency percentiles are inclusive sample estimates. CPU time is summed over the validator test process, including its miner threads. RSS is measured at round boundaries. A controlled one-peer HTTP 503 verifies whether the same app responds at the next signed round. The fixed-time soak preserves services and nonce stores between requests. Its rounds have new challenge IDs and reproduce one selected scenario shape.

The independent process sample launches three real OS processes on loopback TCP and assigns three distinct signing identities. This evidence remains separate from ASGI, localnet receipts and public testnet. No WAN, multi-host, container, public-scale validation, or day-long soak inference follows from these measurements.

[Final benchmark report](FINAL_BENCHMARK_REPORT.md) · [Model cards](MODEL_CARDS.md) · [Scale observations](SCALABILITY_REPORT.md)
