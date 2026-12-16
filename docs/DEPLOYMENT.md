# Deployment

Use the [quick start](QUICKSTART.md) for native setup on Windows or Linux. Default local listeners are loopback-only. A restart preserves the default scenario and job database at `.runtime/gridflex.db`.

| Profile | Runs where | Evidence shown |
| --- | --- | --- |
| Local development | Next.js, FastAPI, SQLite and inline optimization on your host | Recorded fixtures and current local simulations |
| Offline demonstration | Static export and FastAPI on one loopback address with local SQLite and optimization | Recorded fixtures and current local simulations |
| Localnet | Owner-operated Subtensor, miners, validator and network snapshot refresher | Isolated chain with localnet provenance |
| Public web preview | Existing Render Free service with the static export and lightweight API | Lightweight simulations, benchmark artifacts and labeled historical round evidence |
| Browser edition | Hugging Face Static Space and a worker on the visitor's device | Quick and full simulation, ONNX inference, recorded rounds and optional read-only testnet comparison |
| Authorized public testnet | Operator-run miner and validator processes outside Render, official testnet RPC and an observed NetUID | Fresh or stale chain data and authorized validator evidence |

### Free browser edition

Run `node apps/web/scripts/check-public-release.mjs` to check the deployed Render video and cloud entry page at 320 and 1366 pixels. With Chrome installed, it checks for a media request before the click, playback, seeking, closing, the sign-in form and the guest route. To check the static Space, pass `https://atharvdhiman-gridflex-protocol.static.hf.space` as its argument. The script sends no login or save requests.

The [public Space](https://huggingface.co/spaces/AtharvDhiman/gridflex-protocol) uses the [static SDK](https://huggingface.co/docs/hub/spaces-sdks-static). The [scenario studio](https://atharvdhiman-gridflex-protocol.static.hf.space/console/scenarios/index.html) uses explicit `index.html` paths so deep links and refreshes work on the static host. No sign-in or running Render service is needed to simulate. The links to API documentation still open Render. Its [free web service](https://render.com/docs/free) can sleep after 15 idle minutes.

From the repository root, build and check the exact files to be published.

```sh
uv run --locked --group grid python -m scripts.build_browser_archive
cd apps/web
npm ci
npm exec -- playwright install chromium
npm run build:browser
python -m http.server 4173 --bind 127.0.0.1 --directory out
```

In a second terminal at the repository root run `node apps/web/scripts/check-browser.mjs http://127.0.0.1:4173`. The test blocks API requests, exercises mobile and desktop navigation, checks solver results, replays a historical round and verifies session recovery. Stop the temporary server after the test.

To publish a reviewed build, copy `infrastructure/browser-space/README.md` and `LICENSE` into `apps/web/out/`. Inspect the export for unexpected or private files. With the Space owner's Hugging Face CLI session, upload only the export directory.

```sh
hf upload AtharvDhiman/gridflex-protocol apps/web/out . --repo-type space
node apps/web/scripts/check-browser.mjs https://atharvdhiman-gridflex-protocol.static.hf.space
```

Quick mode loads up to 16 MB of computation assets. Full mode loads up to 35 MB including SciPy, and can use substantial memory. Outages select Full automatically. The worker shuts down after one minute of inactivity. The last result stays in the tab if session storage is enabled. The only live chain operation is an optional read of public testnet state.

Both web editions connect to the [private cloud workspace](PRIVATE_WORKSPACE.md) directly from the browser using a publishable key. The static Space runs without a server or wallet. The Render frontend build includes the same browser solver for signed-in users. Render's Python API still uses lightweight dependencies. A continuous competition needs reachable miner processes, a validator and access to operator-controlled signing keys. Keep those keys off static hosts.

### Compose

For two private miners and a scoring-only testnet validator on one owner-approved VPS, use the [GridFlex 721 operations guide](NETWORK_OPERATIONS.md#private-gridflex-721-services). Its separate Compose profile does not expose wallet files to the web preview.

Export an operator-chosen `GRIDFLEX_LOCAL_TOKEN` and run `docker compose up --build --wait api web`. Enter the same token in the browser Settings page. This profile binds ports 3000 and 8000 to loopback, writes SQLite to a named volume and waits for API readiness before starting the frontend. Stop it with `docker compose down` to retain state. Docker services use bounded logs and memory with graceful stop time for in-flight work. Restarted services can recover leased queued work.

Start only the public-preview image locally with `docker compose up --build --wait preview`, then open [port 10000](http://127.0.0.1:10000). The API's readiness profile should be `render-preview`. Use the native same-origin demo for persistent local scenarios and full optimization.

On Linux, the optional `miner`, `validator` and `network-sync` services use host networking so a localnet RPC can remain bound to loopback. Set the network and NetUID in your environment, plus the wallet location, name and hotkey for signing services. Give the container user read access to the wallet directory. Provide `GRIDFLEX_ALLOWED_VALIDATOR` for the miner. Start a single role by name, such as `docker compose up --build network-sync`. For multiple miners, use the native wrappers on separate ports and hotkeys or separate Compose projects with distinct configuration. Run native wrappers under WSL on Windows. The Compose validator evaluates and records rounds with no weight-submission arguments.

With the optional network and validator containers writing evidence, set `GRIDFLEX_COMPOSE_CHAIN_SNAPSHOT=/network/chain.json` and `GRIDFLEX_COMPOSE_ROUND_LEDGER=/network/rounds.db` for the local API. Review the snapshot freshness separately from the current round history. Keep wallet material outside the shared evidence volume. Follow the [localnet guide](LOCALNET_GUIDE.md) or [testnet guide](TESTNET_GUIDE.md) before using an external chain.

### Render preview and split workspace

The existing Render deployment uses a root Dockerfile that builds the static frontend and serves it on the same origin as FastAPI. The public preview can run lightweight simulations and feasibility checks. The browser handles ONNX inference. Full optimizer runs, fresh benchmarks and authenticated persistence require the local or configured worker deployment. Preview jobs expire after an hour and can disappear after a service restart. Render Free spins idle services down and has an ephemeral filesystem. Keep continuous miners, validator scoring, weight settlement and refresh processes on an owner-operated host. [Render free service limits](https://render.com/docs/free)

For a split workspace deployment, use the Vercel project root `apps/web`, set `NEXT_PUBLIC_GRIDFLEX_API` and deploy `infrastructure/api.Dockerfile` as its FastAPI backend. Set `GRIDFLEX_ORIGINS` to the frontend origin. Vercel Hobby is available for eligible personal, noncommercial projects. [Vercel Hobby](https://vercel.com/docs/plans/hobby)

For optional server-side queue processing, configure a separate gateway with `GRIDFLEX_SUPABASE_URL`, anon key and backend-only service key after applying the gateway SQL migrations. Send a valid Supabase access token for authenticated jobs. Run the local worker with the matching HTTPS API URL and worker token by using `uv run --locked python -m workers.jobs` or `docker compose up --build worker`. It polls for a leased job and returns the result. Keep worker and database secrets out of browser-exposed variables.

Use `uv run --locked python -m scripts.verify_deployment --web URL --expect-mode public-demo --expect-profile render-preview --output .runtime/deployment-check.json` after an approved deploy. The check reads health, provenance, benchmarks and frontend assets, and exits nonzero on a failure. The web preview uses the same API origin. For split development, add `--api URL` to check a separate origin. Successful HTTP probes establish availability, while the [testnet guide](TESTNET_GUIDE.md) covers independent registered participant and weight verification.
