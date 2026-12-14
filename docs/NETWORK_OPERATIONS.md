# Network operations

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
