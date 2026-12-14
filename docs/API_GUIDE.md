# API guide

With a running local server, [OpenAPI](http://127.0.0.1:8000/docs) provides request and response schemas. The network view is public. A local loopback client can create or run scenarios. In preview, mutations require the configured workspace auth. Job results use the same owner boundary as creation.

```sh
curl -X POST http://127.0.0.1:8000/api/v1/simulations \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-campus-1' \
  -d '{"name":"North Campus","kind":"campus","seed":21}'
```

Poll `GET /api/v1/simulations/{id}` for queued, running, complete or failed. Read `/results` after completion. For scenario CSV import, send UTF-8 with header names from ScenarioSettings, up to 25 rows and 16 KiB. For forecasts send a bounded array of five features per observation. The browser client is `apps/web/lib/api.ts` and the Python client is `packages/sdk/gridflex_client.py`.

| Endpoint | Source |
| --- | --- |
| GET /api/v1/network/metagraph | SDK-exported snapshot with freshness and environment |
| GET /api/v1/network/miners and /network/validators | Snapshot participants by permit |
| GET /api/v1/network/weights | Observed chain weight rows |
| GET /api/v1/network/rounds?limit=5&offset=0 | Validator ledger for the snapshot's environment and subnet |
| GET /api/v1/adversarial-tests | Supported deterministic validation checks |
| POST /api/v1/adversarial-tests | Queue all checks with an empty body object, or one named case by passing case |
| GET /api/v1/adversarial-tests/{job} | Owner-scoped measured audit output |

The round endpoint returns at most 20 rows per request and reports next_offset for the next batch. It publishes ranking, measured latency, violations, proposed weights and available transaction summaries. Configure the API to read a ledger created by the validator under GRIDFLEX_ROUND_LEDGER. Keep the original audit files and back up the SQLite database as part of the operator's retention policy.
