# Network operations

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
