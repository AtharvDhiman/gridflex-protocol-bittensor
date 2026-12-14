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
