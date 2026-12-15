# API reference

Run the gateway locally and open `/docs` for the OpenAPI interaction and request schema. See the [API guide](API_GUIDE.md) for job polling, authorization and workspace ownership.

| Method and path | Behavior |
| --- | --- |
| GET /health/ready | API profile and storage or worker eligibility |
| GET /api/v1/network/status | Environment, chain sync status and current snapshot if configured |
| GET /api/v1/network/metagraph | Scoped snapshot and observed network participants |
| GET /api/v1/network/miners, /validators and /weights | Views derived from the configured snapshot |
| GET /api/v1/network/rounds | Paginated round summaries, with provenance |
| GET /api/v1/network/rounds/{challenge_id} | Scoped historical dispatch, verified metrics and reward composition |
| POST /api/v1/network/round-publications | Optional HTTPS validator publication with HMAC, recent timestamp and permit check |
| GET /api/v1/adversarial-tests/history | Authenticated owner-scoped completed and queued test jobs |
| POST /api/v1/adversarial-tests | Queues one case or the suite |
| GET /api/v1/benchmarks and /models | Recorded benchmark and model metadata |

The public Render deployment serves a bundled historical localnet evaluation. Live chain status remains unconfigured there until an operator configures a verified feed.

## Hosted energy monitor

The [public worker](https://gridflex-energy.go.altare.global/) runs separately from the gateway. Its API is scoped to NetUID 721. The console reads this origin directly. The worker checks testnet membership and scores off-chain synthetic challenges.

| Method and path | Behavior |
| --- | --- |
| GET /v1/live | Current validator permit, expiry, observed block, latest pair and at most 60 completed round summaries. Weights in these summaries are local proposals. When available the latest pair includes the challenge digest, six reward contributions and allowlisted rejection reasons. A restart can delay diagnostics until the next signed pair. |
| GET /health/ready | Worker readiness |
| GET /health/monitor | Last ten automatic in-process checks, at 60-second intervals, with UTC epoch seconds and the image source revision. HTTP 503 means starting, failed or stale. Reading this endpoint never triggers a check. |
| GET /miners/{uid} | Public profile, current readiness, registered address and latest score for UID 1 or 2 |
| GET /miners/{uid}/health/ready | Solver health and delegated session address |
| POST /miners/{uid}/v1/dispatch | Signed challenge for the allowlisted validator session. Requests without authentication return HTTP 401. |

See [public operation and monitoring](NETWORK_OPERATIONS.md#altare-always-free) for the signing path, update interval, deployment command and external health checks.
