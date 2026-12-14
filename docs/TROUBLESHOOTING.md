# Troubleshooting

## Local demo

- If a listener is already in use, stop the process you started or run the demo with `--port 3001 --api-port 8001`. The launcher supplies the correct frontend API origin and shuts down its own services on exit.
- If Next.js reports absent packages or Chromium is missing, repeat [quick start](QUICKSTART.md) with the browser installation option. On Linux where Chromium system libraries are missing, use `npm exec -- playwright install --with-deps chromium` from `apps/web` on a host where you can install system packages.
- If an offline build is missing or bundles an old API URL, run the offline launcher without `--reuse-build` to rebuild the same-origin export.
- If a Compose token-protected API rejects a scenario save, reload the token in the browser Settings and check that the local Compose token matches your launch environment. For native SQLite, use a directory the process can write, such as `.runtime`.

## Deployment and chain

- Render can need time for the first request after idle spin-down. Run `scripts.verify_deployment` with an explicit expected mode and a longer per-request timeout if needed. Check the latest deployed commit and liveness independently before diagnosing a frontend issue.
- An API status of unconfigured, disconnected or stale has distinct meaning. Check whether the snapshot exporter is running, whether its file is readable and when the snapshot was generated. A loaded landing page does not establish RPC, peer or transaction success.
- Native Windows can run the web and energy tests. Use WSL or Linux for the pinned subnet SDK when the native Windows package has no compatible build. To avoid sharing the Windows Python environment from WSL, set `UV_PROJECT_ENVIRONMENT` to an independent Linux path before invoking the subnet wrappers.
- If a validator reports no reachable peers, check the observed metagraph, transport endpoint and allowlisted signing hotkey on the miner. Begin with the [miner guide](MINER_GUIDE.md), [validator guide](VALIDATOR_GUIDE.md) and [deployment guide](DEPLOYMENT.md).

Keep logs and generated evidence under `.runtime`. Before sharing logs, remove credentials and wallet recovery material.
