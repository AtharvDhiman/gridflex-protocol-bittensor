# Public testnet

GridFlex has already received free test TAO and registered [NetUID 721](../hackathon/TESTNET_EVIDENCE.md). Use that subnet for GridFlex checks. The creation steps below apply only to a new subnet with separate owner approval. The adapter excludes mainnet.

1. Install `bittensor==11.3.11` in Linux/WSL. `btcli --version` should return 11.3.11. This SDK includes the CLI and `bittensor.http_auth`.
2. Owner creates the coldkey and individual miner/validator hotkeys using the current `btcli wallet` help. Keep recovery material offline. The coldkey funds and authorizes registrations, while the hotkeys sign HTTP exchanges and weight submissions.
3. Use `--network test`. [Learn Bittensor](https://learnbittensor.org/concepts/tokenomics/tao) links to the official [Requests for Testnet TAO channel](https://discord.com/channels/799672011265015819/1190048018184011867). An independent option is the [Taoswap community faucet](https://taoswap.org/testnet-faucet) when its [open mode](https://docs.taoswap.org/developers/endpoints/operations/testnet_faucet_create/) is available. Enter only the **public coldkey SS58 address**. Follow the on-screen limits, avoid automated claims, and skip any flow that asks for a mainnet connection, signature, payment or wallet secret.
4. Check `btcli subnet create-cost --network test` and `btcli subnet create --help`. For a public-key-only preview, run `python -m scripts.testnet_preflight --coldkey-address PUBLIC_COLDKEY --owner-hotkey PUBLIC_VALIDATOR_HOTKEY`. Use public sr25519 addresses for both flags. This reads cost and free balance at the specified finalized height, estimates the fee through the SDK and adds the existential deposit as a reserve. The report uses integer RAO (1 billion per test TAO). Recheck immediately before registration. The quote can change before inclusion, and later operations need a separate budget. A sufficient balance alone does not confirm registration.
5. After confirming subnet creation, record the actual NetUID and transaction. Inspect `btcli subnet show NETUID --network test --fallback-endpoints none`, the start schedule and any activation action. Check the current burn cost, register miner and validator hotkeys as needed and obtain the permit required by the chain.
6. Run the miner with its validator allowlist. Verify the announced connection from the validator host with a signed challenge. A mapped HTTPS origin is supported where direct IPv4 ingress is unavailable. Record the endpoint and observed challenge result.
7. Run the validator without submission, inspect its report, then submit with the exact confirmation string after owner approval. Verify the chain event and a later weight read. Record the network, NetUID, UID, block, transaction evidence and commit/reveal state.

For v11, the owner can preview creation with `btcli subnet create --network test --wallet OWNER --wallet-hotkey VALIDATOR --dry-run`. After explicit approval, run the same command without dry-run and record its actual NetUID. Preview participant registration with `btcli subnet register --network test --netuid NETUID --wallet WALLET --wallet-hotkey HOTKEY --dry-run`. Use the current CLI help for the cooldown and activation schedule. Read-only smoke tests use `python -m scripts.testnet_preflight --netuid NETUID --coldkey-address PUBLIC_ADDRESS`. Configure a validator evidence directory and API chain snapshot after registration.

Sources: [Bittensor SDK v11 migration](https://www.bittensor.com/docs/migration) · [SetWeights](https://www.bittensor.com/docs/tx/set-weights) · [Test TAO](https://learnbittensor.org/concepts/tokenomics/tao)

Use [network operations](NETWORK_OPERATIONS.md) for the action-specific lifecycle wrapper, signed miner endpoints, hosted evidence ingestion and finalized receipt checks. The test TAO amount is a changing quote. Verify the latest cost, owner balance and registration schedule immediately before any owner-approved operation.

## Check the registration window

The preflight reads `LastRateLimitedBlock(NetworkLastRegistered)` and `NetworkRateLimit` at one finalized block. The [Subtensor rate limiter](https://github.com/RaoFoundation/subtensor/blob/main/pallets/subtensor/src/utils/rate_limiting.rs) checks the last network registration globally. Another registration can move the earliest block even if your coldkey has never submitted a transaction. A positive balance and a clean SDK fee estimate can coincide with a closed registration window.

When an attempt returns a pre-inclusion rate limit, check the receipt, owner, account nonce and balance before considering any retry. Never repeat a transaction with uncertain inclusion. If another operator took the window, re-read both the schedule and the creation price.

## Verify a direct registration

For immediate, direct registration, verify the public receipt against the canonical block, matching transaction index, signer, hotkey, success event and ownership at registration and at the latest finalized height.

```sh
python -m scripts.verify_testnet_registration --netuid NETUID --owner PUBLIC_COLDKEY \
  --hotkey PUBLIC_OWNER_HOTKEY --extrinsic-id BLOCK-INDEX --block-hash BLOCK_HASH \
  --output .runtime/verified-registration.json
```

Queued, proxy or shielded registrations need separate event correlation. Keep activation, reachability and weight evidence separate from the registration receipt.
