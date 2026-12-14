# Subnet scalability

On 14 December 2026 `uv run --group subnet python -m scripts.measure_subnet` ran 10, 25, 50 and 100 distinct local signing identities through in-process ASGI at concurrency eight. Every response verified. This measures application signing, dispatch and checks on one host and excludes WAN latency, process scheduling across hosts and chain capacity.

| Simulated miners | Verified | p95 round-trip | Wall time |
| ---: | ---: | ---: | ---: |
| 10 | 10 | 53.54 ms | 0.092 s |
| 25 | 25 | 43.19 ms | 0.143 s |
| 50 | 50 | 43.46 ms | 0.264 s |
| 100 | 100 | 57.26 ms | 0.661 s |

The real validator uses bounded concurrent HTTP connections and a round deadline. Slower WAN peers and solver contention require separate observations. Per-validator evidence writes use an indexed SQLite ledger for one host, while scenario and job storage uses a separate store.

[Generated samples](../benchmarks/subnet-refresh/subnet-scale.json)
