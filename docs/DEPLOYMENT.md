# Deployment

Use the [quick start](QUICKSTART.md) for native setup on Windows or Linux. Default local listeners are loopback-only. A restart preserves the default scenario and job database at `.runtime/gridflex.db`.

| Profile | Runs where | Evidence shown |
| --- | --- | --- |
| Local development | Next.js, FastAPI, SQLite and inline optimization on your host | Recorded fixtures and current local simulations |
| Offline demonstration | Static export and FastAPI on one loopback address with local SQLite and optimization | Recorded fixtures and current local simulations |
| Localnet | Owner-operated Subtensor, miners, validator and network snapshot refresher | Isolated chain with localnet provenance |
| Public web preview | Existing Render Free service with the static export and lightweight API | Lightweight simulations, benchmark artifacts and labeled historical round evidence |
| Authorized public testnet | Operator-run miner and validator processes outside Render, official testnet RPC and an observed NetUID | Fresh or stale chain data and authorized validator evidence |

### Compose

Export an operator-chosen `GRIDFLEX_LOCAL_TOKEN` and run `docker compose up --build --wait api web`. Enter the same token in the browser Settings page. This profile binds ports 3000 and 8000 to loopback, writes SQLite to a named volume and waits for API readiness before starting the frontend. Stop it with `docker compose down` to retain state. Docker services use bounded logs and memory with graceful stop time for in-flight work. Restarted services can recover leased queued work.

Start only the public-preview image locally with `docker compose up --build --wait preview`, then open [port 10000](http://127.0.0.1:10000). The API's readiness profile should be `render-preview`. Use the native same-origin demo for persistent local scenarios and full optimization.

On Linux, the optional `miner`, `validator` and `network-sync` services use host networking so a localnet RPC can remain bound to loopback. Set the network and NetUID in your environment, plus the wallet location, name and hotkey for signing services. Give the container user read access to the wallet directory. Provide `GRIDFLEX_ALLOWED_VALIDATOR` for the miner. Start a single role by name, such as `docker compose up --build network-sync`. For multiple miners, use the native wrappers on separate ports and hotkeys or separate Compose projects with distinct configuration. Run native wrappers under WSL on Windows. The Compose validator evaluates and records rounds with no weight-submission arguments.

With the optional network and validator containers writing evidence, set `GRIDFLEX_COMPOSE_CHAIN_SNAPSHOT=/network/chain.json` and `GRIDFLEX_COMPOSE_ROUND_LEDGER=/network/rounds.db` for the local API. Review the snapshot freshness separately from the current round history. Keep wallet material outside the shared evidence volume. Follow the [localnet guide](LOCALNET_GUIDE.md) or [testnet guide](TESTNET_GUIDE.md) before using an external chain.

### Render preview and split workspace

The existing Render deployment uses a root Dockerfile that builds the static frontend and serves it on the same origin as FastAPI. The public preview can run lightweight simulations and feasibility checks. The browser handles ONNX inference. Full optimizer runs, fresh benchmarks and authenticated persistence require the local or configured worker deployment. Preview jobs expire after an hour and can disappear after a service restart. Render Free spins idle services down and has an ephemeral filesystem. Keep continuous miners, validator scoring, weight settlement and refresh processes on an owner-operated host. [Render free service limits](https://render.com/docs/free)

For a split workspace deployment, use the Vercel project root `apps/web`, set `NEXT_PUBLIC_GRIDFLEX_API` and deploy `infrastructure/api.Dockerfile` as its FastAPI backend. Set `GRIDFLEX_ORIGINS` to the frontend origin. Vercel Hobby is available for eligible personal, noncommercial projects. [Vercel Hobby](https://vercel.com/docs/plans/hobby)

For persistence, create an approved Free Supabase workspace and apply the SQL migration. Configure `GRIDFLEX_SUPABASE_URL`, anon key and backend-only service key. Send a valid Supabase access token for authenticated jobs. Run the local worker with the matching HTTPS API URL and worker token by using `uv run --locked python -m workers.jobs` or `docker compose up --build worker`. It polls for a leased job and returns the result. The browser accepts its workspace session token in Settings. Keep worker and database secrets out of browser-exposed variables.

Use `uv run --locked python -m scripts.verify_deployment --web URL --expect-mode public-demo --expect-profile render-preview --output .runtime/deployment-check.json` after an approved deploy. The check reads health, provenance, benchmarks and frontend assets, and exits nonzero on a failure. The web preview uses the same API origin. For split development, add `--api URL` to check a separate origin. Successful HTTP probes establish availability, while the [testnet guide](TESTNET_GUIDE.md) covers independent registered participant and weight verification.
