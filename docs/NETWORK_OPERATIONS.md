# Network operations

## Compact worker with delegated signing

For an operator who keeps the three registered hotkeys offline between renewals, the [worker image](../infrastructure/energy-worker.Dockerfile) runs both energy solvers and the evaluator in one Python process. In the default mode the solvers are private ASGI applications. They exchange signed requests and responses in memory, with separate temporary identities and a shared process boundary. No public HTTP endpoint or inbound port is needed.

The host reads the official NetUID 721 metagraph before each round. It checks the original public identities and validator permit, then evaluates only the authorized private participants. The resulting records use `offchain-delegated` and `network=offchain`. These are off-chain dispatch results from one operator. They convey no on-chain authority, produce no cryptocurrency rewards, publish no axon and submit no weights. Never import them as direct registered-hotkey signatures or settled network rounds.

1. Use a private persistent volume at `/data`, one replica and a restart policy for process failures. Build from the project root with `infrastructure/energy-worker.Dockerfile`. No wallet, provider credential or data volume belongs in the build context.
2. On first start the host generates three new session keys inside its volume. Retrieve the public JSON following `GRIDFLEX_PAIR` from the intended deployment log. Validate its source and save just the JSON as `.runtime/request.json`. Keep `sessions.json` on the server. An unpaired worker waits for authorization and performs no scoring.
3. With the owner's authorization, run the following command on the original signing computer, using the local wallet name and role names. The command signs a domain-separated, off-chain-only document binding the three session addresses, deployment ID, scope and expiry. It does not connect to any RPC.

```sh
python -m scripts.issue_delegation --request .runtime/request.json \
  --wallet-path "$HOME/.bittensor/wallets" --wallet WALLET_NAME \
  --validator VALIDATOR_NAME --miner1 FIRST_MINER_NAME --miner2 SECOND_MINER_NAME \
  --confirm test:721:offchain --days 90 --output .runtime/authorization.json
```

4. Set only the public certificate JSON as `GRIDFLEX_AUTHORIZATION` and restart with the same volume. Check for two verified replies and advancing observed block numbers in consecutive logs. The worker waits three minutes between cycles. It saves a single rolling checkpoint in `/data/gridflex/last.json`. A new volume requires a new pairing.
5. Renew before the certificate expires, at most 90 days after issuance. To stop the worker, stop the service and remove the certificate from the deployment settings. If a host is compromised, treat its session keys as compromised until expiry. A replacement certificate does not cryptographically revoke old certificates. The registered hotkeys remain on the original computer.

The [Railway Free plan](https://docs.railway.com/pricing/free-plan) is usage-capped. A trial can end after 30 days or when the credit runs out. Check the workspace plan and remaining allowance. The hosted code must stay within the [provider rules](https://railway.com/legal/acceptable-use). There is no proof of work, block production, staking, synthetic keep-alive traffic or paid fallback.

### Altare Always Free

The Singapore worker uses the [tested container build](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/50463188831). In the [Docker app](https://docs.altare.gg/apps/docker) settings, preserve the private `/data` directory and use port 8080 for the public profile. Pin the worker image and set its start command as follows.

```text
ghcr.io/atharvdhiman/gridflex-energy-worker@sha256:ef03710633295eadd01584f67f480ba70e88cac67d281c4a21a9661ff62ae176
python -m scripts.energy_worker --public --origin https://gridflex-energy.go.altare.global
```

Keep the provider-managed HTTPS domain attached to this service. Only set the origin after confirming control of the domain and checking both public profiles. Without `--origin`, public mode evaluates through internal ASGI and reports that transport. Omitting both options restores fully private operation. The single worker keeps up to 60 scored summaries in `/data/gridflex/live-history.json`. A changed session binding discards the old history.

The [live leaderboard and validator monitor](https://atharvdhiman-gridflex-protocol.static.hf.space/console/live/index.html) reads the [public feed](https://gridflex-energy.go.altare.global/v1/live). Open [LinearDispatch · UID 1](https://gridflex-energy.go.altare.global/miners/1) and [PowerX · UID 2](https://gridflex-energy.go.altare.global/miners/2) or append `/health/ready` to either URL. The public dispatch paths accept POST at `/miners/1/v1/dispatch` and `/miners/2/v1/dispatch`. The SDK signs the inner route `/v1/dispatch`. Only the allowlisted validator session may submit signed, fresh challenges after a roster check. Public access does not advertise on-chain axons or grant permission to perform arbitrary computation.

The current allocation is 1 GiB memory, 75% CPU and 4 GiB disk. Keep the certificate in production variables only. Each additional host needs a separate volume, pairing request and authorization.

The 19 December build uses [equivalent schedule credit](REWARD_POLICY.md). Its initial score history starts fresh. The rolling display can include earlier records. On a verified one-solver fallback, [continuity](CONTINUITY.md) reports a time-limited advisory separately from the paused rankings. During replacement the public endpoint briefly returned 503 and the host started automatically. Wait for installation and check the public endpoints before attempting another start. The host can require a linked Discord account for manual start. The previous working digest was `sha256:c077120976bab54004a038b39c94472980a94b8f8f6a8badc3ccb57ada82f408`.

- **Check progress.** In Console, look for two consecutive `signed` entries with increasing `observed_testnet_block`, `mode=offchain-delegated`, `verified_replies=2`, both schedules feasible and `chain_writes=false`. A running instance alone can be waiting for pairing or paused.
- **Check the independent timer.** The [Supabase monitor](SUPABASE.md#external-worker-monitoring) checks the public readiness and worker monitor URLs every five minutes. Its execution history is independent of the worker, the owner's PC and GitHub Actions.
- **Check the worker timer.** The [local monitor](https://gridflex-energy.go.altare.global/health/monitor) probes both mounted miner readiness routes once a minute and checks the validator permit, round freshness and two signed replies reported by the worker. A pause or recovery prompts an immediate fresh probe. It retains ten observations in memory. A restart clears those observations. Use the revision to match the source commit. Samples expire after two minutes. The worker cannot detect a public routing outage through these local probes.
- **Trace a pause.** Inspect the worker log fields `stage`, `reason` and `next_attempt_s`. A temporary connection error during observation or a known transient solver request failure can trigger one retry after 12 seconds. Every attempt checks permission anew. Rejected or unverified signatures, identity mismatches and expired authorization get no early retry. The signed leaderboard only advances on verified pairs.
- **Monitor from outside.** Run `python -m scripts.check_live_energy` from the repository root. The [health workflow](../.github/workflows/energy-health.yml) runs on main pushes and on demand. A [separate timer](../.github/workflows/energy-schedule.yml) calls the same check every ten minutes at UTC minutes 02, 12, 22, 32, 42 and 52. Inspect [runs with the schedule event](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/workflows/energy-schedule.yml?query=event%3Aschedule) separately from push or manual runs. The check fails if identities change, either miner is unavailable, validator permission goes missing or the latest verified pair is at least nine minutes old. It reads public summaries and cannot independently replay private signatures. It prints a renewal warning with 14 days left and fails with seven days left so the owner has time to renew. After replacing a volume, compare and update all three public session pins in the checker against the new signed certificate.
- **Renew.** Before expiry, check the saved public pairing request against the original host and the active certificate. Follow steps 3 and 4 above with a fresh output filename. In Settings → Image → How it runs, replace only `GRIDFLEX_AUTHORIZATION`. Save and check that rounds resume after the restart.
- **Recover.** If the worker reports `paused`, check the expiry, official testnet connection, registered identities and validator permit. If the private volume is lost, pair a fresh installation. Never copy session seeds between hosts. A replacement host starts its own score history.

To inspect GitHub timer evidence without triggering any checks, run the following command in the repository.

```sh
gh run list --workflow energy-schedule.yml --event schedule --limit 10 --json createdAt,status,conclusion,url
```

An empty list means there are no recorded timer runs. Compare the timestamps and conclusions with the [database query](../scripts/verify_worker_monitor.sql). A failed check with a worker error is evidence the timer ran. A missing entry has a different meaning. [GitHub documents possible delays and dropped events](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows#scheduled-workflows-running-at-unexpected-times).

The [Supabase timer](SUPABASE.md#github-actions-backup) independently dispatches once per ten-minute slot. A delayed native GitHub event no longer replaces a dispatch. To verify an automatic dispatch, match its stored GitHub run ID with the event, start time and conclusion. Compare two consecutive slots to assess cadence. A successful manual test alone cannot verify either timer.

#### Measured ten-minute coverage

The [public run records](../benchmarks/continuity/health-20261217-19.csv) cover the 48 hours from 17 December 2026 at 08:20 UTC up to 19 December at 08:20 UTC. GitHub created one labeled dispatch per expected slot, **288/288** within three seconds of the scheduled minute. Of those, **285 succeeded**. The native GitHub schedule created ten additional successful runs. The records distinguish the event types. A dispatch label alone cannot identify who initiated it.

| Run | Outcome | What was observed |
| --- | --- | --- |
| [17 Dec 13:04](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/50059364871) | Failed | The HTTPS readiness request timed out. |
| [18 Dec 20:04](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/50377868120) | Failed | Checkout could not reach GitHub. The worker check never ran. |
| [18 Dec 23:24](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/50409909565) | Cancelled | Checkout did not finish within the job budget. The worker check never ran. |

These are sampled checks of the two hosted solvers and validator. A successful check verifies the worker's public report of fresh signatures and the expected identities. It does not replay the private round or establish continuous availability. For example, a brief HTTP 503 during the 19 December worker replacement occurred between observations.

After this window the workflow gained one bounded checkout retry in a fresh folder. The checker retries an interrupted connection once after two seconds and emits a warning. An HTTP error, malformed response, wrong identity, stale pair or failed validation still fails immediately. Both attempts must use the pinned workflow revision. A failed final checkout fails the job. Historical outcomes remain unchanged.

To compare the [workflow history](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/workflows/energy-schedule.yml) while GitHub retains it, run the following from the repository. Each CSV row records the public run ID, event, UTC slot from the dispatch title, creation and update times, attempt, conclusion and revision. The offline test checks that the recorded slots are distinct and complete.

```sh
gh run list --workflow energy-schedule.yml --branch main --limit 360 \
  --created '2026-12-17T08:20:00Z..2026-12-19T08:19:59Z' \
  --json databaseId,event,displayTitle,createdAt,updatedAt,attempt,conclusion,headSha
python -m pytest -q tests/test_monitor_coverage.py
```

GitHub [workflow notifications](https://docs.github.com/en/actions/concepts/workflows-and-actions/notifications-for-workflow-runs) cover failed runs for the triggering account according to its notification preferences. They cannot report a missing run. Review the cron history separately, especially before renewing the 90-day Actions credential. Rotate it in the dedicated project's Vault, keeping the existing name. Never put the value into a workflow input.

The [Always Free plan](https://altare.gg/en/help/billing/free-package-limits) has no fixed expiry or idle sleep. The [service terms](https://altare.gg/en/terms) allow changes to resource limits and give no uptime guarantee. Use this profile only for synthetic energy optimization, scoring and read-only observations. The current signing authorization expires on 15 March 2027 at 11:20:13 IST.

## Private GridFlex 721 services

Use the [three-service profile](../infrastructure/hosted-721.compose.yml) on a dedicated Linux host only after confirming provider permission for the Bittensor testnet workload, fully sponsored usage and owner authorization for that host's signing keys. The target is a 2 vCPU Linux machine with at least 2 GB RAM and 20 GB storage. The Docker daemon must start when the host boots.

| Role | Identity | Access |
| --- | --- | --- |
| Validator | UID 0 | Reads the official testnet over WSS, signs challenges, checks both responses and writes a local ledger |
| LinearDispatch | UID 1 | Serves the allowlisted validator over its own Unix socket |
| PowerX | UID 2 | Serves the allowlisted validator over a second Unix socket |

The miners have networking disabled. All three services run under one operator. This configuration publishes no ports or axon addresses. It has no mainnet mode, proof-of-work jobs, staking, weight submissions or API publishing. It can run when the original workstation is offline once the host has the required signing access.

### Verify before provisioning

From the checkout on Linux, run these checks without any project wallet. The first uses local development identities and the second only reads the public chain.

```sh
uv run --locked --group subnet python -m scripts.hosted_721_smoke
uv run --locked --group subnet python -m scripts.hosted_721 preflight
docker compose -f infrastructure/hosted-721.compose.yml config --quiet
```

The [CI overlay](../infrastructure/hosted-721.smoke.yml) replaces the signing mounts with disposable volumes and disables all network access. The Docker CI job exercises the containers in a separate project. An off-chain smoke pass says nothing about a running public deployment.

### Signer boundary

Each service expects a single SDK hotkey file, readable without interaction, at `/etc/gridflex/721/miner1`, `/etc/gridflex/721/miner2` or `/etc/gridflex/721/validator` on the host. Keep these outside the checkout. The image runs as UID 1000. Account for namespace mapping and restrict file access to the intended service. Use an owner-approved secure provisioning method. Never put key material in chat, container images, logs, environment variables, GitHub or hosting applications. Keep coldkeys and recovery phrases offline. A server administrator can access files used by the containers. Read-only mounts and application-level restrictions do not prevent host administrators from extracting a hotkey. If the operator cannot trust the server with signing, leave this profile stopped.

### Start and verify after authorization

```sh
docker compose -f infrastructure/hosted-721.compose.yml up --build -d --wait --wait-timeout 420
docker compose -f infrastructure/hosted-721.compose.yml ps
docker compose -f infrastructure/hosted-721.compose.yml exec -T validator python -m scripts.hosted_721 check-validator
```

Repeat the last check after the next three-minute cycle. Confirm an advancing block number and two verified replies. A healthy check confirms both response signatures, independent of whether a schedule won. The validator ignores other advertised peers and refreshes identities and permits before evaluating each new round. It pauses on a mismatch or RPC error. The last signed pair expires from health checks after nine minutes. Services restart on process exit or host reboot unless deliberately stopped. An unhealthy status alone does not restart a running container.

The evidence volume holds `rounds.db` and `last-signed.json`. Monitor disk usage, archive old volumes securely and preserve the ledger before any migration. Scoring pauses below 1 GiB of free space. Stop all three with `docker compose -f infrastructure/hosted-721.compose.yml stop`. Keep the named volumes for recovery.

## Existing network tools

On Linux or WSL install the pinned subnet dependency group. The GridFlex adapter accepts a loopback RPC for localnet and the official v11 test endpoint for public testnet. Choose a dedicated hotkey and keep coldkey recovery material offline.

| Task | Read or preview |
| --- | --- |
| Official test quote and finalized height | `python -m scripts.testnet_preflight` |
| Inspect an existing subnet and public coldkey | `python -m scripts.testnet_preflight --netuid NETUID --coldkey-address ADDRESS` |
| Preview start or registration | `python -m scripts.subnet_lifecycle activate --mode public-testnet --netuid NETUID --wallet OWNER --hotkey VALIDATOR` |
| Run read-only local chain sync | `python -m scripts.chain status --mode localnet --netuid NETUID --refresh-seconds 30 --output .runtime/chain.json` |
| Verify a finalized local receipt readback | `python -m scripts.verify_weights ROUND.json --output VERIFIED.json` |

`scripts.subnet_lifecycle` uses the pinned CLI's dry-run by default. Applying a transaction additionally takes the exact action confirmation and the CLI wallet prompts. With commit-reveal, record the verified commit and its reveal round, then inspect the subsequent chain state separately. A read error for a pruned local block yields `historical-read-unavailable`. Use an archive node or retain contemporaneous decoded results and finalized verification evidence. Never correlate a receipt to latest weights by value alone.

For a stuck SQLite settlement, first verify the signed call and finalized chain evidence under the operator wallet. Back up the ledger before recording the reconciled outcome. The API displays pending or missing evidence without retrying a chain write.

For hosted history, apply both Supabase migrations and configure a fresh official testnet snapshot with GRIDFLEX_CHAIN_SNAPSHOT. Give the authorized validator and gateway a dedicated GRIDFLEX_ROUND_PUBLISH_TOKEN and set the validator's address in GRIDFLEX_ROUND_PUBLISH_HOTKEY on the gateway. Validate a signed evaluation file locally with `python -m scripts.publish_round ROUND.json --api https://API_HOST`. An authorized send adds `--send --confirm public-testnet:NETUID`. The API verifies the scoped HMAC, bounded schema and current permit. It labels these as recorded validator publications. The gateway does not hold wallet secrets. Render Free's public preview does not enable the publish endpoint.
